import uuid
import enum
from datetime import datetime
from sqlalchemy import (
    ForeignKey,
    Enum as SAEnum,
    CheckConstraint,
    UniqueConstraint,
    text,
    DateTime
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base, CreatedAtMixin


class RoomInviteStatus(enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"


class RoomInvite(Base, CreatedAtMixin):
    __tablename__ = "room_invites"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    room_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rooms.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    sender_username: Mapped[str] = mapped_column(
        ForeignKey("users.username", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False
    )

    recipient_username: Mapped[str] = mapped_column(
        ForeignKey("users.username", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False
    )

    status: Mapped[RoomInviteStatus] = mapped_column(
        SAEnum(
            RoomInviteStatus,
            name="room_invite_status_enum",
            create_constraint=True
        ),
        default=RoomInviteStatus.PENDING,
        nullable=False
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now() + interval '7 days'"),
        nullable=False
    )
    
    __table_args__ = (
        CheckConstraint(
            "sender_username <> recipient_username",
            name="check_invite_self"
        ),
        UniqueConstraint(
            "room_id",
            "recipient_username",
            name="unique_room_invite"
        ),
    )