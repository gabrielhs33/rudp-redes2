# Documento explicativo — TP Redes de Computadores II

**Transferência confiável de arquivos sobre UDP (RUDP)**

Este documento explica **tudo** o que foi implementado, por que foi feito assim e onde
está no código. O objetivo é que **todos os integrantes do grupo** entendam a solução
inteira e consigam responder às perguntas na apresentação (lembrete do FAQ: o
professor costuma perguntar para quem demonstra menos domínio, e não haverá IA na
apresentação).

Ele **não é o relatório final** (modelo SBC). É a base de estudo e de onde o relatório
poderá ser escrito depois.

---

## Sumário

1. [Visão geral em 1 minuto](#1-visão-geral-em-1-minuto)
2. [O que o enunciado pede × onde foi feito](#2-o-que-o-enunciado-pede--onde-foi-feito)
3. [Conceitos básicos que vocês precisam saber](#3-conceitos-básicos-que-vocês-precisam-saber)
4. [Arquitetura em camadas](#4-arquitetura-em-camadas)
5. [Arquivos do projeto](#5-arquivos-do-projeto)
6. [O cabeçalho do protocolo](#6-o-cabeçalho-do-protocolo)
7. [Tipos de mensagem](#7-tipos-de-mensagem)
8. [Ciclo de vida de uma conexão](#8-ciclo-de-vida-de-uma-conexão)
9. [Entrega confiável: os mecanismos um a um](#9-entrega-confiável-os-mecanismos-um-a-um)
10. [Camada de aplicação: autenticação, LIST, GET, PUT](#10-camada-de-aplicação-autenticação-list-get-put)
11. [Integridade com SHA-256](#11-integridade-com-sha-256)
12. [Tratamento de erros](#12-tratamento-de-erros)
13. [O servidor por dentro](#13-o-servidor-por-dentro)
14. [O cliente por dentro](#14-o-cliente-por-dentro)
15. [O emulador de rede (atraso, perda, corrupção)](#15-o-emulador-de-rede-atraso-perda-corrupção)
16. [Avaliação de desempenho](#16-avaliação-de-desempenho)
17. [Mini-CDN](#17-mini-cdn)
18. [Testes e capturas no Wireshark](#18-testes-e-capturas-no-wireshark)
19. [Roteiro sugerido para a apresentação](#19-roteiro-sugerido-para-a-apresentação)
20. [Perguntas prováveis e respostas](#20-perguntas-prováveis-e-respostas)
21. [Limitações e melhorias possíveis](#21-limitações-e-melhorias-possíveis)
22. [Glossário](#22-glossário)
23. [Bônus: dashboard web](#23-bônus-dashboard-web)

---

## 1. Visão geral em 1 minuto

- O **UDP** só entrega datagramas soltos: pode perder, duplicar, trocar a ordem, e não
  avisa nada. O trabalho pede para construir **em cima do UDP** um protocolo que
  garanta que o arquivo chegue **inteiro, em ordem e sem erro** (o que o TCP faz, e
  o que o QUIC também faz em cima de UDP).
- Nós criamos o **RUDP** (*Reliable UDP*): cada pacote tem um **cabeçalho próprio de
  18 bytes** (tipo, número de sequência, ACK, janela, tamanho, checksum).
- O remetente envia vários pacotes de uma vez (**janela deslizante**, até 512 pacotes
  "em voo"). O receptor confirma cada pacote com um **ACK**. O que não for confirmado
  a tempo (**timeout**) ou que claramente se perdeu (**3 pacotes posteriores já
  confirmados**) é **retransmitido**. Só o pacote perdido é reenviado (**Repetição
  Seletiva / Selective Repeat**).
- Pacotes com erro de bits são detectados pelo **checksum CRC-32** e descartados (e
  depois retransmitidos). O arquivo inteiro é conferido no final com **SHA-256**.
- Em cima desse transporte roda uma aplicação simples de arquivos: **senha**, **listar**,
  **baixar** e **enviar** arquivos.
- Para os experimentos, um **emulador** dentro do programa adiciona atraso (RTT) e
  perda. Um script roda os **4 cenários** do enunciado com um arquivo de **80 MB** e
  gera os **gráficos**.
- **Mini-CDN**: o cliente recebe uma lista de servidores, mede o RTT de cada um com
  PING/PONG e escolhe automaticamente o de **menor RTT**.

Linguagem: **Python 3**, só com a biblioteca padrão (o `matplotlib` é usado apenas
para desenhar os gráficos).

---

## 2. O que o enunciado pede × onde foi feito

| Item do enunciado | Onde / como | Status |
|---|---|---|
| **Servidor:** disponibilizar lista de arquivos | comando `LIST` → `Server.list_files()` em `server.py` | Feito |
| **Servidor:** permitir download | comando `GET` → `Session.cmd_get()` | Feito |
| **Servidor:** autenticação simples (senha) | comando `AUTH`, obrigatório antes dos outros comandos; senha errada encerra a conexão | Feito |
| **Cliente:** conectar ao servidor | `Client.connect()` → handshake `SYN`/`SYN_ACK` (`Connection.connect()`) | Feito |
| **Cliente:** solicitar lista de arquivos | `Client.list_files()` | Feito |
| **Cliente:** downloads e uploads | `Client.get()` e `Client.put()` (servidor: `cmd_get`, `cmd_put`) | Feito |
| **Erros:** tratar exceções | `try/except` em todos os pontos de rede/disco; servidor nunca cai por causa de um cliente | Feito |
| **Erros:** detectar falhas de comunicação | limite de retransmissões, timeout de inatividade + KEEPALIVE, RST, servidor sem resposta | Feito |
| **Erros:** detectar dados corrompidos | checksum CRC-32 por pacote + SHA-256 do arquivo inteiro | Feito |
| **Erros:** mensagens adequadas | mensagens em português em cada caso (ver [seção 12](#12-tratamento-de-erros)) | Feito |
| **Transporte:** entrega confiável | ACK + retransmissão | Feito |
| **Transporte:** entrega em ordem | números de sequência + buffer de reordenação no receptor | Feito |
| **Transporte:** controle de retransmissões | retransmissão seletiva, backoff exponencial, limite de tentativas, flag RETX | Feito |
| **Transporte:** detecção de perdas | timeout e retransmissão rápida (3 posteriores confirmados) | Feito |
| **Transporte:** controle por temporização | RTO adaptativo (RFC 6298) a partir do RTT medido | Feito |
| **Cabeçalho próprio** definido e documentado | `protocol.py` e [seção 6](#6-o-cabeçalho-do-protocolo): tipo, flags, seq, ack, janela, tamanho, checksum | Feito |
| **Janela deslizante** (não só Stop-and-Wait) | Selective Repeat com janela configurável (`--window`, padrão 512) | Feito |
| **Integridade por hash** (SHA-256), mostrando hash original e recebido | cliente imprime os dois hashes em todo GET/PUT e grava no JSON/CSV | Feito |
| **Desempenho:** medir RTT, throughput, taxa de perda, retransmissões | `Stats` em `connection.py` + `Client._metrics()` | Feito |
| **4 cenários** (25 ms/0 %, 100 ms/0 %, 100 ms/5 %, 400 ms/5 %), arquivo ≥ 80 MB | `experiments.py` (cria arquivo de 80 MB, roda tudo) | Feito |
| Atrasos artificiais na aplicação | `netem.py` (permitido pelo enunciado) | Feito |
| **Resultados em gráficos** | `experiments.py` gera `results/grafico_*.png` | Feito |
| **Mini-CDN:** 2 instâncias do servidor, cliente mede RTT e escolhe o menor | `Client.select_server()` (PING/PONG); servidor responde PING em `serve_forever()` | Código pronto para IPs reais; **o teste com 2 máquinas reais ainda precisa ser feito pelo grupo** (`GUIA_DOIS_DISPOSITIVOS.md`) |
| Relatório responde: qual servidor, impacto, relação com CDNs | explicação na [seção 17](#17-mini-cdn) | Relação com CDNs pronta; "qual servidor" e "impacto" dependem do teste com 2 máquinas |
| **Wireshark:** capturas, ACKs, retransmissões, seleção do servidor | dissector `wireshark/rudp.lua` + capturas reais em `capturas/` ([seção 18](#18-testes-e-capturas-no-wireshark)) | Feito numa máquina; **falta a captura da seleção com duas máquinas** |
| README com instruções | `README.md` | Feito |
| Relatório final (SBC) | ainda não (pedido: só depois) | Pendente |
| Bônus: dashboard web (RTT, throughput, perdas, retransmissões, janela atual) | `src/dashboard.py` + `src/dashboard.html` ([seção 23](#23-bônus-dashboard-web)) | Feito |
| Bônus: funcionalidades do QUIC e implantação em nuvem | não implementados (opcionais) — ver [seção 21](#21-limitações-e-melhorias-possíveis) | Opcional |

---

## 3. Conceitos básicos que vocês precisam saber

### 3.1 UDP × TCP

| | UDP | TCP |
|---|---|---|
| Conexão | não tem | tem (handshake de 3 vias) |
| Confiabilidade | nenhuma: pacote pode sumir | garante entrega |
| Ordem | não garante | garante |
| Controle de fluxo/congestionamento | não tem | tem |
| Cabeçalho | 8 bytes | 20+ bytes |

O UDP só tem portas, tamanho e um checksum simples. Tudo o que o TCP faz a mais, nós
tivemos que fazer **na aplicação**. É exatamente a ideia do **QUIC**: ele roda sobre
UDP e implementa confiabilidade, ordem e controle de perdas no espaço do usuário,
o que permite evoluir o protocolo sem mexer no sistema operacional.

### 3.2 RTT (Round-Trip Time)

Tempo de ida e volta: do envio de um pacote até a chegada da resposta. Exemplo: 100 ms
entre Brasil e EUA.

### 3.3 Throughput (vazão)

Quantidade de dados úteis entregue por segundo. Nós medimos:
`throughput = tamanho do arquivo / tempo da transferência` (em MB/s e Mbit/s).

### 3.4 Produto banda × atraso e por que a janela importa

Se o remetente só pode ter **W** pacotes sem confirmação, ele envia W pacotes e
precisa esperar ~1 RTT pelos ACKs para continuar. Então o throughput máximo é:

```
throughput_max ≈ W × tamanho_do_pacote / RTT
```

Exemplos com pacote de 1400 bytes:

| Janela W | RTT 25 ms | RTT 100 ms | RTT 400 ms |
|---|---|---|---|
| 1 (Stop-and-Wait) | 0,056 MB/s | 0,014 MB/s | 0,0035 MB/s |
| 64 | 3,6 MB/s | 0,9 MB/s | 0,22 MB/s |
| 512 (nosso padrão) | 28,7 MB/s | 7,2 MB/s | 1,8 MB/s |

Por isso **Stop-and-Wait é muito lento** (o enunciado tira pontos) e por isso o RTT
alto derruba o desempenho: com a mesma janela, RTT 4× maior → throughput 4× menor.

### 3.5 Perda de pacotes

Na Internet pacotes se perdem principalmente por **filas cheias** em roteadores
(congestionamento) e por **interferência** em redes sem fio. Cada perda exige
detectar e retransmitir, o que custa tempo (pelo menos mais 1 RTT).

---

## 4. Arquitetura em camadas

```
 ┌──────────────────────────────────────────────────────────────┐
 │  APLICAÇÃO  (client.py / server.py / common.py)              │
 │  AUTH, LIST, GET, PUT, QUIT em JSON + bytes do arquivo       │
 │  SHA-256 do arquivo inteiro                                  │
 ├──────────────────────────────────────────────────────────────┤
 │  TRANSPORTE CONFIÁVEL RUDP  (connection.py + protocol.py)    │
 │  handshake, seq/ACK, janela deslizante, retransmissão,       │
 │  RTO adaptativo, controle de fluxo, CRC-32, KEEPALIVE, FIN   │
 ├──────────────────────────────────────────────────────────────┤
 │  EMULADOR  (netem.py) — opcional: atraso, perda, corrupção   │
 ├──────────────────────────────────────────────────────────────┤
 │  UDP  (socket do sistema operacional)                        │
 ├──────────────────────────────────────────────────────────────┤
 │  IP / Ethernet / Wi-Fi                                       │
 └──────────────────────────────────────────────────────────────┘
```

Ponto importante: a camada de transporte oferece para a aplicação um **fluxo de bytes
confiável**, igual a um socket TCP: `conn.send(bytes)` e `conn.recv(n)`. A aplicação
não sabe nada de pacotes, ACKs ou perdas. Isso deixou o código da aplicação simples.

---

## 5. Arquivos do projeto

| Arquivo | O que faz |
|---|---|
| `src/protocol.py` | Define o **cabeçalho** (formato `struct`), os **tipos de mensagem**, `encode()` (monta pacote + CRC-32) e `decode()` (valida e desmonta; devolve `None` se corrompido). |
| `src/connection.py` | **Coração do trabalho.** Classe `Connection`: handshake, janela deslizante, ACKs, retransmissões, RTO, controle de fluxo, keepalive, encerramento, estatísticas. Usada igualzinho pelo cliente e pelo servidor. |
| `src/netem.py` | `NetEmSocket`: socket UDP com emulação opcional de **atraso**, **perda** e **corrupção**. |
| `src/common.py` | Protocolo de aplicação: `send_msg`/`recv_msg` (JSON com prefixo de tamanho), `sha256_file`, utilidades. |
| `src/server.py` | Servidor: recebe pacotes, cria uma **sessão** (thread) por cliente, trata `AUTH/LIST/GET/PUT/QUIT`, responde `PING`. |
| `src/client.py` | Cliente: escolhe servidor (mini-CDN), conecta, autentica, `list/get/put`, mostra hashes e métricas; modo interativo ou comando direto. |
| `src/dashboard.py` / `src/dashboard.html` | Bônus: dashboard web. A thread amostradora lê `Connection.stats` e `Connection.info()` e o servidor HTTP entrega a página e o JSON. |
| `src/experiments.py` | Automatiza os experimentos: cria o arquivo de 80 MB, sobe servidor, roda os 4 cenários, varredura de janela, mini-CDN, salva JSON/CSV e gera gráficos. |
| `wireshark/rudp.lua` | Dissector: faz o Wireshark entender nosso cabeçalho e mostrar "DATA seq=…", "ACK …", "[RETRANSMISSAO]". |
| `README.md` | Instruções de instalação, configuração e execução (exigido na entrega). |

---

## 6. O cabeçalho do protocolo

Definido em `src/protocol.py`. Todo datagrama UDP que o RUDP envia é:

```
 0        8        16                              48                              80
 +--------+--------+-------------------------------+-------------------------------+
 |  tipo  | flags  |        seq (32 bits)          |        ack (32 bits)          |
 +--------+--------+-------------------------------+-------------------------------+
 |  janela (16b)   |  tamanho (16b)  |        checksum CRC-32 (32 bits)            |
 +-----------------+-----------------+---------------------------------------------+
 |                         payload (0 a 1400 bytes)                                |
 +---------------------------------------------------------------------------------+
         Cabeçalho = 1 + 1 + 4 + 4 + 2 + 2 + 4 = 18 bytes
```

| Campo | Tamanho | Significado | Por que esse tamanho |
|---|---|---|---|
| **tipo** | 1 byte | SYN, DATA, ACK, … (ver seção 7) | 10 tipos cabem com folga em 256 valores |
| **flags** | 1 byte | bit `0x01` = **RETX**: este pacote é uma retransmissão | só informativo; facilita ver retransmissões no Wireshark |
| **seq** | 4 bytes | número de sequência do pacote (conta **pacotes**, não bytes). Num ACK: qual pacote está sendo confirmado | 2³² pacotes × 1400 B ≈ 6 TB antes de dar a volta: nunca acontece |
| **ack** | 4 bytes | **ACK cumulativo**: "recebi tudo até `ack-1`, espero o `ack`" | mesmo espaço do seq |
| **janela** | 2 bytes | **janela anunciada**: quantos pacotes o receptor ainda aceita (controle de fluxo) | até 65535 pacotes; usamos buffer de 4096 |
| **tamanho** | 2 bytes | bytes do payload | máximo 1400 cabe em 16 bits |
| **checksum** | 4 bytes | CRC-32 de (cabeçalho com checksum = 0) + payload | CRC-32 detecta todos os erros de 1 a 3 bits e rajadas de até 32 bits; muito mais forte que o checksum de 16 bits do UDP |

**Por que payload máximo de 1400 bytes?** 1400 + 18 (RUDP) + 8 (UDP) + 20 (IP) =
1446 bytes, abaixo do **MTU de 1500 bytes** da Ethernet. Se passasse do MTU, o IP
fragmentaria o datagrama e a perda de um fragmento perderia o pacote inteiro.

**Ordem dos bytes:** *big-endian* ("ordem da rede"), formato `struct` `"!BBIIHHI"`.

### Exemplo real (bytes gerados pelo nosso código)

Pacote `DATA` com seq = 5, ack = 0, janela = 4096, payload = `"Ola"`:

```
03 | 00 | 00 00 00 05 | 00 00 00 00 | 10 00 | 00 03 | e8 01 e6 ce | 4f 6c 61
tipo flags   seq=5         ack=0     jan=4096  tam=3   CRC-32        "Ola"
```

Pacote `ACK` confirmando o seq 5, cumulativo 3, janela 4090, repetindo os seqs 2 e 4:

```
04 | 00 | 00 00 00 05 | 00 00 00 03 | 0f fa | 00 08 | dd 51 80 62 | 00 00 00 02  00 00 00 04
tipo      seq=5          ack=3       jan=4090  tam=8   CRC-32        histórico: 2 e 4
```

### Como o checksum funciona (`encode` / `decode`)

1. `encode`: monta o cabeçalho com checksum = 0, calcula `crc32(cabeçalho + payload)`,
   monta de novo o cabeçalho com o valor calculado.
2. `decode`: separa cabeçalho e payload, confere se `tamanho` bate com o payload
   recebido, recalcula o CRC com o campo zerado e compara. Se **qualquer bit** mudou,
   devolve `None` e o pacote é **descartado em silêncio**. Como o pacote não é
   confirmado, o remetente o retransmite: a correção vem do mecanismo de
   retransmissão.

---

## 7. Tipos de mensagem

| Valor | Nome | Quem envia | Para quê |
|---|---|---|---|
| 1 | `SYN` | cliente | pedir abertura de conexão |
| 2 | `SYN_ACK` | servidor | aceitar a conexão |
| 3 | `DATA` | ambos | carregar um pedaço (até 1400 B) do fluxo de bytes |
| 4 | `ACK` | ambos | confirmar recebimento (seletivo + cumulativo + histórico) |
| 5 | `FIN` | quem encerra | pedir encerramento (só depois de tudo confirmado) |
| 6 | `FIN_ACK` | o outro lado | confirmar o encerramento |
| 7 | `PING` | cliente | medir RTT para escolher servidor (mini-CDN) |
| 8 | `PONG` | servidor | responder ao PING (devolve o mesmo payload) |
| 9 | `KEEPALIVE` | ambos | "ainda estou vivo", quando a conexão está ociosa |
| 10 | `RST` | ambos | "essa conexão não existe / foi abortada" |

---

## 8. Ciclo de vida de uma conexão

### 8.1 Abertura (handshake)

```
   Cliente                                  Servidor
      |  SYN (seq=0)                            |
      |--------------------------------------->|  cria Sessão (thread) para o cliente
      |                   SYN_ACK (janela=4096) |
      |<---------------------------------------|
      |  (mede o RTT do handshake →             |
      |   primeira estimativa do RTO)           |
      |  DATA: {"cmd":"AUTH",...}               |
      |--------------------------------------->|  a 1ª mensagem de dados confirma
      |                                         |  que o cliente recebeu o SYN_ACK
```

- É um handshake de **2 vias** (simplificação do de 3 vias do TCP): o primeiro DATA do
  cliente já serve como confirmação do SYN_ACK.
- **Se o SYN ou o SYN_ACK se perder:** o cliente reenvia o SYN após 1 s, depois 2 s,
  4 s… (até 6 tentativas). O servidor, ao receber um SYN repetido de um cliente que já
  tem sessão, simplesmente reenvia o SYN_ACK.
- **Se ninguém responder:** "servidor nao respondeu ao SYN (sem conexao)".
- Código: `Connection.connect()` (cliente) e `Connection.accept()` (servidor).

### 8.2 Transferência

Pacotes `DATA` e `ACK` (seção 9).

### 8.3 Conexão ociosa: KEEPALIVE

Se um lado fica **3 s sem enviar nada** (ex.: usuário parado no menu), ele envia um
`KEEPALIVE`. Se um lado fica **20 s sem receber nada**, conclui que o outro caiu:
"nenhum pacote recebido ha 20 s (o outro lado caiu?)". Assim detectamos quedas
mesmo quando não há transferência em andamento.

### 8.4 Encerramento

```
   Cliente                                  Servidor
      |  (espera todos os seus dados serem confirmados: flush)
      |  FIN (seq = próximo número de sequência)
      |--------------------------------------->|  só aceita se já recebeu tudo antes
      |                               FIN_ACK  |  do FIN (seq do FIN <= esperado)
      |<---------------------------------------|  sessão termina
```

- Se o FIN_ACK se perder, o cliente reenvia o FIN (até 5 vezes). Se a sessão do
  servidor já acabou, o laço principal do servidor responde FIN_ACK assim mesmo.
- O servidor também pode encerrar (ex.: senha errada): ele envia FIN e o cliente vê
  "fim de fluxo".

### 8.5 RST

Se chega `DATA`, `ACK` ou `KEEPALIVE` de um endereço sem sessão (ex.: servidor
reiniciou), o servidor responde `RST`; o cliente mostra "o outro lado abortou a
conexao (RST)" em vez de ficar tentando para sempre.

---

## 9. Entrega confiável: os mecanismos um a um

Tudo nesta seção está em `src/connection.py`.

### 9.1 Números de sequência

Cada pacote `DATA` recebe um número (0, 1, 2, …), em cada sentido da conexão
separadamente. Com eles o receptor sabe: **o que falta**, **o que é duplicado** e **qual
a ordem certa**.

### 9.2 ACKs: seletivo + cumulativo + redundante

Para **cada** DATA recebido, o receptor manda um ACK com três informações:

1. **`seq` = o pacote que acabou de chegar** (ACK *seletivo*): o remetente sabe que
   aquele pacote específico chegou, mesmo que haja buracos antes dele.
2. **`ack` = próximo pacote esperado em ordem** (ACK *cumulativo*): tudo abaixo dele
   chegou.
3. **payload = os 3 últimos seqs recebidos antes** (ACK *redundante*): se um ACK se
   perder, o próximo ainda confirma aquele pacote.

**Por que o ACK redundante?** Nos nossos testes, sem ele, com 5 % de perda a taxa de
retransmissão dava **~10 %**: metade eram retransmissões **desnecessárias** de pacotes
que tinham chegado mas cujo ACK se perdeu. Com o histórico de 3 seqs, a taxa de
retransmissão caiu para **~5,3 %**, praticamente igual à perda real. (A ideia é a
mesma do SACK do TCP e dos *ACK ranges* do QUIC.)

**Exemplo:** o remetente envia 0, 1, 2, 3, 4 e o pacote 2 se perde.

| Chega no receptor | ACK enviado (seq / ack) | Significado |
|---|---|---|
| 0 | seq=0, ack=1 | recebi 0; espero 1 |
| 1 | seq=1, ack=2 | recebi 1; espero 2 |
| 3 | seq=3, ack=2 | recebi 3, mas ainda espero o 2 (buraco!) |
| 4 | seq=4, ack=2 | recebi 4, ainda espero o 2 |
| 2 (retransmitido) | seq=2, ack=5 | recebi 2; agora tenho tudo até 4 |

### 9.3 A janela deslizante do remetente

Variáveis (em `Connection.__init__`):

- `base`: pacote mais antigo ainda **não** confirmado.
- `next_seq`: próximo número a usar.
- `unacked`: dicionário `seq → (payload, hora do envio, tentativas)` dos pacotes em voo.
- `window`: quantos pacotes podem estar em voo (padrão 512).

```
            base                         next_seq
              v                             v
  ... [✓][✓][ 7 ][✓][ 9 ][10][11] ... [518][   ][   ] ...
              |<-------- em voo (enviados, alguns já confirmados) ---->|
              |<--------------------- janela = 512 ------------------------->|
  ✓ = confirmado seletivamente (já saiu de unacked)
```

Regra de envio (`Connection.send()`): só envia o pacote `next_seq` se

```
next_seq < min(base + window, limite_do_receptor)
```

Se não pode, a thread da aplicação **espera** (bloqueia) até um ACK abrir espaço.

Quando chega um ACK (`_on_ack`):

1. remove `ack.seq` de `unacked` (confirmação seletiva) e, se esse pacote **não foi
   retransmitido**, usa o tempo para medir o RTT;
2. remove os seqs do histórico (ACK redundante);
3. remove tudo abaixo de `ack.ack` (confirmação cumulativa);
4. **desliza a base**: avança `base` enquanto o pacote da base já estiver confirmado.

### 9.4 O receptor: buffer de reordenação e entrega em ordem

Variáveis: `expected` (próximo seq a entregar), `out_of_order` (pacotes que chegaram
adiantados), `ready` (dados prontos, em ordem, esperando a aplicação ler).

Ao chegar um DATA (`_on_data`):

- `seq < expected` ou já guardado → **duplicado** (o ACK anterior se perdeu): só
  reconfirma.
- fora da janela do receptor (buffer cheio) → descarta sem ACK.
- senão → guarda em `out_of_order`; enquanto `expected` estiver guardado, move para
  `ready` e incrementa `expected`. Assim **a aplicação só recebe bytes em ordem**.

Exemplo: chegam 0, 1, 3, 4 (2 perdido). `ready` = [0, 1]; `out_of_order` = {3, 4};
`expected` = 2. Quando o 2 chega: `ready` = [0, 1, 2, 3, 4]; `expected` = 5.

### 9.5 Detecção de perdas (dois jeitos)

A cada 5 ms, a thread de fundo verifica todos os pacotes em voo
(`_check_timers`):

1. **Timeout:** o pacote foi enviado há mais que `RTO × 2^tentativas` e não foi
   confirmado → retransmite.
2. **Retransmissão rápida:** o pacote nunca foi retransmitido e algum pacote **3 ou mais
   números à frente** já foi confirmado (`highest_acked >= seq + 3`). Como nosso
   caminho não reordena pacotes, isso indica perda, e não precisamos esperar o
   timeout inteiro. É a mesma regra do QUIC (*packet threshold = 3*) e equivalente aos
   "3 ACKs duplicados" do TCP.

Nos testes com 5 % de perda, ~94 % das perdas foram recuperadas pela retransmissão
rápida e só ~6 % precisaram de timeout (em geral quando a própria retransmissão
também se perdeu).

Toda retransmissão:

- vai com a flag `RETX` (aparece no Wireshark);
- incrementa o contador de retransmissões (métrica do experimento);
- dobra o timeout daquele pacote (**backoff exponencial**);
- após **12 tentativas** sem sucesso, a conexão é dada como perdida: "pacote X
  retransmitido 12 vezes sem confirmacao (falha de comunicacao)".

### 9.6 Timeout adaptativo (RTO) — RFC 6298

Um timeout fixo seria ruim: curto demais em RTT de 400 ms (retransmitiria à toa),
longo demais em 25 ms (demoraria para recuperar perdas). Por isso calculamos o RTO a
partir do RTT medido (`_update_rto`), como o TCP:

```
primeira amostra R:   SRTT = R          RTTVAR = R / 2
amostras seguintes:   RTTVAR = 0,75 × RTTVAR + 0,25 × |SRTT − R|
                      SRTT   = 0,875 × SRTT  + 0,125 × R
RTO = SRTT + max(50 ms, 4 × RTTVAR)     limitado entre 200 ms e 5 s
```

- **SRTT** = média suavizada do RTT; **RTTVAR** = variação do RTT.
- A margem mínima de 50 ms evita retransmissões falsas quando o RTT é muito estável
  (RTTVAR ≈ 0). Aprendemos isso nos testes: com margem de 10 ms havia retransmissões
  por timeout desnecessárias.
- **Algoritmo de Karn:** não usamos RTT de pacotes retransmitidos, porque não dá para
  saber se o ACK é do envio original ou da retransmissão.
- Antes de qualquer medição, RTO = 1 s. O handshake já fornece a primeira amostra.

**Exemplo numérico** (RTT ≈ 100 ms): primeira amostra 100 ms → SRTT = 100, RTTVAR = 50
→ RTO = 100 + 200 = 300 ms. Com amostras estáveis, RTTVAR cai e a fórmula daria
~150 ms (100 + margem de 50); como o piso é 200 ms, o RTO fica em 200 ms. Com RTT de
400 ms estável, o RTO fica em ~450 ms.

### 9.7 Controle de fluxo (janela anunciada)

O receptor tem um buffer de 4096 pacotes. Em todo pacote ele anuncia no campo
`janela` quanto espaço ainda tem (`_rwnd()`). O remetente nunca envia além de
`ack + janela` (`peer_limit`). Assim um receptor lento (ex.: disco lento) não é
afogado.

Se a janela anunciada chegar a 0 e não houver nada em voo, o remetente envia **um**
pacote mesmo assim ("sonda de janela"): se o receptor ainda não tiver espaço, descarta;
o timeout faz a sonda ser repetida até abrir espaço. Isso evita travamento.

> Atenção: isto é **controle de fluxo** (proteger o receptor), não **controle de
> congestionamento** (proteger a rede). Controle de congestionamento não foi pedido e
> não foi implementado (ver [seção 21](#21-limitações-e-melhorias-possíveis)).

### 9.8 Por que Selective Repeat (e não Go-Back-N ou Stop-and-Wait)?

| | Stop-and-Wait | Go-Back-N | **Selective Repeat (nosso)** |
|---|---|---|---|
| Pacotes em voo | 1 | N | N |
| Receptor guarda fora de ordem? | — | não (descarta) | **sim** |
| Ao perder 1 pacote, retransmite | 1 | **toda a janela** a partir dele | **só o perdido** |
| Desempenho com RTT alto | péssimo | bom sem perda | bom |
| Desempenho com perda | péssimo | ruim (com janela 512 e 5 % de perda, ~25 perdas por janela → retransmitiria quase tudo) | **bom** |

Com o cenário 4 (400 ms, 5 %), Go-Back-N seria inviável. Stop-and-Wait levaria horas
para 80 MB (60.160 pacotes × 0,4 s ≈ 6,7 horas).

### 9.9 Threads e sincronização

Cada conexão tem:

- a **thread da aplicação** (chama `send`, `recv`, `flush`);
- uma **thread de fundo** (`_loop`): recebe pacotes, trata ACK/DATA, verifica timers a
  cada 5 ms, envia KEEPALIVE.

Todo o estado é protegido por **um único `threading.Condition`** (`self.cond`). Quem
precisa esperar (janela cheia, sem dados para ler) chama `cond.wait()`; quem muda o
estado (chegou ACK, chegou DATA) chama `cond.notify_all()`. Um lock só = sem
*deadlock* e fácil de explicar.

Uma única classe `Connection` serve cliente e servidor. A diferença é só de onde vêm os
pacotes, passada como duas funções:

- cliente: `send_raw` = `sock.sendto(servidor)`, `recv_raw` = lê o socket;
- servidor: `send_raw` = `sock.sendto(cliente)`, `recv_raw` = lê a **fila** da sessão.

---

## 10. Camada de aplicação: autenticação, LIST, GET, PUT

Em `src/common.py`. Sobre o fluxo confiável, as mensagens de controle são **JSON**
com um prefixo de **4 bytes** indicando o tamanho (para saber onde cada mensagem
termina):

```
[ 00 00 00 2A ][ {"cmd": "AUTH", "password": "redes2"} ]
   tamanho = 42        JSON em UTF-8
```

| Comando | Pedido do cliente | Resposta do servidor |
|---|---|---|
| Autenticar | `{"cmd":"AUTH","password":"..."}` | `{"ok":true}` ou `{"ok":false,"error":"senha incorreta"}` e o servidor encerra |
| Listar | `{"cmd":"LIST"}` | `{"ok":true,"files":[{"name":"teste_80MB.bin","size":83886080}, ...]}` |
| Baixar | `{"cmd":"GET","name":"arq"}` | `{"ok":true,"size":N,"sha256":"..."}` → **N bytes do arquivo** → `{"ok":true,"stats":{...}}` |
| Enviar | `{"cmd":"PUT","name":"arq","size":N,"sha256":"..."}` | `{"ok":true}` → cliente envia **N bytes** → `{"ok":true,"sha256":"<hash recebido>"}` |
| Sair | `{"cmd":"QUIT"}` | `{"ok":true}` (e depois FIN) |

Regras:

- Qualquer comando antes do `AUTH` correto recebe "nao autenticado".
- Senha errada → resposta de erro e o servidor **encerra a conexão**.
- Nomes de arquivo passam por `os.path.basename` (`Server.safe_path`): impede
  `../../arquivo_do_sistema` (*path traversal*).
- Os bytes do arquivo seguem logo depois da resposta, no mesmo fluxo (como no HTTP:
  cabeçalho + corpo de tamanho conhecido).
- No GET, depois do arquivo o servidor manda suas **estatísticas de envio**
  (retransmissões, timeouts, RTT medido), porque no download quem envia (e portanto
  quem retransmite) é o servidor.

Fluxo de um download:

```
Cliente                                         Servidor
  | GET teste_80MB.bin                              |
  |----------------------------------------------->| calcula SHA-256 (com cache)
  |          {"ok":true,"size":83886080,"sha256":…}|
  |<-----------------------------------------------|
  |      DATA DATA DATA ... (60.160 pacotes)        |
  |<===============================================|
  | ACK ACK ACK ...                                 |
  |===============================================>|
  |   (cliente calcula o SHA-256 enquanto recebe)   | flush(): espera tudo confirmado
  |                  {"ok":true,"stats":{...}}      |
  |<-----------------------------------------------|
  | compara hash original × recebido, mostra métricas
```

---

## 11. Integridade com SHA-256

- **Download:** o servidor calcula o SHA-256 do arquivo e manda **antes** dos dados. O
  cliente calcula o SHA-256 **enquanto recebe** (sem reler o arquivo) e compara.
  Mostra os dois:

  ```
  Hash SHA-256 original: 112c85c22e540f967c0b06a3b737d18bb9f66c13c778a21348fa7dc45a2216d1
  Hash SHA-256 recebido: 112c85c22e540f967c0b06a3b737d18bb9f66c13c778a21348fa7dc45a2216d1
  INTEGRIDADE OK - arquivo salvo em ...
  ```

  O arquivo é gravado como `.part` e só é renomeado se o hash bater; se não bater, é
  apagado e aparece "ERRO: HASH DIFERENTE".
- **Upload:** o cliente manda o hash junto com o `PUT`; o servidor calcula ao receber,
  devolve o hash calculado, e só mantém o arquivo se bater.
- Os dois hashes vão para `results/resultados.csv` (o relatório precisa mostrá-los).

**Por que CRC-32 por pacote E SHA-256 no arquivo?** O CRC-32 é rápido e pega erros de
transmissão de cada pacote para pedir retransmissão. O SHA-256 é uma verificação
fim-a-fim do arquivo inteiro: pegaria até um erro do nosso próprio protocolo (ex.:
pacote entregue fora de ordem, pedaço faltando) ou erro de disco.

---

## 12. Tratamento de erros

| Situação | Como é detectada | Mensagem / ação |
|---|---|---|
| Servidor desligado / endereço errado | nenhum PONG em 5 PINGs; nenhum SYN_ACK após 6 SYNs | "SEM RESPOSTA (servidor fora do ar?)", "nenhum servidor respondeu", "servidor nao respondeu ao SYN" |
| Senha errada | resposta `ok:false` | "autenticacao falhou: senha incorreta" (servidor loga "senha INCORRETA") |
| Comando antes de autenticar | flag `authenticated` da sessão | "nao autenticado" |
| Arquivo inexistente (GET) | `os.path.isfile` | "arquivo nao encontrado" |
| Arquivo local inexistente (PUT) | `os.path.isfile` | "arquivo local nao encontrado" |
| Pacote corrompido | CRC-32 não confere | descartado, contado em `corrupted`, recuperado por retransmissão (`--verbose` mostra "pacote CORROMPIDO descartado") |
| Arquivo corrompido no fim | SHA-256 diferente | "HASH DIFERENTE - arquivo corrompido foi descartado" |
| Pacote perdido | timeout / retransmissão rápida | retransmite (`--verbose` mostra "RETRANSMISSAO seq=… (timeout, tentativa 2)") |
| Outro lado parou de responder no meio | 12 retransmissões do mesmo pacote sem ACK | "pacote X retransmitido 12 vezes sem confirmacao (falha de comunicacao)" |
| Outro lado sumiu (sem tráfego) | 20 s sem receber nada (há KEEPALIVE a cada 3 s) | "nenhum pacote recebido ha 20 s (o outro lado caiu?)" |
| Conexão desconhecida | servidor recebe pacote sem sessão | envia RST → cliente: "o outro lado abortou a conexao (RST)" |
| Conexão fechada no meio do download/upload | fim de fluxo antes de N bytes | "conexao encerrada durante o download"; arquivo `.part` apagado |
| Mensagem JSON inválida | exceção do `json` | servidor responde "mensagem invalida" e continua |
| Porta do servidor ocupada | `OSError` no `bind` | "nao foi possivel abrir a porta UDP 5000 ... Tente --port" |
| Erro inesperado numa sessão | `except Exception` | loga com traceback, encerra só aquela sessão; **o servidor continua** |
| ICMP "port unreachable" no Windows | `ConnectionResetError` no `recvfrom` | ignorado (peculiaridade do Windows com UDP) |
| Ctrl+C | `KeyboardInterrupt` | encerra limpo |

Testamos de verdade: senha errada, arquivo inexistente, servidor fora do ar, 3 % de
pacotes corrompidos (119 descartados e recuperados, hash OK) e **servidor morto no
meio de um download** (cliente mostrou a mensagem de 20 s sem pacotes e saiu com erro).

---

## 13. O servidor por dentro

`src/server.py`

```
                 ┌───────────────────────────── servidor ─────────────────────────────┐
  pacotes UDP    │  laço principal (serve_forever)                                    │
 ───────────────>│   endereço tem sessão?  ── sim ──> coloca na fila da sessão        │
                 │        │ não                                                       │
                 │        ├─ PING  → responde PONG na hora                            │
                 │        ├─ SYN   → cria Session (thread + fila + Connection)        │
                 │        ├─ FIN   → responde FIN_ACK (sessão já acabou)              │
                 │        └─ DATA/ACK/KEEPALIVE → responde RST                        │
                 │                                                                    │
                 │  Session 1 (thread): Connection ← fila;  AUTH/LIST/GET/PUT         │
                 │  Session 2 (thread): ...                                           │
                 └────────────────────────────────────────────────────────────────────┘
```

- **Um socket só** na porta 5000 recebe tudo. Cada cliente é identificado pelo par
  (IP, porta). O laço principal só **despacha**; o trabalho pesado fica na thread de
  cada sessão. Assim o servidor atende **vários clientes ao mesmo tempo**.
- PING é respondido no laço principal, sem criar sessão: fica rápido e preciso para
  medir RTT.
- **Cache de hash:** calcular o SHA-256 de 80 MB leva cerca de 0,3 s; o resultado é
  guardado por (caminho, data de modificação, tamanho).
- Uploads são gravados como `.part` e só renomeados se o hash bater. `.part` não
  aparece no LIST.

---

## 14. O cliente por dentro

`src/client.py`

1. **Escolhe o servidor** (`select_server`): 5 PINGs para cada servidor da lista →
   mediana dos RTTs → escolhe o menor (seção 17).
2. **Conecta** (`connect`): handshake + `AUTH`.
3. **Comandos:** `list_files`, `get`, `put`. Modo interativo (`rudp>`) ou comando
   direto pela linha de comando (usado pelos experimentos).
4. Durante a transferência mostra uma **barra de progresso** com MB/s e RTT atual.
5. No final mostra **hashes** e **métricas**; com `--json arquivo.json` grava tudo.

Exemplo de saída real (cenário 3):

```
Emulacao de rede: RTT +100 ms, perda 5.0%, corrupcao 0.0%
Medindo RTT dos servidores (PING/PONG)...
  127.0.0.1:5000   -> RTT mediano   101.0 ms (min 100.6, max 101.2, 0/5 perdidos)
==> Servidor escolhido: 127.0.0.1:5000 (menor RTT: 101.0 ms)
Conectado a 127.0.0.1:5000 (RTT do handshake: 101.3 ms)
Autenticado.
Baixando teste_80MB.bin (80.0 MB)...
  [####################] 100.0%    1.55 MB/s  RTT 104 ms
  Hash SHA-256 original: 112c85c2...
  Hash SHA-256 recebido: 112c85c2...
  INTEGRIDADE OK - arquivo salvo em ...
  ---------------- metricas ----------------
  Tempo de transferencia : 54.25 s
  Throughput             : 1.55 MB/s (12.4 Mbit/s)
  RTT (PING)             : 101.0 ms
  RTT medio (dados/ACK)  : 103.9 ms
  Pacotes de dados       : 60160
  Retransmissoes         : 3239 (timeout: 195, rapidas: 3044)
  Taxa de perda observada: 5.38% (retransmissoes / pacotes)
  Taxa de perda emulada  : 5.11%
```

---

## 15. O emulador de rede (atraso, perda, corrupção)

`src/netem.py`. O enunciado permite "atrasos artificiais (sleep) na aplicação". A
classe `NetEmSocket` envolve o socket UDP:

- **Atraso:** cada pacote enviado fica numa fila (`DelayLine`) por **RTT/2** antes de
  sair de verdade; cada pacote recebido fica **RTT/2** numa fila antes de ser entregue
  ao protocolo. Ida + volta = RTT configurado. Como o atraso é constante, a fila é
  FIFO, e uma thread dorme até a hora do primeiro item.
- **Perda:** cada pacote, em cada sentido, é descartado com probabilidade `--loss`
  (sorteio com `random`). Ou seja, perdem-se **dados e ACKs**, como numa rede real.
- **Corrupção:** com probabilidade `--corrupt`, um byte aleatório é invertido (testa o
  CRC-32).
- **Contadores** (`counters`): quantos pacotes passaram e quantos foram descartados de
  fato → é a "perda emulada" medida.

**Por que configurar só um lado?** Como o emulador atrasa e perde **nos dois sentidos**
(entrada e saída) do lado onde está, basta colocá-lo no cliente para a conexão inteira
ter o RTT e a perda desejados. O enunciado permite isso explicitamente ("A implementação
pode utilizar atrasos artificiais (sleep) na aplicação"). O servidor também aceita
`--rtt/--loss`, mas os experimentos só usam o emulador no cliente.

**Detalhe de implementação no Windows:** `Condition.wait()` tem resolução de ~15 ms no
Windows, o que estragaria o cenário de 25 ms. Por isso a `DelayLine` usa `time.sleep`,
que tem resolução de ~1 ms. Os RTTs medidos ficaram a ~1 ms do configurado.

**Alternativas** (citar no relatório): `tc netem` no Linux
(`tc qdisc add dev eth0 root netem delay 50ms loss 5%`) ou o *clumsy* no Windows.
Escolhemos emular na aplicação por funcionar igual em qualquer sistema e deixar os
contadores de perda exatos.

---

## 16. Avaliação de desempenho

### 16.1 Métricas e como cada uma é medida

| Métrica | Como medimos | Onde |
|---|---|---|
| **RTT (PING)** | mediana de 5 PING/PONG antes da conexão | `Client.measure_rtt` |
| **RTT (dados)** | média dos tempos envio-do-DATA → chegada-do-ACK, sem pacotes retransmitidos (Karn) | `Stats.add_rtt` (no remetente) |
| **Throughput** | tamanho do arquivo / tempo entre a resposta do GET e o último byte | `Client.get` |
| **Retransmissões** | contador incrementado a cada reenvio (separado em timeout e rápida) | `Connection._retransmit` |
| **Taxa de perda observada** | retransmissões / pacotes de dados originais (visão do protocolo) | `Client._metrics` |
| **Taxa de perda emulada** | pacotes descartados pelo emulador / pacotes que passaram por ele (perda real aplicada) | `NetEmSocket.counters` |

As duas taxas de perda devem ficar parecidas. A observada é um pouco maior porque
retransmissões também podem se perder (e serem retransmitidas de novo).

### 16.2 Cenários (enunciado)

| Cenário | RTT | Perda | Representa |
|---|---|---|---|
| 1 | 25 ms | 0 % | servidor ou CDN próximos |
| 2 | 100 ms | 0 % | Brasil ↔ EUA, nuvem internacional |
| 3 | 100 ms | 5 % | Brasil ↔ EUA + Wi-Fi congestionado |
| 4 | 400 ms | 5 % | satélite GEO, enlaces muito congestionados |

### 16.3 Como rodar

```powershell
cd src
python experiments.py --janelas
```

O script cria `server_files/teste_80MB.bin` (dados aleatórios), sobe um servidor local
na porta 5100, roda o cliente com `--rtt/--loss` de cada cenário, coleta os JSONs e gera:

- `results/resultados.csv` e `resultados.json` (todos os números + hashes);
- `results/grafico_throughput.png`, `grafico_tempo.png`, `grafico_retransmissoes.png`,
  `grafico_rtt.png`, `grafico_perda.png`;
- `results/grafico_janela.png` (efeito do tamanho da janela, com `--janelas`);
- `results/runs/*.log` (saída completa de cada execução: serve de evidência).

Use `--reps 3` para repetir cada cenário e usar a média (recomendado para o relatório).

### 16.4 Resultados obtidos

Execução de 03/12/2026, Windows 11, Python 3.14, tudo na mesma máquina (loopback),
janela de 512 pacotes, arquivo de 80 MB (60.160 pacotes), 1 repetição por cenário.
**Os 4 downloads terminaram com hash idêntico** (original = recebido =
`112c85c22e540f967c0b06a3b737d18bb9f66c13c778a21348fa7dc45a2216d1`).

| Cenário | RTT conf. | Perda conf. | RTT PING | RTT dados | Throughput | Tempo | Retransmissões (timeout / rápidas) | Perda emulada | Retx / pacotes |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 25 ms | 0 % | 26,2 ms | 26,5 ms | **26,46 MB/s** (211,7 Mbit/s) | 3,2 s | 0 | 0 % | 0 % |
| 2 | 100 ms | 0 % | 100,8 ms | 101,1 ms | **7,07 MB/s** (56,5 Mbit/s) | 11,9 s | 0 | 0 % | 0 % |
| 3 | 100 ms | 5 % | 100,9 ms | 103,7 ms | **1,39 MB/s** (11,1 Mbit/s) | 60,2 s | 3.214 (204 / 3.010) | 5,06 % | 5,34 % |
| 4 | 400 ms | 5 % | 400,7 ms | 403,9 ms | **0,53 MB/s** (4,3 Mbit/s) | 157,1 s | 3.313 (214 / 3.099) | 5,21 % | 5,51 % |

Gráficos: `results/grafico_throughput.png`, `grafico_tempo.png`,
`grafico_retransmissoes.png`, `grafico_rtt.png`, `grafico_perda.png`.

**Como interpretar (o que dizer na apresentação):**

1. **Cenário 1 → 2 (só o RTT aumenta 4×):** o throughput caiu de 26,5 para 7,1 MB/s,
   quase exatamente 4× menos. É a fórmula `janela × 1400 / RTT`:
   512 × 1400 / 0,1 s = 7,2 MB/s (medimos 7,07). No cenário 1 o limite teórico seria
   28,7 MB/s e medimos 26,5: ali já começa a pesar o limite de processamento do Python.
   **Conclusão: sem perda, com janela fixa, o desempenho é inversamente proporcional ao RTT.**
2. **Cenário 2 → 3 (mesmo RTT, entra 5 % de perda):** o throughput caiu ~5× (7,07 →
   1,39 MB/s). Não é "só 5 % a menos" porque cada perda **trava a base da janela**:
   o pacote perdido precisa ser detectado (~1 RTT, quando chegam ACKs de pacotes
   posteriores) e retransmitido (+1 RTT). Enquanto isso, a janela de 512 enche e o
   remetente para de enviar. Com 5 % de perda há ~25 perdas por janela, então isso
   acontece o tempo todo.
3. **Cenário 4 (400 ms + 5 %):** o pior caso, 0,53 MB/s (80 MB em 2,6 minutos). Junta
   os dois efeitos: o limite sem perda já seria 1,8 MB/s (512 × 1400 / 0,4) e a perda
   reduz isso mais ~3,4×.
4. **Perda:** a perda aplicada pelo emulador (~5,1 %) e a taxa de retransmissão
   (~5,3–5,5 %) quase coincidem. A diferença é a perda das próprias retransmissões
   (5 % das ~3.000 ≈ 150–200, que batem com os ~200 timeouts). Ou seja, **o protocolo
   praticamente não faz retransmissões desnecessárias**.
5. **Detecção de perdas:** ~94 % das perdas foram recuperadas pela retransmissão rápida e
   ~6 % por timeout. Sem a retransmissão rápida, cada perda custaria um RTO inteiro.
6. **RTT:** o RTT medido por PING ficou a ~1 ms do configurado (precisão do emulador). O
   RTT medido nos dados é um pouco maior (até +4 ms) por causa do tempo de fila e de
   processamento dentro do próprio programa. Num teste sem emulação nenhuma, o PING deu
   0,1 ms, mas o RTT dos dados deu 18,5 ms: com a janela cheia, cada pacote espera atrás
   de centenas de outros nas filas (*bufferbloat*).

### 16.5 Efeito do tamanho da janela (`--janelas`)

RTT 100 ms, sem perda, arquivo de 2 MB (`results/grafico_janela.png`):

| Janela | Medido | Teórico (W × 1400 B / 0,1 s) | Tempo |
|---|---|---|---|
| 1 (Stop-and-Wait) | 0,014 MB/s | 0,014 MB/s | 151,8 s |
| 4 | 0,055 MB/s | 0,056 MB/s | 38,0 s |
| 16 | 0,22 MB/s | 0,22 MB/s | 9,5 s |
| 64 | 0,90 MB/s | 0,90 MB/s | 2,3 s |
| 256 | 4,03 MB/s | 3,58 MB/s | 0,5 s |
| 1024 | 17,2 MB/s | 14,3 MB/s | 0,1 s |

- O throughput cresce **linearmente** com a janela, exatamente como a teoria prevê. Com
  Stop-and-Wait, 2 MB levaram 2,5 minutos; com janela de 64, 2,3 s. Para 80 MB,
  Stop-and-Wait levaria ~100 minutos no cenário 2. **Isso justifica a janela deslizante.**
- Nas janelas 256 e 1024 o medido passa um pouco do teórico porque o arquivo de 2 MB
  (~1.500 pacotes) cabe em 1–6 janelas: o cronômetro começa quando a resposta do GET chega
  ao cliente, e a primeira janela inteira já vem logo atrás dela. É um efeito do arquivo
  pequeno, não do protocolo (para medições exatas nessas janelas, usar arquivo maior:
  `--sweep-size 20`).

---

## 17. Mini-CDN

### 17.1 Como funciona

1. O cliente recebe uma lista: `--servers A:5000,B:5000`.
2. Para cada servidor envia **5 PINGs** (pacote tipo 7 com o horário de envio no
   payload). O servidor responde **PONG** com o mesmo payload, imediatamente.
3. RTT = chegada do PONG − envio do PING. Usamos a **mediana** das 5 amostras (menos
   sensível a uma amostra ruim que a média). PING sem resposta em 2 s conta como perdido.
4. Escolhe o de **menor RTT mediano** e mostra a tabela e a decisão:

```
Medindo RTT dos servidores (PING/PONG)...
  IP_A:5000        -> RTT mediano     X.X ms (min ..., max ..., 0/5 perdidos)
  IP_B:5000        -> RTT mediano     Y.Y ms (min ..., max ..., 0/5 perdidos)
==> Servidor escolhido: IP_do_menor:5000 (menor RTT: ... ms)
```

(formato da saída; os números reais dependem da rede onde o teste for feito)

Servidor que não responde é ignorado (tolerância a falha: se um servidor da "CDN" cair,
o cliente usa o outro).

### 17.2 Como rodar na apresentação (duas máquinas, exigido)

1. Máquina A e máquina B: `python server.py --port 5000` (liberar UDP 5000 no firewall;
   no Windows, aceitar o aviso do firewall para o Python em "redes privadas").
2. Descobrir os IPs (`ipconfig`).
3. No cliente: `python client.py --servers IP_A:5000,IP_B:5000 get teste_80MB.bin`
   (copiar o arquivo de teste para `server_files` das duas máquinas).
4. Para medir o impacto: baixar o mesmo arquivo de cada servidor separadamente
   (`--servers IP_A:5000` e depois `--servers IP_B:5000`) e comparar throughput e tempo.

Passo a passo completo, com captura do Wireshark: `GUIA_DOIS_DISPOSITIVOS.md`.

### 17.3 Respostas para o relatório

**Qual servidor foi escolhido?** O de menor RTT medido por PING/PONG. A resposta
concreta (qual IP, com quantos ms) sai do teste com as duas máquinas reais: registrar a
tabela que o cliente imprime. **Este teste ainda não foi feito.**

**Qual o impacto no desempenho?** Como o throughput de um protocolo com janela é
limitado por `janela / RTT`, escolher o servidor de menor RTT tende a dar throughput
maior e download mais rápido. Os números de verdade vêm do teste com as duas máquinas
(baixar de cada uma e comparar). Os cenários 1 e 2 da seção 16 já mostram o efeito do
RTT: 25 ms → 26,5 MB/s contra 100 ms → 7,1 MB/s. Além disso:
menos tempo de handshake, recuperação de perdas mais rápida (RTO menor) e menos
pacotes em voo para a mesma vazão.

**Como isso se relaciona com o mapeamento das CDNs?** Uma CDN tem servidores
espalhados pelo mundo e precisa **mapear** cada usuário para um servidor "bom"
(perto, pouco carregado). Ela faz isso principalmente por:

- **DNS:** o servidor DNS da CDN responde com o IP de um servidor escolhido conforme a
  localização do usuário (ou do seu resolvedor DNS) e medições de rede;
- **Anycast:** vários servidores anunciam o mesmo IP e o roteamento BGP leva o usuário
  ao "mais próximo" em termos de rede;
- **Medições ativas:** a CDN mede latência/perda entre suas regiões e as redes dos
  usuários (algo parecido com nosso PING) e combina com a carga dos servidores.

Nosso mecanismo é a versão mais simples disso: **o próprio cliente mede** e escolhe
(seleção do lado do cliente). Diferenças: a CDN decide de forma centralizada, considera
carga e custo, e o usuário nem percebe; nós só olhamos o RTT. A ideia central é a
mesma: **diminuir a distância (RTT) entre o usuário e o conteúdo melhora o desempenho**.

---

## 18. Testes e capturas no Wireshark

O enunciado pede: capturas do Wireshark, evidências de ACKs e retransmissões, e
evidências da seleção do servidor. **Feito em 14/12/2026**, com Wireshark 4.6.10 + Npcap
1.90, na interface de loopback desta máquina: as capturas `.pcapng`, as imagens e a
explicação de cada uma estão em `capturas/` (`capturas/LEIAME_CAPTURAS.md`). Cliente e
servidor rodaram na mesma máquina, o que basta para ACKs e retransmissões. Resumo:

| Evidência | Arquivo | O que mostra |
|---|---|---|
| Conexão completa | `01_conexao_completa.pcapng` / `print_01_...png` | PING/PONG, SYN/SYN_ACK, AUTH, LIST, FIN/FIN_ACK |
| ACKs | `02_download_acks.pcapng` / `print_02_acks.png` | 1.511 DATA e 1.511 ACK; ACK com histórico (2, 3, 4) |
| Retransmissões | `03_retransmissoes.pcapng` / `print_03_...png`, `print_03b_...png` | 82 `[RETRANSMISSAO]` com 5% de perda; o seq=45 enviado 2× |
| Seleção do servidor | **ainda não feita** | exige os dois servidores em máquinas diferentes: `GUIA_DOIS_DISPOSITIVOS.md` |

O nome do protocolo no Wireshark é **RUDP-TP** e o filtro é **`rudptp`**, porque o
Wireshark já tem um protocolo interno chamado `rudp`.

### 18.1 Preparação

1. Instalar o Wireshark (instalador `.exe`, que traz o Npcap) marcando a opção de
   **loopback** do Npcap (para capturar testes em `127.0.0.1`). O `.msi`/winget não traz o
   Npcap: nesse caso, instalar de <https://npcap.com/>.
2. Copiar `wireshark/rudp.lua` para `%APPDATA%\Wireshark\plugins\` (criar a pasta se
   não existir) e reabrir o Wireshark. Em *Ajuda → Sobre → Plugins* deve aparecer o
   `rudp.lua`.
3. Interface: *Adapter for loopback traffic capture* (local) ou a placa de rede (duas
   máquinas).
4. Opcional: perfil `TP_Redes` com colunas de porta de origem/destino
   (`wireshark/perfil_TP_Redes_preferences`, ver Parte 10.2 do guia).

Com o dissector, a coluna *Info* mostra `DATA seq=123 len=1400`,
`ACK seq=123 ack=124 win=4096`, `[RETRANSMISSAO] DATA seq=87 ...`, e o painel de
detalhes mostra cada campo do cabeçalho.

### 18.2 Capturas sugeridas (uma por evidência)

Use um arquivo pequeno nas capturas para não gerar milhões de pacotes: crie um
arquivo de 1 a 5 MB em `server_files`.

| Evidência | Como gerar | Filtro | O que mostrar no print |
|---|---|---|---|
| Handshake, AUTH e encerramento | `python client.py list` | `rudptp` | SYN → SYN_ACK → DATA/ACK → FIN → FIN_ACK |
| ACKs | `python client.py get arquivo_pequeno` | `rudptp.type == 4` | ACKs com seq, ack cumulativo e janela |
| Retransmissões | `python client.py --loss 0.05 get arquivo_pequeno` | `rudptp.retx == 1` | pacotes `[RETRANSMISSAO]` e o mesmo seq aparecendo 2 vezes (filtro `rudptp.seq == N`) |
| Seleção do servidor | `python client.py --servers A:5000,B:5000 list` | `rudptp.type == 7 \|\| rudptp.type == 8` | PINGs para os dois servidores, tempos dos PONGs (coluna *Time* / *delta*) e o SYN indo só para o escolhido |
| Pacote corrompido | `python client.py --corrupt 0.05 get arquivo_pequeno` | `rudptp` | o Wireshark mostra o pacote, mas nosso receptor descarta (comparar com o log `--verbose`) |

Dica: rode o cliente e o servidor com `--verbose` ao mesmo tempo, para mostrar o log
"RETRANSMISSAO seq=... (retransmissao rapida, tentativa 1)" lado a lado com a captura.

**Detalhe importante para explicar:** como o emulador está **dentro** do cliente, um
pacote que o cliente "perde" ao enviar nunca chega à rede (não aparece na captura); um
pacote que chega e é "perdido" na recepção **aparece** na captura, mas o protocolo não
o vê. Por isso na captura dá para ver o servidor retransmitindo um seq que aparentemente
já tinha chegado. Com `tc netem` (Linux) ou *clumsy* (Windows) a perda aconteceria
"na rede".

---

## 19. Roteiro sugerido para a apresentação

Simples, curto e que todos consigam conduzir:

1. **Objetivo** (1 min): transferência confiável sobre UDP, ideia do QUIC.
2. **Arquitetura** (2 min): figura da seção 4. A aplicação vê um fluxo de bytes; o RUDP
   faz o trabalho.
3. **Cabeçalho** (2 min): figura da seção 6, campo a campo.
4. **Mecanismos** (4 min): janela deslizante + ACK seletivo/cumulativo, detecção de
   perda (timeout e 3 posteriores), RTO adaptativo, CRC-32 e SHA-256.
5. **Demo ao vivo** (4 min):
   - servidor na máquina A e na B; cliente com `--servers A,B` → mostrar a escolha;
   - `list`, `get` de um arquivo (hashes iguais), `put`;
   - senha errada; `--loss 0.05 --verbose` mostrando retransmissões;
   - Wireshark aberto com o filtro `rudptp`.
6. **Resultados** (3 min): gráficos dos 4 cenários + janela, e a tabela da mini-CDN (duas máquinas); explicar por que
   RTT e perda derrubam o throughput.
7. **Limitações e melhorias** (1 min).

Sugestão de divisão para 3 pessoas: (1) arquitetura + cabeçalho + aplicação;
(2) mecanismos de confiabilidade; (3) experimentos + mini-CDN + Wireshark. **Mas todos
devem conseguir explicar tudo** (ler a seção 20).

---

## 20. Perguntas prováveis e respostas

**Por que UDP e não TCP?** É o objetivo do trabalho: implementar a confiabilidade nós
mesmos, como o QUIC faz. Vantagem real: o protocolo roda no espaço do usuário e pode
ser alterado sem mudar o sistema operacional.

**O que acontece se um pacote se perder?** O receptor não confirma aquele seq. Quando o
remetente recebe ACKs de 3 pacotes posteriores, retransmite na hora (retransmissão
rápida); se nem isso acontecer, o timeout (RTO) dispara. O receptor guarda os pacotes
posteriores e entrega tudo em ordem quando o perdido chega.

**E se o ACK se perder?** O próximo ACK repete os 3 últimos seqs recebidos e traz o ACK
cumulativo, então em geral o remetente fica sabendo assim mesmo. Se não, retransmite;
o receptor vê que é duplicado, descarta e reconfirma.

**E se o pacote chegar duplicado?** `seq < expected` ou já guardado → descartado e
reconfirmado. Contamos em `duplicates`.

**E se chegar corrompido?** O CRC-32 não confere → descartado sem ACK → retransmitido.
No final, o SHA-256 do arquivo confirma que está tudo certo.

**Como vocês garantem a ordem?** Número de sequência + buffer `out_of_order`; só
entregamos à aplicação o próximo seq esperado (`expected`).

**Qual é o tamanho da janela? Por que 512?** 512 pacotes ≈ 700 KB em voo. Dá para encher
um RTT de 25 ms a ~28 MB/s, perto do limite de CPU do Python. Pode ser mudada com
`--window`. O gráfico de janela mostra o efeito: throughput cresce proporcional à janela
até bater no limite do processamento.

**Qual a diferença entre a janela do remetente e a janela anunciada?** A do remetente
(`--window`) é quanto ele se permite ter em voo. A anunciada (campo `janela`) é quanto
espaço o receptor tem no buffer (controle de fluxo). Vale a menor das duas.

**Como é calculado o timeout?** RFC 6298: média suavizada do RTT (SRTT) mais 4 vezes a
variação (RTTVAR), com piso de 200 ms e margem mínima de 50 ms; dobra a cada
retransmissão do mesmo pacote; não mede RTT de pacote retransmitido (Karn).

**O que é Selective Repeat? E Go-Back-N?** Ver tabela da seção 9.8. Resumo: no GBN o
receptor descarta fora de ordem e o remetente reenvia a janela toda; no SR o receptor
guarda e só o perdido é reenviado.

**Vocês fazem controle de congestionamento?** Não; fazemos controle de **fluxo**. A
janela é fixa. Em uma rede real compartilhada isso pode piorar o congestionamento.
Melhoria: AIMD/slow start como o TCP Reno/CUBIC ou o BBR (ver seção 21).

**Por que a taxa de perda observada é um pouco maior que 5 %?** Porque retransmissões
também se perdem (5 % delas) e precisam ser enviadas de novo. Também há perda de ACKs,
que o ACK redundante compensa quase totalmente.

**Por que o throughput cai tanto no cenário 4?** Com janela fixa, throughput ≤
janela × 1400 / RTT = 1,8 MB/s com 400 ms. Com perda, a base da janela fica presa no
pacote perdido por ~1–2 RTTs até a retransmissão ser confirmada; nesse tempo a janela
enche e o remetente para. Como 5 % de 512 ≈ 25 perdas por janela, isso acontece o tempo
todo.

**Por que o RTT medido nos dados (sem emulação) é maior que o do PING?** Porque com a
janela cheia há centenas de pacotes na fila (buffers do sistema e do Python) à frente
de cada um: o RTT medido inclui **atraso de fila**. É o fenômeno do *bufferbloat*.

**Como o servidor atende vários clientes?** Um socket, despacho por (IP, porta) para uma
fila por sessão, uma thread por sessão.

**Como a senha é verificada? É segura?** O servidor compara a senha recebida no `AUTH`
com a configurada. Não é segura contra quem captura o tráfego (vai em texto, visível
no Wireshark). Melhoria: desafio-resposta com hash ou criptografia (como o TLS 1.3
integrado no QUIC).

**Onde está o hash original e o recebido?** Impressos pelo cliente em todo GET/PUT e
salvos no CSV/JSON dos experimentos.

**Como vocês emularam RTT e perda?** Dentro da aplicação (`netem.py`), atrasando
cada pacote RTT/2 na ida e RTT/2 na volta e descartando com a probabilidade dada,
conforme permitido pelo enunciado.

**Por que o pacote tem no máximo 1400 bytes de dados?** Para o datagrama IP (1446
bytes) caber no MTU de 1500 da Ethernet e não ser fragmentado.

**O que acontece se o servidor cair no meio?** O cliente retransmite com backoff; se
ficar 20 s sem receber nada, ou após 12 tentativas do mesmo pacote, desiste com
mensagem de erro e apaga o arquivo parcial.

**Qual a relação com o QUIC?** Ambos rodam sobre UDP, no espaço do usuário, com números
de pacote, ACKs com informação de vários pacotes (o QUIC usa *ACK ranges*; nós usamos
seletivo + cumulativo + histórico), detecção de perda por limiar de 3 pacotes e por
tempo, e RTO a partir do RTT medido. O QUIC tem a mais: criptografia TLS 1.3
obrigatória, múltiplos fluxos (*streams*), 0-RTT, migração de conexão por *connection
ID* e controle de congestionamento.

---

## 21. Limitações e melhorias possíveis

| Limitação | Consequência | Melhoria |
|---|---|---|
| Sem controle de congestionamento (janela fixa) | numa rede real pode causar perdas por rajada e ser injusto com outros fluxos | slow start + AIMD (TCP Reno/CUBIC) ou BBR |
| Janela fixa limita o throughput em RTT alto | cenário 4 limitado a ~1,8 MB/s mesmo sem perda | janela dinâmica / maior; *window scaling* |
| Perda recupera em ~1–2 RTT e trava a base | queda grande de throughput com perda + RTT alto | janela maior que o produto banda-atraso, FEC (correção antecipada de erros) |
| Senha em texto puro | visível no Wireshark | desafio-resposta, criptografia (TLS/DTLS, bônus QUIC) |
| Python + GIL | teto de ~25–30 MB/s no loopback | C/Go/Rust, ou menos threads |
| Conexão identificada por (IP, porta) | se o IP do cliente mudar, a conexão quebra | *connection ID* como o QUIC (migração de conexão, bônus) |
| Um fluxo por conexão | um download grande bloqueia comandos | multiplexação de *streams* (bônus) |
| Mini-CDN só olha RTT | não considera carga do servidor | combinar RTT, perda e carga; re-medir periodicamente |
| Emulador dentro da aplicação | perdas não aparecem "na rede" para o Wireshark | `tc netem` (Linux) ou *clumsy* (Windows) |

**Bônus não implementados** (opcionais, até 10 pontos): funcionalidades do QUIC
(multiplexação, 0-RTT, criptografia, migração) e implantação em nuvem (AWS, Azure, GCP,
Oracle). O dashboard web foi implementado (seção 23).

---

## 22. Glossário

- **ACK:** confirmação de recebimento.
- **ACK cumulativo:** "recebi tudo até X−1".
- **ACK seletivo:** "recebi exatamente o pacote X".
- **Backoff exponencial:** dobrar o timeout a cada nova tentativa.
- **BDP (produto banda × atraso):** quantos bytes "cabem no cano"; a janela precisa ser
  ≥ BDP para usar toda a banda.
- **Checksum / CRC-32:** código calculado sobre os bytes para detectar alterações.
- **CDN:** rede de distribuição de conteúdo, com servidores perto dos usuários.
- **Controle de fluxo:** não enviar mais do que o receptor consegue guardar.
- **Controle de congestionamento:** não enviar mais do que a rede aguenta.
- **Go-Back-N:** janela deslizante em que uma perda faz reenviar toda a janela.
- **Handshake:** troca inicial para abrir a conexão.
- **Karn (algoritmo de):** não medir RTT de pacotes retransmitidos.
- **MTU:** maior pacote que o enlace transmite sem fragmentar (1500 B na Ethernet).
- **QUIC:** protocolo de transporte moderno sobre UDP, base do HTTP/3.
- **RTO:** tempo de espera antes de retransmitir.
- **RTT:** tempo de ida e volta.
- **Selective Repeat:** janela deslizante em que só os perdidos são reenviados.
- **SHA-256:** função de hash criptográfica (256 bits) usada para conferir o arquivo.
- **SRTT / RTTVAR:** média suavizada e variação do RTT.
- **Stop-and-Wait:** envia 1 pacote e espera o ACK antes do próximo.
- **Throughput:** dados úteis por segundo.

---

## 23. Bônus: dashboard web

O enunciado (seção 8) pede uma "Interface Web apresentando RTT, throughput, perdas,
retransmissões e janela atual". Implementado em `src/dashboard.py` e `src/dashboard.html`,
usando só a biblioteca padrão do Python (`http.server`).

### 23.1 Arquitetura

```
 Connection (stats, info())          thread amostradora            servidor HTTP
 contadores reais do protocolo  -->  a cada 0,5 s guarda um   -->   GET /            -> dashboard.html
                                     ponto por conexão             GET /api/state  -> JSON
                                     (até 360 pontos = 3 min)              |
                                                                           v
                                                       navegador: fetch a cada 0,5 s e
                                                       desenho dos gráficos em <canvas>
```

- **Fontes de dados.** O servidor registra uma fonte que lista as sessões ativas
  (`Server.sessions`); o cliente registra a sua única conexão. Cada fonte devolve o
  objeto `Connection`, a atividade (ex.: `GET teste_80MB.bin`) e, opcionalmente, os
  contadores do emulador de rede (`NetEmSocket.counters`).
- **Amostragem.** Para cada conexão, a cada 0,5 s, lê `conn.stats.snapshot()` e
  `conn.info()`. O throughput é a variação de `bytes_sent + bytes_received` dividida pelo
  tempo; a taxa de retransmissão por segundo e os pacotes novos por segundo saem da
  variação dos contadores.
- **Sem bloqueio.** A leitura não toma o lock da conexão (são contadores inteiros e a
  thread da conexão não é atrasada). Qualquer erro na amostragem é ignorado: o dashboard
  nunca derruba o servidor ou o cliente.
- **Conexões encerradas** ficam na lista (até 12), com o histórico, marcadas como
  "encerrada".
- **Sem internet.** A página não carrega bibliotecas externas: os gráficos são
  desenhados com a API `<canvas>` em JavaScript puro.
- **Segurança.** O servidor HTTP só aceita conexões do próprio computador
  (`127.0.0.1`), a menos que se passe `--dashboard-host 0.0.0.0`. A página é só leitura:
  não há nenhum comando que altere o programa.

### 23.2 Métricas exibidas e como são calculadas

| Métrica | Origem | Observação |
|---|---|---|
| RTT suavizado (SRTT) e RTO | `Connection.srtt` e `Connection.rto` (seção 9.6) | só quem **envia** dados mede RTT; a ponta que apenas recebe mostra "sem amostras" |
| Throughput | Δ(`bytes_sent` + `bytes_received`) ÷ Δt | por intervalo de 0,5 s; mostra a oscilação causada por perdas |
| Perdas | `retransmissions` ÷ `data_sent`, acumulada | **estimativa**, a mesma fórmula do cliente nos experimentos (seção 16): inclui retransmissões desnecessárias e não vê perdas de ACK |
| Retransmissões | `retransmissions`, `timeouts`, `fast_retransmits` | total e a taxa por segundo |
| Janela atual | janela configurada, janela efetiva = `min(janela, peer_limit - base)`, pacotes em voo = `next_seq - base`, janela anunciada por esta ponta = `_rwnd()` | a janela é fixa (sem controle de congestionamento); o que varia é o número de pacotes em voo |
| Contadores de recepção | `duplicates`, `out_of_order`, `corrupted` | úteis no lado que recebe, onde o CRC descarta pacotes |
| Perda emulada | `NetEmSocket.counters` | entrada e saída, quando o emulador está ligado naquele processo |

### 23.3 Como rodar

```powershell
python server.py --dashboard            # http://localhost:8080
python client.py --dashboard get ...    # http://localhost:8081 (fica no ar até Ctrl+C)
```

Opções: `--dashboard PORTA` e `--dashboard-host ENDERECO`. O emulador de rede fica no
**cliente** nos experimentos; por isso, ao testar com `--rtt/--loss` no cliente, o
painel do servidor mostra RTT e retransmissões reais, e o do cliente mostra a perda
emulada aplicada.

### 23.4 Limitações

- A janela não é adaptativa: o gráfico de janela mostra um limite constante.
- O dashboard acompanha apenas conexões do processo onde foi ligado (o do servidor não
  vê o cliente, e vice-versa).
- O histórico é mantido só na memória: ao reiniciar o programa, ele recomeça.
- As amostras vêm de contadores lidos sem lock; uma amostra pode, no máximo, ser
  ligeiramente defasada (menos de um pacote) em relação a outra.

