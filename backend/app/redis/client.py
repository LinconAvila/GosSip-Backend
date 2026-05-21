import redis.asyncio as aioredis
from app.core.config import settings

_redis: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
        )
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis:
        await _redis.aclose()
        _redis = None


# blacklist de tokens JWT - armazenar o jti do token para validar na revogação

async def blacklist_token(jti: str, ttl_seconds: int) -> None:
    r = await get_redis()
    await r.setex(f"token_blacklist:{jti}", ttl_seconds, "1")


async def is_token_blacklisted(jti: str) -> bool:
    r = await get_redis()
    return await r.exists(f"token_blacklist:{jti}") == 1


# token de refresh - armazenar o jti do token para validar na renovação

REFRESH_TTL = 60 * 60 * 24 * 7  # 7 dias


async def save_refresh_token(user_id: str, jti: str) -> None:
    r = await get_redis()
    await r.setex(f"refresh:{jti}", REFRESH_TTL, user_id)


async def get_refresh_token_user(jti: str) -> str | None:
    r = await get_redis()
    return await r.get(f"refresh:{jti}")


async def delete_refresh_token(jti: str) -> None:
    r = await get_redis()
    await r.delete(f"refresh:{jti}")


# usuarios online em salas de chat

async def add_online_user(room_id: str, username: str) -> None:
    r = await get_redis()
    await r.sadd(f"online:{room_id}", username)


async def remove_online_user(room_id: str, username: str) -> None:
    r = await get_redis()
    await r.srem(f"online:{room_id}", username)


async def get_online_users(room_id: str) -> set[str]:
    r = await get_redis()
    return await r.smembers(f"online:{room_id}")


# controle de taxa de requisições

async def check_rate_limit(key: str, max_requests: int, ttl_seconds: int) -> bool:
    r = await get_redis()
    count = await r.incr(key)
    if count == 1:
        await r.expire(key, ttl_seconds)
    return count <= max_requests


# Adicionar ao final de app/redis/client.py
# ─────────────────────────────────────────────────────────────────────────────
# SISTEMA DE PRESENÇA GLOBAL
#
# Estratégia:
#   presence:{username}   STRING  TTL=65s   "online"|"idle"|"dnd"|"offline"
#   user_room:{username}  STRING  sem TTL   room_id atual (sala aberta no front)
#
# O TTL de 65s funciona como heartbeat passivo: o ping a cada 30s renova o TTL.
# Se o browser fechar sem enviar disconnect, o Redis expira em ~65s e o usuário
# some do mapa de presença automaticamente — sem depender de evento de fechamento.
#
# O status "offline" nunca é salvo no Redis; ausência da chave = offline.
# ─────────────────────────────────────────────────────────────────────────────

PRESENCE_TTL = 65  # segundos — deve ser > 2× o intervalo do ping (30s)

VALID_STATUSES = {"online", "idle", "dnd"}


async def set_presence(username: str, status: str) -> None:
    """
    Define o status de presença do usuário.
    Offline é representado pela ausência da chave (delete).
    """
    r = await get_redis()
    if status not in VALID_STATUSES:
        await r.delete(f"presence:{username}")
        return
    await r.setex(f"presence:{username}", PRESENCE_TTL, status)


async def get_presence(username: str) -> str:
    """Retorna o status atual. Ausência da chave = 'offline'."""
    r = await get_redis()
    val = await r.get(f"presence:{username}")
    return val if val in VALID_STATUSES else "offline"


async def get_presences_bulk(usernames: list[str]) -> dict[str, str]:
    """Busca status de múltiplos usuários em um único round-trip (MGET)."""
    if not usernames:
        return {}
    r = await get_redis()
    keys = [f"presence:{u}" for u in usernames]
    values = await r.mget(*keys)
    return {
        u: (v if v in VALID_STATUSES else "offline")
        for u, v in zip(usernames, values)
    }


async def renew_presence(username: str) -> None:
    """
    Renova o TTL sem alterar o valor — chamado a cada ping recebido.
    Se a chave não existir (expirou), recria como 'online'.
    """
    r = await get_redis()
    key = f"presence:{username}"
    renewed = await r.expire(key, PRESENCE_TTL)
    if not renewed:
        # Chave expirou entre pings (improvável mas possível) — recria
        await r.setex(key, PRESENCE_TTL, "online")


async def delete_presence(username: str) -> None:
    """Remove imediatamente a presença (usado no disconnect limpo)."""
    r = await get_redis()
    await r.delete(f"presence:{username}")


# ─── Sala atual ──────────────────────────────────────────────────────────────


async def set_user_room(username: str, room_id: str | None) -> None:
    """
    Registra em qual sala o usuário está agora.
    None = limpa (saiu de qualquer sala, está em DM ou tela inicial).
    """
    r = await get_redis()
    key = f"user_room:{username}"
    if room_id:
        await r.set(key, room_id)
    else:
        await r.delete(key)


async def get_user_room(username: str) -> str | None:
    """Retorna o room_id atual do usuário, ou None."""
    r = await get_redis()
    return await r.get(f"user_room:{username}")


async def get_user_rooms_bulk(usernames: list[str]) -> dict[str, str | None]:
    """Busca sala atual de múltiplos usuários em um único round-trip."""
    if not usernames:
        return {}
    r = await get_redis()
    keys = [f"user_room:{u}" for u in usernames]
    values = await r.mget(*keys)
    return {u: v for u, v in zip(usernames, values)}