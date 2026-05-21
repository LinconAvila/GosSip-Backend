
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, and_
from app.websocket.handlers import notify_user_async

from app.database import get_db
from app.middleware.auth_middleware import require_auth
from app.models.user import User
from app.models.friendship import Friendship, FriendshipStatus
from app.schemas.friendship import FriendRequestBody, FriendshipResponse, FriendUpdateBody
from app.services.friendship_service import (
    FriendshipError, get_friends, get_pending, send_request, update_status, remove
)

router = APIRouter(prefix="/friends", tags=["Friends"])


@router.get("", response_model=list[FriendshipResponse])
async def handle_get_friends(
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    friendships = await get_friends(db, current_user.username)
    enriched_result = []

    for f in friendships:
        friend_username = (
            f.recipient_username
            if f.sender_username == current_user.username
            else f.sender_username
        )
        user_query = await db.execute(select(User).where(User.username == friend_username))
        friend_profile = user_query.scalar_one_or_none()

        enriched_result.append({
            "id": f.id,
            "sender_username": f.sender_username,
            "recipient_username": f.recipient_username,
            "status": f.status,
            "friend_name": friend_profile.name if friend_profile else friend_username,
            "friend_avatar_color": friend_profile.avatar_color if friend_profile else "#247BA0",
        })

    return enriched_result


@router.get("/pending", response_model=list[FriendshipResponse])
async def handle_get_pending(
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """
    Retorna APENAS convites com status=PENDING onde o usuário é sender OU recipient.

    NÃO delega para friendship_repository.get_pending() porque esse método
    provavelmente filtra só recipient_username == current_user, excluindo os
    convites enviados (outgoing). A query direta aqui garante os dois lados
    E o filtro estrito de status, evitando que registros 'declined' apareçam
    após uma recusa.
    """
    stmt = select(Friendship).where(
        Friendship.status == FriendshipStatus.PENDING,
        or_(
            Friendship.sender_username == current_user.username,
            Friendship.recipient_username == current_user.username,
        )
    )
    result = await db.execute(stmt)
    friendships = result.scalars().all()

    # Enriquece com nome e cor do peer — igual ao que /friends já faz.
    # Sem isso, friend_name e friend_avatar_color chegam null no frontend.
    enriched = []
    for f in friendships:
        peer_username = (
            f.recipient_username
            if f.sender_username == current_user.username
            else f.sender_username
        )
        peer_result = await db.execute(select(User).where(User.username == peer_username))
        peer_profile = peer_result.scalar_one_or_none()

        enriched.append({
            "id": f.id,
            "sender_username": f.sender_username,
            "recipient_username": f.recipient_username,
            "status": f.status,
            "friend_name": peer_profile.name if peer_profile else peer_username,
            "friend_avatar_color": peer_profile.avatar_color if peer_profile else "#247BA0",
        })

    return enriched


@router.post("/request", response_model=FriendshipResponse, status_code=201)
async def handle_send_request(
    data: FriendRequestBody,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    # Bloqueia auto-convite no router antes do service.
    if data.username == current_user.username:
        raise HTTPException(status_code=400, detail="Cannot send a friend request to yourself.")

    # Verifica existência de registro ativo (PENDING ou ACCEPTED) em qualquer direção.
    # O service só chama get_between(sender, recipient) — não verifica a direção inversa.
    # Esta checagem no router cobre o caso onde B tenta convidar A quando A já convidou B.
    existing_stmt = select(Friendship).where(
        or_(
            and_(
                Friendship.sender_username == current_user.username,
                Friendship.recipient_username == data.username,
            ),
            and_(
                Friendship.sender_username == data.username,
                Friendship.recipient_username == current_user.username,
            ),
        ),
        Friendship.status.in_([FriendshipStatus.PENDING, FriendshipStatus.ACCEPTED]),
    )
    existing_result = await db.execute(existing_stmt)
    existing = existing_result.scalar_one_or_none()

    if existing:
        if existing.status == FriendshipStatus.ACCEPTED:
            raise HTTPException(status_code=409, detail="Already friends.")

        if existing.sender_username == current_user.username:
            # Usuário já enviou — idempotente, não duplica.
            raise HTTPException(status_code=409, detail="Friend request already sent.")

        # FIX (paradoxo A↔B): o outro já enviou convite para este usuário.
        # Auto-aceita em vez de criar segundo registro invertido.
        existing.status = FriendshipStatus.ACCEPTED
        await db.commit()
        await db.refresh(existing)
        await notify_user_async(data.username, {"type": "notification"})
        await notify_user_async(current_user.username, {"type": "notification"})
        return existing

    try:
        result = await send_request(db, current_user.username, data.username)
        await notify_user_async(data.username, {"type": "notification"})
        return result
    except FriendshipError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.patch("/{friendship_id}", response_model=FriendshipResponse)
async def handle_update_status(
    friendship_id: uuid.UUID,
    data: FriendUpdateBody,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """
    Aceitar/recusar convite recebido (recipient).
    Cancelar convite enviado (sender via status='declined').

    O router valida que o registro ainda está PENDING antes de chamar o service,
    garantindo que um segundo clique após a ação já ter sido processada receba
    404 em vez de aplicar uma transição inválida de estado.
    """
    # Valida que o registro existe e ainda está pendente.
    fr_result = await db.execute(
        select(Friendship).where(
            Friendship.id == friendship_id,
            Friendship.status == FriendshipStatus.PENDING,
        )
    )
    friendship = fr_result.scalar_one_or_none()

    if not friendship:
        raise HTTPException(status_code=404, detail="Pending request not found.")

    is_recipient = friendship.recipient_username == current_user.username
    is_sender    = friendship.sender_username    == current_user.username

    if not is_recipient and not is_sender:
        raise HTTPException(status_code=403, detail="Not authorized.")

    if data.status == "accepted" and not is_recipient:
        raise HTTPException(status_code=403, detail="Only the recipient can accept a friend request.")

    try:
        result = await update_status(db, friendship_id, current_user.username, data.status)
        # Notifica o outro lado para atualizar em tempo real.
        peer = friendship.sender_username if is_recipient else friendship.recipient_username
        await notify_user_async(peer, {"type": "notification"})
        return result
    except FriendshipError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.delete("/{friendship_id}", status_code=204)
async def handle_remove(
    friendship_id: uuid.UUID,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    friendship_result = await db.execute(
        select(Friendship).where(Friendship.id == friendship_id)
    )
    friendship = friendship_result.scalar_one_or_none()

    if friendship:
        peer_username = (
            friendship.recipient_username
            if friendship.sender_username == current_user.username
            else friendship.sender_username
        )
    else:
        peer_username = None

    try:
        await remove(db, friendship_id, current_user.username)
    except FriendshipError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    if peer_username:
        await notify_user_async(peer_username, {
            "type": "friend_removed",
            "by": current_user.username,
        })