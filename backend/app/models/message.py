import uuid
from sqlalchemy import Text, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base, CreatedAtMixin


class Message(Base,CreatedAtMixin):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"),
        nullable=False
    )

    sender_username: Mapped[str | None] = mapped_column(
        ForeignKey("users.username", onupdate="CASCADE", ondelete="SET NULL"),
        nullable=True
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    __table_args__ = (
        Index("idx_messages_room_created", "room_id", "created_at"),
    )