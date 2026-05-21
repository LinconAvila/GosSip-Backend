import json
import redis
from app.websocket import handlers
from app.websocket.handlers import publish

# ─── ROTEAMENTO DAS MENSAGENS DE SALA / SERVER ───
def route_room(raw_text: str, room_id: str, r: redis.Redis, ws, username: str):
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        handlers.on_error(ws, code="INVALID_JSON", detail="Payload inválido")
        return

    msg_type = data.get("type")

    if msg_type == "message":
        handlers.on_message(data, room_id, r, sender=username)

    elif msg_type == "typing":
        handlers.on_typing(data, room_id, r, username=username)

    elif msg_type == "react":
        handlers.on_react(data, room_id, r, username=username)

    elif msg_type == "ping":
        # Renova a presença do utilizador junto com o pong
        handlers.on_ping_with_presence(ws, username, r)

    elif msg_type == "status":
        # Cliente reporta mudança voluntária de status
        handlers.on_status(data, username, room_id, r)

    else:
        handlers.on_error(ws, code="UNKNOWN_TYPE", detail=f"Tipo '{msg_type}' desconhecido")


# ─── ROTEAMENTO DAS MENSAGENS EM DIRECT MESSAGES (DM) ───
def route_dm(raw_text: str, sender: str, recipient: str, r: redis.Redis, ws):
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        handlers.on_error(ws, code="INVALID_JSON", detail="Payload inválido")
        return

    msg_type = data.get("type")
    a, b = sorted([sender, recipient])
    dm_id = f"dm:{a}:{b}"

    if msg_type == "message":
        data["sender"]    = sender
        data["recipient"] = recipient
        handlers.on_dm(data, r)

    elif msg_type == "typing":
        handlers.on_typing(data, dm_id, r, username=sender)

    elif msg_type == "react":
        handlers.on_react(data, dm_id, r, username=sender)

    elif msg_type == "ping":
        # Renova presença junto com o pong (room_id=None em DM)
        handlers.on_ping_with_presence(ws, sender, r)

    elif msg_type == "status":
        # Mudança de status executada de dentro de uma conversa DM
        handlers.on_status(data, sender, None, r)

    else:
        handlers.on_error(ws, code="UNKNOWN_TYPE", detail=f"Tipo '{msg_type}' não suportado em DM")


# ─── MODIFICADO: Utilizador entrou na sala (Garante Broadcast do Contador Real) ───
def on_join(room_id: str, username: str, r: redis.Redis):
    # 1. Salva o username no Set (conjunto único) daquela sala no Redis (ignora abas duplicadas do mesmo user)
    r.sadd(f"room:{room_id}:online", username)
    
    # 2. Resgata a contagem exata e absoluta de quantos usuários únicos estão online na sala agora
    count = r.scard(f"room:{room_id}:online")
    
    # 3. Faz o broadcast do pacote 'online_count' via Pub/Sub para atualizar TODAS as conexões ativas!
    publish(r, f"chat:{room_id}", {
        "type": "online_count",
        "count": count,
        "event": "join",
        "username": username,
    })


# ─── MODIFICADO: Utilizador saiu da sala (Conexão fechada ou troca de canal) ───
def on_leave(room_id: str, username: str, r: redis.Redis):
    # 1. Remove o username do conjunto de pessoas online daquela sala no Redis
    r.srem(f"room:{room_id}:online", username)
    
    # 2. Recalcula o número exato de sobreviventes ativos na sala
    count = r.scard(f"room:{room_id}:online")
    
    # 3. Transmite o novo total atualizado para o contador de todos descer em tempo real!
    publish(r, f"chat:{room_id}", {
        "type": "online_count",
        "count": count,
        "event": "leave",
        "username": username,
    })


# ─── DISPARO DE MENSAGENS DE ERRO DO PROTOCOLO WS ───
def on_error(ws, code: str, detail: str):
    try:
        ws.send(json.dumps({
            "type": "error",
            "code": code,
            "detail": detail,
        }))
    except Exception as e:
        print(f"[handlers] erro ao enviar error event: {e}")


# ─── ENVIO DO BURST INICIAL DE HISTÓRICO AO CONECTAR ───
def on_history(ws, messages: list):
    try:
        ws.send(json.dumps({
            "type": "history",
            "messages": messages,
        }))
    except Exception as e:
        print(f"[handlers] erro ao enviar history: {e}")