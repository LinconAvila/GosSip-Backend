from datetime import datetime, timezone
from sqlalchemy import select, or_, and_, func, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.direct_message import DirectMessage

async def get_history(
    db: AsyncSession,
    username_a: str,
    username_b: str,
    limit: int = 50,
    offset: int = 0,
) -> list[DirectMessage]:

    result = await db.execute(
        select(DirectMessage)
        .where(
            or_(
                and_(
                    DirectMessage.sender_username == username_a,
                    DirectMessage.recipient_username == username_b,
                ),
                and_(
                    DirectMessage.sender_username == username_b,
                    DirectMessage.recipient_username == username_a,
                ),
            )
        )
        .order_by(DirectMessage.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())

async def create(
    db: AsyncSession,
    sender_username: str,
    recipient_username: str,
    content: str,
) -> DirectMessage:

    message = DirectMessage(
        sender_username=sender_username,
        recipient_username=recipient_username,
        content=content,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def mark_as_read(
    db: AsyncSession,
    sender_username: str,
    recipient_username: str,
) -> None:
    await db.execute(
        update(DirectMessage)
        .where(
            DirectMessage.sender_username == sender_username,
            DirectMessage.recipient_username == recipient_username,
            DirectMessage.read_at == None,
        )
        .values(read_at=datetime.now(timezone.utc))
    )
    await db.commit()
    

async def get_conversations(
    db: AsyncSession,
    username: str,
) -> list[dict]:

    subquery = (
        select(
            func.least(DirectMessage.sender_username, DirectMessage.recipient_username).label("user_a"),
            func.greatest(DirectMessage.sender_username, DirectMessage.recipient_username).label("user_b"),
            func.max(DirectMessage.created_at).label("last_at"),  
        )
        .where(
            or_(
                DirectMessage.sender_username == username,
                DirectMessage.recipient_username == username,
            )
        )
        .group_by("user_a", "user_b")
        .subquery()
    )
    
    result = await db.execute(
        select(DirectMessage)
        .join(
            subquery,
            and_(
                func.least(DirectMessage.sender_username, DirectMessage.recipient_username) == subquery.c.user_a,
                func.greatest(DirectMessage.sender_username, DirectMessage.recipient_username) == subquery.c.user_b,
                DirectMessage.created_at == subquery.c.last_at,
            )
        )
        .order_by(subquery.c.last_at.desc())
    )
    messages = result.scalars().all()
    
    conversations = []
    for msg in messages:
        with_username = (
            msg.recipient_username if msg.sender_username == username else msg.sender_username
        )
        
        unread_result = await db.execute(
            select(func.count())
            .where(
                DirectMessage.sender_username == with_username,
                DirectMessage.recipient_username == username,
                DirectMessage.read_at == None,
            )
        )
        unread = unread_result.scalar_one()
        conversations.append({
            "with_username": with_username,
            "last_message": msg.content,
            "unread_count": unread,
        })
    return conversations