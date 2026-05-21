# app/repositories/room_invite_repository.py

import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.room import Room
from app.models.room_invite import RoomInvite, RoomInviteStatus
from app.models.room_member import RoomMember, RoomRole


# ─── Leitura ──────────────────────────────────────────────────────────────────

async def get_sent_pending_invites(
    db: AsyncSession,
    sender_username: str,
) -> list[tuple[RoomInvite, str | None]]:
    """Retorna todos os convites PENDENTES enviados pelo usuário, com o nome da sala."""
    result = await db.execute(
        select(RoomInvite, Room.name.label("room_name"))
        .join(Room, Room.id == RoomInvite.room_id)
        .where(
            RoomInvite.sender_username == sender_username,
            RoomInvite.status == RoomInviteStatus.PENDING,
        )
        .order_by(RoomInvite.created_at.desc())
    )
    return result.all()


async def get_pending_invite(
    db: AsyncSession,
    invite_id: uuid.UUID,
    sender_username: str,
) -> RoomInvite | None:
    """Busca um convite pendente pelo ID, verificando que o sender bate."""
    result = await db.execute(
        select(RoomInvite).where(
            RoomInvite.id == invite_id,
            RoomInvite.sender_username == sender_username,
            RoomInvite.status == RoomInviteStatus.PENDING,
        )
    )
    return result.scalar_one_or_none()


async def get_invite_by_id(
    db: AsyncSession,
    invite_id: uuid.UUID,
) -> RoomInvite | None:
    """Busca qualquer convite pelo ID (sem filtro de status ou dono)."""
    result = await db.execute(
        select(RoomInvite).where(RoomInvite.id == invite_id)
    )
    return result.scalar_one_or_none()


async def get_existing_pending(
    db: AsyncSession,
    room_id: uuid.UUID,
    recipient_username: str,
) -> RoomInvite | None:
    """Verifica se já existe um convite pendente para esse usuário nessa sala."""
    result = await db.execute(
        select(RoomInvite).where(
            RoomInvite.room_id == room_id,
            RoomInvite.recipient_username == recipient_username,
            RoomInvite.status == RoomInviteStatus.PENDING,
        )
    )
    return result.scalar_one_or_none()


# ─── Escrita ──────────────────────────────────────────────────────────────────

async def create_invite(
    db: AsyncSession,
    room_id: uuid.UUID,
    sender_username: str,
    recipient_username: str,
) -> RoomInvite:
    """Cria um novo convite pendente."""
    invite = RoomInvite(
        room_id=room_id,
        sender_username=sender_username,
        recipient_username=recipient_username,
        status=RoomInviteStatus.PENDING,
    )
    db.add(invite)
    await db.commit()
    await db.refresh(invite)
    return invite


async def update_invite_status(
    db: AsyncSession,
    invite: RoomInvite,
    new_status: RoomInviteStatus,
) -> RoomInvite:
    """Atualiza o status do convite. Se aceito, adiciona o usuário como membro."""
    invite.status = new_status

    if new_status == RoomInviteStatus.ACCEPTED:
        member = RoomMember(
            room_id=invite.room_id,
            username=invite.recipient_username,
            role=RoomRole.MEMBER,
        )
        db.add(member)

    await db.commit()
    await db.refresh(invite)
    return invite


async def delete_invite(
    db: AsyncSession,
    invite: RoomInvite,
) -> None:
    """Deleta (cancela) um convite."""
    await db.delete(invite)
    await db.commit()