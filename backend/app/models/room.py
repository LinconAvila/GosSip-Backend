import uuid
from sqlalchemy import String, Text, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base, TimestampMixin


class Room(Base, TimestampMixin):
    __tablename__ = "rooms"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(Text)

    is_private: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    owner_username: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("users.username", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    invite_code: Mapped[str | None] = mapped_column(
        String, # Adicionar limitação depois
        unique=True,
        index=True,
        nullable=True
    )