-- rudp.lua - Dissector do Wireshark para o protocolo RUDP do trabalho.
--
-- Instalacao: copie este arquivo para a pasta de plugins pessoais do Wireshark
--   Windows: %APPDATA%\Wireshark\plugins\
--   Linux:   ~/.local/lib/wireshark/plugins/
-- (ou abra o Wireshark com:  wireshark -X lua_script:rudp.lua)
-- Depois reinicie o Wireshark. Pacotes UDP nas portas 5000-5010 e 5100-5112
-- passam a ser exibidos como "RUDP-TP" com os campos do cabecalho.
-- Filtros uteis:
--   rudptp                       todos os pacotes do protocolo
--   rudptp.type == 3             so DATA
--   rudptp.type == 4             so ACK
--   rudptp.retx == 1             so retransmissoes
--   rudptp.type == 7 || rudptp.type == 8   PING/PONG (selecao de servidor)

local rudp = Proto("rudptp", "RUDP-TP - Transferencia confiavel sobre UDP (TP Redes II)")

local types = {
  [1] = "SYN", [2] = "SYN_ACK", [3] = "DATA", [4] = "ACK", [5] = "FIN",
  [6] = "FIN_ACK", [7] = "PING", [8] = "PONG", [9] = "KEEPALIVE", [10] = "RST",
}

local f_type   = ProtoField.uint8("rudptp.type", "Tipo", base.DEC, types)
local f_flags  = ProtoField.uint8("rudptp.flags", "Flags", base.HEX)
local f_retx   = ProtoField.bool("rudptp.retx", "Retransmissao", 8, nil, 0x01)
local f_seq    = ProtoField.uint32("rudptp.seq", "Seq", base.DEC)
local f_ack    = ProtoField.uint32("rudptp.ack", "Ack (cumulativo)", base.DEC)
local f_window = ProtoField.uint16("rudptp.window", "Janela anunciada", base.DEC)
local f_len    = ProtoField.uint16("rudptp.len", "Tamanho do payload", base.DEC)
local f_csum   = ProtoField.uint32("rudptp.checksum", "Checksum (CRC-32)", base.HEX)
local f_hist   = ProtoField.uint32("rudptp.ack_hist", "Seq confirmado de novo (ACK redundante)", base.DEC)
local f_data   = ProtoField.bytes("rudptp.payload", "Payload")

rudp.fields = { f_type, f_flags, f_retx, f_seq, f_ack, f_window, f_len, f_csum, f_hist, f_data }

function rudp.dissector(buf, pinfo, tree)
  if buf:len() < 18 then return 0 end
  pinfo.cols.protocol = "RUDP-TP"
  local t = buf(0, 1):uint()
  local flags = buf(1, 1):uint()
  local seq = buf(2, 4):uint()
  local ack = buf(6, 4):uint()
  local win = buf(10, 2):uint()
  local len = buf(12, 2):uint()

  local sub = tree:add(rudp, buf(0, 18 + len), "RUDP-TP")
  sub:add(f_type, buf(0, 1))
  local fl = sub:add(f_flags, buf(1, 1))
  fl:add(f_retx, buf(1, 1))
  sub:add(f_seq, buf(2, 4))
  sub:add(f_ack, buf(6, 4))
  sub:add(f_window, buf(10, 2))
  sub:add(f_len, buf(12, 2))
  sub:add(f_csum, buf(14, 4))

  local name = types[t] or tostring(t)
  local info = name
  if t == 3 then
    info = string.format("DATA seq=%d len=%d", seq, len)
    if bit.band(flags, 1) == 1 then info = "[RETRANSMISSAO] " .. info end
  elseif t == 4 then
    info = string.format("ACK seq=%d ack=%d win=%d", seq, ack, win)
    local i = 18
    while i + 4 <= 18 + len do
      sub:add(f_hist, buf(i, 4))
      i = i + 4
    end
  else
    info = string.format("%s seq=%d ack=%d", name, seq, ack)
  end
  if len > 0 and t ~= 4 then sub:add(f_data, buf(18, len)) end
  pinfo.cols.info = info
  return buf:len()
end

local udp_port = DissectorTable.get("udp.port")
for p = 5000, 5010 do udp_port:add(p, rudp) end
for p = 5100, 5112 do udp_port:add(p, rudp) end
