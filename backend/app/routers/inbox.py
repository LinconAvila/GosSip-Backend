from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.middleware.auth_middleware import require_auth
from app.models.user import User
from app.models.friendship import Friendship, FriendshipStatus
from app.models.room_invite import RoomInvite, RoomInviteStatus
from app.models.room import Room  # 🔥 IMPORTADO
from app.schemas.inbox import InboxItemResponse

router = APIRouter(prefix="/inbox", tags=["Inbox Central"])

@router.get("", response_model=list[InboxItemResponse])
async def handle_get_my_inbox(
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    
    combined_inbox = []

    friend_stmt = select(Friendship).where(
        Friendship.recipient_username == current_user.username,
        Friendship.status == FriendshipStatus.PENDING
    )
    friend_result = await db.execute(friend_stmt)
    for f in friend_result.scalars().all():
        combined_inbox.append({
            "id": f.id,
            "type": "friend_request",
            "sender": f.sender_username,
            "room_id": None,
            "status": f.status.value,
            "created_at": f.created_at
        })

    
    room_stmt = (
        select(RoomInvite, Room.name.label("room_name"))
        .join(Room, Room.id == RoomInvite.room_id)
        .where(
            RoomInvite.recipient_username == current_user.username,
            RoomInvite.status == RoomInviteStatus.PENDING
        )
    )
    room_result = await db.execute(room_stmt)
    for r, room_name in room_result.all():
        combined_inbox.append({
            "id": r.id,
            "type": "room_invite",
            "sender": r.sender_username,
            "room_id": r.room_id,
            "room_name": room_name,  # 🔥 ENVIADO PARA O FRONTEND
            "status": r.status.value,
            "created_at": r.created_at
        })

    combined_inbox.sort(key=lambda x: x["created_at"], reverse=True)
    return combined_inbox