"""
experiments.py - Roda automaticamente os experimentos de desempenho e gera graficos.

Uso:
    python experiments.py                 # 4 cenarios do enunciado (arquivo de 80 MB)
    python experiments.py --reps 3        # repete cada cenario 3 vezes (media)
    python experiments.py --janelas       # + efeito do tamanho da janela
    python experiments.py --so-graficos   # so refaz os graficos a partir do JSON

O script:
  1. cria o arquivo de teste (dados aleatorios) se ele nao existir;
  2. sobe um servidor local (subprocesso);
  3. roda o cliente com --rtt/--loss de cada cenario e coleta as metricas
     (o cliente grava um JSON por execucao);
  4. salva tudo em results/resultados.json e results/resultados.csv;
  5. gera os graficos PNG em results/.
"""

import argparse
import csv
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS = os.path.join(ROOT, "results")
FILES = os.path.join(ROOT, "server_files")
PY = sys.executable
PASSWORD = "redes2"

# Cenarios exigidos pelo enunciado
SCENARIOS = [
    {"id": 1, "rtt": 25, "loss": 0.00, "desc": "Servidor/CDN proximo"},
    {"id": 2, "rtt": 100, "loss": 0.00, "desc": "Brasil-EUA / nuvem internacional"},
    {"id": 3, "rtt": 100, "loss": 0.05, "desc": "Brasil-EUA + Wi-Fi congestionado"},
    {"id": 4, "rtt": 400, "loss": 0.05, "desc": "Satelite GEO / enlace muito congestionado"},
]

# Paleta (azul = serie principal, laranja = segunda serie, cinza = referencia)
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#9c9c9c"


# ---------------------------------------------------------------------------
def make_file(name, size_mb):
    path = os.path.join(FILES, name)
    if os.path.exists(path) and os.path.getsize(path) == size_mb * 1024 * 1024:
        return name
    os.makedirs(FILES, exist_ok=True)
    print(f"Criando arquivo de teste {name} ({size_mb} MB)...")
    with open(path, "wb") as f:
        for _ in range(size_mb):
            f.write(os.urandom(1024 * 1024))
    return name


def start_server(port, rtt=0, loss=0.0, window=None):
    cmd = [PY, os.path.join(HERE, "server.py"), "--port", str(port),
           "--dir", FILES, "--password", PASSWORD, "--rtt", str(rtt),
           "--loss", str(loss)]
    if window:
        cmd += ["--window", str(window)]  # no download quem envia e o servidor
    log = open(os.path.join(RESULTS, f"servidor_{port}.log"), "w")
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    time.sleep(1.0)
    return proc


def run_client(servers, filename, rtt=0, loss=0.0, tag="run"):
    out_json = os.path.join(RESULTS, "runs", f"{tag}.json")
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    cmd = [PY, os.path.join(HERE, "client.py"), "--servers", servers,
           "--password", PASSWORD, "--rtt", str(rtt), "--loss", str(loss),
           "--downloads", os.path.join(ROOT, "downloads"),
           "get", filename, "--json", out_json]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    with open(os.path.join(RESULTS, "runs", f"{tag}.log"), "w") as f:
        f.write(proc.stdout + proc.stderr)
    if proc.returncode != 0 or not os.path.exists(out_json):
        print(proc.stdout[-2000:], proc.stderr[-2000:])
        raise RuntimeError(f"execucao {tag} falhou")
    with open(out_json) as f:
        result = json.load(f)
    print(f"   {tag}: {result['throughput_MBps']:.2f} MB/s, "
          f"{result['elapsed_s']:.1f} s, {result['retransmissions']} retx, "
          f"hash OK={result['integrity_ok']} (total {time.time() - t0:.0f} s)")
    return result, proc.stdout


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


# ---------------------------------------------------------------------------
def run_scenarios(args, data):
    name = make_file(f"teste_{args.size}MB.bin", args.size)
    server = start_server(args.port, window=args.window)
    try:
        data["scenarios"] = []
        for sc in SCENARIOS:
            print(f"\nCenario {sc['id']}: RTT {sc['rtt']} ms, perda {sc['loss'] * 100:.0f}% "
                  f"({sc['desc']})")
            runs = []
            for r in range(args.reps):
                res, _ = run_client(f"127.0.0.1:{args.port}", name, sc["rtt"],
                                    sc["loss"], f"cenario{sc['id']}_rep{r + 1}")
                runs.append(res)
            summary = dict(sc)
            for key in ("throughput_MBps", "throughput_Mbps", "elapsed_s", "ping_rtt_ms",
                        "rtt_avg_ms", "retransmissions", "timeouts", "fast_retransmits",
                        "loss_rate_observed", "loss_rate_emulated", "data_packets"):
                summary[key] = mean([x[key] for x in runs])
            summary["integrity_ok"] = all(x["integrity_ok"] for x in runs)
            summary["sha256_original"] = runs[0]["sha256_original"]
            summary["sha256_received"] = runs[-1]["sha256_received"]
            summary["window"] = runs[0]["window"]
            summary["reps"] = args.reps
            data["scenarios"].append(summary)
    finally:
        server.terminate()


def run_window_sweep(args, data):
    name = make_file(f"teste_{args.sweep_size}MB.bin", args.sweep_size)
    server_procs = []
    data["windows"] = []
    try:
        for w in args.window_list:
            # cada janela usa um servidor proprio (a janela e do remetente = servidor)
            port = args.port + 10
            proc = start_server(port, window=w)
            server_procs.append(proc)
            print(f"\nJanela = {w} pacotes (RTT 100 ms, perda 0%)")
            res, _ = run_client(f"127.0.0.1:{port}", name, 100, 0.0, f"janela_{w}")
            data["windows"].append({"window": w, "throughput_MBps": res["throughput_MBps"],
                                    "elapsed_s": res["elapsed_s"],
                                    "theoretical_MBps": w * 1400 / 0.1 / 1e6})
            proc.terminate()
            proc.wait()
    finally:
        for p in server_procs:
            p.terminate()


# ---------------------------------------------------------------------------
def save_tables(data):
    with open(os.path.join(RESULTS, "resultados.json"), "w") as f:
        json.dump(data, f, indent=2)
    if data.get("scenarios"):
        cols = ["id", "rtt", "loss", "throughput_MBps", "throughput_Mbps", "elapsed_s",
                "ping_rtt_ms", "rtt_avg_ms", "data_packets", "retransmissions", "timeouts",
                "fast_retransmits", "loss_rate_emulated", "loss_rate_observed",
                "integrity_ok", "sha256_original", "sha256_received"]
        with open(os.path.join(RESULTS, "resultados.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for row in data["scenarios"]:
                w.writerow(row)


def _style(ax, title, ylabel):
    ax.set_title(title, fontsize=12, loc="left", pad=12)
    ax.set_ylabel(ylabel, fontsize=10, color="#555555")
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bbbbbb")
    ax.tick_params(colors="#555555", labelsize=9)


def _bar_labels(ax, bars, fmt):
    for b in bars:
        h = b.get_height()
        ax.annotate(fmt(h), (b.get_x() + b.get_width() / 2, h), xytext=(0, 3),
                    textcoords="offset points", ha="center", va="bottom", fontsize=9,
                    color="#333333")


def make_charts(data):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib nao instalado: graficos nao gerados (pip install matplotlib)")
        return
    out = []

    sc = data.get("scenarios")
    if sc:
        labels = [f"C{s['id']}\n{s['rtt']} ms / {s['loss'] * 100:.0f}%" for s in sc]
        x = range(len(sc))

        def single(key, title, ylabel, fname, fmt, scale=1.0):
            fig, ax = plt.subplots(figsize=(7, 4.2))
            bars = ax.bar(x, [s[key] * scale for s in sc], width=0.55, color=BLUE)
            _bar_labels(ax, bars, fmt)
            ax.set_xticks(list(x), labels)
            _style(ax, title, ylabel)
            fig.tight_layout()
            path = os.path.join(RESULTS, fname)
            fig.savefig(path, dpi=150)
            plt.close(fig)
            out.append(path)

        single("throughput_MBps", "Throughput por cenario (arquivo de 80 MB)", "MB/s",
               "grafico_throughput.png", lambda v: f"{v:.2f}")
        single("elapsed_s", "Tempo total de transferencia", "segundos",
               "grafico_tempo.png", lambda v: f"{v:.1f}")
        single("retransmissions", "Numero de retransmissoes", "pacotes retransmitidos",
               "grafico_retransmissoes.png", lambda v: f"{v:.0f}")

        def grouped(series, title, ylabel, fname, fmt):
            fig, ax = plt.subplots(figsize=(7.5, 4.2))
            n = len(series)
            width = 0.8 / n
            for i, (lab, vals, color) in enumerate(series):
                pos = [xi - 0.4 + width * (i + 0.5) for xi in x]
                bars = ax.bar(pos, vals, width=width - 0.03, color=color, label=lab)
                _bar_labels(ax, bars, fmt)
            ax.set_xticks(list(x), labels)
            _style(ax, title, ylabel)
            ax.legend(frameon=False, fontsize=9, loc="upper left")
            fig.tight_layout()
            path = os.path.join(RESULTS, fname)
            fig.savefig(path, dpi=150)
            plt.close(fig)
            out.append(path)

        grouped([("RTT configurado", [s["rtt"] for s in sc], GRAY),
                 ("RTT medido (PING)", [s["ping_rtt_ms"] or 0 for s in sc], BLUE),
                 ("RTT medido (dados/ACK)", [s["rtt_avg_ms"] or 0 for s in sc], ORANGE)],
                "RTT configurado x medido", "ms", "grafico_rtt.png", lambda v: f"{v:.0f}")
        grouped([("Perda configurada", [s["loss"] * 100 for s in sc], GRAY),
                 ("Perda aplicada (emulador)", [s["loss_rate_emulated"] * 100 for s in sc], BLUE),
                 ("Retransmissoes / pacotes", [s["loss_rate_observed"] * 100 for s in sc], ORANGE)],
                "Taxa de perda", "%", "grafico_perda.png", lambda v: f"{v:.1f}")

    win = data.get("windows")
    if win:
        fig, ax = plt.subplots(figsize=(7, 4.2))
        ws = [w["window"] for w in win]
        ax.plot(ws, [w["theoretical_MBps"] for w in win], color=GRAY, linewidth=2,
                linestyle="--", label="Limite teorico (janela x 1400 B / RTT)")
        ax.plot(ws, [w["throughput_MBps"] for w in win], color=BLUE, linewidth=2,
                marker="o", markersize=8, label="Medido")
        for w in win:
            ax.annotate(f"{w['throughput_MBps']:.2f}", (w["window"], w["throughput_MBps"]),
                        xytext=(0, 8), textcoords="offset points", ha="center", fontsize=9)
        ax.set_xscale("log", base=2)
        ax.set_yscale("log")
        ax.set_xticks(ws, [str(v) for v in ws])
        ax.set_xlabel("Tamanho da janela (pacotes) - janela 1 = Stop-and-Wait", fontsize=10,
                      color="#555555")
        _style(ax, "Efeito do tamanho da janela (RTT 100 ms, sem perda)", "MB/s (escala log)")
        ax.legend(frameon=False, fontsize=9, loc="upper left")
        fig.tight_layout()
        path = os.path.join(RESULTS, "grafico_janela.png")
        fig.savefig(path, dpi=150)
        plt.close(fig)
        out.append(path)

    for p in out:
        print("Grafico:", p)


def main():
    ap = argparse.ArgumentParser(description="Experimentos de desempenho do RUDP")
    ap.add_argument("--size", type=int, default=80, help="tamanho do arquivo (MB)")
    ap.add_argument("--reps", type=int, default=1, help="repeticoes por cenario")
    ap.add_argument("--window", type=int, default=None, help="janela do remetente/servidor (padrao 512)")
    ap.add_argument("--port", type=int, default=5100)
    ap.add_argument("--janelas", action="store_true", help="roda a varredura de janela")
    ap.add_argument("--window-list", type=lambda s: [int(v) for v in s.split(",")],
                    default=[1, 4, 16, 64, 256, 1024])
    ap.add_argument("--sweep-size", type=int, default=2, help="arquivo da varredura (MB)")
    ap.add_argument("--sem-cenarios", action="store_true", help="pula os 4 cenarios")
    ap.add_argument("--so-graficos", action="store_true")
    args = ap.parse_args()

    os.makedirs(RESULTS, exist_ok=True)
    json_path = os.path.join(RESULTS, "resultados.json")
    data = {}
    if os.path.exists(json_path):
        with open(json_path) as f:
            data = json.load(f)
    data.pop("cdn", None)  # a mini-CDN e avaliada com dois dispositivos reais (ver guia)

    if not args.so_graficos:
        if not args.sem_cenarios:
            run_scenarios(args, data)
            save_tables(data)
        if args.janelas:
            run_window_sweep(args, data)
            save_tables(data)
    make_charts(data)
    print(f"\nResultados em {RESULTS}")


if __name__ == "__main__":
    main()
