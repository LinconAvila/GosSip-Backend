import uuid
from pydantic import BaseModel
from app.models.friendship import FriendshipStatus

# Schemas relacionados a amizades, usados para validação e formatação de dados nas rotas de amizades
class FriendshipResponse(BaseModel):
    id: uuid.UUID
    sender_username: str
    recipient_username: str
    status: FriendshipStatus
    
    
    friend_name: str | None = None
    friend_avatar_color: str | None = None

    model_config = {"from_attributes": True}

# Modelo para representar o corpo da requisição de envio de solicitação de amizade
class FriendRequestBody(BaseModel):
    username: str

# Modelo para representar o corpo da requisição de atualização de status de amizade
class FriendUpdateBody(BaseModel):
    status: FriendshipStatus