import uuid
import enum
from sqlalchemy import CheckConstraint, String, Text, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base, TimestampMixin


class DirectMessagePrivacy(enum.Enum):
    EVERYONE = "everyone"
    FRIENDS_ONLY = "friends_only"


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    username: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        index=True,
        nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )

    password_hash: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    avatar_color: Mapped[str] = mapped_column(
        String(7),
        default="#000000",
        nullable=False
    )

    dm_privacy: Mapped[DirectMessagePrivacy] = mapped_column(
        SAEnum(DirectMessagePrivacy, name="dm_privacy_enum"),
        default=DirectMessagePrivacy.EVERYONE,
        nullable=False
    )
    
    __table_args__ = (
            CheckConstraint("length(username) >= 3", name="username_min_length"),
        )