import uuid
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import create_access_token, create_refresh_token, decode_token, hash_password, verify_password
from app.models.user import User
from app.repositories import user_repository
from app.schemas.auth import AuthResponse, LoginRequest, SignupRequest, UserPrivateResponse
from app.redis.client import (
    blacklist_token, is_token_blacklisted,
    save_refresh_token, get_refresh_token_user, delete_refresh_token
)

# Serviço de autenticação, responsável por lidar com cadastro, login, refresh e logout de usuários
class AuthError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)

# Função auxiliar para construir a resposta de autenticação, gerando tokens e formatando o usuário
async def _build_auth_response(user: User) -> AuthResponse:
    access_token, access_jti = create_access_token({"sub": str(user.id)})
    refresh_token, refresh_jti = create_refresh_token()
    await save_refresh_token(str(user.id), refresh_jti)
    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserPrivateResponse.model_validate(user),
    )

# Endpoint para cadastro de novos usuários, garantindo unicidade de email e username
async def signup(db: AsyncSession, data: SignupRequest) -> AuthResponse:
    if await user_repository.get_by_email(db, data.email):
        raise AuthError("Email already in use", status_code=409)
    if await user_repository.get_by_username(db, data.username):
        raise AuthError("Username already in use", status_code=409)
    user = await user_repository.create(
        db,
        username=data.username,
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        avatar_color=data.avatar_color,
    )
    return await _build_auth_response(user)

# Endpoint para login, gerando tokens de acesso e refresh token
async def login(db: AsyncSession, data: LoginRequest) -> AuthResponse:
    user = await user_repository.get_by_email(db, data.email)
    if not user or not verify_password(data.password, user.password_hash):
        raise AuthError("Invalid email or password", status_code=401)
    return await _build_auth_response(user)

# Endpoint para refresh, gerando um novo token de acesso a partir do refresh token
async def refresh(db: AsyncSession, token: str) -> AuthResponse:
    try:
        payload = decode_token(token)
        if payload.get("type") != "refresh":
            raise AuthError("Invalid token type", status_code=401)
        jti = payload["jti"]
    except (JWTError, KeyError):
        raise AuthError("Invalid or expired refresh token", status_code=401)

    user_id = await get_refresh_token_user(jti)
    if not user_id:
        raise AuthError("Refresh token revoked or expired", status_code=401)
    await delete_refresh_token(jti)

    user = await user_repository.get_by_id(db, uuid.UUID(user_id))
    if not user:
        raise AuthError("User not found", status_code=401)
    return await _build_auth_response(user)

# Endpoint para logout, revogando o token de acesso e o refresh token associados
async def logout(access_token: str, refresh_token: str) -> None:
    try:
        payload = decode_token(access_token)
        jti = payload.get("jti")
        exp = payload.get("exp")
        if jti and exp:
            from datetime import datetime, timezone
            ttl = int(exp - datetime.now(timezone.utc).timestamp())
            if ttl > 0:
                await blacklist_token(jti, ttl)
    except JWTError:
        pass

    try:
        payload = decode_token(refresh_token)
        jti = payload.get("jti")
        if jti:
            await delete_refresh_token(jti)
    except JWTError:
        pass

# Dependência para obter o usuário atual a partir do token de acesso
async def get_current_user(db: AsyncSession, token: str) -> User:
    try:
        payload = decode_token(token)
        user_id = uuid.UUID(payload["sub"])
        jti = payload.get("jti")
    except (JWTError, KeyError, ValueError):
        raise AuthError("Invalid or expired token", status_code=401)

    if jti and await is_token_blacklisted(jti):
        raise AuthError("Token revoked", status_code=401)

    user = await user_repository.get_by_id(db, user_id)
    if not user:
        raise AuthError("User not found", status_code=401)
    return user