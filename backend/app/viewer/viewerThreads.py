import threading
from datetime import datetime
# Configuração para armazenamento de logs de threads
MAX_LOGS = 100
debug_storage = []
storage_lock = threading.Lock()

# Função para logar mensagens de gerenciamento de threads
def log_thread(mensagem: str):
    timestamp = datetime.now().strftime("%H:%M:%S")
    thread_id = threading.get_ident() # "PID" da thread
    active = threading.active_count()
       
    # Formata a string com as informações de gerenciamento
    log_entry = f"[{timestamp}] [Thread:{thread_id}] [Total:{active}] -> {mensagem}"
       
    with storage_lock:
        debug_storage.append(log_entry)
        # Mantém apenas as últimas mensagens
        if len(debug_storage) > MAX_LOGS:
            debug_storage.pop(0)
      
    # Imprime o log no console 
    print(log_entry)
    