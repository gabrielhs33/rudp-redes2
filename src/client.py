"""
client.py - Cliente de arquivos sobre o protocolo RUDP.

Exemplos:
    # modo interativo (menu), com escolha automatica do servidor mais proximo
    python client.py --servers 127.0.0.1:5000,192.168.0.20:5000

    # comandos diretos
    python client.py --servers 127.0.0.1:5000 list
    python client.py --servers 127.0.0.1:5000 get teste_80MB.bin
    python client.py --servers 127.0.0.1:5000 put ../meu_arquivo.pdf

    # emulando um cenario (RTT 100 ms e 5% de perda) e salvando metricas
    python client.py --servers 127.0.0.1:5000 --rtt 100 --loss 0.05 \
                     get teste_80MB.bin --json ../results/c3.json
"""

import argparse
import hashlib
import json
import os
import socket
import statistics
import struct
import sys
import time

import protocol as P
from common import CHUNK, human, parse_addr, recv_msg, send_msg, sha256_file
from connection import DEFAULT_WINDOW, Connection, ConnectionError_
from netem import NetEmSocket
from dashboard import Dashboard

PING_COUNT = 5
PING_TIMEOUT = 2.0


class Client:

    def __init__(self, servers, password, window=DEFAULT_WINDOW, rtt_ms=0,
                 loss=0.0, corrupt=0.0, verbose=False, download_dir="."):
        self.servers = servers
        self.password = password
        self.window = window
        self.verbose = verbose
        self.download_dir = download_dir
        self.sock = NetEmSocket(("0.0.0.0", 0), rtt_ms=rtt_ms, loss=loss,
                                corrupt=corrupt)
        self.server_addr = None
        self.conn = None
        self.ping_results = {}
        self.activity = None

    # =================================================================
    # Mini-CDN: mede o RTT de cada servidor e escolhe o menor
    # =================================================================
    def measure_rtt(self, addr, count=PING_COUNT):
        """Envia `count` PINGs e devolve a lista de RTTs (ms) obtidos."""
        samples = []
        for i in range(count):
            t0 = time.perf_counter()
            payload = struct.pack("!d", t0)
            self.sock.sendto(P.encode(P.PING, seq=i, payload=payload), addr)
            deadline = t0 + PING_TIMEOUT
            while True:
                remaining = deadline - time.perf_counter()
                if remaining <= 0:
                    break                     # PING perdido
                item = self.sock.recvfrom(remaining)
                if item is None:
                    break
                data, src = item
                pkt = P.decode(data)
                if pkt and pkt.type == P.PONG and src == addr and pkt.seq == i:
                    samples.append((time.perf_counter() - t0) * 1000)
                    break
        return samples

    def select_server(self):
        print("Medindo RTT dos servidores (PING/PONG)...")
        best = None
        for addr in self.servers:
            try:
                resolved = (socket.gethostbyname(addr[0]), addr[1])
            except OSError:
                print(f"  {addr[0]}:{addr[1]:<6} -> nome invalido")
                continue
            samples = self.measure_rtt(resolved)
            if samples:
                med = statistics.median(samples)
                self.ping_results[f"{addr[0]}:{addr[1]}"] = {
                    "samples_ms": samples, "median_ms": med,
                    "lost": PING_COUNT - len(samples)}
                print(f"  {addr[0]}:{addr[1]:<6} -> RTT mediano {med:7.1f} ms "
                      f"(min {min(samples):.1f}, max {max(samples):.1f}, "
                      f"{PING_COUNT - len(samples)}/{PING_COUNT} perdidos)")
                if best is None or med < best[1]:
                    best = (resolved, med, addr)
            else:
                self.ping_results[f"{addr[0]}:{addr[1]}"] = {
                    "samples_ms": [], "median_ms": None, "lost": PING_COUNT}
                print(f"  {addr[0]}:{addr[1]:<6} -> SEM RESPOSTA (servidor fora do ar?)")
        if best is None:
            raise ConnectionError_("nenhum servidor respondeu")
        print(f"==> Servidor escolhido: {best[2][0]}:{best[2][1]} "
              f"(menor RTT: {best[1]:.1f} ms)\n")
        self.server_addr = best[0]
        self.chosen_rtt = best[1]
        return best[0]

    # =================================================================
    # Conexao e autenticacao
    # =================================================================
    def _recv_raw(self, timeout):
        end = time.monotonic() + timeout
        while True:
            item = self.sock.recvfrom(max(0.0, end - time.monotonic()))
            if item is None:
                return None
            data, src = item
            if src == self.server_addr:      # ignora pacotes de outros hosts
                return data
            if time.monotonic() >= end:
                return None

    def connect(self):
        if self.server_addr is None:
            self.select_server()
        self.conn = Connection(
            send_raw=lambda d: self.sock.sendto(d, self.server_addr),
            recv_raw=self._recv_raw, window=self.window, name="cliente",
            verbose=self.verbose)
        self.conn.connect()
        hs = f"{self.conn.srtt * 1000:.1f} ms" if self.conn.srtt else "nao medido (SYN retransmitido)"
        print(f"Conectado a {self.server_addr[0]}:{self.server_addr[1]} (RTT do handshake: {hs})")
        send_msg(self.conn, {"cmd": "AUTH", "password": self.password})
        resp = recv_msg(self.conn)
        if not resp.get("ok"):
            raise PermissionError(f"autenticacao falhou: {resp.get('error')}")
        print("Autenticado.")

    def close(self):
        if self.conn and self.conn.running and not self.conn.peer_closed:
            try:
                send_msg(self.conn, {"cmd": "QUIT"})
                recv_msg(self.conn)
            except (ConnectionError_, ValueError):
                pass
        if self.conn:
            self.conn.close()
        self.sock.close()

    # =================================================================
    # Comandos
    # =================================================================
    def list_files(self):
        send_msg(self.conn, {"cmd": "LIST"})
        resp = recv_msg(self.conn)
        if not resp.get("ok"):
            print("ERRO:", resp.get("error"))
            return []
        print(f"\n{'Arquivo':<40} {'Tamanho':>12}")
        print("-" * 53)
        for f in resp["files"]:
            print(f"{f['name']:<40} {human(f['size']):>12}")
        print()
        return resp["files"]

    def get(self, name):
        self.activity = f"download {name}"
        try:
            return self._get(name)
        finally:
            self.activity = None

    def put(self, path):
        self.activity = f"upload {os.path.basename(path)}"
        try:
            return self._put(path)
        finally:
            self.activity = None

    def start_dashboard(self, host, port):
        dash = Dashboard("Cliente RUDP", "Cliente de arquivos | transporte confiável sobre UDP",
                         host, port)

        def fonte():
            conn = self.conn
            if conn is None or self.server_addr is None:
                return []
            return [{"id": f"c{id(conn)}",
                     "label": f"Servidor {self.server_addr[0]}:{self.server_addr[1]}",
                     "conn": conn, "activity": self.activity, "extra": self._netem_info}]

        dash.add_source(fonte)
        try:
            url = dash.start()
        except OSError as e:
            print(f"AVISO: dashboard nao iniciou na porta {port}: {e}")
            return None
        print(f"Dashboard: {url}")
        return url

    def _netem_info(self):
        return {"emulating": self.sock.emulating, "netem": dict(self.sock.counters),
                "ping_rtt_ms": getattr(self, "chosen_rtt", None)}

    def _get(self, name):
        send_msg(self.conn, {"cmd": "GET", "name": name})
        resp = recv_msg(self.conn)
        if not resp.get("ok"):
            print("ERRO:", resp.get("error"))
            return None
        size, original_hash = resp["size"], resp["sha256"]
        os.makedirs(self.download_dir, exist_ok=True)
        dest = os.path.join(self.download_dir, os.path.basename(name))
        tmp = dest + ".part"
        before = self.conn.stats.snapshot()
        h = hashlib.sha256()
        print(f"Baixando {name} ({human(size)})...")
        t0 = time.monotonic()
        received = 0
        last_print = 0
        try:
            with open(tmp, "wb") as f:
                while received < size:
                    piece = self.conn.recv(min(size - received, CHUNK))
                    if not piece:
                        raise ConnectionError_("conexao encerrada durante o download")
                    h.update(piece)
                    f.write(piece)
                    received += len(piece)
                    now = time.monotonic()
                    if now - last_print > 0.5 or received == size:
                        last_print = now
                        self._progress(received, size, now - t0)
        except Exception:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
        elapsed = time.monotonic() - t0
        print()
        server_stats = recv_msg(self.conn).get("stats", {})
        client_stats = self.conn.stats.delta(before)

        received_hash = h.hexdigest()
        ok = received_hash == original_hash
        print(f"  Hash SHA-256 original: {original_hash}")
        print(f"  Hash SHA-256 recebido: {received_hash}")
        if ok:
            os.replace(tmp, dest)
            print(f"  INTEGRIDADE OK - arquivo salvo em {dest}")
        else:
            os.remove(tmp)
            print("  ERRO: HASH DIFERENTE - arquivo corrompido foi descartado")

        result = self._metrics("download", name, size, elapsed, server_stats,
                               client_stats, original_hash, received_hash)
        self._print_metrics(result)
        return result

    def _put(self, path):
        if not os.path.isfile(path):
            print("ERRO: arquivo local nao encontrado:", path)
            return None
        name = os.path.basename(path)
        size = os.path.getsize(path)
        original_hash = sha256_file(path)
        send_msg(self.conn, {"cmd": "PUT", "name": name, "size": size,
                             "sha256": original_hash})
        resp = recv_msg(self.conn)
        if not resp.get("ok"):
            print("ERRO:", resp.get("error"))
            return None
        print(f"Enviando {name} ({human(size)})...")
        before = self.conn.stats.snapshot()
        t0 = time.monotonic()
        sent = 0
        last_print = 0
        with open(path, "rb") as f:
            while True:
                block = f.read(CHUNK)
                if not block:
                    break
                self.conn.send(block)
                sent += len(block)
                now = time.monotonic()
                if now - last_print > 0.5:
                    last_print = now
                    self._progress(sent, size, now - t0)
        self.conn.flush()
        elapsed = time.monotonic() - t0
        self._progress(size, size, elapsed)
        print()
        resp = recv_msg(self.conn)
        received_hash = resp.get("sha256")
        print(f"  Hash SHA-256 original: {original_hash}")
        print(f"  Hash SHA-256 recebido: {received_hash}  (calculado pelo servidor)")
        print("  INTEGRIDADE OK - upload concluido" if resp.get("ok")
              else f"  ERRO: {resp.get('error')}")
        stats = self.conn.stats.delta(before)
        stats["elapsed_s"] = elapsed
        result = self._metrics("upload", name, size, elapsed, stats, {},
                               original_hash, received_hash)
        self._print_metrics(result)
        return result

    # =================================================================
    # Metricas
    # =================================================================
    def _progress(self, done, total, elapsed):
        pct = done / total * 100 if total else 100
        rate = done / elapsed / 1e6 if elapsed > 0 else 0
        info = self.conn.info()
        bar = "#" * int(pct / 5)
        srtt = f"{info['srtt_ms']:.0f}" if info["srtt_ms"] else "-"
        sys.stdout.write(f"\r  [{bar:<20}] {pct:5.1f}%  {rate:6.2f} MB/s  "
                         f"RTT {srtt} ms  ")
        sys.stdout.flush()

    def _metrics(self, op, name, size, elapsed, sender, receiver, h1, h2):
        """Junta as metricas do remetente (quem enviou os dados) e do receptor."""
        data_sent = sender.get("data_sent", 0)
        retx = sender.get("retransmissions", 0)
        c = self.sock.counters
        if op == "download":
            emu_loss = c["in_dropped"] / c["in_total"] if c["in_total"] else 0.0
        else:
            emu_loss = c["out_dropped"] / c["out_total"] if c["out_total"] else 0.0
        return {
            "operation": op,
            "file": name,
            "size_bytes": size,
            "elapsed_s": elapsed,
            "throughput_MBps": size / elapsed / 1e6 if elapsed > 0 else 0,
            "throughput_Mbps": size * 8 / elapsed / 1e6 if elapsed > 0 else 0,
            "ping_rtt_ms": getattr(self, "chosen_rtt", None),
            "rtt_avg_ms": sender.get("rtt_avg_ms"),
            "rtt_min_ms": sender.get("rtt_min_ms"),
            "rtt_max_ms": sender.get("rtt_max_ms"),
            "data_packets": data_sent,
            "retransmissions": retx,
            "timeouts": sender.get("timeouts", 0),
            "fast_retransmits": sender.get("fast_retransmits", 0),
            "loss_rate_observed": retx / data_sent if data_sent else 0.0,
            "loss_rate_emulated": emu_loss,
            "duplicates_received": receiver.get("duplicates"),
            "out_of_order_received": receiver.get("out_of_order"),
            "corrupted_discarded": receiver.get("corrupted"),
            "window": sender.get("window", self.window),
            "sha256_original": h1,
            "sha256_received": h2,
            "integrity_ok": h1 == h2,
            "server": f"{self.server_addr[0]}:{self.server_addr[1]}",
            "ping_results": self.ping_results,
            "netem": dict(c),
        }

    @staticmethod
    def _print_metrics(r):
        def fmt(v, suffix=""):
            return "-" if v is None else (f"{v:.1f}{suffix}" if isinstance(v, float) else f"{v}{suffix}")
        print("  ---------------- metricas ----------------")
        print(f"  Tempo de transferencia : {r['elapsed_s']:.2f} s")
        print(f"  Throughput             : {r['throughput_MBps']:.2f} MB/s "
              f"({r['throughput_Mbps']:.1f} Mbit/s)")
        print(f"  RTT (PING)             : {fmt(r['ping_rtt_ms'], ' ms')}")
        print(f"  RTT medio (dados/ACK)  : {fmt(r['rtt_avg_ms'], ' ms')}")
        print(f"  Pacotes de dados       : {r['data_packets']}")
        print(f"  Retransmissoes         : {r['retransmissions']} "
              f"(timeout: {r['timeouts']}, rapidas: {r['fast_retransmits']})")
        print(f"  Taxa de perda observada: {r['loss_rate_observed'] * 100:.2f}% "
              f"(retransmissoes / pacotes)")
        print(f"  Taxa de perda emulada  : {r['loss_rate_emulated'] * 100:.2f}%")
        if r["corrupted_discarded"]:
            print(f"  Pacotes corrompidos descartados: {r['corrupted_discarded']}")
        print("  ------------------------------------------")


# =====================================================================
def interactive(client):
    print("Comandos: list | get <arquivo> | put <caminho> | quit")
    while True:
        try:
            line = input("rudp> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        cmd, _, arg = line.partition(" ")
        cmd = cmd.lower()
        try:
            if cmd == "list":
                client.list_files()
            elif cmd == "get" and arg:
                client.get(arg.strip())
            elif cmd == "put" and arg:
                client.put(arg.strip().strip('"'))
            elif cmd in ("quit", "exit", "sair"):
                break
            else:
                print("Comandos: list | get <arquivo> | put <caminho> | quit")
        except ConnectionError_ as e:
            print(f"\nERRO de comunicacao: {e}")
            break


def main():
    ap = argparse.ArgumentParser(description="Cliente de arquivos RUDP")
    ap.add_argument("--servers", default="127.0.0.1:5000",
                    help="lista host:porta separada por virgula (mini-CDN)")
    ap.add_argument("--password", default="redes2")
    ap.add_argument("--window", type=int, default=DEFAULT_WINDOW)
    ap.add_argument("--rtt", type=float, default=0, help="RTT extra emulado (ms)")
    ap.add_argument("--loss", type=float, default=0, help="perda emulada (0 a 1)")
    ap.add_argument("--corrupt", type=float, default=0, help="corrupcao emulada (0 a 1)")
    ap.add_argument("--downloads", default=os.path.join(os.path.dirname(__file__), "..", "downloads"))
    ap.add_argument("--json", help="salva as metricas da transferencia neste arquivo")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--dashboard", nargs="?", type=int, const=8081, default=None, metavar="PORTA",
                    help="liga o dashboard web (porta TCP, padrao 8081); depois do comando "
                         "a pagina continua no ar ate Ctrl+C")
    ap.add_argument("--dashboard-host", default="127.0.0.1",
                    help="endereco do dashboard (padrao 127.0.0.1)")
    ap.add_argument("command", nargs="?", choices=["list", "get", "put", "shell"],
                    default="shell")
    ap.add_argument("arg", nargs="?")
    args = ap.parse_args()

    servers = [parse_addr(s.strip()) for s in args.servers.split(",") if s.strip()]
    client = Client(servers, args.password, args.window, args.rtt, args.loss,
                    args.corrupt, args.verbose, args.downloads)
    if client.sock.emulating:
        print(f"Emulacao de rede: RTT +{args.rtt:.0f} ms, perda {args.loss * 100:.1f}%, "
              f"corrupcao {args.corrupt * 100:.1f}%")
    exit_code = 0
    dash_url = None
    if args.dashboard is not None:
        dash_url = client.start_dashboard(args.dashboard_host, args.dashboard)
    try:
        client.connect()
        result = None
        if args.command == "list":
            client.list_files()
        elif args.command == "get":
            result = client.get(args.arg)
        elif args.command == "put":
            result = client.put(args.arg)
        else:
            interactive(client)
        if args.json and result:
            os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
            with open(args.json, "w") as f:
                json.dump(result, f, indent=2)
        if result is not None and not result["integrity_ok"]:
            exit_code = 2
        if dash_url and args.command != "shell":
            print(f"\nDashboard ainda no ar em {dash_url} (Ctrl+C para sair)")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                print()
    except ConnectionError_ as e:
        print(f"\nERRO de comunicacao: {e}")
        exit_code = 1
    except PermissionError as e:
        print(f"ERRO: {e}")
        exit_code = 1
    except KeyboardInterrupt:
        print("\nInterrompido.")
        exit_code = 1
    finally:
        client.close()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
