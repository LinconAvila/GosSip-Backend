#!/bin/sh
set -e

# Servidores WebSocket — não sobem a API
if [ "$ROLE" = "ws_primary" ]; then
    echo "Iniciando WebSocket Primary na porta ${WS_PORT_PRIMARY:-8765}..."
    exec python -m app.websocket.server_rearme
fi

if [ "$ROLE" = "ws_replica" ]; then
    echo "Iniciando WebSocket Replica na porta ${WS_PORT_REPLICA:-8766}..."
    exec python -m app.websocket.server_rearme
fi

# Containers FastAPI — executam migrações se for primary
if [ "$ROLE" = "primary" ]; then
    echo "Running migrations..."
    alembic upgrade head
fi

echo "Iniciando API na porta ${PORT:-8000}..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"