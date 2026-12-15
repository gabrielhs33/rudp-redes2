"""
netem.py - Emulador de rede dentro da aplicacao (atraso, perda e corrupcao).

O enunciado permite usar "atrasos artificiais (sleep) na aplicacao". Esta classe
envolve um socket UDP e, opcionalmente:

  * ATRASO: segura cada pacote por RTT/2 ao ENVIAR e por RTT/2 ao RECEBER.
            Assim, uma ida-e-volta ganha exatamente o RTT configurado.
  * PERDA:  descarta cada pacote com probabilidade `loss` (em cada sentido).
  * CORRUPCAO: altera 1 byte do pacote com probabilidade `corrupt`
            (serve para demonstrar a deteccao de dados corrompidos via checksum).

Se nenhum parametro for usado (rtt=0, loss=0, corrupt=0), o socket e usado
diretamente, sem nenhuma interferencia.

Basta configurar o emulador em UM dos lados (normalmente o cliente) para que a
conexao inteira sofra o atraso e a perda desejados.
"""

import collections
import queue
import random
import socket
import threading
import time


class DelayLine:
    """
    "Fila com atraso": cada item entra com um horario de entrega
    (agora + atraso) e uma thread entrega o item quando chega a hora.
    Como o atraso e constante, a fila e FIFO: o primeiro da fila e sempre o
    proximo a vencer.
    """

    def __init__(self, delay_s, deliver):
        self.delay = delay_s
        self.deliver = deliver          # funcao chamada quando o item vence
        self.items = collections.deque()
        self.cond = threading.Condition()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def put(self, item):
        with self.cond:
            self.items.append((time.perf_counter() + self.delay, item))
            self.cond.notify()

    def _run(self):
        while True:
            with self.cond:
                while not self.items:
                    self.cond.wait()
                due, item = self.items[0]
            # time.sleep tem boa precisao (~1 ms); Condition.wait no Windows
            # tem granularidade de ~15 ms, por isso dormimos fora do lock.
            remaining = due - time.perf_counter()
            if remaining > 0:
                time.sleep(remaining)
            with self.cond:
                self.items.popleft()
            try:
                self.deliver(item)
            except OSError:
                pass


class NetEmSocket:
    """Socket UDP com emulacao opcional de atraso, perda e corrupcao."""

    def __init__(self, bind_addr=("0.0.0.0", 0), rtt_ms=0.0, loss=0.0,
                 corrupt=0.0, seed=None):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # buffers grandes no SO evitam perdas "reais" quando chegam rajadas
        for opt in (socket.SO_RCVBUF, socket.SO_SNDBUF):
            try:
                self.sock.setsockopt(socket.SOL_SOCKET, opt, 8 * 1024 * 1024)
            except OSError:
                pass
        self.sock.bind(bind_addr)

        self.one_way = (rtt_ms / 1000.0) / 2.0
        self.loss = loss
        self.corrupt = corrupt
        self.rng = random.Random(seed)
        self.emulating = rtt_ms > 0 or loss > 0 or corrupt > 0

        # contadores do emulador (perda REAL aplicada)
        self.counters = {"out_total": 0, "out_dropped": 0,
                         "in_total": 0, "in_dropped": 0, "corrupted": 0}

        if self.emulating:
            self.inbox = queue.Queue()
            self.out_line = DelayLine(self.one_way, self._real_send)
            self.in_line = DelayLine(self.one_way, self.inbox.put)
            threading.Thread(target=self._reader, daemon=True).start()

    # ------------------------------------------------------------------
    def getsockname(self):
        return self.sock.getsockname()

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    # ------------------------------------------------------------------
    def _maybe_corrupt(self, data):
        if self.corrupt > 0 and data and self.rng.random() < self.corrupt:
            self.counters["corrupted"] += 1
            pos = self.rng.randrange(len(data))
            data = data[:pos] + bytes([data[pos] ^ 0xFF]) + data[pos + 1:]
        return data

    def _real_send(self, item):
        data, addr = item
        self.sock.sendto(data, addr)

    def sendto(self, data, addr):
        if not self.emulating:
            self.sock.sendto(data, addr)
            return
        self.counters["out_total"] += 1
        if self.rng.random() < self.loss:       # pacote "perdido"
            self.counters["out_dropped"] += 1
            return
        data = self._maybe_corrupt(data)
        if self.one_way > 0:
            self.out_line.put((data, addr))
        else:
            self._real_send((data, addr))

    # ------------------------------------------------------------------
    def _reader(self):
        """Thread que le o socket real e aplica perda/atraso na chegada."""
        while True:
            try:
                data, addr = self.sock.recvfrom(65535)
            except ConnectionResetError:
                # No Windows, um ICMP "port unreachable" vira excecao no
                # proximo recvfrom de um socket UDP. Basta ignorar.
                continue
            except OSError:
                return  # socket fechado
            self.counters["in_total"] += 1
            if self.rng.random() < self.loss:
                self.counters["in_dropped"] += 1
                continue
            data = self._maybe_corrupt(data)
            if self.one_way > 0:
                self.in_line.put((data, addr))
            else:
                self.inbox.put((data, addr))

    def recvfrom(self, timeout):
        """Retorna (dados, endereco) ou None se o tempo `timeout` esgotar."""
        if self.emulating:
            try:
                return self.inbox.get(timeout=timeout)
            except queue.Empty:
                return None
        self.sock.settimeout(timeout)
        while True:
            try:
                return self.sock.recvfrom(65535)
            except socket.timeout:
                return None
            except ConnectionResetError:
                continue  # ver comentario em _reader
            except OSError:
                return None  # socket ja fechado
