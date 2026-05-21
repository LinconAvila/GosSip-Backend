from app.redis.client import get_user_rooms_bulk, get_presences_bulk
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
import re

from app.database import get_db
from app.middleware.auth_middleware import require_auth
from app.models.user import User
from app.schemas.auth import UserPrivateResponse, UserPublicResponse
from app.schemas.user import UserUpdate, PresenceEntry
# FIX (NameError): importa get_by_username diretamente — o namespace
# user_repository nunca existiu neste arquivo, causando NameError em runtime
# ao tentar atualizar o perfil via PATCH /users/me.
from app.repositories.user_repository import search_by_username, get_by_username

router = APIRouter(prefix="/users", tags=["Users"])


@router.patch("/me", response_model=UserPrivateResponse)
async def handle_update_profile(
    data: UserUpdate,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    if data.username is not None:
        # FIX (NameError): usa get_by_username importado diretamente,
        # não o namespace user_repository que não existe neste módulo.
        existing = await get_by_username(db, data.username)
        if existing and existing.id != current_user.id:
            raise HTTPException(status_code=409, detail="Username already in use")
        current_user.username = data.username
    if data.name is not None:
        current_user.name = data.name
    if data.avatar_color is not None:
        current_user.avatar_color = data.avatar_color
    if data.dm_privacy is not None:
        current_user.dm_privacy = data.dm_privacy

    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.get("/presence", response_model=list[PresenceEntry])
async def handle_get_presences(
    usernames: str = Query(..., description="Comma-separated list of usernames"),
    current_user: User = Depends(require_auth),
):
    """
    Busca o status de presença de uma lista de usuários.

    Exemplo: GET /users/presence?usernames=alice,bob,carol

    Retorna:
        [
          { "username": "alice", "status": "online",  "room_id": "uuid-da-sala" },
          { "username": "bob",   "status": "idle",    "room_id": null },
          { "username": "carol", "status": "offline", "room_id": null },
        ]

    Por que é necessário além do WebSocket?
    Ao montar a sidebar/lista de amigos pela primeira vez, o frontend não tem
    nenhum evento WS de presença ainda. Este endpoint dá o estado inicial;
    os eventos WS mantêm o estado atualizado em tempo real depois disso.
    """
    names = [u.strip() for u in usernames.split(",") if u.strip()]

    # Limita a 100 usuários por request para evitar abuse
    names = names[:100]

    statuses, rooms = await get_presences_bulk(names), await get_user_rooms_bulk(names)

    return [
        PresenceEntry(
            username=name,
            status=statuses.get(name, "offline"),
            room_id=rooms.get(name),
        )
        for name in names
    ]


@router.get("/{username}", response_model=UserPublicResponse)
async def handle_get_user_by_username(
    username: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Busca um usuário específico pelo username de forma case-insensitive.
    """
    user = await get_by_username(db, username)

    if not user:
        raise HTTPException(
            status_code=404,
            detail=f"O usuário @{username} não foi encontrado no sistema."
        )
    return user


@router.get("", response_model=list[UserPublicResponse])
async def handle_search_users(
    q: str | None = None,
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db)
):
    if not q:
        return []

    # FIX (SQL injection / caracteres especiais): sanitiza o query antes de
    # passar para o repositório. Permite apenas alfanuméricos, underscore e hífen.
    # O ORM SQLAlchemy com ilike() já usa parameterização, mas esta camada extra
    # evita que o LIKE seja "poluído" por %, _, ou outros metacaracteres.
    safe_q = re.sub(r"[^a-zA-Z0-9_\-]", "", q)
    if not safe_q:
        return []

    users = await search_by_username(db, safe_q, limit=limit)
    return users