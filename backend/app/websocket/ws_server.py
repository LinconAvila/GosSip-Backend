import websockets.sync.server as ws_sync
import threading
import os
import sys



# Adiciona o diretório raiz ao path para permitir execução direta do módulo
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.websocket.ws_manager import Client_manager

class Websocket_Server:
    def __init__(self, host: str, port: int, name: str = "WS-Server"):
        self.host = host
        self.port = port
        self.name = name
        self.manager = Client_manager()
        self.server = None

    def client_handle(self, ws):
        self.manager.register(ws)

    def start(self):
        self.server = ws_sync.serve(self.client_handle, self.host, self.port)
        print(f"WebSocket Server [{self.name}] rodando em {self.host}:{self.port}")
        self.server.serve_forever()

    def stop(self):
        if self.server:
            # shutdown() para o serve_forever()
            self.server.shutdown()
            self.server = None
            print(f"WebSocket Server [{self.name}] encerrado")

def start_all_websockets():
    """
    Inicia os servidores via server_rearme para manter a compatibilidade
    com as funções de desarme/rearme.
    """
    from app.websocket.server_rearme import rearme_primary, rearme_replica
    
    # Passamos args=(True,) para ignorar o delay de 30s no boot
    t1 = threading.Thread(target=rearme_primary, args=(True,), daemon=True)
    t2 = threading.Thread(target=rearme_replica, args=(True,), daemon=True)
    
    t1.start()
    t2.start()
    
    return t1, t2

if __name__ == "__main__":
    t1, t2 = start_all_websockets()
    try:
        while True:
            t1.join(timeout=1)
            t2.join(timeout=1)
    except KeyboardInterrupt:
        print("Encerrando...")
