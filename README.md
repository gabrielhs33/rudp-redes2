# RUDP: transferência confiável de arquivos sobre UDP

Trabalho Prático de **CSI510 – Redes de Computadores II (UFOP)**.

Sistema cliente-servidor de arquivos sobre **UDP**. A confiabilidade fica num protocolo
de transporte próprio (**RUDP**), feito em Python e inspirado no QUIC: cabeçalho próprio,
janela deslizante (*Selective Repeat*), ACKs, retransmissão por timeout e por
"retransmissão rápida", CRC-32 em cada pacote e SHA-256 no arquivo inteiro.

Este README explica, **passo a passo e sem pular nada**, como instalar, rodar e refazer
**todos os testes que o enunciado pede**. Ele mostra também o que já está pronto e o que
ainda falta.

| Arquivo | Para quê |
|---|---|
| `README.md` (este) | instalar, executar e refazer cada teste pedido |
| [`GUIA_DOIS_DISPOSITIVOS.md`](GUIA_DOIS_DISPOSITIVOS.md) | **mini-CDN com dois computadores reais** (seção 6 do enunciado), com Wireshark |
| [`DOCUMENTO_EXPLICATIVO.md`](DOCUMENTO_EXPLICATIVO.md) | explicação técnica de todo o código e do protocolo (para estudar e para o relatório) |
| [`GUIA_COMPLETO_PASSO_A_PASSO.md`](GUIA_COMPLETO_PASSO_A_PASSO.md) | guia para iniciantes: conceitos, apresentação, perguntas prováveis |
| [`capturas/LEIAME_CAPTURAS.md`](capturas/LEIAME_CAPTURAS.md) | as capturas do Wireshark já feitas e o que cada uma mostra |

---

## Sumário

1. [Situação atual: o que está pronto e o que falta](#1-situação-atual-o-que-está-pronto-e-o-que-falta)
2. [Instalação](#2-instalação)
3. [Estrutura do projeto](#3-estrutura-do-projeto)
4. [Preparar os arquivos de teste](#4-preparar-os-arquivos-de-teste)
5. [Primeira execução (um computador)](#5-primeira-execução-um-computador)
6. [Roteiro de testes do enunciado, item por item](#6-roteiro-de-testes-do-enunciado-item-por-item)
7. [Referência de comandos e opções](#7-referência-de-comandos-e-opções)
8. [O cabeçalho do protocolo](#8-o-cabeçalho-do-protocolo)
9. [Decisões que o enunciado deixou livres](#9-decisões-que-o-enunciado-deixou-livres)
10. [Problemas comuns](#10-problemas-comuns)
11. [Como colaborar neste repositório (Git)](#11-como-colaborar-neste-repositório-git)

---

## 1. Situação atual: o que está pronto e o que falta

Cada linha é um item do enunciado (o número entre parênteses é a seção do PDF).

| Item pedido | Situação | Onde testar |
|---|---|---|
| (3) Servidor lista arquivos | ✅ feito e testado | [6.1](#61-servidor-lista-download-e-senha-seção-3) |
| (3) Servidor permite download | ✅ feito e testado | 6.1 |
| (3) Servidor exige senha | ✅ feito e testado | 6.1 |
| (3) Cliente conecta, lista, baixa e **envia** (upload) | ✅ feito e testado | 6.1 |
| (3) Tratar exceções, detectar falhas e dados corrompidos, mensagens de erro | ✅ feito e testado | 6.2 |
| (4) Entrega confiável, em ordem, retransmissão, detecção de perda, timeout | ✅ feito e testado | 6.3 |
| (4) Cabeçalho próprio documentado | ✅ | [seção 8](#8-o-cabeçalho-do-protocolo) deste README |
| (4) Janela deslizante (não Stop-and-Wait) | ✅ Selective Repeat, janela padrão de 512 pacotes | 6.3 |
| (4) Hash SHA-256 original × recebido | ✅ impresso em todo download e upload | 6.4 |
| (5) 4 cenários (RTT/perda), arquivo ≥ 80 MB; RTT, throughput, perda, retransmissões | ✅ medido numa máquina (15/12/2026, média de 3 repetições) | 6.5 |
| (5) Resultados em gráficos | ✅ `results/*.png` | 6.5 |
| (6) Mini-CDN: cliente mede RTT e escolhe o servidor de menor atraso | ✅ código pronto | 6.6 |
| (6) **Dois servidores em máquinas diferentes** | ✅ testado em 15/12/2026 (PC Windows + notebook Linux) | [`RESULTADOS_2_MAQUINAS.md`](RESULTADOS_2_MAQUINAS.md) |
| (6) Relatório responde: qual servidor, qual impacto, relação com CDN | ✅ dados medidos; a relação com CDN está no `DOCUMENTO_EXPLICATIVO.md` (seção 17) | `RESULTADOS_2_MAQUINAS.md` |
| (7) Capturas do Wireshark, evidência de ACKs e retransmissões | ✅ feitas (loopback, uma máquina) | 6.7 |
| (7) Evidência da seleção do servidor no Wireshark | ✅ capturada entre as duas máquinas | relatório |
| (8) Bônus: dashboard web (RTT, throughput, perdas, retransmissões, janela atual) | ✅ feito | [6.8](#68-bônus-dashboard-web-seção-8) |
| (8) Bônus: funcionalidades do QUIC e implantação em nuvem | ❌ **não implementados** (opcionais) | — |
| (9) Código-fonte completo | ✅ pasta `src/` | — |
| (9) README com compilação, configuração e execução | ✅ este arquivo | — |
| (9) Relatório final no modelo SBC | ❌ **não feito** | — |

O relatório no modelo SBC é entregue à parte (Moodle) e não fica neste repositório.

---

## 2. Instalação

Funciona em **Windows, Linux e macOS**. Foi desenvolvido e testado no **Windows 11**
com **Python 3.14**. Os comandos deste README são para o **PowerShell** do Windows; no
Linux/macOS troque `python` por `python3` e as barras `\` por `/`.

### 2.1 Python (obrigatório)

1. Baixe em <https://www.python.org/downloads/> (versão **3.8 ou mais nova**).
2. Na primeira tela do instalador, **marque "Add python.exe to PATH"**.
3. Confira, num PowerShell novo:

   ```powershell
   python --version
   ```

   Deve aparecer algo como `Python 3.14.0`.

O cliente e o servidor usam **apenas a biblioteca padrão** do Python: não há nada para
instalar além do Python. **Não existe etapa de compilação** (Python é interpretado).

### 2.2 matplotlib (só para os gráficos)

```powershell
python -m pip install matplotlib
```

### 2.3 Baixar o projeto

**Opção A, com Git** (recomendado, para poder enviar alterações):

```powershell
git clone https://github.com/gabrielhs33/rudp-redes2.git
```

```powershell
cd rudp-redes2
```

**Opção B, sem Git:** na página do repositório no GitHub, botão verde **Code →
Download ZIP**, e extraia o ZIP numa pasta.

### 2.4 Wireshark (para a seção 7 do enunciado)

1. Baixe em <https://www.wireshark.org/download.html> o **Windows x64 Installer** (o
   `.exe`, que já traz o **Npcap**).
2. Durante a instalação, aceite instalar o Npcap e marque **"Support loopback traffic"**
   (necessário para capturar quando cliente e servidor estão no mesmo computador).
   - Se instalou pelo `.msi` ou pelo `winget`, o Npcap **não** vem junto: instale-o
     separado, de <https://npcap.com/>.
3. Instale o nosso **plugin**, para o Wireshark entender o cabeçalho RUDP:
   - aperte **Windows + R**, digite `%APPDATA%\Wireshark` e Enter;
   - crie ali uma pasta `plugins` (se não existir);
   - copie para dentro dela o arquivo `wireshark\rudp.lua` deste projeto;
   - abra (ou reabra) o Wireshark. Em **Ajuda → Sobre o Wireshark → Plugins** deve
     aparecer `rudp.lua`.
   - O protocolo aparece como **RUDP-TP** e o **filtro é `rudptp`**. Não é `rudp`: o
     Wireshark já tem um protocolo interno com esse nome.
4. (Opcional, recomendado) Perfil com colunas de porta de origem/destino. Quando cliente
   e servidor estão no mesmo PC, os dois têm o IP 127.0.0.1 e só a porta mostra quem é
   quem:
   - crie a pasta `%APPDATA%\Wireshark\profiles\TP_Redes`;
   - copie para dentro dela `wireshark\perfil_TP_Redes_preferences`, **renomeado para
     `preferences`** (sem extensão);
   - no Wireshark, clique no canto inferior direito, em **Perfil**, e escolha `TP_Redes`.

Versões usadas nas capturas já feitas: Wireshark 4.6.10 e Npcap 1.90.

---

## 3. Estrutura do projeto

```
src/protocol.py      cabeçalho RUDP (18 bytes), tipos de mensagem, CRC-32
src/connection.py    transporte confiável: janela deslizante, ACKs, timeout, retransmissão
src/netem.py         emulador de atraso/perda/corrupção (dentro da aplicação)
src/common.py        mensagens da aplicação (JSON), SHA-256, utilidades
src/server.py        servidor de arquivos
src/client.py        cliente (comandos diretos ou modo interativo) + escolha do servidor
src/experiments.py   roda os 4 cenários do enunciado e gera tabelas e gráficos
src/dashboard.py     dashboard web (bônus): amostragem e servidor HTTP
src/dashboard.html   a página do dashboard (HTML, CSS e JavaScript, sem bibliotecas)
server_files/        arquivos que o servidor oferece (e onde ficam os uploads)
downloads/           onde o cliente salva os downloads (criada sozinha)
results/             resultados medidos: resultados.csv/.json, gráficos, logs de cada execução
capturas/            capturas do Wireshark (.pcapng), imagens e explicação
wireshark/rudp.lua   plugin do Wireshark (protocolo RUDP-TP)
wireshark/perfil_TP_Redes_preferences   perfil do Wireshark com colunas de porta
```

**Todos os comandos `python ...` deste README são executados dentro da pasta `src`.**
Por exemplo, se o projeto está em `C:\rudp-redes2`:

```powershell
cd C:\rudp-redes2\src
```

---

## 4. Preparar os arquivos de teste

O repositório traz só o arquivo pequeno `server_files\exemplo.txt`. Os arquivos grandes
**não estão no GitHub**, porque o GitHub não aceita arquivos acima de 100 MB e eles
deixariam o repositório pesado. Cada um cria os seus, dentro da pasta `src`:

Arquivo de **2 MB** (para testes rápidos e para o Wireshark):

```powershell
python -c "import os; open(r'..\server_files\teste_2MB.bin','wb').write(os.urandom(2*1024*1024))"
```

Arquivo de **80 MB** (o enunciado exige **pelo menos 80 MB** nos experimentos):

```powershell
python -c "import os; f=open(r'..\server_files\teste_80MB.bin','wb'); [f.write(os.urandom(1048576)) for _ in range(80)]; f.close()"
```

O conteúdo é aleatório, então **o hash SHA-256 de cada computador será diferente**.
Isso é normal: cada download é conferido contra o hash calculado pelo servidor de onde
veio. (O `experiments.py` também cria o `teste_80MB.bin` sozinho, se ele não existir.)

---

## 5. Primeira execução (um computador)

Abra **dois** PowerShell, os dois na pasta `src`.

**PowerShell 1: o servidor** (fica rodando; para parar, **Ctrl + C**):

```powershell
python server.py
```

Saída esperada:

```
Servidor RUDP ouvindo em 0.0.0.0:5000
Pasta de arquivos: ...\server_files
```

**PowerShell 2: o cliente**:

```powershell
python client.py list
```

Saída real (de um teste nosso, feito na porta 5055; com os padrões aparece
`127.0.0.1:5000`):

```
Medindo RTT dos servidores (PING/PONG)...
  127.0.0.1:5055   -> RTT mediano     0.1 ms (min 0.0, max 0.2, 0/5 perdidos)
==> Servidor escolhido: 127.0.0.1:5055 (menor RTT: 0.1 ms)

Conectado a 127.0.0.1:5055 (RTT do handshake: 0.7 ms)
Autenticado.

Arquivo                                       Tamanho
-----------------------------------------------------
exemplo.txt                                      50 B
teste_2MB.bin                                  2.0 MB
teste_80MB.bin                                80.0 MB
```

Sem `--servers`, o cliente usa `127.0.0.1:5000` e, sem `--password`, a senha
`redes2`, que é a senha padrão do servidor.

---

## 6. Roteiro de testes do enunciado, item por item

Para cada teste: o comando, o que deve aparecer e o item do enunciado que ele comprova.
Deixe o servidor do passo 5 rodando no PowerShell 1 (salvo quando o teste disser outra
coisa). Os comandos do cliente vão no PowerShell 2.

### 6.1 Servidor: lista, download e senha (seção 3)

| # | Teste | Comando no cliente | Resultado esperado |
|---|---|---|---|
| T1 | Conectar e listar | `python client.py list` | `Autenticado.` e a tabela de arquivos |
| T2 | Download | `python client.py get teste_2MB.bin` | barra de progresso, os dois hashes iguais e `INTEGRIDADE OK - arquivo salvo em ...\downloads\teste_2MB.bin` |
| T3 | Upload | `python client.py put ..\server_files\exemplo.txt` (ou o caminho de qualquer arquivo seu) | hash original = hash `(calculado pelo servidor)` e `INTEGRIDADE OK - upload concluido`; o arquivo aparece no próximo `list` |
| T4 | Senha exigida | `python client.py --password errada list` | `ERRO: autenticacao falhou: senha incorreta`; no servidor: `senha INCORRETA - conexao encerrada` |
| T5 | Modo interativo | `python client.py shell` | aparece o prompt `rudp>`; digite `list`, `get exemplo.txt`, `put <caminho>` e `quit` |

Saída real do T2:

```
Conectado a 127.0.0.1:5055 (RTT do handshake: 0.4 ms)
Autenticado.
Baixando teste_2MB.bin (2.0 MB)...
  [####################] 100.0%   16.40 MB/s  RTT 0 ms
  Hash SHA-256 original: a030838ba0b0aa14fb609293ce217966d06f58796b47b179ac672b8273a473a5
  Hash SHA-256 recebido: a030838ba0b0aa14fb609293ce217966d06f58796b47b179ac672b8273a473a5
  INTEGRIDADE OK - arquivo salvo em D:\redes 2\src\..\downloads\teste_2MB.bin
  ---------------- metricas ----------------
  Tempo de transferencia : 0.13 s
  Throughput             : 16.38 MB/s (131.0 Mbit/s)
  RTT (PING)             : 0.1 ms
  RTT medio (dados/ACK)  : 25.3 ms
  Pacotes de dados       : 1504
  Retransmissoes         : 0 (timeout: 0, rapidas: 0)
  Taxa de perda observada: 0.00% (retransmissoes / pacotes)
  Taxa de perda emulada  : 0.00%
  ------------------------------------------
```

O "RTT médio (dados/ACK)" fica maior que o RTT do PING porque, durante a transferência,
centenas de pacotes ficam na fila esperando ACK.

### 6.2 Tratamento de erros (seção 3)

| # | Situação | Como provocar | Mensagem esperada |
|---|---|---|---|
| T6 | Arquivo que não existe | `python client.py get naoexiste.bin` | `ERRO: arquivo nao encontrado` |
| T7 | Servidor desligado | pare o servidor (Ctrl + C no PowerShell 1) e rode `python client.py list` | `SEM RESPOSTA (servidor fora do ar?)` e `ERRO de comunicacao: nenhum servidor respondeu` |
| T8 | Servidor cai no meio do download | ligue o servidor de novo; rode `python client.py --rtt 100 get teste_80MB.bin` e, no meio, Ctrl + C no servidor | depois de ~20 s sem pacotes: `nenhum pacote recebido ha 20 s`; o arquivo incompleto (`.part`) é apagado |
| T9 | **Dados corrompidos** | `python client.py --corrupt 0.03 get teste_2MB.bin` (estraga 3 % dos pacotes) | os pacotes estragados são descartados pelo CRC-32 e retransmitidos; o arquivo chega com **hash igual** |
| T10 | Senha errada | (o mesmo do T4) | `ERRO: autenticacao falhou: senha incorreta` |
| T11 | Porta ocupada | abra um segundo `python server.py` com o primeiro ainda rodando | `ERRO: nao foi possivel abrir a porta UDP 5000` |

### 6.3 Protocolo de transporte confiável (seção 4)

O emulador de rede (`--rtt`, `--loss`, `--corrupt`) fica **dentro do cliente**. Ele
atrasa e descarta pacotes nos dois sentidos. O enunciado permite isso: "A implementação
pode utilizar atrasos artificiais (sleep) na aplicação".

Para **ver** as retransmissões acontecendo, pare o servidor e ligue-o com `--verbose`:

```powershell
python server.py --verbose
```

e, no cliente, baixe com 5 % de perda:

```powershell
python client.py --loss 0.05 get teste_2MB.bin
```

| Mecanismo pedido | O que observar |
|---|---|
| **Detecção de perdas** e **controle de retransmissões** | no servidor, linhas como `RETRANSMISSAO seq=45 (retransmissao rapida, tentativa 1)` ou com o motivo `timeout`; no cliente, `Retransmissoes : N (timeout: x, rapidas: y)` |
| **Controle por temporização (timeout)** | retransmissões com o motivo `timeout`; o tempo limite é calculado a partir do RTT medido (RFC 6298) |
| **Entrega confiável** | mesmo perdendo 5 % dos pacotes, os dois hashes saem iguais |
| **Entrega em ordem** | o arquivo é montado na ordem certa (hash igual), mesmo com pacotes retransmitidos chegando depois dos seguintes |
| **Taxa de perda** | `Taxa de perda observada` (retransmissões ÷ pacotes) próxima da `Taxa de perda emulada` |
| **Janela deslizante** | ligue o servidor com `python server.py --window 1` (Stop-and-Wait) e rode `python client.py --rtt 100 get teste_2MB.bin`: leva ~2,5 min. Com o servidor normal (janela de 512), o mesmo comando levou 0,22 s no nosso teste. A varredura completa está em 6.5 |

A janela de **envio** é de quem manda os dados: no download é a do servidor
(`server.py --window`); no upload é a do cliente (`client.py --window`).

### 6.4 Integridade SHA-256 (seção 4)

Todo `get` e todo `put` imprimem o hash original e o recebido:

```
  Hash SHA-256 original: ...
  Hash SHA-256 recebido: ...
  INTEGRIDADE OK - ...
```

Se os hashes não baterem, o download imprime
`ERRO: HASH DIFERENTE - arquivo corrompido foi descartado` e apaga o arquivo. Os
hashes dos experimentos de 80 MB ficam também em `results\resultados.csv`, para o
relatório.

### 6.5 Avaliação de desempenho: 4 cenários (seção 5)

| Cenário | RTT | Perda | Exemplo do enunciado |
|---|---|---|---|
| 1 | 25 ms | 0 % | servidor ou CDN próximos |
| 2 | 100 ms | 0 % | Brasil → EUA ou nuvem internacional |
| 3 | 100 ms | 5 % | Brasil → EUA + Wi-Fi congestionado |
| 4 | 400 ms | 5 % | satélite GEO ou enlaces muito congestionados |

**Forma automática (gera tabelas e gráficos):** feche qualquer servidor aberto (o
programa sobe o seu, na porta 5100) e rode:

```powershell
python experiments.py --janelas
```

- Leva cerca de **10 minutos** (o cenário 4 sozinho leva ~2,5 min).
- Cria `teste_80MB.bin` se não existir e baixa-o nos 4 cenários. Com `--janelas`, mede
  também o efeito do tamanho da janela (1, 4, 16, 64, 256 e 1024 pacotes, arquivo de
  2 MB; o enunciado cita "tamanho da janela" no objetivo).
- Saídas em `results\`:

| Arquivo | Conteúdo |
|---|---|
| `resultados.csv` / `resultados.json` | todos os números, incluindo os hashes original e recebido |
| `grafico_throughput.png` | throughput por cenário |
| `grafico_tempo.png` | tempo de download por cenário |
| `grafico_retransmissoes.png` | retransmissões (por timeout e rápidas) |
| `grafico_rtt.png` | RTT configurado × RTT medido |
| `grafico_perda.png` | perda configurada × perda medida |
| `grafico_janela.png` | throughput × tamanho da janela |
| `runs\*.log` | a saída completa de cada download (evidência) |

**Atenção:** rodar de novo **substitui** os resultados que estão em `results\`. Para
guardar os atuais, copie a pasta antes.

- `--reps 3`: repete cada cenário 3 vezes e usa a média (recomendado para o relatório;
  ~30 min).
- `--so-graficos`: refaz só os gráficos a partir do `resultados.json`.

**Forma manual (um cenário por vez, para mostrar ao vivo):** com o servidor normal
rodando:

```powershell
python client.py --rtt 25 get teste_80MB.bin
```

```powershell
python client.py --rtt 100 get teste_80MB.bin
```

```powershell
python client.py --rtt 100 --loss 0.05 get teste_80MB.bin
```

```powershell
python client.py --rtt 400 --loss 0.05 get teste_80MB.bin
```

Cada um imprime RTT, throughput, taxa de perda, retransmissões e os hashes.

**Resultados que já medimos** (15/12/2026, Windows 11, arquivo de 80 MB, janela de 512,
**média de 3 repetições**, **todos com hash igual**):

| Cenário | RTT medido (PING) | Throughput | Tempo | Retransmissões (timeout / rápidas) | Perda emulada → observada |
|---|---|---|---|---|---|
| 1 | 26,1 ms | 26,72 MB/s | 3,1 s | 0 | 0 % |
| 2 | 100,9 ms | 7,07 MB/s | 11,9 s | 0 | 0 % |
| 3 | 100,9 ms | 1,57 MB/s | 53,4 s | 3161 (194 / 2967) | 4,99 % → 5,25 % |
| 4 | 400,8 ms | 0,56 MB/s | 151,1 s | 3141 (195 / 2946) | 4,95 % → 5,22 % |

A interpretação desses números está no `DOCUMENTO_EXPLICATIVO.md`, seção 16.

### 6.6 Mini-CDN com duas máquinas (seção 6)

O enunciado exige **dois servidores em computadores diferentes**. O cliente recebe a
lista, manda 5 PINGs para cada servidor, usa a mediana do RTT e conecta no de **menor
RTT**:

```powershell
python client.py --servers IP_A:5000,IP_B:5000 get teste_80MB.bin
```

**Testado em 15/12/2026** com um PC (Windows, cabo) e um notebook (Linux, Wi-Fi), sem
alterar o código: o cliente escolheu o servidor de menor RTT. Resultados, capturas e
limitações: **[`RESULTADOS_2_MAQUINAS.md`](RESULTADOS_2_MAQUINAS.md)**.
Para refazer (por exemplo, na apresentação), siga o
**[`GUIA_DOIS_DISPOSITIVOS.md`](GUIA_DOIS_DISPOSITIVOS.md)**.

### 6.7 Capturas do Wireshark (seção 7)

Já feitas (Windows 11, interface de loopback, cliente e servidor no mesmo computador),
na pasta [`capturas/`](capturas/):

| Evidência | Captura | Imagem |
|---|---|---|
| Conexão completa (PING/PONG, SYN/SYN_ACK, senha, LIST, FIN/FIN_ACK) | `01_conexao_completa.pcapng` | `print_01_conexao_completa.png` |
| **ACKs** (1.511 DATA e 1.511 ACK) | `02_download_acks.pcapng` | `print_02_acks.png` |
| **Retransmissões** (5 % de perda, 82 pacotes marcados) | `03_retransmissoes.pcapng` | `print_03_retransmissoes.png`, `print_03b_mesmo_seq_2x.png` |
| **Seleção do servidor** (2 máquinas) | não publicada (está no relatório) | não publicada |

Para abrir: dois cliques no `.pcapng`; depois digite um filtro. O
`capturas/LEIAME_CAPTURAS.md` explica cada imagem.

**Como capturar você mesmo:**

1. Abra o Wireshark e dê dois cliques na interface:
   - mesmo computador: **Adapter for loopback traffic capture**;
   - dois computadores: a placa em uso (**Wi-Fi** ou **Ethernet**).
2. Na barra de filtro, digite `rudptp` e Enter.
3. Rode o comando do cliente.
4. Pare (quadrado vermelho) e salve: **Arquivo → Salvar como** (`.pcapng`).

| O que mostrar | Comando no cliente | Filtro |
|---|---|---|
| Conexão completa | `python client.py list` | `rudptp` |
| ACKs | `python client.py get teste_2MB.bin` | `rudptp.type == 4` |
| Retransmissões | `python client.py --loss 0.05 get teste_2MB.bin` | `rudptp.retx == 1` |
| Mesmo pacote enviado duas vezes | (mesma captura) | `rudptp.type == 3 && rudptp.seq == N` (N = o seq de uma retransmissão) |
| Seleção do servidor | `python client.py --servers IP_A:5000,IP_B:5000 list` | `rudptp.type == 7 \|\| rudptp.type == 8 \|\| rudptp.type == 1` |

Use arquivos pequenos (2 MB): 80 MB geram mais de 100 mil pacotes.

A perda é emulada **dentro do cliente**: um pacote "perdido" na chegada aparece na
captura, mas o programa o ignora. Por isso a captura pode mostrar o servidor reenviando
um pacote que já tinha aparecido antes. É esperado.

### 6.8 Bônus: dashboard web (seção 8)

Implementado o **Dashboard Web**: uma página que mostra, em tempo real, **RTT, throughput,
perdas, retransmissões e janela atual**, com gráficos e contadores. Os outros dois
bônus (funcionalidades do QUIC e implantação em nuvem) **não foram implementados**.

**Como usar.** Ligue o dashboard no **servidor** (que é quem envia os dados num download,
e por isso quem mede RTT, perdas e retransmissões):

```powershell
python server.py --dashboard
```

Ele imprime `Dashboard: http://localhost:8080`. Abra esse endereço no navegador e, em
outro PowerShell, faça uma transferência com atraso e perda para ver os gráficos se
mexerem:

```powershell
python client.py --rtt 100 --loss 0.05 get teste_80MB.bin
```

O cliente também tem o seu painel (útil para ver os **uploads** e o lado que recebe):

```powershell
python client.py --dashboard --rtt 100 --loss 0.05 get teste_80MB.bin
```

Ele abre em `http://localhost:8081` e, ao final da transferência, **continua no ar** até
você apertar Ctrl + C (para dar tempo de olhar). As portas podem ser trocadas
(`--dashboard 9000`). Por padrão a página só abre no próprio computador
(`127.0.0.1`); para abrir de outro, use `--dashboard-host 0.0.0.0` (qualquer pessoa na
rede passa a poder ver a página, que é só leitura).

O que a página mostra:

| Pedido no enunciado | Onde aparece |
|---|---|
| RTT | cartão "RTT suavizado" e gráfico "RTT (ms)", com o timeout (RTO) |
| Throughput | cartão "Throughput atual" e gráfico "Throughput (MB/s)" |
| Perdas | cartão e gráfico "Taxa de perda estimada" (retransmissões ÷ pacotes enviados) |
| Retransmissões | cartão e gráfico "Retransmissões acumuladas" (separando timeout e rápidas) |
| Janela atual | cartão "Janela de envio", cartão "Pacotes em voo" e gráfico "Janela (pacotes)" |

Também há a tabela de conexões (várias ao mesmo tempo) e os contadores completos da
conexão selecionada. Detalhes técnicos: `DOCUMENTO_EXPLICATIVO.md`, seção 23.

**Pontos a saber (e que o professor pode perguntar):**
- Os números são os contadores reais do protocolo, lidos a cada 0,5 s. Nada é simulado
  ou estimado pela página.
- A "janela atual" é **fixa em 512 pacotes** (não há controle de congestionamento). O
  que varia é quantos pacotes estão **em voo**; o gráfico mostra os dois.
- O RTT e a taxa de perda são medidos por **quem envia** os dados. Num download, olhe o
  painel do **servidor**; o do cliente mostra a vazão e os contadores de recepção.
- A "taxa de perda" é uma **estimativa** (retransmissões ÷ pacotes enviados): inclui
  retransmissões desnecessárias e não enxerga perda de ACK.
- A página não usa nada da internet (sem bibliotecas externas): funciona offline.

**Não implementados:** funcionalidades inspiradas no QUIC e implantação em nuvem.

---

## 7. Referência de comandos e opções

### Servidor: `python server.py [opções]`

| Opção | Padrão | O que faz |
|---|---|---|
| `--host` | `0.0.0.0` | endereço onde escutar (`0.0.0.0` = todas as placas de rede) |
| `--port` | `5000` | porta UDP |
| `--dir` | `..\server_files` | pasta dos arquivos oferecidos (e dos uploads) |
| `--password` | `redes2` | senha exigida dos clientes |
| `--window` | `512` | janela de envio, em pacotes (vale para os downloads) |
| `--rtt` / `--loss` / `--corrupt` | 0 | emulação de rede no lado do servidor |
| `--verbose` | desligado | mostra cada retransmissão |
| `--dashboard [PORTA]` | desligado | liga o dashboard web (padrão: porta 8080) |
| `--dashboard-host` | `127.0.0.1` | endereço do dashboard (`0.0.0.0` para abrir de outro computador) |

### Cliente: `python client.py [opções] [comando] [argumento]`

| Comando | O que faz |
|---|---|
| `list` | lista os arquivos do servidor |
| `get ARQUIVO` | baixa para a pasta `downloads` |
| `put CAMINHO` | envia um arquivo local para o servidor |
| `shell` (ou nenhum comando) | modo interativo `rudp>` |

| Opção | Padrão | O que faz |
|---|---|---|
| `--servers` | `127.0.0.1:5000` | um ou mais `ip:porta` separados por vírgula; com mais de um, escolhe o de menor RTT |
| `--password` | `redes2` | senha |
| `--window` | `512` | janela de envio do cliente (uploads) |
| `--rtt MS` | 0 | soma esse atraso de ida e volta (emulação) |
| `--loss P` | 0 | perde essa fração dos pacotes em cada sentido (`0.05` = 5 %) |
| `--corrupt P` | 0 | estraga essa fração dos pacotes |
| `--downloads` | `..\downloads` | pasta onde salvar os downloads |
| `--json ARQ` | — | salva as métricas da transferência nesse arquivo |
| `--verbose` | desligado | mostra cada retransmissão |
| `--dashboard [PORTA]` | desligado | liga o dashboard web (padrão: porta 8081); depois do comando continua no ar até Ctrl+C |
| `--dashboard-host` | `127.0.0.1` | endereço do dashboard |

### Experimentos: `python experiments.py [opções]`

| Opção | O que faz |
|---|---|
| (nenhuma) | roda os 4 cenários e gera os gráficos |
| `--janelas` | também mede o efeito do tamanho da janela |
| `--reps N` | repete cada cenário N vezes (média) |
| `--size MB` | tamanho do arquivo dos cenários (padrão 80) |
| `--sem-cenarios` | pula os 4 cenários (útil com `--janelas`) |
| `--so-graficos` | só refaz os gráficos |

---

## 8. O cabeçalho do protocolo

Todo datagrama UDP enviado pelo RUDP tem um cabeçalho de **18 bytes**, em ordem de rede
(big-endian, formato `struct` `"!BBIIHHI"`, definido em `src/protocol.py`), seguido de
até **1400 bytes** de dados:

```
 0        8        16                              48                              80
 +--------+--------+-------------------------------+-------------------------------+
 |  tipo  | flags  |        seq (32 bits)          |        ack (32 bits)          |
 +--------+--------+-------------------------------+-------------------------------+
 |  janela (16b)   |  tamanho (16b)  |        checksum CRC-32 (32 bits)            |
 +-----------------+-----------------+---------------------------------------------+
 |                         payload (0 a 1400 bytes)                                |
 +---------------------------------------------------------------------------------+
```

| Campo | Bytes | Significado |
|---|---|---|
| tipo | 1 | tipo da mensagem (tabela abaixo) |
| flags | 1 | bit `0x01` = pacote retransmitido (aparece no Wireshark) |
| seq | 4 | número de sequência do pacote (conta pacotes, não bytes); num ACK, o pacote confirmado |
| ack | 4 | ACK cumulativo: "recebi tudo até ack-1" |
| janela | 2 | janela anunciada: quantos pacotes o receptor ainda aceita |
| tamanho | 2 | tamanho do payload em bytes |
| checksum | 4 | CRC-32 do cabeçalho (com este campo zerado) + payload; se não bater, o pacote é descartado |

| Tipo | Nome | Uso |
|---|---|---|
| 1 | SYN | abrir conexão |
| 2 | SYN_ACK | resposta ao SYN |
| 3 | DATA | dados (comandos da aplicação e pedaços de arquivo) |
| 4 | ACK | confirmação (seletiva + cumulativa + histórico dos 3 últimos seqs no payload) |
| 5 | FIN | encerrar conexão |
| 6 | FIN_ACK | resposta ao FIN |
| 7 | PING | medir RTT (mini-CDN) |
| 8 | PONG | resposta ao PING |
| 9 | KEEPALIVE | manter a conexão viva quando não há tráfego |
| 10 | RST | conexão desconhecida ou abortada |

1400 + 18 (RUDP) + 8 (UDP) + 20 (IP) = 1446 bytes, abaixo do MTU de 1500 da Ethernet:
o IP não precisa fragmentar. Detalhes e exemplos em bytes: `DOCUMENTO_EXPLICATIVO.md`,
seção 6.

---

## 9. Decisões que o enunciado deixou livres

O enunciado não fixa estes pontos. Estas foram as nossas escolhas, e o grupo precisa
saber justificá-las:

| Ponto | Nossa escolha | Por quê |
|---|---|---|
| Linguagem | Python 3, só biblioteca padrão | o enunciado deixa livre; fácil de ler e apresentar |
| Tipo de janela deslizante | Selective Repeat | reenvia só o que se perdeu (Go-Back-N reenviaria a janela toda) |
| Tamanho da janela | 512 pacotes no envio; o receptor aceita até 4096 | grande o bastante para 400 ms de RTT |
| Detecção de perda | timeout **e** "3 pacotes posteriores confirmados" (retransmissão rápida) | só com timeout, os cenários com perda ficariam muito lentos |
| Timeout | RTO = SRTT + 4·RTTVAR (RFC 6298), mínimo de 0,2 s, máximo de 5 s, dobra a cada nova tentativa, desiste após 12 | padrão usado no TCP |
| Checksum | CRC-32 | mais forte que o checksum de 16 bits do UDP |
| Controle de congestionamento | **não tem** (janela fixa) | o enunciado não pede; está citado como limitação |
| Emulação de RTT e perda | dentro do cliente (`netem.py`), nos dois sentidos | o enunciado permite "atrasos artificiais (sleep) na aplicação"; funciona igual em qualquer sistema |
| Taxa de perda medida | retransmissões ÷ pacotes enviados, mostrada ao lado da perda realmente aplicada | o enunciado não define a fórmula |
| Escolha do servidor | 5 PINGs por servidor, mediana, menor vence | a mediana é menos sensível a uma amostra ruim |
| Autenticação | uma senha em texto puro; errou, a conexão é encerrada | o enunciado pede "autenticação simples" |
| Mensagens da aplicação | JSON com prefixo de tamanho (AUTH, LIST, GET, PUT, QUIT) | fácil de ler e depurar |
| Repetições dos experimentos | 3 por cenário nos resultados atuais (média) | reduz o efeito de variações entre execuções |

Fizemos também itens que o enunciado não pediu diretamente: retransmissão rápida, ACK
com histórico dos 3 últimos seqs, KEEPALIVE, RST, emulação de corrupção, varredura do
tamanho da janela e o plugin do Wireshark.

**Limitações conhecidas:** sem controle de congestionamento, senha sem criptografia e
throughput limitado pelo Python (~25 MB/s no loopback).

---

## 10. Problemas comuns

| Sintoma | Causa provável | Solução |
|---|---|---|
| `python` não é reconhecido | Python fora do PATH | reinstale marcando "Add python.exe to PATH", ou use `py` no lugar de `python` |
| `No module named matplotlib` | falta a biblioteca dos gráficos | `python -m pip install matplotlib` |
| `can't open file ...client.py` | o PowerShell não está na pasta `src` | `cd` até a pasta `src` do projeto |
| `ERRO: nao foi possivel abrir a porta UDP 5000` | já existe um servidor nessa porta | feche o outro servidor ou use `--port 5001` (e `--servers 127.0.0.1:5001` no cliente) |
| `nenhum servidor respondeu` | servidor desligado, IP/porta errados ou firewall | confira o servidor, o IP (`ipconfig`) e o firewall (ver `GUIA_DOIS_DISPOSITIVOS.md`) |
| `ERRO: arquivo nao encontrado` | o arquivo não está em `server_files` do servidor | crie-o (seção 4) ou use um nome que aparece no `list` |
| O Wireshark mostra só "UDP" | o plugin não está instalado | seção 2.4, passo 3 |
| O filtro `rudptp` fica vermelho | o plugin não carregou | confira em Ajuda → Sobre → Plugins; reabra o Wireshark |
| Não aparece a interface de loopback | Npcap sem suporte a loopback | reinstale o Npcap marcando "Support loopback traffic" |
| `ERRO: dashboard nao iniciou na porta` (aviso) | a porta TCP já está em uso | use outra, ex.: `--dashboard 9000` |
| O dashboard abre, mas fica vazio | ainda não houve conexão | faça um `list` ou `get` num cliente; a página mostra "sem conexões" até lá |
| Download muito lento | emulação ligada ou arquivo grande | normal: com `--rtt 400 --loss 0.05`, 80 MB levam ~2,5 min |

---

## 11. Como colaborar neste repositório (Git)

Primeira vez (precisa ter o Git: <https://git-scm.com/download/win>):

```powershell
git clone https://github.com/gabrielhs33/rudp-redes2.git
```

Antes de começar a mexer, pegue as alterações dos outros:

```powershell
git pull
```

Depois de alterar (por exemplo, ao incluir as capturas das duas máquinas):

```powershell
git add .
```

```powershell
git commit -m "Adiciona capturas da mini-CDN com duas maquinas"
```

```powershell
git push
```

Para conseguir dar `push`, o dono do repositório precisa adicionar você como
colaborador (no GitHub: **Settings → Collaborators → Add people**).

Os arquivos grandes de teste (`*.bin`) e a pasta `downloads/` são ignorados pelo Git
(arquivo `.gitignore`): não tente enviá-los.
