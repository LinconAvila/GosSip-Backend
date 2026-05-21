import uuid
from datetime import datetime
from sqlalchemy import Text, ForeignKey, Index, func, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base, CreatedAtMixin

class DirectMessage(Base, CreatedAtMixin):
    __tablename__ = "dm_messages"
    
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sender_username: Mapped[str] = mapped_column(ForeignKey("users.username", onupdate="CASCADE", ondelete="CASCADE"), nullable=False)
    recipient_username: Mapped[str] = mapped_column(ForeignKey("users.username", onupdate="CASCADE", ondelete="CASCADE"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    
    
Index(
    "idx_dm_pair",
    func.least(DirectMessage.sender_username, DirectMessage.recipient_username),
    func.greatest(DirectMessage.sender_username, DirectMessage.recipient_username),
    DirectMessage.created_at.desc()
)