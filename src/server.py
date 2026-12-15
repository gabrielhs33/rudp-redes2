"""
server.py - Servidor de arquivos sobre o protocolo RUDP.

Uso:
    python server.py --port 5000 --dir ../server_files --password redes2

Funcionamento:
  * Um unico socket UDP recebe TODOS os pacotes.
  * Cada cliente e identificado pelo seu endereco (IP, porta). Para cada
    cliente novo (pacote SYN) e criada uma SESSAO com uma thread propria e uma
    fila de pacotes. O laco principal so faz o "despacho": pega o pacote do
    socket e coloca na fila da sessao certa.
  * Pacotes PING sao respondidos imediatamente com PONG (medicao de RTT usada
    pelo cliente para escolher o servidor mais proximo - mini-CDN).
  * Pacotes de enderecos desconhecidos (sem SYN) recebem RST.
"""

import argparse
import hashlib
import os
import queue
import threading
import time
import traceback

import protocol as P
from common import CHUNK, recv_msg, send_msg, sha256_file
from connection import DEFAULT_WINDOW, Connection, ConnectionError_
from netem import NetEmSocket
from dashboard import Dashboard


class Session:
    """Uma conexao com um cliente."""

    def __init__(self, server, addr):
        self.server = server
        self.addr = addr
        self.inbox = queue.Queue()
        self.authenticated = False
        self.activity = None      # exibido no dashboard (ex.: "GET arquivo")
        self.conn = Connection(
            send_raw=lambda data: server.sock.sendto(data, addr),
            recv_raw=self._recv_raw,
            window=server.window,
            name=f"srv {addr[0]}:{addr[1]}",
            verbose=server.verbose,
        )
        self.thread = threading.Thread(target=self.run, daemon=True)

    def _recv_raw(self, timeout):
        try:
            return self.inbox.get(timeout=timeout)
        except queue.Empty:
            return None

    def log(self, msg):
        print(f"[{time.strftime('%H:%M:%S')}] {self.addr[0]}:{self.addr[1]} {msg}",
              flush=True)

    # ------------------------------------------------------------------
    def run(self):
        self.conn.accept()
        self.log("conectado")
        try:
            while True:
                try:
                    msg = recv_msg(self.conn)
                except ConnectionError_ as e:
                    if self.conn.peer_closed:
                        self.log("cliente encerrou a conexao")
                    else:
                        self.log(f"ERRO de comunicacao: {e}")
                    break
                except (ValueError, KeyError) as e:
                    self.log(f"ERRO: mensagem invalida ({e})")
                    send_msg(self.conn, {"ok": False, "error": "mensagem invalida"})
                    continue
                if not self.handle(msg):
                    break
        except ConnectionError_ as e:
            self.log(f"ERRO de comunicacao: {e}")
        except Exception as e:  # nunca derrubar o servidor por causa de 1 cliente
            self.log(f"ERRO inesperado: {e}")
            traceback.print_exc()
        finally:
            self.conn.close()
            self.server.remove_session(self.addr)
            self.log("sessao finalizada")

    # ------------------------------------------------------------------
    def handle(self, msg):
        """Trata um comando. Retorna False para encerrar a sessao."""
        cmd = msg.get("cmd")

        if cmd == "AUTH":
            if msg.get("password") == self.server.password:
                self.authenticated = True
                self.log("autenticado com sucesso")
                send_msg(self.conn, {"ok": True})
                return True
            self.log("senha INCORRETA - conexao encerrada")
            send_msg(self.conn, {"ok": False, "error": "senha incorreta"})
            return False

        if cmd == "QUIT":
            send_msg(self.conn, {"ok": True})
            return True  # espera o FIN do cliente

        if not self.authenticated:
            send_msg(self.conn, {"ok": False, "error": "nao autenticado"})
            return True

        if cmd == "LIST":
            send_msg(self.conn, {"ok": True, "files": self.server.list_files()})
            self.log("LIST")
        elif cmd == "GET":
            self.activity = f"GET {msg.get('name')}"
            try:
                self.cmd_get(msg)
            finally:
                self.activity = None
        elif cmd == "PUT":
            self.activity = f"PUT {msg.get('name')}"
            try:
                self.cmd_put(msg)
            finally:
                self.activity = None
        else:
            send_msg(self.conn, {"ok": False, "error": f"comando desconhecido: {cmd}"})
        return True

    # ------------------------------------------------------------------
    def cmd_get(self, msg):
        path = self.server.safe_path(msg.get("name", ""))
        if path is None or not os.path.isfile(path):
            send_msg(self.conn, {"ok": False, "error": "arquivo nao encontrado"})
            self.log(f"GET {msg.get('name')!r}: arquivo nao encontrado")
            return
        size = os.path.getsize(path)
        digest = self.server.file_hash(path)
        send_msg(self.conn, {"ok": True, "size": size, "sha256": digest})
        self.log(f"GET {os.path.basename(path)} ({size} bytes) iniciado")

        before = self.conn.stats.snapshot()
        t0 = time.monotonic()
        with open(path, "rb") as f:
            while True:
                block = f.read(CHUNK)
                if not block:
                    break
                self.conn.send(block)
        self.conn.flush()  # espera o cliente confirmar tudo
        elapsed = time.monotonic() - t0
        stats = self.conn.stats.delta(before)
        stats["elapsed_s"] = elapsed
        stats["window"] = self.conn.window
        stats["final_rto_ms"] = self.conn.rto * 1000
        send_msg(self.conn, {"ok": True, "stats": stats})
        self.log(f"GET concluido em {elapsed:.2f} s | {stats['data_sent']} pacotes, "
                 f"{stats['retransmissions']} retransmissoes")

    def cmd_put(self, msg):
        path = self.server.safe_path(msg.get("name", ""))
        size = msg.get("size")
        expected_hash = msg.get("sha256", "")
        if path is None or not isinstance(size, int) or size < 0:
            send_msg(self.conn, {"ok": False, "error": "nome ou tamanho invalido"})
            return
        send_msg(self.conn, {"ok": True})
        self.log(f"PUT {os.path.basename(path)} ({size} bytes) iniciado")

        tmp = path + ".part"
        h = hashlib.sha256()
        remaining = size
        t0 = time.monotonic()
        try:
            with open(tmp, "wb") as f:
                while remaining > 0:
                    piece = self.conn.recv(min(remaining, CHUNK))
                    if not piece:
                        raise ConnectionError_("conexao encerrada no meio do upload")
                    h.update(piece)
                    f.write(piece)
                    remaining -= len(piece)
        except Exception:
            os.remove(tmp)   # nao deixa arquivo pela metade na pasta
            raise
        received_hash = h.hexdigest()
        elapsed = time.monotonic() - t0
        if received_hash == expected_hash:
            os.replace(tmp, path)
            self.server.invalidate_hash(path)
            send_msg(self.conn, {"ok": True, "sha256": received_hash})
            self.log(f"PUT concluido em {elapsed:.2f} s, hash OK")
        else:
            os.remove(tmp)
            send_msg(self.conn, {"ok": False, "sha256": received_hash,
                                 "error": "hash nao confere - arquivo descartado"})
            self.log("PUT: HASH NAO CONFERE, arquivo descartado")


class Server:

    def __init__(self, host, port, files_dir, password, window=DEFAULT_WINDOW,
                 rtt_ms=0, loss=0.0, corrupt=0.0, verbose=False):
        self.files_dir = os.path.abspath(files_dir)
        os.makedirs(self.files_dir, exist_ok=True)
        self.password = password
        self.window = window
        self.verbose = verbose
        self.sock = NetEmSocket((host, port), rtt_ms=rtt_ms, loss=loss,
                                corrupt=corrupt)
        self.sessions = {}
        self.lock = threading.Lock()
        self.hash_cache = {}

    # ------------------------------------------------------------ arquivos
    def list_files(self):
        files = []
        for name in sorted(os.listdir(self.files_dir)):
            full = os.path.join(self.files_dir, name)
            if os.path.isfile(full) and not name.endswith(".part"):
                files.append({"name": name, "size": os.path.getsize(full)})
        return files

    def safe_path(self, name):
        """Impede acesso fora da pasta (ex.: '../../etc/passwd')."""
        name = os.path.basename(str(name))
        if not name or name in (".", ".."):
            return None
        return os.path.join(self.files_dir, name)

    def file_hash(self, path):
        """SHA-256 com cache (calcular o hash de 80 MB leva ~0,3 s)."""
        key = (path, os.path.getmtime(path), os.path.getsize(path))
        if key not in self.hash_cache:
            self.hash_cache[key] = sha256_file(path)
        return self.hash_cache[key]

    def invalidate_hash(self, path):
        for key in [k for k in self.hash_cache if k[0] == path]:
            del self.hash_cache[key]

    # ------------------------------------------------------------ dashboard
    def start_dashboard(self, host, port):
        dash = Dashboard("Servidor RUDP", "Servidor de arquivos | transporte confiável sobre UDP",
                         host, port)

        def fonte():
            with self.lock:
                sessoes = list(self.sessions.items())
            out = []
            for addr, sess in sessoes:
                out.append({"id": f"{addr[0]}:{addr[1]}",
                            "label": f"Cliente {addr[0]}:{addr[1]}",
                            "conn": sess.conn, "activity": sess.activity,
                            "extra": self._netem_info})
            return out

        dash.add_source(fonte)
        try:
            url = dash.start()
        except OSError as e:
            print(f"AVISO: dashboard nao iniciou na porta {port}: {e}")
            return
        print(f"Dashboard: {url}")

    def _netem_info(self):
        return {"emulating": self.sock.emulating, "netem": dict(self.sock.counters)}

    # ------------------------------------------------------------ sessoes
    def remove_session(self, addr):
        with self.lock:
            self.sessions.pop(addr, None)

    def serve_forever(self):
        host, port = self.sock.getsockname()
        print(f"Servidor RUDP ouvindo em {host}:{port}")
        print(f"Pasta de arquivos: {self.files_dir}")
        if self.sock.emulating:
            print(f"Emulacao de rede: RTT +{self.sock.one_way * 2000:.0f} ms, "
                  f"perda {self.sock.loss * 100:.1f}%, corrupcao {self.sock.corrupt * 100:.1f}%")
        while True:
            item = self.sock.recvfrom(1.0)
            if item is None:
                continue
            data, addr = item
            with self.lock:
                session = self.sessions.get(addr)
            if session is not None:
                session.inbox.put(data)   # despacha para a sessao
                continue

            pkt = P.decode(data)
            if pkt is None:
                continue                  # corrompido e sem sessao: ignora
            if pkt.type == P.PING:
                # devolve o mesmo payload (contem o instante do envio)
                self.sock.sendto(P.encode(P.PONG, seq=pkt.seq, payload=pkt.payload), addr)
            elif pkt.type == P.SYN:
                session = Session(self, addr)
                with self.lock:
                    self.sessions[addr] = session
                session.thread.start()
            elif pkt.type == P.FIN:
                # sessao ja acabou mas o FIN_ACK se perdeu: confirma de novo
                self.sock.sendto(P.encode(P.FIN_ACK, seq=pkt.seq, ack=pkt.seq + 1), addr)
            elif pkt.type in (P.DATA, P.ACK, P.KEEPALIVE):
                self.sock.sendto(P.encode(P.RST), addr)


def main():
    ap = argparse.ArgumentParser(description="Servidor de arquivos RUDP")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--dir", default=os.path.join(os.path.dirname(__file__), "..", "server_files"))
    ap.add_argument("--password", default="redes2")
    ap.add_argument("--window", type=int, default=DEFAULT_WINDOW,
                    help="tamanho da janela do remetente (pacotes)")
    ap.add_argument("--rtt", type=float, default=0, help="RTT extra emulado (ms)")
    ap.add_argument("--loss", type=float, default=0, help="taxa de perda emulada (0 a 1)")
    ap.add_argument("--corrupt", type=float, default=0, help="taxa de corrupcao emulada (0 a 1)")
    ap.add_argument("--verbose", action="store_true", help="mostra retransmissoes etc.")
    ap.add_argument("--dashboard", nargs="?", type=int, const=8080, default=None, metavar="PORTA",
                    help="liga o dashboard web (porta TCP, padrao 8080)")
    ap.add_argument("--dashboard-host", default="127.0.0.1",
                    help="endereco do dashboard (padrao 127.0.0.1; use 0.0.0.0 para abrir "
                         "de outro computador)")
    args = ap.parse_args()

    try:
        server = Server(args.host, args.port, args.dir, args.password, args.window,
                        args.rtt, args.loss, args.corrupt, args.verbose)
    except OSError as e:
        print(f"ERRO: nao foi possivel abrir a porta UDP {args.port}: {e}")
        print("Outra aplicacao ja esta usando essa porta? Tente --port com outro numero.")
        raise SystemExit(1)
    if args.dashboard is not None:
        server.start_dashboard(args.dashboard_host, args.dashboard)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")


if __name__ == "__main__":
    main()
