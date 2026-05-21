# websocket/ws_scheduler.py
#
# Escalonador manual de threads WebSocket.
#
# FUNCIONAMENTO:
#   1. A biblioteca websockets.sync.server cria uma thread por conexão normalmente.
#   2. Cada thread, ao iniciar, chama ws_scheduler.acquire() — que a bloqueia
#      em um threading.Condition até que um slot ativo esteja disponível.
#   3. Quando a conexão encerra, ws_scheduler.release() é chamado, acorda
#      a próxima thread da fila FIFO e libera o slot.
#
# CONFIGURAÇÃO:
#   WS_MAX_WORKERS  — número máximo de conexões rodando simultaneamente.
#                     Padrão: 100.

import os
import threading
import time
from collections import deque

import logging
logger = logging.getLogger(__name__)


class _WSScheduler:
    """
    Escalonador FIFO com controle de slots ativos via Mutex (Condition).

    Internamente usa um threading.Condition que envolve um Lock.
    Cada thread que entra na fila recebe um Event individual; o escalonador
    acorda APENAS a próxima da fila (não faz notify_all), evitando thundering herd.
    """

    def __init__(self):
        self._lock      = threading.Lock()
        self._condition = threading.Condition(self._lock)

        # Slots disponíveis — lido em runtime para permitir mudança via env
        self._max_workers: int = int(os.getenv("WS_MAX_WORKERS", "100"))
        self._active: int = 0

        # Fila FIFO de Events; cada posição representa uma thread esperando
        self._queue: deque[threading.Event] = deque()

        # Estatísticas (úteis para o viewer de threads)
        self._total_enqueued: int = 0
        self._total_released: int = 0

        logger.info(
            "[ws_scheduler] Escalonador iniciado | max_workers=%d",
            self._max_workers,
        )

    # API pública

    def acquire(self, timeout: float | None = None) -> bool:
        """
        Bloqueia a thread chamante até que um slot ativo esteja disponível.

        Retorna True se o slot foi adquirido, False se o timeout expirou
        (nesse caso a conexão deve ser fechada pelo chamador).

        Uso:
            if not ws_scheduler.acquire(timeout=30):
                ws.close(1013, "Server overloaded")
                return
            try:
                ... lógica da conexão ...
            finally:
                ws_scheduler.release()
        """
        # Event individual desta thread na fila
        ticket = threading.Event()
        enqueue_time = time.monotonic()

        with self._condition:
            self._total_enqueued += 1
            position = len(self._queue)

            if self._active < self._max_workers:
                # Slot disponível imediatamente — não precisa entrar na fila
                self._active += 1
                logger.debug(
                    "[ws_scheduler] SLOT IMEDIATO | active=%d/%d",
                    self._active, self._max_workers,
                )
                return True

            # Sem slot — entra na fila e dorme
            self._queue.append(ticket)
            logger.debug(
                "[ws_scheduler] FILA | posição=%d active=%d/%d",
                position + 1, self._active, self._max_workers,
            )

        # Aguarda fora do lock para não bloquear release() de outras threads
        acquired = ticket.wait(timeout=timeout)

        if not acquired:
            # Timeout: remove o ticket da fila (pode já ter sido removido
            # por um release() concorrente — verificamos com segurança)
            with self._condition:
                try:
                    self._queue.remove(ticket)
                except ValueError:
                    # Race condition: release() já acordou este ticket
                    # e incrementou _active — precisamos liberar o slot
                    self._active -= 1
                    self._condition.notify()

            wait_s = time.monotonic() - enqueue_time
            logger.warning(
                "[ws_scheduler] TIMEOUT após %.1fs | active=%d/%d fila=%d",
                wait_s, self._active, self._max_workers, len(self._queue),
            )
            return False

        wait_s = time.monotonic() - enqueue_time
        logger.debug(
            "[ws_scheduler] ACORDADA após %.2fs | active=%d/%d",
            wait_s, self._active, self._max_workers,
        )
        return True

    def release(self):
        """
        Libera o slot da thread atual e acorda a próxima da fila FIFO.
        Deve ser chamado SEMPRE no bloco finally após acquire().
        """
        with self._condition:
            self._total_released += 1

            if self._queue:
                # Acorda apenas o próximo da fila (FIFO) — não altera _active
                # porque o slot passa diretamente para a thread acordada
                next_ticket: threading.Event = self._queue.popleft()
                next_ticket.set()
                logger.debug(
                    "[ws_scheduler] RELEASE → acordou próximo | active=%d/%d fila=%d",
                    self._active, self._max_workers, len(self._queue),
                )
            else:
                # Ninguém esperando — devolve o slot ao pool
                self._active -= 1
                logger.debug(
                    "[ws_scheduler] RELEASE → slot livre | active=%d/%d",
                    self._active, self._max_workers,
                )

    # Utilitários de monitoramento

    @property
    def active(self) -> int:
        with self._lock:
            return self._active

    @property
    def queued(self) -> int:
        with self._lock:
            return len(self._queue)

    @property
    def max_workers(self) -> int:
        return self._max_workers

    def stats(self) -> dict:
        with self._lock:
            return {
                "max_workers":     self._max_workers,
                "active":          self._active,
                "queued":          len(self._queue),
                "total_enqueued":  self._total_enqueued,
                "total_released":  self._total_released,
            }


# Instância global única — importada pelos outros módulos
ws_scheduler = _WSScheduler()
