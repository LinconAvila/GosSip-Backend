# app/routers/rooms.py

import uuid
import secrets
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.middleware.auth_middleware import require_auth

from app.database import get_db
from app.models.user import User
from app.models.room import Room
from app.models.room_member import RoomMember, RoomRole
from app.models.room_invite import RoomInviteStatus, RoomInvite
from app.schemas.rooms import (
    RoomCreate, RoomResponse,
    RoomJoin, MessageCreate, MessageResponse, RoomInviteCreate, RoomInviteResponse
)
from app.repositories import room_message_repository, room_invite_repository
from app.websocket.handlers import notify_user_async

router = APIRouter(prefix="/rooms", tags=["Rooms"])

@router.post("", response_model=RoomResponse, status_code=201)
async def handle_create_room(
    data: RoomCreate,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    invite_code = secrets.token_urlsafe(8) if data.is_private else None

    new_room = Room(
        name=data.name,
        description=data.description,
        is_private=data.is_private,
        owner_username=current_user.username,
        invite_code=invite_code,
    )
    db.add(new_room)
    await db.flush()

    member = RoomMember(
        room_id=new_room.id,
        username=current_user.username,
        role=RoomRole.OWNER,
    )
    db.add(member)

    await db.commit()
    await db.refresh(new_room)
    return new_room

@router.get("", response_model=list[RoomResponse])
async def handle_list_my_rooms(
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Room)
        .join(RoomMember)
        .where(RoomMember.username == current_user.username)
        .order_by(Room.created_at.desc())
    )
    return list(result.scalars().all())

@router.get("/search", response_model=list[RoomResponse])
async def handle_search_rooms(
    q: str = "",
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    query = select(Room).where(Room.is_private == False)
    if q:
        query = query.where(Room.name.ilike(f"%{q}%"))
    
    result = await db.execute(query.order_by(Room.created_at.desc()).limit(50))
    return list(result.scalars().all())

@router.post("/{room_id}/join", response_model=RoomResponse)
async def handle_join_room(
    room_id: uuid.UUID,
    data: RoomJoin,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Room).where(Room.id == room_id))
    room = result.scalar_one_or_none()

    if not room:
        raise HTTPException(status_code=404, detail="Sala não encontrada")

    if room.is_private and data.invite_code != room.invite_code:
        raise HTTPException(status_code=403, detail="Código de convite inválido")

    member_result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id,
            RoomMember.username == current_user.username,
        )
    )
    if member_result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Usuário já é membro da sala")

    new_member = RoomMember(
        room_id=room_id,
        username=current_user.username,
        role=RoomRole.MEMBER,
    )
    db.add(new_member)
    await db.commit()
    return room

@router.post("/{room_id}/messages", response_model=MessageResponse, status_code=201)
async def handle_send_room_message(
    room_id: uuid.UUID,
    data: MessageCreate,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    member_result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id,
            RoomMember.username == current_user.username,
        )
    )
    if not member_result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Usuário não é membro da sala")

    return await room_message_repository.create_room_message(
        db=db,
        room_id=room_id,
        sender_username=current_user.username,
        content=data.content,
    )

@router.get("/{room_id}/members", status_code=200)
async def handle_get_room_members(
    room_id: uuid.UUID,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    room_result = await db.execute(select(Room).where(Room.id == room_id))
    if not room_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Sala não encontrada")
        
    stmt = (
        select(RoomMember, User)
        .join(User, User.username == RoomMember.username)
        .where(RoomMember.room_id == room_id)
    )
    result = await db.execute(stmt)
    rows = result.all()
    
    members = []
    for member, user in rows:
        members.append({
            "id": f"{member.room_id}-{member.username}",
            "username": user.username,
            "name": user.name,
            "avatar_color": user.avatar_color,
            "is_admin": member.role in (RoomRole.ADMIN, RoomRole.OWNER),
            "is_online": False 
        })
    return members

@router.get("/{room_id}/messages", response_model=list[MessageResponse])
async def handle_get_room_messages(
    room_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    member_result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id,
            RoomMember.username == current_user.username,
        )
    )
    if not member_result.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Usuário não é membro da sala")

    return await room_message_repository.get_room_history(
        db=db,
        room_id=room_id,
        limit=limit,
        offset=offset,
    )

@router.post("/{room_id}/invite", response_model=RoomInviteResponse, status_code=201)
async def handle_invite_user(
    room_id: uuid.UUID,
    data: RoomInviteCreate,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    member_result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id,
            RoomMember.username == current_user.username,
        )
    )
    member = member_result.scalar_one_or_none()
    if not member or member.role not in (RoomRole.ADMIN, RoomRole.OWNER):
        raise HTTPException(status_code=403, detail="Apenas administradores ou donos podem enviar convites")
    
    existing_member_result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id,
            RoomMember.username == data.recipient_username,
        )
    )
    if existing_member_result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Usuário já é membro da sala")

    if await room_invite_repository.get_existing_pending(db, room_id, data.recipient_username):
        raise HTTPException(status_code=409, detail="Já existe um convite pendente para esse usuário")

    # 🔥 CORREÇÃO AQUI: Apagamos qualquer histórico antigo de convites 
    # (recusados ou aceites do passado) para evitar o bloqueio de segurança do Banco de Dados
    old_invite_result = await db.execute(
        select(RoomInvite).where(
            RoomInvite.room_id == room_id,
            RoomInvite.recipient_username == data.recipient_username
        )
    )
    old_invite = old_invite_result.scalar_one_or_none()
    if old_invite:
        await db.delete(old_invite)
        await db.flush()

    # Cria o novo convite com o caminho livre
    invite = await room_invite_repository.create_invite(
        db,
        room_id=room_id,
        sender_username=current_user.username,
        recipient_username=data.recipient_username,
    )
    
    await notify_user_async(data.recipient_username, {"type": "notification"})
    return invite

@router.patch("/{room_id}/members/{target_username}/promote", status_code=200)
async def handle_promote_member(
    room_id: uuid.UUID,
    target_username: str,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    room_result = await db.execute(select(Room).where(Room.id == room_id))
    room = room_result.scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Sala não encontrada")

    if room.owner_username != current_user.username:
        raise HTTPException(status_code=403, detail="Apenas o Admin Master pode promover membros.")

    member_result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id,
            RoomMember.username == target_username,
        )
    )
    member = member_result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Este usuário não é membro desta sala.")

    member.role = RoomRole.ADMIN
    await db.commit()
    return {"message": f"Usuário @{target_username} foi promovido a Administrador."}

@router.delete("/{room_id}/members/{target_username}/kick", status_code=200)
async def handle_kick_member(
    room_id: uuid.UUID,
    target_username: str,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    room_result = await db.execute(select(Room).where(Room.id == room_id))
    room = room_result.scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Sala não encontrada")

    current_member_result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id,
            RoomMember.username == current_user.username,
        )
    )
    current_member = current_member_result.scalar_one_or_none()

    is_owner = room.owner_username == current_user.username
    is_admin = current_member and current_member.role == RoomRole.ADMIN

    if not is_owner and not is_admin:
        raise HTTPException(status_code=403, detail="Você não tem permissões de moderação nesta sala.")

    if target_username == current_user.username:
        raise HTTPException(status_code=400, detail="Você não pode se expulsar. Use a rota de sair da sala.")

    target_result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id,
            RoomMember.username == target_username,
        )
    )
    target_member = target_result.scalar_one_or_none()
    if not target_member:
        raise HTTPException(status_code=404, detail="Usuário alvo não encontrado na sala.")

    if target_member.role == RoomRole.ADMIN and not is_owner:
        raise HTTPException(status_code=403, detail="Admins normais não podem expulsar outros Administradores.")

    if room.owner_username == target_username:
        raise HTTPException(status_code=403, detail="O Criador do grupo não pode ser expulso.")

    await db.delete(target_member)
    await db.commit()
    return {"message": f"Usuário @{target_username} foi removido da sala com sucesso."}

@router.post("/{room_id}/leave", status_code=200)
async def handle_leave_room(
    room_id: uuid.UUID,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    member_result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id, 
            RoomMember.username == current_user.username
        )
    )
    current_member = member_result.scalar_one_or_none()
    
    if not current_member:
        raise HTTPException(status_code=400, detail="Você não faz parte desta sala.")

    if current_member.role == RoomRole.OWNER:
        raise HTTPException(status_code=400, detail="O Criador do grupo não pode abandoná-lo. Use excluir grupo.")

    await db.delete(current_member)
    await db.commit()
    return {"message": "Você saiu da sala com sucesso."}

@router.delete("/{room_id}", status_code=200)
async def handle_delete_room(
    room_id: uuid.UUID,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    room_result = await db.execute(select(Room).where(Room.id == room_id))
    room = room_result.scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Sala não encontrada.")

    member_result = await db.execute(
        select(RoomMember).where(
            RoomMember.room_id == room_id, 
            RoomMember.username == current_user.username
        )
    )
    current_member = member_result.scalar_one_or_none()

    if not current_member or current_member.role != RoomRole.OWNER:
        raise HTTPException(status_code=403, detail="Apenas o criador/owner original tem permissão para excluir esta sala.")

    await db.delete(room)
    await db.commit()
    return {"message": "A sala foi removida com sucesso."}