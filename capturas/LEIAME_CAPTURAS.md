# Capturas do Wireshark (seção 7 do enunciado)

Capturas **reais**, feitas em 14/12/2026 com o Wireshark 4.6.10 + Npcap 1.90, na
interface de loopback (*Adapter for loopback traffic capture*) desta máquina Windows 11.
Cliente e servidor rodaram no mesmo computador (endereço 127.0.0.1). Por isso, nas
imagens, o que distingue cliente e servidor são as **portas**: o servidor usa a 5000 e
o cliente usa uma porta alta, escolhida pelo sistema (ex.: 59310).

O Wireshark decodifica o nosso cabeçalho graças ao plugin `wireshark/rudp.lua`
(protocolo exibido como **RUDP-TP**; filtro `rudptp`). As colunas de porta vêm do perfil
`TP_Redes` (arquivo `wireshark/perfil_TP_Redes_preferences`).

## Arquivos

| Evidência pedida | Captura (abrir no Wireshark) | Imagem | Saída do cliente |
|---|---|---|---|
| Conexão completa (escolha de servidor, handshake, senha, LIST, encerramento) | `01_conexao_completa.pcapng` | `print_01_conexao_completa.png` | `01_conexao_completa_cliente.txt` |
| **ACKs** | `02_download_acks.pcapng` | `print_02_acks.png` | `02_download_acks_cliente.txt` |
| **Retransmissões** | `03_retransmissoes.pcapng` | `print_03_retransmissoes.png` e `print_03b_mesmo_seq_2x.png` | `03_retransmissoes_cliente.txt` (+ `servidor_5000.log`) |
| **Seleção do servidor** | **ainda não feita**: precisa de dois dispositivos reais | — | — |

## O que cada imagem mostra

### print_01_conexao_completa.png (comando: `client.py list`)
- Pacotes 1–10: 5 **PING** do cliente (porta 59310) e 5 **PONG** do servidor (5000).
- 11–12: **SYN** e **SYN_ACK** (abertura da conexão).
- 13: DATA com a senha (`AUTH`), 14: o ACK do servidor.
- 15–24: respostas e comandos (`LIST`, lista de arquivos, `QUIT`), cada DATA seguido do seu ACK.
- 25–26: **FIN** e **FIN_ACK** (encerramento).
- Embaixo, o cabeçalho do SYN_ACK decodificado: tipo, flags, seq, ack, janela anunciada
  (4096), tamanho e checksum CRC-32.

### print_02_acks.png (comando: `client.py get teste_2MB.bin`, sem perda)
- Filtro `rudptp.type == 4` (só ACKs). Na captura há **1.511 DATA e 1.511 ACK**: um ACK
  para cada pacote de dados.
- Cada linha mostra `seq` (o pacote confirmado), `ack` (cumulativo: próximo esperado) e
  `win` (janela anunciada).
- Detalhe do pacote 34: além dos campos, o ACK carrega os seqs **2, 3 e 4** de novo
  ("ACK redundante"), que cobrem ACKs anteriores perdidos.

### print_03_retransmissoes.png (comando: `client.py --loss 0.05 get teste_2MB.bin`)
- Filtro `rudptp.retx == 1`: **82 retransmissões** (marcadas `[RETRANSMISSAO]`). Quase
  todas vão do servidor (5000) para o cliente, porque no download quem envia os dados é o
  servidor. As contas batem com os logs:
  - 1 é do **cliente** (pacote 1232: o comando `GET`, seq=1, 43 bytes, se perdeu e foi reenviado);
  - 81 são do servidor (`servidor_5000.log` tem 81 linhas `RETRANSMISSAO`);
  - destas, 80 aconteceram durante o arquivo (é o número que o cliente mostra nas
    métricas: `Retransmissoes: 80 (timeout: 5, rapidas: 75)`) e 1 é a resposta ao
    `QUIT` (pacote 3048, seq=1507, 16 bytes), enviada depois do arquivo.
- No detalhe: `Flags: 0x01` → `Retransmissao: True`.
- O log do servidor (`servidor_5000.log`) mostra o motivo de cada uma, ex.:
  `RETRANSMISSAO seq=45 (retransmissao rapida, tentativa 1)`.

### print_03b_mesmo_seq_2x.png
- Filtro `rudptp.type == 3 && rudptp.seq == 45`: o **mesmo pacote seq=45** aparece duas
  vezes: o original (pacote 82, t = 2,0185 s) e a retransmissão (pacote 182, t = 2,0203 s).

### Seleção do servidor (pendente)
A evidência da seleção do servidor exige **dois servidores em máquinas diferentes**
(seção 6 do enunciado). Ela deve ser capturada seguindo o `GUIA_DOIS_DISPOSITIVOS.md`
(na raiz do projeto) e salva aqui como `04_selecao_servidor.pcapng` + imagem.

## Observação sobre as perdas na captura

A perda de 5% é simulada **dentro do cliente** (`netem.py`). Um pacote "perdido" na saída
do cliente nunca chega à rede (não aparece na captura). Um pacote "perdido" na chegada
**aparece** na captura, mas o programa o descarta. Por isso o Wireshark mostra
retransmissões de pacotes cujo original também aparece na captura (como o seq=45).

## Como refazer

Com o Wireshark/Npcap instalados, o plugin copiado para `%APPDATA%\Wireshark\plugins\` e
o servidor rodando, basta capturar em *Adapter for loopback traffic capture* com o filtro
`rudptp` e rodar os mesmos comandos do cliente listados acima.
