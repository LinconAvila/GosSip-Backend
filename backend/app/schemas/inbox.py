import uuid
from pydantic import BaseModel
from datetime import datetime

# Modelo para representar um item na caixa de entrada do usuário, como convites para salas ou mensagens diretas
class InboxItemResponse(BaseModel):
    id: uuid.UUID
    type: str          
    sender: str       
    room_id: uuid.UUID | None = None 
    room_name: str | None = None
    status: str        
    created_at: datetime

    class Config:
        from_attributes = True