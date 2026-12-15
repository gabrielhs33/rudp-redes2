"""
common.py - Funcoes compartilhadas entre cliente e servidor (camada de aplicacao).

Protocolo de APLICACAO (roda em cima do fluxo confiavel da Connection):
cada comando/resposta e um objeto JSON precedido de 4 bytes com o tamanho:

    [tamanho (4 bytes, big-endian)] [JSON em UTF-8]

Comandos do cliente:
    {"cmd": "AUTH", "password": "..."}      -> {"ok": true} | {"ok": false, "error": ...}
    {"cmd": "LIST"}                          -> {"ok": true, "files": [{"name":..,"size":..}]}
    {"cmd": "GET", "name": "arq"}            -> {"ok": true, "size": N, "sha256": "..."}
                                                + N bytes do arquivo
                                                + {"ok": true, "stats": {...}}   (estatisticas do servidor)
    {"cmd": "PUT", "name": "arq", "size": N, "sha256": "..."}
                                             -> {"ok": true}  (pode mandar)
                                                cliente envia N bytes
                                             -> {"ok": true/false, "sha256": "<hash recebido>"}
    {"cmd": "QUIT"}                          -> {"ok": true}
"""

import hashlib
import json
import struct

CHUNK = 64 * 1024  # tamanho dos blocos lidos/escritos em disco


def send_msg(conn, obj):
    data = json.dumps(obj).encode("utf-8")
    conn.send(struct.pack("!I", len(data)) + data)


def recv_msg(conn):
    (length,) = struct.unpack("!I", conn.recv_exact(4))
    if length > 10 * 1024 * 1024:
        raise ValueError("mensagem de controle grande demais")
    return json.loads(conn.recv_exact(length).decode("utf-8"))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(1024 * 1024)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def parse_addr(text, default_port=5000):
    """'host:porta' -> (host, porta)."""
    if ":" in text:
        host, port = text.rsplit(":", 1)
        return host, int(port)
    return text, default_port


def human(nbytes):
    for unit in ("B", "KB", "MB", "GB"):
        if nbytes < 1024 or unit == "GB":
            return f"{nbytes:.1f} {unit}" if unit != "B" else f"{nbytes} B"
        nbytes /= 1024
