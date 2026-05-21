from pydantic import BaseModel
from typing import Optional

# Modelo para representar a solicitação de criação de uma sala de chat
class RoomCreateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    is_private: bool = False
