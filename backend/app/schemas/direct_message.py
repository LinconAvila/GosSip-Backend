import uuid
from datetime import datetime
from pydantic import BaseModel, Field

# Schemas relacionados a mensagens diretas, usados para validação e formatação de dados nas rotas de mensagens diretas
class DirectMessageResponse(BaseModel):
    id: uuid.UUID
    sender_username: str
    recipient_username: str
    content: str
    read_at: datetime | None
    created_at: datetime
    
    model_config = { "from_attributes": True }
    
# Modelo para representar a resposta de uma conversa, incluindo o usuário com quem se tem a conversa, a última mensagem e a contagem de mensagens não lidas
class ConversationResponse(BaseModel):
    with_username: str
    last_message: str
    unread_count: int
    
# Modelo para representar o corpo da requisição de envio de mensagem direta, com validação de conteúdo    
class SendDirectMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)
    