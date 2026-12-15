"""Dashboard web do RUDP (bonus, secao 8 do enunciado).

Mostra, em tempo real, para cada conexao: RTT, throughput, perdas (taxa de
retransmissao), retransmissoes e janela atual.

Como funciona
-------------
* Uma thread amostradora le, a cada INTERVALO segundos, os contadores reais da
  `Connection` (`conn.stats`, `conn.info()`, ...). Nada e simulado ou inventado:
  a pagina so desenha o que o protocolo mede.
* Um servidor HTTP (biblioteca padrao `http.server`) entrega a pagina
  (`dashboard.html`) e o estado em JSON (`/api/state`). A pagina consulta esse
  JSON a cada meio segundo e desenha os graficos num <canvas>, sem bibliotecas
  externas (funciona sem internet).

Uso: `python server.py --dashboard` ou `python client.py --dashboard ...`
"""

import collections
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

INTERVALO = 0.5        # segundos entre amostras
MAX_AMOSTRAS = 360     # 3 minutos de historico por conexao
MAX_CONEXOES = 12      # conexoes (ativas + encerradas) mantidas na tela

PAGINA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard.html")


class _Serie:
    """Historico e totais de uma conexao."""

    def __init__(self, cid, label):
        self.cid = cid
        self.label = label
        self.activity = None
        self.start = time.time()
        self.end = None
        self.active = True
        self.points = collections.deque(maxlen=MAX_AMOSTRAS)
        self.last = None            # (t, snapshot) da amostra anterior
        self.peak_thr = 0.0
        self.current = {}

    def to_json(self):
        pts = list(self.points)
        keys = ["t", "srtt_ms", "rto_ms", "thr_MBps", "in_flight", "window_eff",
                "window_cfg", "rwnd", "retx", "retx_ps", "new_ps", "loss_pct"]
        return {
            "id": self.cid,
            "label": self.label,
            "activity": self.activity,
            "active": self.active,
            "start": self.start,
            "end": self.end,
            "current": self.current,
            "peak_thr_MBps": self.peak_thr,
            "series": {k: [p.get(k) for p in pts] for k in keys},
        }


class Dashboard:
    """Registra conexoes por meio de `fontes` e as amostra periodicamente.

    `add_source(fn)`: fn() devolve uma lista de dicts com as chaves
        id      identificador estavel da conexao
        label   texto exibido
        conn    objeto `Connection`
        activity (opcional) texto, ex.: "GET teste_80MB.bin"
        extra   (opcional) funcao sem argumentos que devolve um dict com
                contadores do emulador de rede (`netem`) e o RTT por PING
    """

    def __init__(self, role, title, host="127.0.0.1", port=8080):
        self.role = role
        self.title = title
        self.host = host
        self.port = port
        self.sources = []
        self.conns = collections.OrderedDict()
        self.lock = threading.Lock()
        self.started = time.time()
        self.httpd = None

    # ------------------------------------------------------------------
    def add_source(self, fn):
        self.sources.append(fn)

    def start(self):
        dash = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):   # silencia o log de cada requisicao
                pass

            def _send(self, code, body, ctype):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                path = self.path.split("?", 1)[0]
                try:
                    if path in ("/", "/index.html"):
                        with open(PAGINA, "rb") as f:
                            self._send(200, f.read(), "text/html; charset=utf-8")
                    elif path == "/api/state":
                        body = json.dumps(dash.state()).encode("utf-8")
                        self._send(200, body, "application/json; charset=utf-8")
                    else:
                        self._send(404, b"nao encontrado", "text/plain; charset=utf-8")
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.httpd = ThreadingHTTPServer((self.host, self.port), Handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        threading.Thread(target=self._sampler, daemon=True).start()
        shown = "localhost" if self.host in ("127.0.0.1", "0.0.0.0") else self.host
        return f"http://{shown}:{self.port}"

    def stop(self):
        if self.httpd:
            self.httpd.shutdown()

    # ------------------------------------------------------------------
    def _sampler(self):
        while True:
            try:
                self._sample()
            except Exception:       # o dashboard nunca pode derrubar o programa
                pass
            time.sleep(INTERVALO)

    def _sample(self):
        now = time.time()
        seen = set()
        for fn in self.sources:
            for src in fn():
                cid = src["id"]
                seen.add(cid)
                with self.lock:
                    s = self.conns.get(cid)
                    if s is None:
                        s = self.conns[cid] = _Serie(cid, src["label"])
                        while len(self.conns) > MAX_CONEXOES:
                            old = next((k for k, v in self.conns.items() if not v.active), None)
                            if old is None:
                                break
                            del self.conns[old]
                    s.activity = src.get("activity")
                    s.active = True
                    s.end = None
                self._amostra(s, src, now)
        with self.lock:
            for cid, s in self.conns.items():
                if cid not in seen and s.active:
                    s.active = False
                    s.end = now

    def _amostra(self, s, src, now):
        conn = src["conn"]
        st = conn.stats.snapshot()
        info = conn.info()
        extra = {}
        if src.get("extra"):
            try:
                extra = src["extra"]() or {}
            except Exception:
                extra = {}

        in_flight = info["in_flight"]
        peer_room = conn.peer_limit - conn.base
        window_eff = max(0, min(conn.window, peer_room))
        rwnd = conn._rwnd()
        total_bytes = st["bytes_sent"] + st["bytes_received"]

        p = {"t": now, "srtt_ms": info["srtt_ms"], "rto_ms": info["rto_ms"],
             "in_flight": in_flight, "window_eff": window_eff,
             "window_cfg": conn.window, "rwnd": rwnd,
             "retx": st["retransmissions"]}
        p["loss_pct"] = (st["retransmissions"] / st["data_sent"] * 100
                         if st["data_sent"] else None)
        if s.last is not None:
            t0, st0, b0 = s.last
            dt = now - t0
            if dt > 0:
                p["thr_MBps"] = (total_bytes - b0) / dt / 1e6
                p["retx_ps"] = (st["retransmissions"] - st0["retransmissions"]) / dt
                p["new_ps"] = (st["data_sent"] - st0["data_sent"]) / dt
                s.peak_thr = max(s.peak_thr, p["thr_MBps"])
        s.last = (now, st, total_bytes)
        s.points.append(p)

        s.current = {
            "srtt_ms": info["srtt_ms"],
            "rto_ms": info["rto_ms"],
            "rtt_min_ms": st["rtt_min"] * 1000 if st["rtt_min"] is not None else None,
            "rtt_max_ms": st["rtt_max"] * 1000 if st["rtt_max"] is not None else None,
            "rtt_avg_ms": st["rtt_sum"] / st["rtt_count"] * 1000 if st["rtt_count"] else None,
            "thr_MBps": p.get("thr_MBps"),
            "bytes_sent": st["bytes_sent"],
            "bytes_received": st["bytes_received"],
            "data_sent": st["data_sent"],
            "data_received": st["data_received"],
            "acks_sent": st["acks_sent"],
            "acks_received": st["acks_received"],
            "retransmissions": st["retransmissions"],
            "timeouts": st["timeouts"],
            "fast_retransmits": st["fast_retransmits"],
            "loss_pct": p["loss_pct"],
            "duplicates": st["duplicates"],
            "out_of_order": st["out_of_order"],
            "corrupted": st["corrupted"],
            "in_flight": in_flight,
            "window_eff": window_eff,
            "window_cfg": conn.window,
            "rwnd": rwnd,
            "extra": extra,
        }

    # ------------------------------------------------------------------
    def state(self):
        with self.lock:
            conns = [s.to_json() for s in self.conns.values()]
        return {"now": time.time(), "started": self.started, "role": self.role,
                "title": self.title, "interval_s": INTERVALO, "connections": conns}
