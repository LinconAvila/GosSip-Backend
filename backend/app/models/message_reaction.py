import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, func, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class MessageReaction(Base):
    __tablename__ = "message_reactions"

    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("messages.id", ondelete="CASCADE"),
        primary_key=True
    )

    username: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("users.username", onupdate="CASCADE", ondelete="CASCADE"),
        primary_key=True
    )

    emoji: Mapped[str] = mapped_column(
        String(16),
        primary_key=True
    )

    reacted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )