"""
connection.py - Transporte confiavel sobre UDP (o "coracao" do trabalho).

Oferece para a aplicacao um FLUXO DE BYTES confiavel e em ordem (parecido com
um socket TCP): conn.send(bytes) e conn.recv(n). Por baixo, usa UDP e
implementa:

  * Abertura de conexao (handshake SYN / SYN_ACK) e encerramento (FIN / FIN_ACK)
  * Numeros de sequencia (por pacote) e ACKs
  * Janela deslizante com REPETICAO SELETIVA (Selective Repeat):
      - o remetente pode ter ate `window` pacotes "em voo" sem confirmacao;
      - o receptor guarda pacotes que chegam fora de ordem e entrega para a
        aplicacao somente em ordem;
      - so os pacotes perdidos sao retransmitidos (nao a janela toda).
  * Deteccao de perda de dois jeitos:
      1) TIMEOUT: o pacote nao foi confirmado dentro do RTO;
      2) RETRANSMISSAO RAPIDA: 3 ou mais pacotes POSTERIORES ja foram
         confirmados e ele nao (mesma ideia do "packet threshold = 3" do QUIC
         e dos 3 ACKs duplicados do TCP).
  * Timeout adaptativo (RTO) calculado a partir do RTT medido (RFC 6298),
    com algoritmo de Karn (nao mede RTT de pacote retransmitido) e backoff
    exponencial por pacote.
  * Controle de fluxo: o receptor anuncia sua janela livre (campo janela).
  * Deteccao de falhas: limite de retransmissoes e timeout de inatividade,
    com KEEPALIVE quando a conexao esta ociosa.
  * Descarte de pacotes corrompidos (checksum CRC-32 invalido).

A mesma classe e usada pelo cliente e pelo servidor. A unica diferenca e de
onde vem/para onde vao os pacotes, passado como duas funcoes:
    send_raw(bytes)        -> envia um datagrama ao outro lado
    recv_raw(timeout)      -> devolve o proximo datagrama ou None
"""

import collections
import struct
import threading
import time

import protocol as P

# ---------------------------------------------------------------------------
# Parametros do protocolo
# ---------------------------------------------------------------------------
DEFAULT_WINDOW = 512        # pacotes em voo (janela do remetente)
RECV_BUFFER = 4096          # capacidade do buffer do receptor (em pacotes)
INITIAL_RTO = 1.0           # RTO antes da primeira medicao de RTT (RFC 6298)
MIN_RTO = 0.2               # limites do RTO (segundos)
MAX_RTO = 5.0
MAX_RETRIES = 12            # retransmissoes de um mesmo pacote antes de desistir
FAST_RETX_THRESHOLD = 3     # "3 pacotes posteriores confirmados" => perda
RTO_MARGIN = 0.05           # margem minima somada ao SRTT no calculo do RTO
ACK_HISTORY = 3             # cada ACK repete os 3 ultimos seqs recebidos
KEEPALIVE_INTERVAL = 3.0    # envia KEEPALIVE se ficar esse tempo sem enviar
IDLE_TIMEOUT = 20.0         # sem receber nada por esse tempo => conexao caiu
HANDSHAKE_RETRIES = 6
TIMER_CHECK_INTERVAL = 0.005


class ConnectionError_(Exception):
    """Erro de comunicacao (servidor/cliente nao responde, conexao abortada)."""


class Stats:
    """Contadores usados nos experimentos de desempenho."""

    FIELDS = ("data_sent", "retransmissions", "timeouts", "fast_retransmits",
              "acks_received", "data_received", "duplicates", "out_of_order",
              "corrupted", "acks_sent", "bytes_sent", "bytes_received",
              "rtt_sum", "rtt_count")

    def __init__(self):
        for f in self.FIELDS:
            setattr(self, f, 0)
        self.rtt_min = None
        self.rtt_max = None

    def add_rtt(self, sample):
        self.rtt_sum += sample
        self.rtt_count += 1
        self.rtt_min = sample if self.rtt_min is None else min(self.rtt_min, sample)
        self.rtt_max = sample if self.rtt_max is None else max(self.rtt_max, sample)

    def snapshot(self):
        d = {f: getattr(self, f) for f in self.FIELDS}
        d["rtt_min"] = self.rtt_min
        d["rtt_max"] = self.rtt_max
        return d

    def delta(self, before):
        """Diferenca entre o estado atual e um snapshot anterior."""
        now = self.snapshot()
        d = {f: now[f] - before[f] for f in self.FIELDS}
        d["rtt_avg_ms"] = (d["rtt_sum"] / d["rtt_count"] * 1000) if d["rtt_count"] else None
        d["rtt_min_ms"] = now["rtt_min"] * 1000 if now["rtt_min"] is not None else None
        d["rtt_max_ms"] = now["rtt_max"] * 1000 if now["rtt_max"] is not None else None
        return d


class _Unacked:
    """Informacoes de um pacote enviado e ainda nao confirmado."""
    __slots__ = ("seq", "payload", "first_sent", "last_sent", "retries")

    def __init__(self, seq, payload, now):
        self.seq = seq
        self.payload = payload
        self.first_sent = now
        self.last_sent = now
        self.retries = 0


class Connection:

    def __init__(self, send_raw, recv_raw, window=DEFAULT_WINDOW, name="conn",
                 verbose=False):
        self.send_raw = send_raw
        self.recv_raw = recv_raw
        self.name = name
        self.verbose = verbose
        self.cond = threading.Condition()   # protege todo o estado abaixo
        self.stats = Stats()

        # ---------------- estado do REMETENTE ----------------
        self.window = max(1, window)
        self.base = 0              # pacote mais antigo ainda nao confirmado
        self.next_seq = 0          # proximo numero de sequencia a usar
        self.unacked = {}          # seq -> _Unacked (pacotes em voo)
        self.peer_limit = RECV_BUFFER  # receptor aceita seq < peer_limit
        self.highest_acked = -1    # maior seq ja confirmado individualmente

        # ---------------- estado do RECEPTOR -----------------
        self.expected = 0          # proximo seq que entregaremos em ordem
        self.out_of_order = {}     # seq -> payload (chegou adiantado)
        self.recent = collections.deque(maxlen=ACK_HISTORY)  # ultimos seqs recebidos
        self.ready = collections.deque()  # payloads em ordem p/ a aplicacao
        self.ready_offset = 0      # quanto do 1o payload ja foi lido

        # ---------------- RTT / RTO (RFC 6298) ---------------
        self.srtt = None
        self.rttvar = None
        self.rto = INITIAL_RTO

        # ---------------- ciclo de vida ----------------------
        self.is_server = False
        self.running = False
        self.peer_closed = False   # recebemos FIN
        self.fin_acked = False     # nosso FIN foi confirmado
        self.error = None          # mensagem de erro fatal
        self.last_heard = time.monotonic()
        self.last_sent = time.monotonic()
        self.thread = None

    # =====================================================================
    # Utilidades
    # =====================================================================
    def log(self, msg):
        if self.verbose:
            print(f"[{self.name}] {msg}", flush=True)

    def _raw(self, ptype, seq=0, ack=0, payload=b"", flags=0):
        """Envia um pacote ja anunciando nossa janela livre."""
        data = P.encode(ptype, seq, ack, self._rwnd(), payload, flags)
        self.last_sent = time.monotonic()
        try:
            self.send_raw(data)
        except OSError as e:
            self.log(f"erro ao enviar: {e}")

    def _rwnd(self):
        """Janela anunciada = espaco livre no buffer de recepcao (pacotes)."""
        return max(0, RECV_BUFFER - len(self.ready))

    def _update_rto(self, sample):
        """Atualiza SRTT, RTTVAR e RTO conforme a RFC 6298."""
        if self.srtt is None:
            self.srtt = sample
            self.rttvar = sample / 2
        else:
            self.rttvar = 0.75 * self.rttvar + 0.25 * abs(self.srtt - sample)
            self.srtt = 0.875 * self.srtt + 0.125 * sample
        self.rto = min(MAX_RTO, max(MIN_RTO, self.srtt + max(RTO_MARGIN, 4 * self.rttvar)))
        self.stats.add_rtt(sample)

    def _fail(self, msg):
        if self.error is None:
            self.error = msg
            self.log(f"ERRO: {msg}")
        self.running = False
        self.cond.notify_all()

    def _check_error(self):
        if self.error:
            raise ConnectionError_(self.error)

    # =====================================================================
    # Abertura da conexao
    # =====================================================================
    def connect(self):
        """Lado cliente: envia SYN e espera SYN_ACK (3 vias simplificado)."""
        timeout = INITIAL_RTO
        for attempt in range(1, HANDSHAKE_RETRIES + 1):
            t0 = time.monotonic()
            self._raw(P.SYN, seq=0)
            self.log(f"SYN enviado (tentativa {attempt})")
            deadline = t0 + timeout
            while time.monotonic() < deadline:
                data = self.recv_raw(max(0.001, deadline - time.monotonic()))
                if data is None:
                    continue
                pkt = P.decode(data)
                if pkt is None:
                    self.stats.corrupted += 1
                    continue
                if pkt.type == P.SYN_ACK:
                    if attempt == 1:  # Karn: so mede se nao houve retransmissao
                        self._update_rto(time.monotonic() - t0)
                    self.peer_limit = pkt.window
                    self.log(f"SYN_ACK recebido (tentativa {attempt})")
                    self._start()
                    return
                if pkt.type == P.RST:
                    raise ConnectionError_("servidor recusou a conexao (RST)")
            timeout = min(MAX_RTO, timeout * 2)
        raise ConnectionError_("servidor nao respondeu ao SYN (sem conexao)")

    def accept(self):
        """Lado servidor: o SYN ja foi recebido pelo servidor; responde."""
        self.is_server = True
        self._raw(P.SYN_ACK, seq=0, ack=0)
        self.log("SYN_ACK enviado")
        self._start()

    def _start(self):
        self.running = True
        self.last_heard = time.monotonic()
        self.thread = threading.Thread(target=self._loop, daemon=True,
                                       name=f"loop-{self.name}")
        self.thread.start()

    # =====================================================================
    # Laco principal (thread de fundo): recebe pacotes e verifica timers
    # =====================================================================
    def _loop(self):
        last_check = 0.0
        while self.running:
            data = self.recv_raw(0.01)
            now = time.monotonic()
            with self.cond:
                if data is not None:
                    self._handle(data, now)
                if now - last_check >= TIMER_CHECK_INTERVAL:
                    last_check = now
                    self._check_timers(now)

    def _handle(self, data, now):
        pkt = P.decode(data)
        if pkt is None:
            # Checksum invalido: descarta. O remetente vai retransmitir.
            self.stats.corrupted += 1
            self.log("pacote CORROMPIDO descartado (checksum invalido)")
            return
        self.last_heard = now
        t = pkt.type

        if t == P.DATA:
            self._on_data(pkt)
        elif t == P.ACK:
            self._on_ack(pkt, now)
        elif t == P.SYN and self.is_server:
            # nosso SYN_ACK se perdeu e o cliente repetiu o SYN
            self._raw(P.SYN_ACK, seq=0, ack=0)
        elif t == P.SYN_ACK:
            pass  # SYN_ACK duplicado, ignorar
        elif t == P.FIN:
            # outro lado encerrou; so aceitamos FIN quando todos os dados
            # anteriores ja chegaram (pkt.seq = ultimo seq usado + 1)
            if pkt.seq <= self.expected:
                self._raw(P.FIN_ACK, seq=pkt.seq, ack=pkt.seq + 1)
                if not self.peer_closed:
                    self.log("FIN recebido -> FIN_ACK enviado")
                self.peer_closed = True
                self.cond.notify_all()
        elif t == P.FIN_ACK:
            self.fin_acked = True
            self.cond.notify_all()
        elif t == P.RST:
            self._fail("o outro lado abortou a conexao (RST)")
        # KEEPALIVE: so serve para atualizar last_heard (feito acima)

    # ---------------------------------------------------------------- RECEPTOR
    def _on_data(self, pkt):
        seq = pkt.seq
        self.stats.data_received += 1
        if seq < self.expected or seq in self.out_of_order:
            # Ja recebido antes (o ACK provavelmente se perdeu): so reconfirma
            self.stats.duplicates += 1
        elif seq >= self.expected + self._rwnd():
            # Fora da janela do receptor (buffer cheio): descarta sem ACK
            return
        else:
            if seq != self.expected:
                self.stats.out_of_order += 1
            self.out_of_order[seq] = pkt.payload
            # entrega em ordem tudo o que estiver contiguo
            while self.expected in self.out_of_order:
                payload = self.out_of_order.pop(self.expected)
                self.ready.append(payload)
                self.stats.bytes_received += len(payload)
                self.expected += 1
            self.cond.notify_all()
        # ACK seletivo (seq = pacote recebido) + cumulativo (ack = esperado).
        # O payload do ACK repete os ultimos seqs recebidos ("ACK redundante"):
        # se um ACK se perder, o proximo ainda confirma aquele pacote e evita
        # uma retransmissao desnecessaria.
        history = struct.pack(f"!{len(self.recent)}I", *self.recent)
        self._raw(P.ACK, seq=seq, ack=self.expected, payload=history)
        self.stats.acks_sent += 1
        if seq not in self.recent:
            self.recent.append(seq)

    # ---------------------------------------------------------------- REMETENTE
    def _on_ack(self, pkt, now):
        self.stats.acks_received += 1
        # controle de fluxo: receptor aceita ate (ack + janela)
        self.peer_limit = pkt.ack + pkt.window

        # 1) confirmacao seletiva do pacote pkt.seq
        entry = self.unacked.pop(pkt.seq, None)
        if entry is not None:
            if entry.retries == 0:            # algoritmo de Karn
                self._update_rto(now - entry.first_sent)
            if pkt.seq > self.highest_acked:
                self.highest_acked = pkt.seq
        # 1b) seqs repetidos no payload (ACKs anteriores que podem ter se perdido)
        for s in struct.unpack(f"!{len(pkt.payload) // 4}I", pkt.payload[:len(pkt.payload) // 4 * 4]):
            if self.unacked.pop(s, None) is not None and s > self.highest_acked:
                self.highest_acked = s

        # 2) confirmacao cumulativa: tudo abaixo de pkt.ack chegou
        if pkt.ack > self.base:
            for s in range(self.base, min(pkt.ack, self.next_seq)):
                self.unacked.pop(s, None)

        # 3) desliza a base da janela
        while self.base < self.next_seq and self.base not in self.unacked:
            self.base += 1
        self.cond.notify_all()

    def _retransmit(self, entry, now, reason):
        entry.retries += 1
        entry.last_sent = now
        self.stats.retransmissions += 1
        self._raw(P.DATA, seq=entry.seq, ack=self.expected,
                  payload=entry.payload, flags=P.FLAG_RETX)
        self.log(f"RETRANSMISSAO seq={entry.seq} ({reason}, tentativa {entry.retries})")

    def _check_timers(self, now):
        for entry in self.unacked.values():
            # timeout com backoff exponencial individual por pacote
            timeout = min(MAX_RTO, self.rto * (2 ** entry.retries))
            if now - entry.last_sent >= timeout:
                if entry.retries >= MAX_RETRIES:
                    self._fail(f"pacote {entry.seq} retransmitido {MAX_RETRIES} "
                               "vezes sem confirmacao (falha de comunicacao)")
                    return
                self.stats.timeouts += 1
                self._retransmit(entry, now, "timeout")
            elif (entry.retries == 0 and
                  self.highest_acked >= entry.seq + FAST_RETX_THRESHOLD):
                self.stats.fast_retransmits += 1
                self._retransmit(entry, now, "retransmissao rapida")

        if now - self.last_heard > IDLE_TIMEOUT:
            self._fail(f"nenhum pacote recebido ha {IDLE_TIMEOUT:.0f} s "
                       "(o outro lado caiu?)")
        elif now - self.last_sent > KEEPALIVE_INTERVAL:
            self._raw(P.KEEPALIVE)

    # =====================================================================
    # API usada pela aplicacao
    # =====================================================================
    def send(self, data):
        """Envia bytes de forma confiavel (bloqueia se a janela estiver cheia)."""
        view = memoryview(data)
        for i in range(0, len(view), P.MAX_PAYLOAD):
            chunk = bytes(view[i:i + P.MAX_PAYLOAD])
            with self.cond:
                while True:
                    self._check_error()
                    in_flight = self.next_seq - self.base
                    limit = min(self.base + self.window, self.peer_limit)
                    # se o receptor anunciou janela 0 e nada esta em voo,
                    # mandamos 1 pacote mesmo assim ("sonda de janela")
                    if self.next_seq < limit or in_flight == 0:
                        break
                    self.cond.wait(0.05)
                seq = self.next_seq
                self.next_seq += 1
                self.unacked[seq] = _Unacked(seq, chunk, time.monotonic())
                self.stats.data_sent += 1
                self.stats.bytes_sent += len(chunk)
                self._raw(P.DATA, seq=seq, ack=self.expected, payload=chunk)

    def flush(self):
        """Espera ate que todos os dados enviados tenham sido confirmados."""
        with self.cond:
            while self.unacked:
                self._check_error()
                self.cond.wait(0.05)
            self._check_error()

    def recv(self, max_bytes):
        """Recebe ate max_bytes. Retorna b'' quando o outro lado encerrou."""
        with self.cond:
            while not self.ready:
                if self.peer_closed:
                    return b""
                self._check_error()
                self.cond.wait(0.05)
            first = self.ready[0]
            piece = first[self.ready_offset:self.ready_offset + max_bytes]
            self.ready_offset += len(piece)
            if self.ready_offset >= len(first):
                self.ready.popleft()
                self.ready_offset = 0
            return piece

    def recv_exact(self, n):
        """Recebe exatamente n bytes (ou erro se a conexao fechar antes)."""
        buf = bytearray()
        while len(buf) < n:
            piece = self.recv(n - len(buf))
            if not piece:
                raise ConnectionError_("conexao encerrada pelo outro lado")
            buf += piece
        return bytes(buf)

    def close(self):
        """Encerramento: espera os dados serem confirmados, envia FIN."""
        if not self.running:
            self._stop()
            return
        try:
            if not self.peer_closed:
                self.flush()
                with self.cond:
                    fin_seq = self.next_seq
                    for attempt in range(5):
                        self._raw(P.FIN, seq=fin_seq)
                        end = time.monotonic() + max(self.rto, 0.2) * (2 ** attempt)
                        while not self.fin_acked and not self.peer_closed \
                                and time.monotonic() < end and self.running:
                            self.cond.wait(0.05)
                        if self.fin_acked or self.peer_closed or not self.running:
                            break
                    self.log("conexao encerrada (FIN/FIN_ACK)")
        except ConnectionError_:
            pass
        finally:
            self._stop()

    def _stop(self):
        self.running = False
        if self.thread and self.thread is not threading.current_thread():
            self.thread.join(timeout=1.0)

    def abort(self):
        """Encerra imediatamente avisando o outro lado (RST)."""
        self._raw(P.RST)
        self._stop()

    def info(self):
        """Estado atual (usado para exibir janela, RTT, etc.)."""
        return {
            "srtt_ms": self.srtt * 1000 if self.srtt else None,
            "rto_ms": self.rto * 1000,
            "in_flight": self.next_seq - self.base,
            "window": self.window,
        }
