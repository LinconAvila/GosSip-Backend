import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.message import Message


async def create(
    db: AsyncSession,
    room_id: str,
    sender_username: str,
    content: str,
    msg_id: str,
) -> Message:
    message = Message(
        id=uuid.UUID(msg_id),
        room_id=uuid.UUID(room_id),
        sender_username=sender_username,
        content=content,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def get_last_50(
    db: AsyncSession,
    room_id: str,
) -> list[dict]:
    result = await db.execute(
        select(Message)
        .where(Message.room_id == uuid.UUID(room_id))
        .order_by(Message.created_at.desc())
        .limit(50)
    )
    messages = result.scalars().all()
    return [
        {
            "id": str(m.id),
            "room_id": str(m.room_id),
            "sender_username": m.sender_username,
            "content": m.content,
            "created_at": m.created_at.isoformat(),
        }
        for m in reversed(messages)
    ]


async def get_history(
    db: AsyncSession,
    room_id: str,
    limit: int = 50,
    offset: int = 0,
) -> list[Message]:
    result = await db.execute(
        select(Message)
        .where(Message.room_id == uuid.UUID(room_id))
        .order_by(Message.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())