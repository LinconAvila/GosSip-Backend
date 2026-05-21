from datetime import datetime, timedelta, timezone
from typing import Any
import uuid
import bcrypt
from jose import JWTError, jwt
from app.core.config import settings


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def create_access_token(payload: dict[str, Any]) -> tuple[str, str]:
    data = payload.copy()
    jti = str(uuid.uuid4())
    data["jti"] = jti
    data["exp"] = datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRE_HOURS)
    return jwt.encode(data, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM), jti


def create_refresh_token() -> tuple[str, str]:
    jti = str(uuid.uuid4())
    data = {
        "jti": jti,
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
        "type": "refresh",
    }
    return jwt.encode(data, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM), jti


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])