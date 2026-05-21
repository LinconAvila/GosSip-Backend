from pydantic import BaseModel, Field, field_validator
from app.models.user import DirectMessagePrivacy

# Modelo para representar a atualização de perfil do usuário
class UserUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    username: str | None = Field(None, min_length=3, max_length=32)
    avatar_color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    dm_privacy: DirectMessagePrivacy | None = None

    @field_validator("username")
    @classmethod
    def username_alphanumeric(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not v.replace("_", "").replace("-", "").isalnum():
            raise ValueError(
                "Username must contain only alphanumeric characters, underscores, or hyphens"
            )
        return v.lower()

# Modelo para representar a atualização de senha do usuário
class PasswordUpdate(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8)
    
# Modelo para representar a presença de um usuário
class PresenceEntry(BaseModel):
    username: str
    status: str          
    room_id: str | None  
 
