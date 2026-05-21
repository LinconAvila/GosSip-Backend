# Possivelmente nao sera mais usado 



import time
import os
import threading
from app.websocket.ws_server import Websocket_Server

SECONDS_TO_REARME = 30

# referências globais aos servidores ativos
_ws_primary: Websocket_Server | None = None
_ws_replica: Websocket_Server | None = None


def _run_primary():
    global _ws_primary
    port = int(os.getenv("WS_PORT_PRIMARY", 8765))
    _ws_primary = Websocket_Server(host="0.0.0.0", port=port, name="PRIMARY")
    _ws_primary.start()

def _run_replica():
    global _ws_replica
    port = int(os.getenv("WS_PORT_REPLICA", 8766))
    _ws_replica = Websocket_Server(host="0.0.0.0", port=port, name="REPLICA")
    _ws_replica.start()


def rearme_primary(wait: bool = False):
    """
    Reinicia o servidor primário. 
    Se wait=True (usado no boot), ele ignora o delay.
    """
    if not wait:
        time.sleep(SECONDS_TO_REARME)
    
    # Se já houver um rodando, desarmamos antes
    desarme_primary()
    
    # Inicia em uma thread para não travar quem chamou
    threading.Thread(target=_run_primary, daemon=True).start()


def rearme_replica(wait: bool = False):
    """Reinicia o servidor réplica."""
    if not wait:
        time.sleep(SECONDS_TO_REARME)
        
    desarme_replica()
    
    threading.Thread(target=_run_replica, daemon=True).start()


def desarme_primary():
    global _ws_primary
    if _ws_primary:
        _ws_primary.stop()
        _ws_primary = None


def desarme_replica():
    global _ws_replica
    if _ws_replica:
        _ws_replica.stop()
        _ws_replica = None
