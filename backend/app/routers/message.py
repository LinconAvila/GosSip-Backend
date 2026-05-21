import uuid
from pydantic import BaseModel, Field
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth_middleware import require_auth
from app.models.user import User
from app.repositories import message_repository, room_member_repository



class MessageResponse(BaseModel):
    id: uuid.UUID
    room_id: uuid.UUID
    sender_username: str | None
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}



router = APIRouter(prefix="/rooms", tags=["Messages"])


@router.get("/{room_id}/history", response_model=list[MessageResponse])
async def handle_get_history(
    room_id: uuid.UUID,
    limit: int = Query(default=50, le=100),
    offset: int = Query(default=0),
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    member = await room_member_repository.get_member(db, str(room_id), current_user.username)
    if not member:
        raise HTTPException(status_code=403, detail="NOT_MEMBER")

    return await message_repository.get_history(db, str(room_id), limit, offset)