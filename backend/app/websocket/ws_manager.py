# websocket/ws_manager.py

import threading
import redis
import os
import json
import psycopg2
import psycopg2.extras
from urllib.parse import parse_qs
from app.websocket.ws_router import route_room, route_dm, on_join, on_leave, on_history
from app.core.config import settings
from app.websocket.handlers import on_presence_connect, on_presence_disconnect, on_status, on_ping_with_presence
from app.websocket.ws_scheduler import ws_scheduler
from app.viewer.viewerThreads import log_thread


# HELPERS DE BANCO

def _get_sync_conn():
    url = settings.DATABASE_URL
    url = url.replace("postgresql+asyncpg://", "postgresql://")
    url = url.replace("postgres+asyncpg://", "postgresql://")
    return psycopg2.connect(url, cursor_factory=psycopg2.extras.RealDictCursor)


def verify_jwt_sync(token: str):
    from jose import jwt as jose_jwt, JWTError

    try:
        payload = jose_jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
    except JWTError as e:
        raise ValueError(f"Token inválido: {e}")

    sub = payload.get("sub")
    jti = payload.get("jti")

    if not sub:
        raise ValueError("Token sem campo 'sub'")

    redis_host = os.getenv("REDIS_HOST", "redis")
    r = redis.Redis(host=redis_host, port=6379, decode_responses=True)
    try:
        if jti and r.exists(f"token_blacklist:{jti}"):
            raise ValueError("Token revogado")
    finally:
        r.close()

    conn = _get_sync_conn()
    try:
        import uuid as _uuid
        try:
            _uuid.UUID(sub)
            query = "SELECT username FROM users WHERE id = %s"
        except ValueError:
            query = "SELECT username FROM users WHERE username = %s"

        with conn.cursor() as cur:
            cur.execute(query, (sub,))
            row = cur.fetchone()
        if not row:
            raise ValueError("Usuário não encontrado")
    finally:
        conn.close()

    class _User:
        pass

    u = _User()
    u.username = row["username"]
    return u


def check_access_sync(room_id: str, username: str, is_dm: bool, recipient: str = None) -> bool:
    if is_dm:
        conn = _get_sync_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT dm_privacy FROM users WHERE username = %s",
                    (recipient,),
                )
                row = cur.fetchone()
            if not row:
                return False
            if row["dm_privacy"] == "everyone":
                return True
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT 1 FROM friendships
                    WHERE status = 'ACCEPTED'
                      AND (
                        (sender_username = %s AND recipient_username = %s)
                        OR
                        (sender_username = %s AND recipient_username = %s)
                      )
                    """,
                    (username, recipient, recipient, username),
                )
                return cur.fetchone() is not None
        except Exception as e:
            print(f"[ws_manager] check_access DM erro: {e}")
            return False
        finally:
            conn.close()
    else:
        if room_id == "geral":
            return True
        conn = _get_sync_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT role FROM room_members
                    WHERE room_id = %s AND username = %s
                    """,
                    (room_id, username),
                )
                row = cur.fetchone()
            if not row or row["role"] == "banned":
                return False
            return True
        except Exception as e:
            print(f"[ws_manager] check_access sala erro: {e}")
            return False
        finally:
            conn.close()


def fetch_history_sync(
    identifier: str, is_dm: bool, username: str = None, recipient: str = None
) -> list:
    conn = _get_sync_conn()
    try:
        with conn.cursor() as cur:
            if is_dm:
                cur.execute(
                    """
                    SELECT id, content, sender_username, created_at
                    FROM dm_messages
                    WHERE (sender_username = %s AND recipient_username = %s)
                       OR (sender_username = %s AND recipient_username = %s)
                    ORDER BY created_at DESC
                    LIMIT 50
                    """,
                    (username, recipient, recipient, username),
                )
            else:
                if identifier == "geral":
                    return []
                try:
                    import uuid as _uuid
                    _uuid.UUID(identifier)
                except ValueError:
                    return []
                cur.execute(
                    """
                    SELECT id, content, sender_username, created_at
                    FROM messages
                    WHERE room_id = %s
                    ORDER BY created_at DESC
                    LIMIT 50
                    """,
                    (identifier,),
                )
            rows = list(reversed(cur.fetchall()))
        return [
            {
                "id": str(row["id"]),
                "content": row["content"],
                "sender": row["sender_username"],
                "created_at": row["created_at"].isoformat(),
            }
            for row in rows
        ]
    except Exception as e:
        print(f"[ws_manager] fetch_history erro: {e}")
        return []
    finally:
        conn.close()


# CLIENT MANAGER

class Client_manager:
    def __init__(self):
        self.lock = threading.Lock()
        self.rooms_conections: dict[str, set] = {}

    def add_client(self, identifier: str, ws):
        with self.lock:
            self.rooms_conections.setdefault(identifier, set()).add(ws)

    def remove_client(self, identifier: str, ws):
        with self.lock:
            self.rooms_conections.get(identifier, set()).discard(ws)

    def redis_listener(self, ws, redis_channel: str, stop: threading.Event):

        log_thread(f"[redis_listener] INICIADA canal={redis_channel}")

        redis_host = os.getenv("REDIS_HOST", "redis")
        r = redis.Redis(host=redis_host, port=6379, decode_responses=True)
        pubsub = r.pubsub()
        pubsub.subscribe(redis_channel)

        for raw in pubsub.listen():
            if stop.is_set():
                break
            if raw["type"] != "message":
                continue
            try:
                ws.send(raw["data"])
            except Exception as e:
                print(f"[ws_manager] erro ao entregar mensagem canal={redis_channel}: {e}")
                break

        pubsub.unsubscribe()
        pubsub.close()
        r.close()

        log_thread(f"[redis_listener] ENCERRADA canal={redis_channel}")

    # REGISTER — ponto de entrada de cada conexão WebSocket

    def register(self, ws):

        log_thread("[register] NOVA CONEXÃO recebida | aguardando token")

        # 1. Autenticação (antes de entrar na fila — rejeições baratas)

        raw_path = ws.request.path.split("?")[0].strip("/").split("/")

        query_string = getattr(ws.request, "query", "")
        if not query_string and "?" in ws.request.path:
            query_string = ws.request.path.split("?")[1]

        query_params = parse_qs(query_string)
        token = query_params.get("token", [None])[0]

        if not token:
            log_thread("[register] REJEITADA | token ausente")
            ws.close(1008, "Token missing")
            return

        try:
            user = verify_jwt_sync(token)
            username = user.username
            log_thread(f"[register] TOKEN válido | user={username}")
        except Exception as e:
            log_thread(f"[register] REJEITADA | token inválido: {e}")
            print(f"[ws_manager] Conexão rejeitada. Token inválido: {e}")
            ws.close(1008, "Invalid or expired token")
            return

        # 2. Identificação do tipo de conexão

        is_dm    = "dm"    in raw_path
        is_inbox = "inbox" in raw_path

        recipient = None
        room_id   = None

        if is_inbox:
            redis_channel = f"inbox:{username}"
            identifier    = redis_channel

        elif is_dm:
            recipient     = raw_path[-1]
            sender        = username
            a, b          = sorted([sender, recipient])
            redis_channel = f"chat:dm:{a}:{b}"
            identifier    = redis_channel

        else:
            room_id       = raw_path[-1] if len(raw_path) >= 2 else "geral"
            redis_channel = f"chat:{room_id}"
            identifier    = room_id

            log_thread(f"[register] TIPO=SALA:{room_id} | user={username} canal={redis_channel}")

        if not is_inbox and not check_access_sync(room_id, username, is_dm, recipient):
            print(f"[ws_manager] Acesso negado para {username} em {identifier}")
            ws.close(1008, "Access denied")
            return

        # 3. ESCALONADOR — bloqueia aqui até slot disponível
        #
        #   Timeout de 30 s: se o servidor estiver lotado por mais que isso,
        #   recusamos com 1013 (Try Again Later) em vez de deixar a thread
        #   dormindo indefinidamente.

        log_thread(
            f"[register] AGUARDANDO SLOT | user={username} "
            f"scheduler={ws_scheduler.stats()}"
        )

        slot_acquired = ws_scheduler.acquire(timeout=30)

        if not slot_acquired:
            log_thread(f"[register] SLOT NEGADO (timeout) | user={username}")
            ws.close(1013, "Server at capacity — try again later")
            return

        log_thread(
            f"[register] SLOT ADQUIRIDO | user={username} "
            f"active={ws_scheduler.active}/{ws_scheduler.max_workers}"
        )

        # 4. A partir daqui a thread está "rodando" no escalonador

        self.add_client(identifier, ws)
        log_thread(f"[register] CLIENTE ADICIONADO | user={username} identifier={identifier}")

        stop = threading.Event()

        if not is_inbox:
            history = fetch_history_sync(identifier, is_dm, username, recipient)
            on_history(ws, history)
            log_thread(f"[register] HISTÓRICO enviado ({len(history)} msgs) | user={username}")

        redis_thread = threading.Thread(
            target=self.redis_listener,
            args=(ws, redis_channel, stop),
            daemon=True,
        )
        redis_thread.start()

        log_thread(
            f"[register] redis_listener CRIADA | user={username} "
            f"canal={redis_channel} thread_id={redis_thread.ident}"
        )

        redis_host = os.getenv("REDIS_HOST", "redis")
        r_pub = redis.Redis(host=redis_host, port=6379, decode_responses=True)

        presence_room = room_id if not is_dm and not is_inbox else None
        on_presence_connect(username, presence_room, r_pub)

        try:
            # Inbox
            if is_inbox:
                log_thread(f"[register] LOOP INBOX aguardando | user={username}")
                for raw_text in ws:
                    try:
                        data = json.loads(raw_text)
                    except (json.JSONDecodeError, TypeError):
                        continue

                    msg_type = data.get("type")
                    if msg_type == "status":
                        on_status(data, username, None, r_pub)
                    elif msg_type == "ping":
                        on_ping_with_presence(ws, username, r_pub)

            # DM
            elif is_dm:
                log_thread(f"[register] LOOP DM ativo | user={username} → {recipient}")
                for raw_text in ws:
                    route_dm(raw_text, username, recipient, r_pub, ws)

            # Sala
            else:
                on_join(room_id, username, r_pub)
                log_thread(f"[register] JOIN | user={username} sala={room_id}")

                for raw_text in ws:
                    log_thread(f"[register] MENSAGEM SALA recebida | user={username} sala={room_id}")
                    route_room(raw_text, room_id, r_pub, ws, username=username)

                on_leave(room_id, username, r_pub)
                log_thread(f"[register] LEAVE | user={username} sala={room_id}")

        except Exception as e:
            log_thread(f"[register] ERRO no loop | user={username} identifier={identifier} erro={e}")
            print(f"[ws_manager] erro na conexão {identifier}: {e}")

        finally:
            # 5. Sempre libera o slot ao encerrar, independente do motivo
            stop.set()
            self.remove_client(identifier, ws)
            on_presence_disconnect(username, presence_room, r_pub)
            r_pub.close()

            ws_scheduler.release()
            log_thread(
                f"[register] CONEXÃO ENCERRADA + SLOT LIBERADO | user={username} "
                f"active={ws_scheduler.active}/{ws_scheduler.max_workers} fila={ws_scheduler.queued}"
            )
