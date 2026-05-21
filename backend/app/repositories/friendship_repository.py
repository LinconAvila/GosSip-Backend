import uuid
from sqlalchemy import select, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.friendship import Friendship, FriendshipStatus



async def get_by_id(db: AsyncSession, friendship_id: uuid.UUID) -> Friendship | None:
    result = await db.execute(select(Friendship).where(Friendship.id == friendship_id))
    return result.scalar_one_or_none()


async def get_between(db: AsyncSession, username_a: str, username_b: str) -> Friendship | None:
    result = await db.execute(
        select(Friendship).where(
            or_(
                and_(Friendship.sender_username == username_a, Friendship.recipient_username == username_b),
                and_(Friendship.sender_username == username_b, Friendship.recipient_username == username_a),
            )
        )
    )
    return result.scalar_one_or_none()


async def get_friends(db: AsyncSession, username: str) -> list[Friendship]:
    result = await db.execute(
        select(Friendship).where(
            and_(
                or_(
                    Friendship.sender_username == username,
                    Friendship.recipient_username == username,
                ),
                Friendship.status == FriendshipStatus.ACCEPTED,
            )
        )
    )
    return list(result.scalars().all())


async def get_pending(db: AsyncSession, username: str) -> list[Friendship]:
    result = await db.execute(
        select(Friendship).where(
            and_(
                Friendship.recipient_username == username,
                Friendship.status == FriendshipStatus.PENDING,
            )
        )
    )
    return list(result.scalars().all())


async def create(db: AsyncSession, sender_username: str, recipient_username: str) -> Friendship:
    friendship = Friendship(
        sender_username=sender_username,
        recipient_username=recipient_username,
    )
    db.add(friendship)
    await db.commit()
    await db.refresh(friendship)
    return friendship


async def update_status(db: AsyncSession, friendship: Friendship, status: FriendshipStatus) -> Friendship:
    friendship.status = status
    await db.commit()
    await db.refresh(friendship)
    return friendship


async def delete(db: AsyncSession, friendship: Friendship) -> None:
    await db.delete(friendship)
    await db.commit()