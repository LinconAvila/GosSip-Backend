import uuid
from datetime import datetime
from pydantic import BaseModel, Field 
from app.models.room_invite import RoomInviteStatus

# Schemas relacionados a salas de chat, mensagens, convites e reações, usados para validação e formatação de dados nas rotas de salas
class RoomCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    is_private: bool = False

# Modelo para representar a resposta de uma sala
class RoomResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    is_private: bool
    owner_username: str
    invite_code: str | None
    created_at: datetime

    model_config = {"from_attributes": True}

# Modelo para representar a solicitação de entrada em uma sala
class RoomJoin(BaseModel): 
    invite_code: str | None = None

# Modelo para representar a criação de uma mensagem em uma sala
class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)

# Modelo para representar a resposta de uma mensagem em uma sala
class MessageResponse(BaseModel):
    id: uuid.UUID
    room_id: uuid.UUID
    content: str
    sender_username: str | None
    created_at: datetime

    model_config = {"from_attributes": True}

# Modelo para representar a criação de um convite para uma sala
class RoomInviteCreate(BaseModel):
    recipient_username: str = Field(..., min_length=3)


class RoomInviteUpdate(BaseModel):
    status: RoomInviteStatus


class RoomInviteResponse(BaseModel):
    id: uuid.UUID
    room_id: uuid.UUID
    sender_username: str 
    recipient_username: str
    status: RoomInviteStatus
    created_at: datetime
    expires_at: datetime

    model_config = {"from_attributes": True}

# Modelo para representar a criação de uma reação a uma mensagem em uma sala
class MessageReactionCreate(BaseModel):
    emoji: str

# Modelo para representar a resposta de uma reação a uma mensagem em uma sala
class MessageReactionResponse(BaseModel):
    emoji: str
    username: str
    message_id: uuid.UUID

    model_config = {"from_attributes": True}