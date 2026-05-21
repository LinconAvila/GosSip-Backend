import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.room import Room
from app.models.room_member import RoomMember, RoomRole


async def create_room(
    db: AsyncSession,
    *,
    owner_username: str,
    name: str,
    description: str | None = None,
    is_private: bool = False,
) -> dict:
    room = Room(
        name=name,
        description=description,
        is_private=is_private,
        owner_username=owner_username,
    )
    db.add(room)

    await db.flush()

    membership = RoomMember(
        room_id=room.id,
        username=owner_username,
        role=RoomRole.ADMIN,
    )
    db.add(membership)

    await db.commit()
    await db.refresh(room)

    return {
        "id": str(room.id),
        "name": room.name,
        "description": room.description,
        "is_private": room.is_private,
    }


async def get_user_rooms(db: AsyncSession, user: str) -> list[dict]:
    result = await db.execute(
        select(Room.id, Room.name, Room.description)
        .join(RoomMember, RoomMember.room_id == Room.id)
        .where(RoomMember.username == user)
    )
    return [dict(row) for row in result.mappings().all()]


