import uuid
from datetime import datetime
from pydantic import BaseModel

# Schemas relacionados a mensagens, usados para validação e formatação de dados nas rotas de mensagens
class MessageResponse(BaseModel):
    id: uuid.UUID
    room_id: uuid.UUID
    sender_username: str | None
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}

# Modelo para representar a resposta do histórico de mensagens de uma sala
class HistoryResponse(BaseModel):
    messages: list[MessageResponse]