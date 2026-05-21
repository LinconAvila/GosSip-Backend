# app/routers/room_invite.py

import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth_middleware import require_auth
from app.models.user import User
from app.models.room_invite import RoomInviteStatus
from app.repositories import room_invite_repository
from app.schemas.rooms import RoomInviteResponse
from pydantic import BaseModel
from datetime import datetime

router = APIRouter(prefix="/rooms", tags=["Room Invites"])


# ─── Schema local (resposta dos convites enviados) ────────────────────────────

class SentRoomInviteOut(BaseModel):
    id: uuid.UUID
    room_id: uuid.UUID
    room_name: str | None
    recipient_username: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ─── GET /rooms/invites/sent ──────────────────────────────────────────────────
# Convites de sala PENDENTES enviados pelo usuário logado.
# ATENÇÃO: esta rota deve ser registrada no main.py ANTES do router de rooms
# para que /rooms/invites/sent não colida com /rooms/{room_id}.

@router.get("/invites/sent", response_model=list[SentRoomInviteOut])
async def handle_get_sent_invites(
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    rows = await room_invite_repository.get_sent_pending_invites(
        db, sender_username=current_user.username
    )
    return [
        SentRoomInviteOut(
            id=invite.id,
            room_id=invite.room_id,
            room_name=room_name,
            recipient_username=invite.recipient_username,
            status=invite.status.value,
            created_at=invite.created_at,
        )
        for invite, room_name in rows
    ]


# ─── PATCH /rooms/invites/{invite_id} ────────────────────────────────────────
# Aceitar ou recusar um convite recebido.

@router.patch("/invites/{invite_id}", response_model=RoomInviteResponse)
async def handle_update_invite(
    invite_id: uuid.UUID,
    data: dict,  # usa RoomInviteUpdate do schema se preferir
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    from app.schemas.rooms import RoomInviteUpdate
    from app.websocket.handlers import notify_user_async

    # reparse com o schema correto
    parsed = RoomInviteUpdate(**data) if isinstance(data, dict) else data

    invite = await room_invite_repository.get_invite_by_id(db, invite_id)

    if not invite:
        raise HTTPException(status_code=404, detail="Convite não encontrado")
    if invite.recipient_username != current_user.username:
        raise HTTPException(status_code=403, detail="Apenas o destinatário pode responder ao convite")
    if invite.status != RoomInviteStatus.PENDING:
        raise HTTPException(status_code=400, detail="Convite já foi respondido")

    updated = await room_invite_repository.update_invite_status(db, invite, parsed.status)

    # Notifica o remetente em tempo real
    try:
        await notify_user_async(invite.sender_username, {"type": "notification"})
    except Exception:
        pass

    return updated


# ─── DELETE /rooms/invites/{invite_id} ───────────────────────────────────────
# Cancelar um convite ENVIADO (só o sender, só se ainda pendente).

@router.delete("/invites/{invite_id}", status_code=204)
async def handle_cancel_invite(
    invite_id: uuid.UUID,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    invite = await room_invite_repository.get_pending_invite(
        db, invite_id=invite_id, sender_username=current_user.username
    )

    if not invite:
        raise HTTPException(status_code=404, detail="Convite não encontrado ou já resolvido")

    await room_invite_repository.delete_invite(db, invite)