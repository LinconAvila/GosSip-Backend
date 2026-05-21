from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.message import Message
import uuid

async def get_room_history(
    db: AsyncSession,
    room_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
) -> list[Message]:
    result = await db.execute(
        select(Message)
        .where(Message.room_id == room_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())

async def create_room_message(
    db: AsyncSession,
    room_id: uuid.UUID,
    sender_username: str,
    content: str,
) -> Message:
    new_msg = Message(
        room_id=room_id,
        sender_username=sender_username,
        content=content
    )
    db.add(new_msg)
    await db.commit()
    await db.refresh(new_msg)
    return new_msg