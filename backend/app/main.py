from contextlib import asynccontextmanager
import time
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.routers.auth import router as auth_router
from app.routers.direct_message import router as direct_message_router
from app.database import engine
from app.redis.client import get_redis, close_redis
from app.routers.friendship import router as friendships_router
from app.routers.user import router as user_router
from app.routers.rooms import router as room_router
from app.routers.room_invite import router as room_invite_router   # ← NOVO
from app.routers.desarme_server import router as desarme_router
from app.routers.inbox import router as inbox_router
from app.routers.debug_threads import router as debug_router
from app.websocket import start_all_websockets

# Configurações de ambiente
@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_redis()
    print("Iniciando servidores WebSocket integrados...")
    start_all_websockets()
    yield
    await close_redis()
    await engine.dispose()

# Configuração do FastAPI
app = FastAPI(
    title="Chat API",
    version="1.0.0",
    lifespan=lifespan,
)
# Configuração de CORS para permitir conexões do frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Inclusão dos routers para as diferentes funcionalidades da API
app.include_router(auth_router,         prefix="/api/v1")
app.include_router(friendships_router,  prefix="/api/v1")
app.include_router(direct_message_router, prefix="/api/v1")
app.include_router(user_router,         prefix="/api/v1")
app.include_router(room_invite_router,  prefix="/api/v1")  
app.include_router(room_router,         prefix="/api/v1")
app.include_router(desarme_router,      prefix="/api/v1")
app.include_router(inbox_router,        prefix="/api/v1")
app.include_router(debug_router,        prefix="/api/v1")




@app.get("/api/v1/health")
async def health():
    redis_ok = False
    try:
        r = await get_redis()
        await r.ping()
        redis_ok = True
    except Exception:
        pass
    return {
        "status": "ok" if redis_ok else "degraded",
        "role": settings.ROLE,
        "redis": redis_ok,
        "uptime_s": int(time.time()),
    }


@app.get("/")
def root():
    return {"message": "API is running"}