from fastapi import APIRouter
from app.viewer.viewerThreads import debug_storage, storage_lock

router = APIRouter(tags=["Debug"])

@router.get("/debug-terminal")
async def get_terminal_logs():
    with storage_lock:
        # Retorna uma cópia da lista atual para o front consumir
        return {"logs": list(debug_storage)}
