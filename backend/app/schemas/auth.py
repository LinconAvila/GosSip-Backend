import uuid
from pydantic import BaseModel, EmailStr, Field, field_validator

# Schemas relacionados à autenticação, usados para validação e formatação de dados nas rotas de autenticação
class SignupRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    username: str = Field(..., min_length=3, max_length=32)
    email: EmailStr
    password: str = Field(..., min_length=8)
    avatar_color: str = Field(default="#000000", pattern=r"^#[0-9a-fA-F]{6}$")

    @field_validator("username")
    @classmethod
    def username_alphanumeric(cls, v: str) -> str:
        if not v.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username must contain only alphanumeric characters, underscores, or hyphens")
        return v.lower()

# Modelo para representar a resposta de autenticação, incluindo os tokens de acesso e atualização, o tipo de token e as informações do usuário autenticado
class LoginRequest(BaseModel):
    email: EmailStr
    password: str

# Modelo para representar a resposta de autenticação, incluindo os tokens de acesso e atualização, o tipo de token e as informações do usuário autenticado
class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

# Modelo para representar as informações públicas de um usuário, como nome, username e cor do avatar
class UserPublicResponse(BaseModel):
    id: uuid.UUID
    username: str
    name: str
    avatar_color: str

    model_config = {"from_attributes": True}

#  Modelo para representar as informações privadas de um usuário, incluindo o email, estendendo as informações públicas do usuário
class UserPrivateResponse(UserPublicResponse):
    email: str

# Modelo para representar a resposta de autenticação, incluindo os tokens de acesso e atualização, o tipo de token e as informações do usuário autenticado
class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserPrivateResponse


class RefreshRequest(BaseModel):
    refresh_token: str