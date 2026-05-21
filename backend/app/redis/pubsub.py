import asyncio
import json
from typing import Callable, Awaitable
from app.redis.client import get_redis

# Envio do json pelo canal
async def publish(channel: str, message: dict) -> None:
    r = await get_redis()
    await r.publish(channel, json.dumps(message))


async def subscribe(
    channel: str,
    handler: Callable[[dict], Awaitable[None]],
) -> None:
    r = await get_redis()
    pubsub = r.pubsub()
    await pubsub.subscribe(channel)
    async for raw in pubsub.listen():
        if raw["type"] == "message":
            try:
                data = json.loads(raw["data"])
                await handler(data)
            except Exception:
                pass 


def room_channel(room_id: str) -> str:
    return f"chat:{room_id}"


def dm_channel(username_a: str, username_b: str) -> str:
    a, b = sorted([username_a, username_b])
    return f"chat:dm:{a}:{b}"


def typing_channel(room_id: str) -> str:
    return f"typing:{room_id}"