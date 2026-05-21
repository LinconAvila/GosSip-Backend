import os
import signal
from fastapi import APIRouter
from app.core.config import settings

router = APIRouter(tags=["System Test"])

@router.post("/desarme")
async def trigger_shutdown():
    
    role = settings.ROLE
    os.kill(os.getpid(), signal.SIGKILL)
    
    return {"message": f"Deu ruim matamos um servidor: {role}"}