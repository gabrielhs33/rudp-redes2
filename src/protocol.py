"""
protocol.py - Definicao do cabecalho e dos tipos de mensagem do protocolo RUDP.

Todo pacote enviado pela rede (dentro de um datagrama UDP) tem o formato:

    +--------+--------+----------------+----------------+--------+--------+----------------+
    |  tipo  | flags  |   seq (32b)    |   ack (32b)    | janela | tamanho|  checksum(32b) |
    | (8b)   | (8b)   |                |                | (16b)  | (16b)  |    CRC-32      |
    +--------+--------+----------------+----------------+--------+--------+----------------+
    |                         payload (0 a 1400 bytes)                                      |
    +---------------------------------------------------------------------------------------+

    Total do cabecalho: 1 + 1 + 4 + 4 + 2 + 2 + 4 = 18 bytes.

Campos:
    tipo     -> qual e a mensagem (SYN, DATA, ACK, ...). Ver constantes abaixo.
    flags    -> bit 0x01 = RETX (o pacote e uma retransmissao). So informativo,
                ajuda a enxergar retransmissoes no Wireshark.
    seq      -> numero de sequencia do pacote (conta PACOTES, nao bytes).
                Em um ACK, seq = numero do pacote que esta sendo confirmado.
    ack      -> ACK cumulativo: "ja recebi tudo ate ack-1, espero o ack".
    janela   -> janela anunciada (quantos pacotes o receptor ainda aceita).
    tamanho  -> numero de bytes do payload (usado para validar o pacote).
    checksum -> CRC-32 calculado sobre o cabecalho (com checksum = 0) + payload.
"""

import struct
import zlib

# ---------------------------------------------------------------------------
# Formato do cabecalho para o modulo struct
#   !  = ordem de bytes da rede (big-endian)
#   B  = unsigned char  (1 byte)   -> tipo, flags
#   I  = unsigned int   (4 bytes)  -> seq, ack, checksum
#   H  = unsigned short (2 bytes)  -> janela, tamanho
# ---------------------------------------------------------------------------
HEADER_FORMAT = "!BBIIHHI"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)  # 18 bytes

# Tamanho maximo do payload. 1400 + 18 (nosso cabecalho) + 8 (UDP) + 20 (IP)
# = 1446 bytes, abaixo do MTU tipico de 1500 bytes da Ethernet -> evita
# fragmentacao IP.
MAX_PAYLOAD = 1400

# ---------------------------------------------------------------------------
# Tipos de mensagem
# ---------------------------------------------------------------------------
SYN = 1         # cliente pede abertura de conexao
SYN_ACK = 2     # servidor aceita a conexao
DATA = 3        # pacote de dados (carrega um pedaco do fluxo de bytes)
ACK = 4         # confirmacao de recebimento
FIN = 5         # pedido de encerramento da conexao
FIN_ACK = 6     # confirmacao do encerramento
PING = 7        # sonda para medir RTT (usada na escolha de servidor / mini-CDN)
PONG = 8        # resposta ao PING
KEEPALIVE = 9   # "ainda estou vivo" - enviado quando a conexao esta ociosa
RST = 10        # "nao conheco essa conexao" - conexao inexistente/abortada

TYPE_NAMES = {
    SYN: "SYN", SYN_ACK: "SYN_ACK", DATA: "DATA", ACK: "ACK",
    FIN: "FIN", FIN_ACK: "FIN_ACK", PING: "PING", PONG: "PONG",
    KEEPALIVE: "KEEPALIVE", RST: "RST",
}

# Flags
FLAG_RETX = 0x01  # pacote retransmitido


class Packet:
    """Representa um pacote ja decodificado."""

    __slots__ = ("type", "flags", "seq", "ack", "window", "payload")

    def __init__(self, ptype, seq=0, ack=0, window=0, payload=b"", flags=0):
        self.type = ptype
        self.flags = flags
        self.seq = seq
        self.ack = ack
        self.window = window
        self.payload = payload

    def __repr__(self):
        name = TYPE_NAMES.get(self.type, str(self.type))
        return (f"<{name} seq={self.seq} ack={self.ack} win={self.window} "
                f"len={len(self.payload)} flags={self.flags}>")


def encode(ptype, seq=0, ack=0, window=0, payload=b"", flags=0):
    """Monta os bytes de um pacote: cabecalho + payload, com checksum CRC-32."""
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload maior que MAX_PAYLOAD")
    window = min(window, 0xFFFF)
    # 1) monta o cabecalho com checksum = 0
    header = struct.pack(HEADER_FORMAT, ptype, flags, seq, ack, window,
                         len(payload), 0)
    # 2) calcula o CRC-32 sobre cabecalho + payload
    checksum = zlib.crc32(header + payload) & 0xFFFFFFFF
    # 3) remonta o cabecalho com o checksum correto
    header = struct.pack(HEADER_FORMAT, ptype, flags, seq, ack, window,
                         len(payload), checksum)
    return header + payload


def decode(data):
    """
    Converte bytes recebidos em um Packet.
    Retorna None se o pacote estiver corrompido (checksum invalido, tamanho
    inconsistente ou curto demais). Quem chama simplesmente descarta o pacote;
    a retransmissao do remetente cuida da recuperacao.
    """
    if len(data) < HEADER_SIZE:
        return None
    ptype, flags, seq, ack, window, length, checksum = struct.unpack(
        HEADER_FORMAT, data[:HEADER_SIZE])
    payload = data[HEADER_SIZE:]
    if length != len(payload):
        return None
    # recalcula o checksum com o campo zerado e compara
    header_zero = struct.pack(HEADER_FORMAT, ptype, flags, seq, ack, window,
                              length, 0)
    if (zlib.crc32(header_zero + payload) & 0xFFFFFFFF) != checksum:
        return None
    if ptype not in TYPE_NAMES:
        return None
    return Packet(ptype, seq, ack, window, payload, flags)
