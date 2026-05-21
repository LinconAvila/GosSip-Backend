from sqlalchemy.ext.asyncio import AsyncSession
from app.models.friendship import FriendshipStatus
from app.models.user import DirectMessagePrivacy as DmPrivacy
from app.repositories import direct_message_repository, user_repository, friendship_repository

# Serviço de mensagens diretas, responsável por lidar com envio, histórico e permissões de mensagens entre usuários
class DirectMessageError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)
        
# Função auxiliar para verificar permissões de envio de mensagens diretas, considerando bloqueios e configurações de privacidade
async def _check_direct_message_permission(
    db: AsyncSession, sender_username: str, recipient_username: str
) -> None:
    recipient = await user_repository.get_by_username(db, recipient_username)
    if not recipient:
        raise DirectMessageError("User not found", status_code=404)

    friendship = await friendship_repository.get_between(db, sender_username, recipient_username)

    if friendship and friendship.status == FriendshipStatus.BLOCKED:
        raise DirectMessageError("Cannot send the message", status_code=403)

    if recipient.dm_privacy == DmPrivacy.FRIENDS_ONLY:
        if not friendship or friendship.status != FriendshipStatus.ACCEPTED:
            raise DirectMessageError("This user only accepts messages from friends", status_code=403)
    
# Endpoint para obter as conversas do usuário, listando os usuários com quem ele tem mensagens diretas    
async def get_conversations(db: AsyncSession, username: str):
    return await direct_message_repository.get_conversations(db, username)
# Endpoint para obter o histórico de mensagens diretas entre dois usuários, com paginação e marcação de mensagens como lidas
async def get_history(
    db: AsyncSession,
    current_username: str,
    target_username: str,
    limit: int = 50,
    offset: int = 0
):
    await _check_direct_message_permission(db, current_username, target_username)
    messages = await direct_message_repository.get_history(
        db, current_username, target_username, limit, offset
    )
    await direct_message_repository.mark_as_read(db, current_username, target_username)
    return messages

# Endpoint para enviar uma mensagem direta, verificando permissões e criando a mensagem no banco de dados
async def send_direct_message(
    db: AsyncSession,
    sender_username: str,
    recipient_username: str,
    content: str
):
    await _check_direct_message_permission(db, sender_username, recipient_username)
    return await direct_message_repository.create(db, sender_username, recipient_username, content)
    
