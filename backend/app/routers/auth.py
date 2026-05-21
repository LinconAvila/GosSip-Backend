from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth_middleware import require_auth
from app.models.user import User
from app.redis.client import check_rate_limit
from app.schemas.auth import AuthResponse, LoginRequest, RefreshRequest, SignupRequest, UserPrivateResponse
from app.services.auth_service import AuthError, login, logout, refresh, signup

router = APIRouter(prefix="/auth", tags=["Auth"])
_bearer = HTTPBearer()


@router.post("/signup", response_model=AuthResponse, status_code=201)
async def handle_signup(
    request: Request,
    data: SignupRequest,
    db: AsyncSession = Depends(get_db),
):
    ip = request.client.host
    if not await check_rate_limit(f"rate:signup:{ip}", max_requests=5, ttl_seconds=300):
        raise HTTPException(status_code=429, detail="Muitas tentativas. Tente novamente em 5 minutos.")
    try:
        return await signup(db, data)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.post("/login", response_model=AuthResponse)
async def handle_login(
    request: Request,
    data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    ip = request.client.host
    if not await check_rate_limit(f"rate:login:{ip}", max_requests=10, ttl_seconds=60):
        raise HTTPException(status_code=429, detail="Muitas tentativas. Tente novamente em 1 minuto.")
    try:
        return await login(db, data)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.post("/refresh", response_model=AuthResponse)
async def handle_refresh(data: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        return await refresh(db, data.refresh_token)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.post("/logout", status_code=204)
async def handle_logout(
    data: RefreshRequest,
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
):
    await logout(credentials.credentials, data.refresh_token)


@router.get("/me", response_model=UserPrivateResponse)
async def handle_me(current_user: User = Depends(require_auth)):
    return current_user