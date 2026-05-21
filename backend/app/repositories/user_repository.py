import uuid

from sqlalchemy import select, or_, func  
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def get_by_username(db: AsyncSession, username: str) -> User | None:
    
    result = await db.execute(
        select(User).where(func.lower(User.username) == func.lower(username))
    )
    return result.scalar_one_or_none()


async def get_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def create(
    db: AsyncSession,
    *,
    username: str,
    name: str,
    email: str,
    password_hash: str,
    avatar_color: str,
) -> User:
    user = User(
        username=username,
        name=name,
        email=email,
        password_hash=password_hash,
        avatar_color=avatar_color,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def search_by_username(db: AsyncSession, query: str, limit: int = 10) -> list[User]:
    if not query:
        return []
    stmt = select(User).where(
        or_(User.username.ilike(f"%{query}%"), User.name.ilike(f"%{query}%"))
    ).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()