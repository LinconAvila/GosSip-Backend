import uuid
import enum
from datetime import datetime
from sqlalchemy import ForeignKey, Enum as SAEnum, Index, func, String, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class RoomRole(enum.Enum): # Tipos de role em uma sala
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    BANNED = "banned"


class RoomMember(Base): # Associação entre usuários e salas, com seus respectivos roles
    __tablename__ = "room_members"

    room_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rooms.id", onupdate="CASCADE", ondelete="CASCADE"),
        primary_key=True
    )

    username: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("users.username", onupdate="CASCADE", ondelete="CASCADE"),
        primary_key=True
    )

    role: Mapped[RoomRole] = mapped_column(
        SAEnum(RoomRole, name="room_role_enum", create_constraint=True),
        default=RoomRole.MEMBER,
        nullable=False
    )

    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
