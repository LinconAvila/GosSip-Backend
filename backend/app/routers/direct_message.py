from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth_middleware import require_auth
from app.models.user import User
from app.schemas.direct_message import ConversationResponse, DirectMessageResponse, SendDirectMessageRequest
from app.services.direct_message_service import DirectMessageError, get_conversations, get_history, send_direct_message
from app.repositories import direct_message_repository


router = APIRouter(prefix="/dm", tags=["DM"])


@router.get("/conversations", response_model=list[ConversationResponse])
async def handle_get_conversations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_auth)
):
    return await get_conversations(db, current_user.username)


@router.get("/{username}/history", response_model=list[DirectMessageResponse])
async def handle_get_history(
    username: str,
    limit: int = Query(default=50,le=100),
    offset: int = Query(default=0),
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await get_history(db, current_user.username, username, limit, offset)
    except DirectMessageError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    
    
@router.post("/{username}", response_model=DirectMessageResponse, status_code=201)
async def handle_send_direct_message(
    username: str,
    data: SendDirectMessageRequest,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await send_direct_message(db, current_user.username, username, data.content)
    except DirectMessageError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    
    
@router.post("/{username}/read", status_code=204)
async def handle_mark_as_read(
    username: str,
    current_user: User = Depends(require_auth),
    db: AsyncSession = Depends(get_db)
):
    await direct_message_repository.mark_as_read(db, username, current_user.username)