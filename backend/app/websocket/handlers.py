# websocket/handlers.py

import os
import json
import uuid
import asyncio
import threading
import redis

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.core.config import settings
from app.repositories import direct_message_repository
from app.repositories import messages_repository


# PERSISTÊNCIA ASSÍNCRONA COM LOOP ISOLADO

def _run_persist(coro_factory):
    """
    Cria um event loop isolado, uma engine asyncpg exclusiva,
    executa a corrotina de persistência e descarta tudo ao final.
    Deve ser chamado APENAS dentro de uma thread síncrona.
    """
    async def runner():
        engine = create_async_engine(
            settings.DATABASE_URL,
            echo=False,
            pool_size=1,
            max_overflow=0,
        )

        session_factory = async_sessionmaker(
            engine,
            expire_on_commit=False,
        )

        try:
            async with session_factory() as db:
                await coro_factory(db)
        except Exception as e:
            print(f"[handlers] erro ao persistir: {e}")
        finally:
            await engine.dispose()

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(runner())
    finally:
        pending = asyncio.all_tasks(loop)
        for task in pending:
            task.cancel()
        if pending:
            loop.run_until_complete(
                asyncio.gather(*pending, return_exceptions=True)
            )
        loop.close()


# REDIS PUB/SUB

def publish(r: redis.Redis, channel: str, payload: dict):
    """
    Publica payload JSON em um canal Redis Pub/Sub.
    """
    r.publish(channel, json.dumps(payload))


# PERSISTÊNCIA DE DM

def persist_dm_sync(sender: str, recipient: str, content: str):
    async def coro(db):
        await direct_message_repository.create(
            db,
            sender,
            recipient,
            content,
        )
    _run_persist(coro)


def persist_dm_async(sender: str, recipient: str, content: str):
    threading.Thread(
        target=persist_dm_sync,
        args=(sender, recipient, content),
        daemon=True,
    ).start()


# PERSISTÊNCIA DE MENSAGENS DE SALA

def persist_message_sync(room_id: str, sender: str, content: str, msg_id: str):
    try:
        valid_uuid = str(uuid.UUID(room_id))
    except ValueError:
        print(f"[handlers] ignorado: room_id '{room_id}' não é um UUID válido.")
        return

    async def coro(db):
        await messages_repository.create(
            db,
            valid_uuid,
            sender,
            content,
            msg_id,
        )
    _run_persist(coro)


def persist_message_async(room_id: str, sender: str, content: str, msg_id: str):
    threading.Thread(
        target=persist_message_sync,
        args=(room_id, sender, content, msg_id),
        daemon=True,
    ).start()


# HANDLERS DE EVENTOS DE CHAT

def on_message(data: dict, room_id: str, r: redis.Redis, sender: str = ""):
    content = data.get("content", "").strip()
    if not sender:
        sender = data.get("sender", "")

    if not content or len(content) > 4000:
        return

    msg_id = str(uuid.uuid4())

    publish(r, f"chat:{room_id}", {
        "type": "message",
        "room_id": room_id,
        "content": content,
        "sender": sender,
        "msg_id": msg_id,
    })

    persist_message_async(room_id, sender, content, msg_id)


def on_dm(data: dict, r: redis.Redis):
    content = data.get("content", "").strip()
    sender = data.get("sender", "")
    recipient = data.get("recipient", "")

    if not content or not sender or not recipient:
        return

    a, b = sorted([sender, recipient])

    publish(r, f"chat:dm:{a}:{b}", {
        "type": "message",
        "content": content,
        "sender": sender,
        "recipient": recipient,
        "msg_id": str(uuid.uuid4()),
    })

    persist_dm_async(sender, recipient, content)


def on_typing(data: dict, room_id: str, r: redis.Redis, username: str):
    publish(r, f"chat:{room_id}", {
        "type": "typing",
        "username": username,
        "is_typing": bool(data.get("is_typing")),
    })


def on_react(data: dict, room_id: str, r: redis.Redis, username: str):
    msg_id = data.get("msg_id")
    emoji = data.get("emoji")

    if not msg_id or not emoji:
        return

    publish(r, f"chat:{room_id}", {
        "type": "react",
        "msg_id": msg_id,
        "emoji": emoji,
        "username": username,
    })


# PING / PONG

def on_ping(ws):
    try:
        ws.send(json.dumps({"type": "pong"}))
    except Exception as e:
        print(f"[handlers] erro ao enviar pong: {e}")


def on_ping_with_presence(ws, username: str, r: redis.Redis):
    """
    Responde ao ping do frontend para manter a conexão viva e
    renova o tempo de vida (TTL) da presença do usuário no Redis.
    """
    on_ping(ws)
    
    redis_host = os.getenv("REDIS_HOST", "redis")
    r_kv = redis.Redis(host=redis_host, port=6379, decode_responses=True)
    try:
        current_status = r_kv.get(f"presence:{username}") or "online"
        r_kv.setex(f"presence:{username}", 65, current_status)
    finally:
        r_kv.close()


# PRESENCE & SYNC SYSTEM

async def notify_user_async(username: str, payload: dict):
    """
    Envia notificação em tempo real para o inbox do usuário.
    """
    from app.redis.client import get_redis
    r = await get_redis()
    await r.publish(f"inbox:{username}", json.dumps(payload))


def _broadcast_presence_sync(
    username: str,
    status: str,
    room_id: str | None,
    r: redis.Redis,
):
    """ 
    Avisa todos os amigos que o status ou sala mudou. 
    """
    async def coro(db):
        from app.repositories.friendship_repository import get_friends
        from app.models.room import Room  # 🔥 IMPORTANTE: Importar o modelo Room
        from sqlalchemy import select
        
        # 🔥 NOVO: Procura o nome da sala na Base de Dados se houver um room_id
        room_name = None
        if room_id:
            try:
                result = await db.execute(select(Room).where(Room.id == room_id))
                room_obj = result.scalar_one_or_none()
                if room_obj:
                    room_name = room_obj.name
            except Exception as e:
                print(f"[presence] Erro ao buscar nome da sala: {e}")

        friends = await get_friends(db, username)
        
        # 🔥 NOVO: Adiciona o room_name no payload
        payload = json.dumps({
            "type": "presence",
            "username": username,
            "status": status,
            "room_id": room_id,
            "room_name": room_name  
        })
        
        # Envia a presença para a própria conta
        r.publish(f"inbox:{username}", payload)

        # Envia para todos os amigos
        for f in friends:
            friend_username = (
                f.recipient_username 
                if f.sender_username == username 
                else f.sender_username
            )
            r.publish(f"inbox:{friend_username}", payload)

    _run_persist(coro)


def on_presence_connect(username: str, room_id: str | None, r: redis.Redis):
    """Chamado quando o usuário conecta no WebSocket."""
    redis_host = os.getenv("REDIS_HOST", "redis")
    r_kv = redis.Redis(host=redis_host, port=6379, decode_responses=True)
    try:
        # Recupera o último status manual salvo (ou assume online)
        saved_status = r_kv.get(f"status_pref:{username}") or "online"
        
        r_kv.setex(f"presence:{username}", 65, saved_status)

        if room_id:
            r_kv.set(f"user_room:{username}", room_id)
        else:
            r_kv.delete(f"user_room:{username}")

        _broadcast_presence_sync(username, saved_status, room_id, r)
    finally:
        r_kv.close()


def on_presence_disconnect(username: str, room_id: str | None, r: redis.Redis):
    """Chamado no disconnect do websocket."""
    redis_host = os.getenv("REDIS_HOST", "redis")
    r_kv = redis.Redis(host=redis_host, port=6379, decode_responses=True)
    try:
        # Em vez de forçar o estado "offline" instantaneamente (o que causa o piscar
        # caso feche apenas a aba de uma DM), removemos apenas a sala em que ele estava.
        # Se ele fechar o PC de verdade, o Ping de 65s expira e ele cai naturalmente!
        r_kv.delete(f"user_room:{username}")

        # Mantém o status que ele já tinha (online/idle/dnd) e só limpa a sala
        current_status = r_kv.get(f"presence:{username}") or "offline"
        
        _broadcast_presence_sync(username, current_status, None, r)
    finally:
        r_kv.close()


def on_status(data: dict, username: str, room_id: str | None, r: redis.Redis):
    """Atualiza o status manualmente e espalha para os amigos e para a sala."""
    status = data.get("status", "online")
    
    redis_host = os.getenv("REDIS_HOST", "redis")
    r_kv = redis.Redis(host=redis_host, port=6379, decode_responses=True)
    try:
        r_kv.setex(f"presence:{username}", 65, status)
        
        # Salva a preferência do usuário indefinidamente!
        r_kv.set(f"status_pref:{username}", status)

        if room_id is None:
            room_id = r_kv.get(f"user_room:{username}")

        if room_id:
            publish(r, f"chat:{room_id}", {
                "type": "presence",
                "username": username,
                "status": status,
                "room_id": room_id
            })

        _broadcast_presence_sync(username, status, room_id, r)
    finally:
        r_kv.close()
