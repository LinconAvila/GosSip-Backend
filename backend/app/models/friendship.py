import uuid
import enum
from sqlalchemy import ForeignKey, Enum as SAEnum, CheckConstraint, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base, TimestampMixin


class FriendshipStatus(enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    BLOCKED = "blocked"


class Friendship(Base, TimestampMixin):
    __tablename__ = "friendships"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    sender_username: Mapped[str] = mapped_column(
        ForeignKey("users.username", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False
    )

    recipient_username: Mapped[str] = mapped_column(
        ForeignKey("users.username", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False
    )

    status: Mapped[FriendshipStatus] = mapped_column(
        SAEnum(FriendshipStatus, name="friendship_status_enum"),
        default=FriendshipStatus.PENDING,
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "sender_username",
            "recipient_username",
            name="uq_friendship_pair"
        ),
        CheckConstraint(
            "sender_username <> recipient_username",
            name="check_not_self_friendship"
        ),
    )