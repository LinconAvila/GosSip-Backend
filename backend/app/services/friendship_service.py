import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.friendship import Friendship, FriendshipStatus
from app.repositories import friendship_repository
from app.repositories import user_repository

# Serviço de amizade, responsável por lidar com envio de solicitações, aceitação, recusa, bloqueio e listagem de amigos
class FriendshipError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)

# Endpoint para obter a lista de amigos do usuário, retornando os relacionamentos de amizade aceitos
async def get_friends(db: AsyncSession, username: str) -> list[Friendship]:
    return await friendship_repository.get_friends(db, username)

# Endpoint para obter a lista de solicitações de amizade pendentes, retornando os relacionamentos de amizade com status PENDING
async def get_pending(db: AsyncSession, username: str) -> list[Friendship]:
    return await friendship_repository.get_pending(db, username)

# Endpoint para enviar uma solicitação de amizade, verificando regras de negócio como não enviar para si mesmo, não enviar múltiplas solicitações e não enviar para usuários bloqueados
async def send_request(
    db: AsyncSession,
    sender_username: str,
    recipient_username: str,
) -> Friendship:
    if sender_username == recipient_username:
        raise FriendshipError("Cannot send friend request to yourself", status_code=400)

    recipient = await user_repository.get_by_username(db, recipient_username)
    if not recipient:
        raise FriendshipError("User not found", status_code=404)

    existing = await friendship_repository.get_between(db, sender_username, recipient_username)
    if existing:
        if existing.status == FriendshipStatus.ACCEPTED:
            raise FriendshipError("You are already friends", status_code=409)
        if existing.status == FriendshipStatus.PENDING:
            raise FriendshipError("Friend request already sent", status_code=409)
        if existing.status == FriendshipStatus.BLOCKED:
            raise FriendshipError("Not possible to send friend request", status_code=403)
        if existing.status == FriendshipStatus.DECLINED:
            # Registro antigo recusado — deleta para permitir novo convite.
            await friendship_repository.delete(db, existing)

    return await friendship_repository.create(db, sender_username, recipient_username)

# Endpoint para atualizar o status de uma amizade, permitindo aceitar, recusar ou bloquear um relacionamento de amizade, com validações de permissão para cada ação
async def update_status(
    db: AsyncSession,
    friendship_id: uuid.UUID,
    current_username: str,
    new_status: FriendshipStatus,
) -> Friendship:
    friendship = await friendship_repository.get_by_id(db, friendship_id)
    if not friendship:
        raise FriendshipError("Friendship not found", status_code=404)

    if new_status == FriendshipStatus.ACCEPTED:
        # Apenas o destinatário pode aceitar.
        if friendship.recipient_username != current_username:
            raise FriendshipError("Permission denied", status_code=403)

    elif new_status == FriendshipStatus.DECLINED:

        if current_username not in (friendship.sender_username, friendship.recipient_username):
            raise FriendshipError("Permission denied", status_code=403)

    elif new_status == FriendshipStatus.BLOCKED:
        # Qualquer um dos dois pode bloquear.
        if current_username not in (friendship.sender_username, friendship.recipient_username):
            raise FriendshipError("Permission denied", status_code=403)

    return await friendship_repository.update_status(db, friendship, new_status)

# Endpoint para remover uma amizade, deletando o relacionamento de amizade do banco de dados, com validação de permissão para garantir que apenas os envolvidos possam remover a amizade
async def remove(
    db: AsyncSession,
    friendship_id: uuid.UUID,
    current_username: str,
) -> None:
    friendship = await friendship_repository.get_by_id(db, friendship_id)
    if not friendship:
        raise FriendshipError("Friendship not found", status_code=404)

    if current_username not in (friendship.sender_username, friendship.recipient_username):
        raise FriendshipError("Permission denied", status_code=403)

    await friendship_repository.delete(db, friendship)