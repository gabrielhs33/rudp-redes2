# Guia completo, do zero: o trabalho, o que foi feito, como executar e como apresentar

> **Para quem é este guia:** para quem **não sabe nada** sobre o trabalho nem sobre como
> ele foi feito. Leia na ordem. Não precisa saber programar para executar e apresentar:
> todos os comandos estão prontos para copiar e colar, com o resultado que deve aparecer.
>
> Outros arquivos da pasta:
> - `README.md`: instruções curtas (exigido na entrega).
> - `DOCUMENTO_EXPLICATIVO.md`: explicação **técnica** detalhada (use como consulta depois de ler este guia).
> - Este arquivo: **o ponto de partida**.

---

## Sumário

- [Parte 1 — Entendendo o assunto em linguagem simples](#parte-1--entendendo-o-assunto-em-linguagem-simples)
- [Parte 2 — O que o professor pediu](#parte-2--o-que-o-professor-pediu)
- [Parte 3 — O que nós construímos](#parte-3--o-que-nós-construímos)
- [Parte 4 — Como funciona por dentro (explicado devagar)](#parte-4--como-funciona-por-dentro-explicado-devagar)
- [Parte 5 — Tutorial: preparar o computador](#parte-5--tutorial-preparar-o-computador)
- [Parte 6 — Tutorial: executar o sistema numa máquina só](#parte-6--tutorial-executar-o-sistema-numa-máquina-só)
- [Parte 7 — Tutorial: simular redes ruins (atraso, perda, corrupção)](#parte-7--tutorial-simular-redes-ruins-atraso-perda-corrupção)
- [Parte 8 — Tutorial: experimentos e gráficos](#parte-8--tutorial-experimentos-e-gráficos)
- [Parte 9 — Tutorial: mini-CDN com duas máquinas](#parte-9--tutorial-mini-cdn-com-duas-máquinas)
- [Parte 10 — Tutorial: capturas no Wireshark](#parte-10--tutorial-capturas-no-wireshark)
- [Parte 11 — Os resultados que já obtivemos e o que eles significam](#parte-11--os-resultados-que-já-obtivemos-e-o-que-eles-significam)
- [Parte 12 — Como conduzir a apresentação (roteiro com falas)](#parte-12--como-conduzir-a-apresentação-roteiro-com-falas)
- [Parte 13 — Perguntas que o professor pode fazer (com respostas)](#parte-13--perguntas-que-o-professor-pode-fazer-com-respostas)
- [Parte 14 — Decisões que tomamos e o que ainda falta](#parte-14--decisões-que-tomamos-e-o-que-ainda-falta)
- [Parte 15 — Problemas comuns e como resolver](#parte-15--problemas-comuns-e-como-resolver)
- [Parte 16 — Folha de cola (decorar antes da apresentação)](#parte-16--folha-de-cola-decorar-antes-da-apresentação)
- [Parte 17 — Bônus: o dashboard web](#parte-17--bônus-o-dashboard-web)

---

# Parte 1 — Entendendo o assunto em linguagem simples

### 1.1 Como dados viajam na Internet

Quando você baixa um arquivo, ele **não vai inteiro**. Ele é picado em pedaços pequenos
chamados **pacotes** (no nosso caso, cada pacote leva até 1400 bytes do arquivo). Cada
pacote viaja sozinho pela rede, passando por vários roteadores, e o computador de destino
remonta o arquivo.

Problemas que podem acontecer com um pacote no caminho:

| Problema | Exemplo do dia a dia |
|---|---|
| **Se perder** | uma carta que o correio extraviou |
| **Chegar fora de ordem** | a carta 3 chega antes da carta 2 |
| **Chegar duplicado** | a mesma carta chega duas vezes |
| **Chegar estragado** (bits trocados) | a carta chega molhada e com letras borradas |
| **Demorar** | a carta leva dias para chegar |

### 1.2 TCP e UDP: as duas "transportadoras" da Internet

O computador oferece duas formas principais de enviar pacotes:

- **TCP**: transportadora **cuidadosa**. Numera os pacotes, confirma o recebimento,
  reenvia o que se perdeu, entrega tudo na ordem. É o que navegadores e downloads usam.
- **UDP**: transportadora **rápida e descuidada**. Só joga o pacote na rede. Se perdeu,
  perdeu; se chegou fora de ordem, problema seu. Ninguém avisa nada.

**O trabalho pede o seguinte:** usar o UDP (o descuidado) e **nós mesmos** programarmos
todo o cuidado que o TCP tem: numerar, confirmar, reenviar, ordenar e conferir. É como
contratar a transportadora barata e criar o seu próprio sistema de rastreio por cima.

### 1.3 Por que alguém faria isso? (o QUIC)

O Google criou o **QUIC**, um protocolo moderno que faz exatamente isso: roda em cima do
UDP e implementa a confiabilidade no próprio programa. Hoje o QUIC é a base do HTTP/3
(usado pelo YouTube, Google e muitos outros sites). A vantagem é poder melhorar o
protocolo atualizando só o programa, sem mexer no sistema operacional. O trabalho é uma
versão didática dessa ideia.

### 1.4 Palavras que você vai ouvir o tempo todo

| Termo | Significado simples |
|---|---|
| **Pacote** | um pedaço do arquivo com uma "etiqueta" (o cabeçalho) |
| **Cabeçalho** | a etiqueta do pacote: número, tipo, tamanho, código de verificação |
| **Número de sequência (seq)** | o número do pacote (0, 1, 2, 3…), para saber a ordem e o que falta |
| **ACK** | "recebi!", a confirmação que o destinatário manda de volta |
| **Retransmissão** | reenviar um pacote que se perdeu |
| **Timeout** | tempo máximo de espera pelo ACK; passou disso, reenvia |
| **RTT** | tempo de ida e volta de um pacote (ex.: 100 ms entre Brasil e EUA) |
| **Throughput (vazão)** | velocidade real da transferência (ex.: 7 MB/s) |
| **Taxa de perda** | porcentagem de pacotes que se perdem (ex.: 5 %) |
| **Janela** | quantos pacotes podem ser enviados sem esperar confirmação |
| **Checksum** | um "código de verificação" calculado sobre o pacote para detectar se ele estragou |
| **Hash (SHA-256)** | uma "impressão digital" do arquivo inteiro; se 1 bit mudar, o hash muda totalmente |
| **Servidor** | o programa que guarda os arquivos e atende pedidos |
| **Cliente** | o programa do usuário, que lista, baixa e envia arquivos |
| **CDN** | rede de servidores espalhados pelo mundo para cada usuário baixar do mais perto |

### 1.5 A ideia mais importante do trabalho: a janela

Imagine mandar 100 cartas e só poder mandar a próxima depois que a anterior foi
confirmada. Se cada ida e volta leva 1 dia, você leva 100 dias. Isso se chama
**Stop-and-Wait** ("envia e espera"), e é **muito lento**.

Agora imagine poder mandar **512 cartas de uma vez**, e ir mandando mais conforme as
confirmações chegam. Isso é a **janela deslizante**: ela "desliza" para a frente conforme
as confirmações chegam. É muito mais rápido. O enunciado **exige** janela deslizante
(Stop-and-Wait perde pontos).

A regra de ouro, que explica quase todos os nossos resultados:

```
velocidade máxima ≈ tamanho da janela ÷ RTT
```

Se o RTT aumenta 4 vezes, a velocidade cai 4 vezes. Guarde isso.

---

# Parte 2 — O que o professor pediu

Resumo do enunciado (arquivo `TP - RC2-1.pdf`), em linguagem simples. Disciplina CSI510,
grupos de 3, linguagem livre, vale 22 pontos, apresentação e relatório até 15/12/2026,
na sala A409.

### 2.1 Um sistema de arquivos cliente-servidor usando UDP

**O servidor deve:**
- (a) mostrar a lista de arquivos disponíveis;
- (b) permitir baixar (download) esses arquivos;
- (c) pedir uma senha (autenticação simples).

**O cliente deve:**
- (a) conectar ao servidor;
- (b) pedir a lista de arquivos;
- (c) baixar (download) e enviar (upload) arquivos.

**Os dois devem tratar erros:** não travar com exceções, perceber quando a comunicação
caiu ou quando os dados chegaram estragados, e mostrar mensagens de erro claras.

### 2.2 Um protocolo próprio de transporte confiável

Como o UDP não garante nada, o grupo deve programar:
- **entrega confiável** (nada se perde);
- **entrega em ordem**;
- **controle de retransmissões**;
- **detecção de perdas**;
- **controle por tempo (timeout)**.

E também:
- um **cabeçalho próprio**, definido e documentado (exemplos dados: número de sequência,
  ACK, tipo da mensagem, tamanho, checksum, janela anunciada);
- **janela deslizante** (Stop-and-Wait é aceito, mas perde pontos de desempenho);
- **verificação do arquivo por hash (SHA-256)**, e o relatório deve mostrar o hash
  original e o hash recebido.

### 2.3 Avaliação de desempenho em 4 cenários

Medir **RTT, throughput, taxa de perda e número de retransmissões**, com arquivos de
**pelo menos 80 MB**, nestes cenários:

| Cenário | RTT | Perda | Exemplo da vida real |
|---|---|---|---|
| 1 | 25 ms | 0 % | servidor ou CDN perto |
| 2 | 100 ms | 0 % | Brasil ↔ EUA, nuvem internacional |
| 3 | 100 ms | 5 % | Brasil ↔ EUA + Wi-Fi congestionado |
| 4 | 400 ms | 5 % | satélite ou enlaces muito congestionados |

Pode-se usar atrasos artificiais no próprio programa. Os resultados devem virar
**gráficos**.

### 2.4 Mini-CDN

Rodar **dois servidores em máquinas diferentes**. O cliente deve **medir o RTT** até cada
um e **escolher sozinho** o de menor atraso. O relatório deve responder:
1. Qual servidor foi escolhido?
2. Qual o impacto no desempenho?
3. Como isso se relaciona com o mapeamento que as CDNs fazem?

### 2.5 Testes e capturas

Incluir **prints do Wireshark** (programa que mostra os pacotes passando na rede), com
evidências de **ACKs**, **retransmissões** e da **escolha do servidor**.

### 2.6 Bônus (opcional, até 10 pontos)

Dashboard web; funcionalidades do QUIC (múltiplos fluxos, conexão rápida, criptografia,
migração de conexão); implantação em nuvem (AWS, Azure, Google, Oracle). **Feito: o
dashboard web** (Parte 17). **Não feitos:** QUIC e nuvem (opcionais).

### 2.7 Entrega

Código-fonte completo, um README com instruções e um relatório no modelo da SBC.

### 2.8 Avisos importantes do FAQ do professor

- Pode usar IA para ajudar, **mas todos precisam entender tudo**, e não haverá IA na
  apresentação.
- Se alguém do grupo não dominar o conteúdo, **o grupo inteiro pode tirar zero**. O
  professor costuma perguntar para quem parece saber menos.
- Por isso a recomendação é uma **abordagem simples**, que todos consigam explicar. Este
  guia existe para isso.

---

# Parte 3 — O que nós construímos

### 3.1 Em uma frase

Um programa **servidor** e um programa **cliente**, escritos em **Python**, que trocam
arquivos usando **UDP** e um protocolo próprio chamado **RUDP** (*Reliable UDP*, "UDP
confiável"), que nós criamos.

### 3.2 Checklist: pedido × feito

| Pedido | Feito? | Como |
|---|---|---|
| Servidor lista arquivos | ✅ | comando `list` |
| Servidor permite download | ✅ | comando `get` |
| Servidor pede senha | ✅ | senha padrão `redes2`; senha errada derruba a conexão |
| Cliente conecta | ✅ | "aperto de mão" (SYN / SYN_ACK) |
| Cliente pede a lista | ✅ | `list` |
| Cliente faz download e upload | ✅ | `get` e `put` |
| Tratar exceções e erros | ✅ | mensagens em português para cada problema |
| Detectar falha de comunicação | ✅ | percebe servidor fora do ar, queda no meio da transferência |
| Detectar dados corrompidos | ✅ | checksum CRC-32 em cada pacote + SHA-256 no arquivo |
| Entrega confiável, em ordem | ✅ | números de sequência, ACKs, reordenação |
| Retransmissão, detecção de perda, timeout | ✅ | timeout adaptativo + retransmissão rápida |
| Cabeçalho próprio documentado | ✅ | 18 bytes, 7 campos (Parte 4) |
| Janela deslizante | ✅ | até 512 pacotes ao mesmo tempo |
| Hash SHA-256 original × recebido | ✅ | mostrado a cada download e upload |
| 4 cenários com arquivo de 80 MB | ✅ | script automático `experiments.py` |
| Gráficos | ✅ | gerados automaticamente em `results/` |
| Mini-CDN: escolha automática por RTT | ✅ | o cliente mede e escolhe |
| Mini-CDN em **duas máquinas** | ⚠️ **falta vocês fazerem** | ainda não testada com dois computadores: `GUIA_DOIS_DISPOSITIVOS.md` |
| Capturas do Wireshark (ACKs e retransmissões) | ✅ feitas numa máquina | 3 capturas e 4 imagens em `capturas\` (Parte 10.5) |
| Captura da **seleção do servidor** | ⚠️ **falta vocês fazerem** | junto com a mini-CDN em duas máquinas |
| README | ✅ | `README.md` |
| Relatório SBC | ⏳ ainda não | ficou para depois, por decisão do grupo |
| Bônus: dashboard web | ✅ feito | Parte 17 |
| Bônus: QUIC e nuvem | ❌ não feitos | opcionais |

### 3.3 Os arquivos da pasta e para que servem

```
D:\redes 2\
├── TP - RC2-1.pdf                 ← o enunciado do professor
├── GUIA_COMPLETO_PASSO_A_PASSO.md ← ESTE guia
├── DOCUMENTO_EXPLICATIVO.md       ← explicação técnica detalhada
├── README.md                      ← instruções curtas (vai na entrega)
├── src\                           ← o código (os programas)
│   ├── server.py        o programa SERVIDOR
│   ├── client.py        o programa CLIENTE
│   ├── connection.py    o "coração": a parte que garante a entrega confiável
│   ├── protocol.py      define o cabeçalho (a "etiqueta" dos pacotes)
│   ├── netem.py         o simulador de rede ruim (atraso, perda, corrupção)
│   ├── common.py        funções que cliente e servidor usam em comum
│   └── experiments.py   roda os experimentos e gera os gráficos sozinho
├── server_files\        ← arquivos que o servidor oferece (o "acervo")
├── downloads\           ← onde o cliente salva o que baixou
├── results\             ← resultados dos experimentos (tabelas e gráficos)
└── wireshark\rudp.lua   ← complemento para o Wireshark entender nosso protocolo
```

Você **não precisa abrir o código** para executar. Mas na apresentação é bom saber qual
arquivo faz o quê (tabela acima).

---

# Parte 4 — Como funciona por dentro (explicado devagar)

### 4.1 As camadas: quem faz o quê

Pense em três andares:

```
┌─────────────────────────────────────────────────────┐
│ 3º andar: APLICAÇÃO (client.py / server.py)          │
│   "quero a lista", "quero o arquivo X", senha        │
│   confere o hash SHA-256 do arquivo inteiro          │
├─────────────────────────────────────────────────────┤
│ 2º andar: TRANSPORTE CONFIÁVEL — RUDP               │
│   (connection.py + protocol.py)                      │
│   numera, confirma, reenvia, ordena, confere pacotes │
├─────────────────────────────────────────────────────┤
│ 1º andar: UDP (do sistema operacional)               │
│   só leva os pacotes, sem garantia nenhuma           │
└─────────────────────────────────────────────────────┘
```

O 3º andar **não sabe** que existem perdas: ele só diz "envia estes bytes" e "me dá os
bytes que chegaram". Todo o trabalho duro fica no 2º andar. Isso é igual a como os
programas usam o TCP.

### 4.2 A etiqueta de cada pacote (o cabeçalho de 18 bytes)

Todo pacote que o nosso protocolo envia começa com esta etiqueta:

| Campo | Tamanho | Para que serve | Analogia |
|---|---|---|---|
| **tipo** | 1 byte | que tipo de mensagem é (dados, confirmação, pedido de conexão…) | "carta", "aviso de recebimento" |
| **flags** | 1 byte | marca se o pacote é uma **retransmissão** | carimbo "2ª via" |
| **seq** | 4 bytes | número do pacote | "carta nº 57" |
| **ack** | 4 bytes | "já recebi tudo até aqui, quero o próximo" | "recebi até a 56, mande a 57" |
| **janela** | 2 bytes | quanto espaço o destinatário ainda tem para receber | "minha caixa de correio ainda cabe 4000 cartas" |
| **tamanho** | 2 bytes | quantos bytes de dados vêm depois da etiqueta | "esta carta tem 3 páginas" |
| **checksum** | 4 bytes | código de verificação (CRC-32) do pacote todo | lacre: se estiver violado, a carta foi mexida |

Depois da etiqueta vêm os dados: até **1400 bytes** do arquivo. Por que 1400? Porque
somando a nossa etiqueta (18), a do UDP (8) e a do IP (20) dá 1446 bytes, que cabe no
limite de 1500 bytes das redes Ethernet. Passar disso faria o pacote ser picado em dois.

### 4.3 Os 10 tipos de mensagem

| Tipo | Nome | O que significa |
|---|---|---|
| 1 | SYN | cliente: "quero conectar" |
| 2 | SYN_ACK | servidor: "pode conectar" |
| 3 | DATA | um pedaço de dados |
| 4 | ACK | "recebi o pacote X" |
| 5 | FIN | "terminei, vou desligar" |
| 6 | FIN_ACK | "ok, pode desligar" |
| 7 | PING | "você está aí? quanto tempo leva?" (usado para escolher o servidor) |
| 8 | PONG | resposta ao PING |
| 9 | KEEPALIVE | "ainda estou vivo" (quando ninguém está transferindo nada) |
| 10 | RST | "não conheço essa conexão" (conexão inválida) |

### 4.4 Uma conexão do começo ao fim

```
   CLIENTE                                   SERVIDOR
     | --- PING ----------------------------->  |  (mede o tempo: escolha do servidor)
     | <-------------------------------- PONG - |
     | --- SYN  (quero conectar) ------------>  |
     | <----------------- SYN_ACK (pode) ------ |
     | --- DATA: senha "redes2" ------------->  |
     | <---------------------- DATA: "ok" ----- |
     | --- DATA: "quero o arquivo X" -------->  |
     | <---- DATA DATA DATA DATA ... (arquivo)  |
     | --- ACK ACK ACK ACK ... -------------->  |
     | --- FIN (terminei) ------------------->  |
     | <------------------------ FIN_ACK ------ |
```

### 4.5 Como garantimos que nada se perde

**Passo 1: numerar.** Cada pacote de dados recebe um número: 0, 1, 2, 3…

**Passo 2: confirmar.** Para cada pacote que chega, o destinatário manda um ACK dizendo:
- "recebi o pacote **X**" (o número exato que chegou);
- "já tenho tudo **até Y−1**, estou esperando o **Y**";
- e repete os **3 últimos números** que recebeu antes (assim, se um ACK se perder, o
  seguinte "cobre" ele).

**Passo 3: perceber a perda.** O remetente sabe que um pacote se perdeu de dois jeitos:
1. **Retransmissão rápida:** chegaram confirmações de 3 pacotes **depois** dele, e dele
   não. Exemplo: chegou ACK do 8, 9 e 10, mas não do 7 → o 7 se perdeu → reenvia já.
2. **Timeout:** passou o tempo limite e nada de confirmação → reenvia.

**Passo 4: reenviar só o que se perdeu.** Não reenviamos todos os pacotes, só o perdido.
O nome técnico disso é **Selective Repeat** (repetição seletiva).

**Passo 5: reorganizar no destino.** Se chegam 0, 1, 3, 4 (o 2 se perdeu), o destinatário
**guarda** o 3 e o 4 numa área de espera e só entrega para o programa o 0 e o 1. Quando o
2 chega (reenviado), entrega 2, 3 e 4 de uma vez, na ordem certa.

Exemplo completo:

| O que chega | ACK que volta | Situação |
|---|---|---|
| pacote 0 | "recebi 0, espero 1" | tudo certo |
| pacote 1 | "recebi 1, espero 2" | tudo certo |
| ~~pacote 2~~ (perdido) | — | — |
| pacote 3 | "recebi 3, **ainda espero 2**" | buraco no 2 |
| pacote 4 | "recebi 4, **ainda espero 2**" | buraco no 2 |
| pacote 5 | "recebi 5, **ainda espero 2**" | 3 pacotes depois do 2 chegaram → remetente reenvia o 2 |
| pacote 2 (reenviado) | "recebi 2, espero 6" | buraco resolvido |

### 4.6 O tempo de espera (timeout) se ajusta sozinho

Um tempo fixo seria ruim: numa rede de 25 ms, esperar 1 segundo é lento demais; numa de
400 ms, esperar 200 ms faria reenviar à toa. Por isso o programa **mede o RTT o tempo
todo** (quanto tempo leva entre enviar um pacote e receber o ACK) e calcula o timeout com
a mesma fórmula do TCP (padrão RFC 6298):

```
timeout = média do RTT + 4 × variação do RTT   (no mínimo 200 ms, no máximo 5 s)
```

Se o mesmo pacote precisar ser reenviado de novo, o tempo de espera dele **dobra** a cada
tentativa. Depois de **12 tentativas**, o programa desiste e avisa que a comunicação caiu.

### 4.7 Como detectamos dados estragados

- **Em cada pacote:** o remetente calcula o **CRC-32** (um número de 4 bytes) sobre o
  pacote e coloca na etiqueta. O destinatário recalcula. Se for diferente, algum bit
  mudou no caminho: o pacote é **jogado fora** e, como não será confirmado, será reenviado.
- **No arquivo inteiro:** antes de mandar, o servidor calcula o **SHA-256** do arquivo
  (uma sequência de 64 letras e números). O cliente calcula o SHA-256 do que recebeu. Se
  os dois forem **iguais**, o arquivo chegou perfeito. O programa mostra os dois na tela.
  Se forem diferentes, o arquivo é apagado e aparece um erro.

### 4.8 Controle de fluxo (não afogar o destinatário)

O destinatário tem uma área de espera para 4096 pacotes. Em todo pacote ele avisa,
no campo **janela**, quanto espaço ainda tem. O remetente nunca manda mais do que cabe.
Isso se chama **controle de fluxo**.

### 4.9 O simulador de rede ruim

Para os experimentos, precisamos de redes com 25, 100 ou 400 ms de atraso e 5 % de perda.
Em vez de depender da Internet de verdade, o arquivo `netem.py` **simula** isso dentro do
programa (o enunciado permite):
- **atraso:** segura cada pacote metade do RTT na saída e metade na chegada;
- **perda:** joga fora cada pacote com a probabilidade escolhida (ex.: 5 %), nos dois
  sentidos (dados e confirmações);
- **corrupção:** estraga um byte de alguns pacotes, para testar o checksum.

Basta ligar o simulador **no cliente** que a conexão inteira fica "ruim".

### 4.10 Escolha automática do servidor (mini-CDN)

O cliente recebe uma lista de servidores. Para cada um, manda **5 PINGs** e mede quanto
tempo cada resposta (PONG) leva. Pega a **mediana** (o valor do meio) e escolhe o
servidor com o **menor tempo**. Mostra tudo na tela, por exemplo:

```
Medindo RTT dos servidores (PING/PONG)...
  IP_A:5000        -> RTT mediano     X.X ms (min ..., max ..., 0/5 perdidos)
  IP_B:5000        -> RTT mediano     Y.Y ms (min ..., max ..., 0/5 perdidos)
==> Servidor escolhido: IP_do_menor:5000 (menor RTT: ... ms)
```

(os números dependem da rede de vocês)

---

# Parte 5 — Tutorial: preparar o computador

Faça isto **em todos os computadores** que forem usados (o seu, e as máquinas dos
servidores na apresentação).

### 5.1 Copiar a pasta do trabalho

Copie a pasta inteira `redes 2` para o computador (pendrive, Google Drive etc.). Neste
guia o caminho usado é `D:\redes 2`. Se na sua máquina for outro, troque nos comandos.

### 5.2 Instalar o Python

1. Veja se já tem: abra o **PowerShell** (tecla Windows → digite `PowerShell` → Enter) e
   digite:

   ```powershell
   python --version
   ```

   Se aparecer algo como `Python 3.12.1` (qualquer 3.8 ou mais novo), **pule para 5.3**.
2. Se der erro ou abrir a Microsoft Store: baixe em <https://www.python.org/downloads/>,
   execute o instalador e **marque a caixa "Add python.exe to PATH"** antes de clicar em
   *Install Now*.
3. Feche e abra o PowerShell de novo e repita `python --version`.

### 5.3 Instalar o matplotlib (só para os gráficos)

```powershell
python -m pip install matplotlib
```

Só é necessário na máquina onde forem rodados os experimentos. O servidor e o cliente não
precisam de nada além do Python.

### 5.4 Abrir o PowerShell na pasta do código

Todos os comandos deste guia são executados **dentro da pasta `src`**. Sempre que abrir um
PowerShell novo, digite primeiro (as aspas são necessárias por causa do espaço no nome):

```powershell
cd "D:\redes 2\src"
```

Dica: no Explorador de Arquivos, abra a pasta `src`, clique na barra de endereço, digite
`powershell` e aperte Enter. Abre um PowerShell já na pasta certa.

Para conferir se está no lugar certo:

```powershell
dir
```

Devem aparecer `client.py`, `server.py`, `connection.py` etc.

---

# Parte 6 — Tutorial: executar o sistema numa máquina só

Você vai precisar de **duas janelas do PowerShell** abertas ao mesmo tempo: uma para o
servidor e outra para o cliente. Nas duas, entre na pasta `src` (passo 5.4).

### 6.1 Ligar o servidor (janela 1)

```powershell
python server.py --port 5000 --password redes2
```

Deve aparecer:

```
Servidor RUDP ouvindo em 0.0.0.0:5000
Pasta de arquivos: D:\redes 2\server_files
```

A janela fica "parada": é normal, o servidor está esperando clientes. **Não feche.** Cada
vez que um cliente fizer algo, aparece uma linha aqui, por exemplo:

```
[18:09:19] 127.0.0.1:49191 conectado
[18:09:19] 127.0.0.1:49191 autenticado com sucesso
[18:09:19] 127.0.0.1:49191 LIST
```

Se o Windows mostrar um aviso do **Firewall**, clique em **Permitir acesso** (marque
"Redes privadas").

Para desligar o servidor: clique na janela e aperte **Ctrl + C**.

### 6.2 Abrir o cliente no modo menu (janela 2)

```powershell
python client.py --servers 127.0.0.1:5000 --password redes2
```

`127.0.0.1` significa "este mesmo computador". Deve aparecer:

```
Medindo RTT dos servidores (PING/PONG)...
  127.0.0.1:5000   -> RTT mediano     0.1 ms (min 0.0, max 0.3, 0/5 perdidos)
==> Servidor escolhido: 127.0.0.1:5000 (menor RTT: 0.1 ms)

Conectado a 127.0.0.1:5000 (RTT do handshake: 1.2 ms)
Autenticado.
Comandos: list | get <arquivo> | put <caminho> | quit
rudp>
```

O `rudp>` é o menu esperando um comando.

### 6.3 Listar os arquivos

No `rudp>`, digite `list` e Enter:

```
Arquivo                                       Tamanho
-----------------------------------------------------
exemplo.txt                                      50 B
teste_20MB.bin                                20.0 MB
teste_2MB.bin                                  2.0 MB
teste_80MB.bin                                80.0 MB
```

### 6.4 Baixar um arquivo

```
rudp> get exemplo.txt
```

Resultado:

```
Baixando exemplo.txt (50 B)...
  [####################] 100.0%    0.47 MB/s  RTT 0 ms
  Hash SHA-256 original: 49bb1c4839972b35a0aeb465325c5a5c48d79f02cde56672c9844f02c839f573
  Hash SHA-256 recebido: 49bb1c4839972b35a0aeb465325c5a5c48d79f02cde56672c9844f02c839f573
  INTEGRIDADE OK - arquivo salvo em D:\redes 2\src\..\downloads\exemplo.txt
  ---------------- metricas ----------------
  Tempo de transferencia : 0.00 s
  Throughput             : 0.27 MB/s (2.1 Mbit/s)
  ...
```

**O que mostrar aqui:** os dois hashes são **iguais** → o arquivo chegou perfeito. O
arquivo fica na pasta `D:\redes 2\downloads`.

Experimente o grande: `get teste_80MB.bin` (leva uns 3 segundos numa máquina só).

### 6.5 Enviar um arquivo (upload)

Escolha qualquer arquivo do seu computador e passe o caminho completo (entre aspas se
tiver espaço):

```
rudp> put "C:\Users\SeuNome\Documents\trabalho.pdf"
```

O cliente mostra o hash original (calculado por ele) e o hash recebido (calculado pelo
servidor). O arquivo aparece em `D:\redes 2\server_files` e passa a sair no `list`.

### 6.6 Sair

```
rudp> quit
```

### 6.7 Usar sem o menu (um comando só)

Útil para testes rápidos e para a apresentação:

```powershell
python client.py --servers 127.0.0.1:5000 list
```

```powershell
python client.py --servers 127.0.0.1:5000 get teste_80MB.bin
```

```powershell
python client.py --servers 127.0.0.1:5000 put "D:\redes 2\README.md"
```

### 6.8 Testar os erros (mostrar na apresentação)

**Senha errada:**

```powershell
python client.py --servers 127.0.0.1:5000 --password errada list
```

Resultado: `ERRO: autenticacao falhou: senha incorreta` (e no servidor:
`senha INCORRETA - conexao encerrada`).

**Arquivo que não existe:**

```powershell
python client.py --servers 127.0.0.1:5000 get naoexiste.txt
```

Resultado: `ERRO: arquivo nao encontrado`.

**Servidor desligado** (use uma porta onde não há servidor):

```powershell
python client.py --servers 127.0.0.1:5999 list
```

Resultado: `SEM RESPOSTA (servidor fora do ar?)` e `ERRO de comunicacao: nenhum servidor respondeu`.

**Servidor cai no meio do download:** comece um download lento (com atraso simulado) e,
enquanto ele acontece, aperte **Ctrl + C** na janela do servidor:

```powershell
python client.py --servers 127.0.0.1:5000 --rtt 400 get teste_80MB.bin
```

Depois de 20 segundos sem receber nada, o cliente mostra:
`ERRO de comunicacao: nenhum pacote recebido ha 20 s (o outro lado caiu?)`.
Lembre de ligar o servidor de novo depois.

### 6.9 Todas as opções

**Servidor (`server.py`):**

| Opção | Para que | Padrão |
|---|---|---|
| `--port 5000` | porta em que o servidor escuta | 5000 |
| `--password redes2` | senha exigida | redes2 |
| `--dir PASTA` | pasta com os arquivos oferecidos | `..\server_files` |
| `--window 512` | quantos pacotes podem estar "em voo" | 512 |
| `--rtt 100` | soma 100 ms de atraso (simulação) | 0 |
| `--loss 0.05` | perde 5 % dos pacotes (simulação) | 0 |
| `--corrupt 0.03` | estraga 3 % dos pacotes (simulação) | 0 |
| `--verbose` | mostra cada retransmissão na tela | desligado |

**Cliente (`client.py`):**

| Opção | Para que | Padrão |
|---|---|---|
| `--servers IP:PORTA,IP:PORTA` | um ou mais servidores (escolhe o mais rápido) | 127.0.0.1:5000 |
| `--password redes2` | senha | redes2 |
| `--rtt`, `--loss`, `--corrupt` | simulação de rede ruim (como no servidor) | 0 |
| `--window 512` | janela usada quando o cliente envia (upload) | 512 |
| `--downloads PASTA` | onde salvar downloads | `..\downloads` |
| `--json arquivo.json` | salva as métricas da transferência num arquivo | — |
| `--verbose` | mostra detalhes do protocolo | desligado |
| `list` / `get ARQ` / `put CAMINHO` | comando direto (sem menu) | menu |

---

# Parte 7 — Tutorial: simular redes ruins (atraso, perda, corrupção)

Com o servidor ligado (Parte 6.1), na janela do cliente:

### 7.1 Atraso (RTT)

```powershell
python client.py --servers 127.0.0.1:5000 --rtt 100 get teste_80MB.bin
```

O PING vai mostrar ~101 ms e o download fica ~4× mais lento que com 25 ms.

### 7.2 Perda de pacotes

```powershell
python client.py --servers 127.0.0.1:5000 --rtt 100 --loss 0.05 get teste_80MB.bin
```

`0.05` = 5 %. No fim aparecem as retransmissões:

```
  Retransmissoes         : 3239 (timeout: 195, rapidas: 3044)
  Taxa de perda observada: 5.38% (retransmissoes / pacotes)
  Taxa de perda emulada  : 5.11%
```

E os hashes continuam **iguais**: mesmo perdendo 5 % dos pacotes, o arquivo chega perfeito.

### 7.3 Ver as retransmissões acontecendo

Num download, **quem reenvia é o servidor** (é ele quem manda os dados). Então, para ver
cada retransmissão, ligue o **servidor** com `--verbose`. Desligue o servidor (Ctrl + C) e
ligue assim:

```powershell
python server.py --port 5000 --verbose
```

No cliente, use um arquivo pequeno para não encher a tela:

```powershell
python client.py --servers 127.0.0.1:5000 --loss 0.05 get teste_2MB.bin
```

Na janela do servidor aparecem linhas como:

```
[srv 127.0.0.1:52344] RETRANSMISSAO seq=87 (retransmissao rapida, tentativa 1)
[srv 127.0.0.1:52344] RETRANSMISSAO seq=412 (timeout, tentativa 2)
```

### 7.4 Dados corrompidos

```powershell
python client.py --servers 127.0.0.1:5000 --corrupt 0.03 get teste_80MB.bin
```

No fim aparece `Pacotes corrompidos descartados: ...` e mesmo assim `INTEGRIDADE OK`: o
checksum detectou os pacotes estragados, eles foram jogados fora e reenviados.

---

# Parte 8 — Tutorial: experimentos e gráficos

Esta é a parte que gera os números e gráficos do relatório. **Um único comando faz tudo.**

### 8.1 Antes de começar

- Feche servidores que estiverem abertos (Ctrl + C), para não disputar o processador.
- Tenha o matplotlib instalado (passo 5.3).
- Leva **uns 10 minutos**. Não use o computador para coisas pesadas enquanto roda.

### 8.2 Rodar

```powershell
cd "D:\redes 2\src"
```

```powershell
python experiments.py --janelas
```

O que o script faz sozinho:
1. cria o arquivo `teste_80MB.bin` (dados aleatórios), se não existir;
2. liga um servidor (porta 5100);
3. baixa o arquivo de 80 MB nos 4 cenários (25 ms/0 %, 100 ms/0 %, 100 ms/5 %, 400 ms/5 %);
4. `--janelas`: mede a velocidade com janelas de 1, 4, 16, 64, 256 e 1024 pacotes;
5. salva tabelas e gráficos.

A mini-CDN **não** faz parte deste script: ela exige duas máquinas reais
(`GUIA_DOIS_DISPOSITIVOS.md`).

Saída esperada (resumida):

```
Cenario 1: RTT 25 ms, perda 0% (Servidor/CDN proximo)
   cenario1_rep1: 26.46 MB/s, 3.2 s, 0 retx, hash OK=True
Cenario 2: RTT 100 ms, perda 0% (Brasil-EUA / nuvem internacional)
   cenario2_rep1: 7.07 MB/s, 11.9 s, 0 retx, hash OK=True
Cenario 3: RTT 100 ms, perda 5% (Brasil-EUA + Wi-Fi congestionado)
   cenario3_rep1: 1.39 MB/s, 60.2 s, 3214 retx, hash OK=True
Cenario 4: RTT 400 ms, perda 5% (Satelite GEO / enlace muito congestionado)
   cenario4_rep1: 0.53 MB/s, 157.1 s, 3313 retx, hash OK=True
...
Resultados em D:\redes 2\results
```

### 8.3 Onde ficam os resultados

Pasta `D:\redes 2\results`:

| Arquivo | O que é |
|---|---|
| `resultados.csv` | tabela com todos os números (abre no Excel), incluindo os hashes |
| `resultados.json` | os mesmos dados em outro formato |
| `grafico_throughput.png` | velocidade de cada cenário |
| `grafico_tempo.png` | tempo de cada download |
| `grafico_retransmissoes.png` | quantos pacotes foram reenviados |
| `grafico_rtt.png` | RTT configurado × medido |
| `grafico_perda.png` | perda configurada × perda real × retransmissões |
| `grafico_janela.png` | efeito do tamanho da janela |
| `runs\*.log` | a saída completa de cada download (serve de evidência) |

### 8.4 Variações úteis

Repetir cada cenário 3 vezes e usar a média (recomendado para o relatório; leva ~30 min):

```powershell
python experiments.py --reps 3 --janelas
```

Refazer só os gráficos, sem rodar nada de novo:

```powershell
python experiments.py --so-graficos
```


---

# Parte 9 — Tutorial: mini-CDN com duas máquinas

O enunciado (seção 6) exige **duas instâncias do servidor em máquinas diferentes**, com o
cliente medindo o RTT e escolhendo o menor. **Isto ainda não foi testado** com dois
computadores: precisa ser feito por vocês, antes da apresentação (para as evidências e
o relatório) e de novo ao vivo.

O passo a passo completo está no arquivo **`GUIA_DOIS_DISPOSITIVOS.md`**, na raiz do
projeto: rede, IPs, firewall, ligar os servidores, rodar o cliente, medir o impacto,
capturar no Wireshark e o que anotar para o relatório.

Resumo:

1. Máquina A e máquina B: `python server.py` (porta 5000; permitir no firewall).
2. Descobrir o IP de cada uma com `ipconfig`.
3. Na máquina do cliente: `python client.py --servers IP_A:5000,IP_B:5000 get teste_80MB.bin`
   → o cliente mede os dois, mostra a tabela e baixa do menor RTT.
4. Impacto: baixar de cada servidor separadamente e comparar velocidade e tempo.
5. Wireshark na placa de rede do cliente, filtro `rudptp.type == 7 || rudptp.type == 8 || rudptp.type == 1`.

---

# Parte 10 — Tutorial: capturas no Wireshark

O **Wireshark** é um programa que mostra cada pacote que passa pela rede. O enunciado
(seção 7) pede "capturas do Wireshark" com evidências de ACKs, de retransmissões e da
seleção do servidor.

**Já feito nesta máquina (14/12/2026):** Wireshark 4.6.10 e Npcap 1.90 instalados e
**três capturas reais**, com imagens, na pasta `capturas\`. O arquivo
`capturas\LEIAME_CAPTURAS.md` explica cada uma (veja a 10.5). **Falta** a captura da
seleção de servidor, que exige **duas máquinas de verdade** (`GUIA_DOIS_DISPOSITIVOS.md`).
Esta parte ensina a fazer tudo de novo em qualquer computador.

### 10.1 Instalar

1. Baixe em <https://www.wireshark.org/download.html> o **Windows x64 Installer**
   (o `.exe`; ele traz o Npcap junto).
2. Durante a instalação, aceite instalar o **Npcap** e, na tela do Npcap, **marque
   "Support loopback traffic"** (necessário para capturar quando cliente e servidor estão
   na mesma máquina).
3. Atenção: o instalador `.msi` (e o `winget install WiresharkFoundation.Wireshark`)
   **não** traz o Npcap. Nesse caso, instale o Npcap separado, baixando de
   <https://npcap.com/> (foi o que fizemos nesta máquina).

### 10.2 Instalar o nosso complemento (para o Wireshark entender o RUDP)

Sem isso, o Wireshark só mostra "UDP" e bytes sem sentido. Com ele, mostra
"DATA seq=123", "ACK ...", "[RETRANSMISSAO]".

1. Aperte **Windows + R**, digite `%APPDATA%\Wireshark` e Enter.
2. Se não existir, crie uma pasta chamada `plugins` ali dentro.
3. Copie o arquivo `D:\redes 2\wireshark\rudp.lua` para dentro de `plugins`.
4. Abra (ou reabra) o Wireshark. Para conferir: menu **Ajuda → Sobre o Wireshark → aba
   Plugins**: deve aparecer `rudp.lua`. O nosso protocolo aparece como **RUDP-TP** e o
   filtro é **`rudptp`**. (Não é `rudp`: o Wireshark já tem outro protocolo com esse nome.)
5. **Opcional, recomendado:** colunas com as portas de origem e destino. Como cliente e
   servidor no mesmo PC têm o mesmo IP (127.0.0.1), só as portas mostram quem é quem.
   Crie a pasta `%APPDATA%\Wireshark\profiles\TP_Redes`, copie para dentro dela o
   arquivo `D:\redes 2\wireshark\perfil_TP_Redes_preferences` **renomeado para
   `preferences`** (sem extensão) e, no Wireshark, escolha o perfil no canto inferior
   direito (**Perfil: TP_Redes**).

### 10.3 Começar a capturar

1. Na tela inicial do Wireshark, escolha a interface:
   - testes na mesma máquina (127.0.0.1): **Adapter for loopback traffic capture**;
   - testes entre máquinas: a placa de rede em uso (Wi-Fi ou Ethernet).
2. Dê dois cliques nela: a captura começa.
3. Na barra de filtro (em cima), digite `rudptp` e aperte Enter.
4. Rode o comando do cliente que quiser mostrar.
5. Para parar: botão quadrado vermelho.
6. Para salvar a captura: **Arquivo → Salvar como** (formato `.pcapng`).

Para os prints, use um arquivo pequeno (`teste_2MB.bin` ou `exemplo.txt`): 80 MB geram
mais de 100 mil pacotes.

### 10.4 Os prints que precisam ser feitos

| Print | Comando no cliente | Filtro no Wireshark | O que deve aparecer |
|---|---|---|---|
| 1. Conexão completa | `python client.py list` | `rudptp` | PING, PONG, SYN, SYN_ACK, DATA, ACK, FIN, FIN_ACK |
| 2. ACKs | `python client.py get teste_2MB.bin` | `rudptp.type == 4` | linhas `ACK seq=... ack=... win=...` |
| 3. Retransmissões | `python client.py --loss 0.05 get teste_2MB.bin` | `rudptp.retx == 1` | linhas `[RETRANSMISSAO] DATA seq=...` |
| 4. Mesmo pacote enviado duas vezes | (mesma captura do 3) | `rudptp.seq == 87` (troque pelo número de uma retransmissão) | o mesmo seq aparecendo 2 vezes |
| 5. Escolha do servidor | `python client.py --servers IP_A:5000,IP_B:5000 list` | `rudptp.type == 7 \|\| rudptp.type == 8` | PINGs indo para os dois servidores e os PONGs voltando; o tempo de resposta de cada um |
| 6. Detalhe do cabeçalho | qualquer | `rudptp` | clique num pacote e expanda "RUDP-TP" no painel de baixo: tipo, seq, ack, janela, tamanho, checksum |

Para ver o tempo entre PING e PONG: clique no PING e aperte **Ctrl + T** (*Set/Unset Time
Reference*), ou observe a coluna de tempo.

Para ver os campos do cabeçalho: clique num pacote e, no painel de baixo, clique na
setinha de **RUDP-TP** (e na de **Flags**, para ver "Retransmissao: True/False").

**Detalhe que pode aparecer e como explicar:** o simulador de perda fica **dentro do
cliente**. Um pacote "perdido" na **chegada** ao cliente **aparece** no Wireshark, mas o
nosso programa finge que não recebeu. Por isso, às vezes, o Wireshark mostra o servidor
reenviando um pacote que "parece" já ter chegado. Isso é esperado.

### 10.5 As capturas que já fizemos (pasta `capturas\`)

| Evidência | Arquivo da captura | Imagem | O que se vê |
|---|---|---|---|
| Conexão completa | `01_conexao_completa.pcapng` | `print_01_conexao_completa.png` | 5 PING/PONG, SYN/SYN_ACK, senha, LIST, FIN/FIN_ACK, e o cabeçalho decodificado |
| ACKs | `02_download_acks.pcapng` | `print_02_acks.png` | 1.511 DATA e 1.511 ACK (um para cada); detalhe de um ACK com o histórico 2, 3, 4 |
| Retransmissões | `03_retransmissoes.pcapng` | `print_03_retransmissoes.png` | 82 pacotes `[RETRANSMISSAO]` com 5% de perda; detalhe: "Retransmissao: True" |
| Mesmo pacote 2× | (a mesma do 3) | `print_03b_mesmo_seq_2x.png` | o seq=45 original (t=2,0185 s) e reenviado (t=2,0203 s) |
| Seleção do servidor | **ainda não feita** | — | exige duas máquinas: `GUIA_DOIS_DISPOSITIVOS.md` |

Para abrir: dê dois cliques no `.pcapng` (abre no Wireshark) e digite o filtro da tabela
da 10.4. Junto de cada captura está a saída do cliente (`*_cliente.txt`) e o log do
servidor (`servidor_5000.log`), que mostra o motivo de cada retransmissão.

Como usar na apresentação e no relatório: as imagens `print_*.png` vão no relatório. Na
apresentação, abra os `.pcapng` ao vivo ou capture de novo seguindo a 10.3.

**Ainda falta:** a captura da seleção do servidor com dois computadores
(`GUIA_DOIS_DISPOSITIVOS.md`), feita na placa de rede (Wi-Fi/Ethernet) da máquina cliente.

---

# Parte 11 — Os resultados que já obtivemos e o que eles significam

Medições feitas em 03/12/2026, numa máquina Windows 11, arquivo de 80 MB, janela de 512
pacotes. **Todos os downloads chegaram com o hash idêntico ao original**
(`112c85c22e540f967c0b06a3b737d18bb9f66c13c778a21348fa7dc45a2216d1`).

| Cenário | RTT | Perda | Velocidade | Tempo | Retransmissões |
|---|---|---|---|---|---|
| 1 | 25 ms | 0 % | **26,5 MB/s** | 3,2 s | 0 |
| 2 | 100 ms | 0 % | **7,1 MB/s** | 11,9 s | 0 |
| 3 | 100 ms | 5 % | **1,4 MB/s** | 60,2 s | 3.214 |
| 4 | 400 ms | 5 % | **0,53 MB/s** | 157 s | 3.313 |

**Como explicar cada salto (decore estas quatro frases):**

1. **Do 1 para o 2, o RTT ficou 4× maior e a velocidade caiu ~4×.** É a regra
   `velocidade ≈ janela ÷ RTT`: 512 pacotes × 1400 bytes ÷ 0,1 s = 7,2 MB/s (medimos 7,1).
2. **Do 2 para o 3, entrou 5 % de perda e a velocidade caiu ~5×.** Não cai "só 5 %"
   porque cada pacote perdido **trava a janela**: leva ~2 RTTs para perceber a perda e
   reenviar, e nesse tempo a janela enche e o remetente para. Com 512 pacotes por janela
   e 5 % de perda, há ~25 perdas em cada janela: trava o tempo todo.
3. **O 4 é o pior caso**: junta RTT alto (limite de 1,8 MB/s mesmo sem perda) com a perda.
4. **Perda:** a perda real aplicada foi ~5,1 % e a taxa de retransmissão ~5,3–5,5 %.
   A pequena diferença são retransmissões que também se perderam. Ou seja, **quase não há
   reenvio desnecessário**. E ~94 % das perdas foram recuperadas pela retransmissão rápida.

**Efeito da janela** (RTT 100 ms, sem perda, arquivo de 2 MB):

| Janela | 1 (Stop-and-Wait) | 4 | 16 | 64 | 256 | 1024 |
|---|---|---|---|---|---|---|
| Velocidade | 0,014 MB/s | 0,055 | 0,22 | 0,90 | 4,0 | 17,2 |
| Tempo | **152 s** | 38 s | 9,5 s | 2,3 s | 0,5 s | 0,1 s |

Frase para a apresentação: *"Com Stop-and-Wait, 2 MB levaram dois minutos e meio; com
janela de 64, 2 segundos. A velocidade cresce na mesma proporção da janela, como a teoria
prevê. Para 80 MB, Stop-and-Wait levaria uns 100 minutos."*

**Mini-CDN: ainda sem resultados.** Os números saem do teste com duas máquinas reais
(`GUIA_DOIS_DISPOSITIVOS.md`, que tem a tabela para preencher).

Respostas para o relatório:
1. **Qual servidor foi escolhido?** O de menor RTT medido. Qual foi (IP e ms) vocês anotam
   no teste com as duas máquinas.
2. **Qual o impacto?** Comparar velocidade e tempo baixando de cada servidor separadamente.
   A teoria (velocidade ≈ janela ÷ RTT) diz que o de menor RTT tende a ser mais rápido;
   os cenários 1 e 2 já mostram isso (25 ms → 26,5 MB/s; 100 ms → 7,1 MB/s). Numa rede
   local os dois RTTs podem ficar parecidos, e aí a diferença também fica pequena: isso
   é um resultado válido e deve ser relatado como foi medido.
3. **Relação com CDNs:** as CDNs (Akamai, Cloudflare etc.) têm servidores no mundo todo e
   precisam **mapear** cada usuário para um servidor bom. Fazem isso pelo **DNS** (o
   endereço devolvido depende de onde o usuário está), por **anycast** (vários servidores
   com o mesmo IP; a rede leva ao mais próximo) e por **medições de latência**, junto com a
   carga dos servidores. Nosso cliente faz a versão mais simples: **ele mesmo mede o RTT e
   escolhe**. A ideia central é a mesma: **conteúdo mais perto = RTT menor = mais rápido.**

---

# Parte 12 — Como conduzir a apresentação (roteiro com falas)

### 12.1 Um dia antes (checklist)

- [ ] Todos os 3 leram este guia inteiro e a Parte 13 (perguntas).
- [ ] Python instalado e testado nos notebooks que serão usados (Parte 5).
- [ ] Mini-CDN com duas máquinas **testada** em casa, na rede (ou hotspot) que será usada
      (Parte 9). Prints tirados.
- [ ] Captura da seleção de servidor com duas máquinas (Parte 9 e 10); as outras
      capturas já estão em `capturas\`. Wireshark com o plugin instalado no notebook da
      demonstração.
- [ ] Gráficos de `results\` abertos ou colados nos slides.
- [ ] Um **plano B**: prints de tudo, caso a rede da sala não funcione no dia.
- [ ] Hotspot de celular combinado (redes de universidade costumam bloquear a comunicação
      entre notebooks).

### 12.2 Slides sugeridos (simples, 10 slides)

1. Título, nomes, disciplina.
2. Objetivo: transferência confiável sobre UDP, inspirada no QUIC.
3. Arquitetura em camadas (figura da Parte 4.1).
4. O cabeçalho de 18 bytes (tabela da Parte 4.2).
5. Como garantimos a entrega: numeração, ACK, janela, retransmissão (exemplo da Parte 4.5).
6. Timeout adaptativo, checksum CRC-32 e hash SHA-256.
7. Resultados: gráfico de throughput dos 4 cenários + a tabela.
8. Gráfico da janela (Stop-and-Wait × janela deslizante).
9. Mini-CDN: como escolhe + gráfico + relação com CDNs.
10. Limitações e melhorias.

### 12.3 Divisão entre os 3 integrantes

| Pessoa | Parte | Tempo |
|---|---|---|
| **Integrante 1** | objetivo, camadas, cabeçalho, aplicação (senha/list/get/put) | ~5 min |
| **Integrante 2** | entrega confiável: janela, ACK, perda, timeout, checksum, hash | ~5 min |
| **Integrante 3** | demonstração ao vivo, resultados, mini-CDN, Wireshark | ~7 min |

**Mesmo com a divisão, todos devem saber explicar tudo**: o professor pode perguntar
qualquer coisa a qualquer um.

### 12.4 Roteiro com falas (adapte com suas palavras)

**1. Abertura (Integrante 1, ~1 min)**
> "Nosso trabalho é um sistema de transferência de arquivos que usa UDP. Como o UDP não
> garante nada (pacotes podem se perder, chegar fora de ordem ou estragados), nós
> implementamos na própria aplicação um protocolo confiável, que chamamos de RUDP. É a
> mesma ideia do QUIC, que roda sobre UDP e é a base do HTTP/3. Fizemos em Python, só com
> a biblioteca padrão."

**2. Arquitetura (Integrante 1, ~1 min)** — slide das camadas
> "São três camadas. Embaixo, o UDP. No meio, o nosso protocolo de transporte, no arquivo
> connection.py: ele numera os pacotes, confirma, reenvia o que se perde e entrega em
> ordem. Em cima, a aplicação de arquivos: senha, listar, baixar e enviar. A aplicação não
> sabe nada de perdas: ela só manda e recebe bytes, como faria com o TCP."

**3. Cabeçalho (Integrante 1, ~2 min)** — slide do cabeçalho
> "Todo pacote tem um cabeçalho de 18 bytes: tipo da mensagem; flags, que marcam
> retransmissão; número de sequência; ACK cumulativo; janela anunciada, para o controle de
> fluxo; tamanho dos dados; e um checksum CRC-32. Cada pacote leva até 1400 bytes de dados
> para caber nos 1500 bytes da Ethernet sem fragmentar."

**4. Aplicação (Integrante 1, ~1 min)**
> "Na aplicação, o cliente primeiro manda a senha. Sem senha correta, nenhum comando
> funciona, e senha errada derruba a conexão. Depois pode listar, baixar e enviar. No fim
> de cada transferência, comparamos o hash SHA-256 do arquivo original com o do recebido."

**5. Confiabilidade (Integrante 2, ~5 min)** — slides 5 e 6
> "Para garantir a entrega usamos janela deslizante com repetição seletiva. O remetente
> pode ter até 512 pacotes enviados sem confirmação. Para cada pacote que chega, o
> receptor manda um ACK dizendo qual pacote chegou e até onde já tem tudo em ordem."
>
> "Detectamos perda de dois jeitos: se chegaram confirmações de 3 pacotes posteriores e
> não deste, ele se perdeu e reenviamos na hora, como o QUIC e o TCP fazem; e se o tempo
> limite estoura, reenviamos. Só reenviamos o pacote perdido, não a janela toda."
>
> "O receptor guarda os pacotes que chegam fora de ordem e só entrega à aplicação em
> ordem."
>
> "O tempo limite não é fixo: medimos o RTT continuamente e calculamos com a fórmula do
> TCP: média mais quatro vezes a variação. Se o mesmo pacote precisa ser reenviado de novo,
> o tempo dobra; depois de 12 tentativas, desistimos e avisamos falha de comunicação."
>
> "Para dados estragados: cada pacote tem CRC-32; se não bater, descartamos e ele é
> reenviado. E o arquivo inteiro é conferido com SHA-256."

**6. Demonstração ao vivo (Integrante 3, ~4 min)**

Prepare antes: servidores ligados nas máquinas A e B; Wireshark aberto capturando com o
filtro `rudptp`; uma janela de PowerShell no cliente, já na pasta `src`.

| Passo | Comando | O que falar |
|---|---|---|
| 1 | `python client.py --servers IP_A:5000,IP_B:5000` | "O cliente mede o RTT dos dois servidores com PING e escolhe o menor." (mostrar a tabela e a escolha) |
| 2 | `list` | "Lista de arquivos do servidor." |
| 3 | `get teste_80MB.bin` | "Download de 80 MB. Vejam: hash original e recebido são iguais." |
| 4 | `put "caminho\de\um\arquivo"` | "Upload: o servidor confere o hash e confirma." |
| 5 | `quit`, depois `python client.py --servers IP_A:5000 --password errada list` | "Senha errada: conexão recusada." |
| 6 | `python client.py --servers IP_A:5000 --loss 0.05 get teste_2MB.bin` (com o servidor A em `--verbose`) | "Simulando 5 % de perda: no servidor aparecem as retransmissões, e mesmo assim o hash confere." |
| 7 | Wireshark com filtro `rudptp.retx == 1` | "Aqui as retransmissões na rede, com o nosso cabeçalho decodificado." |

**7. Resultados (Integrante 3, ~2 min)** — slides 7 e 8
> "Rodamos os 4 cenários com 80 MB. Sem perda, a velocidade é limitada por janela dividida
> pelo RTT: de 25 para 100 ms ela caiu de 26 para 7 MB/s, quatro vezes. Com 5 % de perda
> caiu para 1,4 MB/s, porque cada perda trava a janela por uns dois RTTs. No satélite,
> 400 ms com perda, ficou em 0,5 MB/s. A taxa de retransmissão ficou muito perto da perda
> real, então quase não fazemos reenvio desnecessário. E no gráfico da janela dá para ver
> que com Stop-and-Wait seria centenas de vezes mais lento."

**8. Mini-CDN (Integrante 3, ~1 min)** — slide 9
> "O cliente mediu os dois servidores, escolheu o de menor RTT e [dizer o resultado medido
> nas duas máquinas: qual servidor, RTTs e velocidades]. É a versão simples do que as CDNs fazem com DNS, anycast e medições: levar o usuário ao
> servidor mais perto."

**9. Limitações e encerramento (qualquer um, ~1 min)** — slide 10
> "Limitações: não temos controle de congestionamento (a janela é fixa), a senha vai em
> texto puro e o desempenho é limitado pelo Python. Como melhorias, poderíamos implementar
> controle de congestionamento como o do TCP, criptografia e as funções do QUIC. Obrigado."

### 12.5 Se algo der errado na hora

| Problema | O que fazer |
|---|---|
| As máquinas não se enxergam na rede da sala | usar o hotspot do celular (ver `GUIA_DOIS_DISPOSITIVOS.md`, problemas comuns); mostrar as evidências do teste feito antes |
| Firewall bloqueando | Parte 15 |
| Demorou demais | usar `teste_2MB.bin` em vez do de 80 MB |
| Esqueceu um comando | este guia aberto no notebook |

---

# Parte 13 — Perguntas que o professor pode fazer (com respostas)

**Por que usar UDP e não TCP?**
Porque o objetivo do trabalho é implementar a confiabilidade nós mesmos, como o QUIC
faz. A vantagem real é poder mudar o protocolo sem mexer no sistema operacional.

**O que acontece quando um pacote se perde?**
O receptor não confirma aquele número. Quando o remetente recebe confirmação de 3 pacotes
posteriores, reenvia na hora (retransmissão rápida). Se nem isso acontecer, o timeout
dispara e ele reenvia. O receptor guarda os pacotes seguintes e entrega tudo em ordem
quando o perdido chega.

**E se o ACK se perder?**
Cada ACK repete os 3 últimos números recebidos e também diz até onde tudo chegou em
ordem, então o seguinte cobre o perdido. Se mesmo assim o remetente reenviar, o receptor
vê que é repetido, descarta e confirma de novo.

**E se chegar um pacote duplicado?**
Número menor que o esperado ou já guardado → é duplicado: descartado e confirmado de novo.

**E se chegar estragado?**
O checksum CRC-32 não confere → descartado sem confirmação → o remetente reenvia. No final,
o SHA-256 confirma que o arquivo está perfeito.

**Como garantem a ordem?**
Pelo número de sequência. O receptor guarda os que chegam adiantados e só entrega à
aplicação o próximo número esperado.

**O que é janela deslizante? Qual o tamanho da de vocês?**
É o número de pacotes que podem ser enviados sem esperar confirmação; ela "desliza" para
a frente conforme as confirmações chegam. A nossa é de 512 pacotes (cerca de 700 KB) e
pode ser mudada com `--window`.

**Por que 512?**
É suficiente para encher um RTT de 25 ms a ~28 MB/s, que é perto do máximo que o Python
consegue processar na nossa máquina.

**Diferença entre Selective Repeat, Go-Back-N e Stop-and-Wait?**
Stop-and-Wait: 1 pacote por vez, muito lento. Go-Back-N: vários pacotes, mas o receptor
descarta os fora de ordem e, numa perda, reenvia-se a janela toda. Selective Repeat (o
nosso): o receptor guarda os fora de ordem e só o perdido é reenviado. Com 5 % de perda e
janela de 512, o Go-Back-N reenviaria quase tudo.

**Como é calculado o timeout?**
Como no TCP (RFC 6298): média suavizada do RTT mais 4 vezes a variação, com mínimo de
200 ms e máximo de 5 s; dobra a cada nova tentativa do mesmo pacote; não usamos o RTT de
pacotes reenviados para não confundir a medida (algoritmo de Karn).

**O que é a janela anunciada?**
É o espaço livre no buffer do receptor, enviado em todo pacote. O remetente nunca manda
mais do que isso. Chama-se controle de fluxo.

**Vocês fazem controle de congestionamento?**
Não. Fazemos controle de **fluxo** (proteger o receptor), não de **congestionamento**
(proteger a rede). A janela é fixa. É uma limitação; a melhoria seria algo como o TCP
Reno/CUBIC ou o BBR.

**Por que a velocidade cai tanto com perda?**
Porque cada perda trava o início da janela até o pacote ser reenviado e confirmado (cerca
de 2 RTTs). Nesse tempo a janela enche e o remetente para. Com 5 % de perda há cerca de 25
perdas por janela.

**Por que a taxa de retransmissão é um pouco maior que 5 %?**
Porque as retransmissões também podem se perder (5 % delas) e precisam ser reenviadas.

**Como vocês simularam o atraso e a perda?**
No próprio programa (arquivo netem.py), como o enunciado permite: cada pacote espera metade
do RTT na ida e metade na volta, e é descartado com a probabilidade escolhida.

**Como o cliente escolhe o servidor?**
Manda 5 PINGs para cada um, pega a mediana do tempo de resposta e escolhe o menor.

**Como o servidor atende vários clientes?**
Um único socket recebe tudo; o servidor identifica cada cliente pelo IP e porta e passa os
pacotes para a sessão daquele cliente, que roda numa thread própria.

**O que acontece se o servidor cair no meio?**
O cliente reenvia com tempo cada vez maior; se ficar 20 segundos sem receber nada, ou
após 12 tentativas do mesmo pacote, desiste com mensagem de erro e apaga o arquivo
incompleto.

**A senha é segura?**
Não: vai em texto puro e aparece no Wireshark. O enunciado pede autenticação simples.
Melhoria: criptografia, como o TLS 1.3 que o QUIC usa.

**Onde estão o hash original e o recebido?**
O cliente mostra os dois em todo download e upload, e eles ficam salvos no
`results/resultados.csv`.

**Qual a relação com o QUIC?**
Ambos rodam sobre UDP e fazem a confiabilidade no programa: números de pacote, ACKs com
informação de vários pacotes, detecção de perda por limiar de 3 pacotes e por tempo,
timeout baseado no RTT medido. O QUIC tem a mais: criptografia obrigatória, vários fluxos
na mesma conexão, conexão em 0-RTT, migração de conexão e controle de congestionamento.

**Por que 1400 bytes por pacote?**
Para o pacote inteiro (1446 bytes com os cabeçalhos) caber no limite de 1500 bytes da
Ethernet e não ser fragmentado.

**Qual arquivo do código faz o quê?** (ver tabela da Parte 3.3)
`connection.py` é o coração (confiabilidade); `protocol.py` o cabeçalho; `server.py` e
`client.py` os programas; `netem.py` o simulador; `experiments.py` os experimentos.

---

# Parte 14 — Decisões que tomamos e o que ainda falta

O enunciado deixa várias escolhas para o grupo. Estas foram as nossas (e por quê), para
vocês saberem defender:

| Ponto em aberto no enunciado | Nossa escolha | Motivo |
|---|---|---|
| Linguagem | Python 3 | livre escolha; fácil de ler e explicar |
| Tipo de janela | Selective Repeat | melhor desempenho com perda |
| Campos do cabeçalho ("exemplos") | os 6 exemplos + flags | a flag marca retransmissões no Wireshark |
| Tipo de checksum | CRC-32 | bem mais forte que o checksum de 16 bits do UDP |
| Tamanhos e tempos | janela 512, pacote 1400 B, timeout mín. 200 ms, 12 tentativas, 20 s sem resposta | valores usuais; 1400 vem do limite da Ethernet |
| Como simular a rede | dentro do programa, no cliente | o enunciado permite; funciona em qualquer sistema |
| "5 % de perda" | aplicada nos dois sentidos (dados e ACKs) | mais parecido com uma rede real (é uma interpretação) |
| Como medir a taxa de perda | retransmissões ÷ pacotes, e a perda real aplicada | o enunciado não define |
| Escolha do servidor | mediana de 5 PINGs | o enunciado só diz "medir o RTT" |
| Autenticação | uma senha fixa, texto puro; errou, cai | o enunciado pede "simples" |
| Repetições dos experimentos | 1 por cenário | para o relatório, recomendamos `--reps 3` |

Coisas a mais que fizemos (não pedidas diretamente): retransmissão rápida, ACK que repete
os 3 últimos números, KEEPALIVE, RST, simulação de corrupção, varredura do tamanho da
janela e o complemento do Wireshark. Os quatro primeiros servem para cumprir "detecção de
perdas" e "detecção de falhas" com bom desempenho.

**O que ainda falta (tarefa do grupo):**
1. **Mini-CDN em duas máquinas reais** (`GUIA_DOIS_DISPOSITIVOS.md`) e os prints.
2. **Captura do Wireshark da seleção de servidor com duas máquinas** (mesmo guia). As
   capturas de ACKs e retransmissões já estão feitas em `capturas\`.
3. **Relatório no modelo SBC** (pode usar este guia, o `DOCUMENTO_EXPLICATIVO.md`, os
   gráficos e o `resultados.csv`).
4. Recomendado: rodar `python experiments.py --reps 3 --janelas` para ter médias.
5. Bônus restantes, se quiserem (opcional): funcionalidades do QUIC e nuvem. O dashboard já está feito.

---

# Parte 15 — Problemas comuns e como resolver

| Problema | Causa provável | Solução |
|---|---|---|
| `python` não é reconhecido / abre a Microsoft Store | Python não instalado ou fora do PATH | reinstale marcando "Add python.exe to PATH" (Parte 5.2); ou use `py` no lugar de `python` |
| `can't open file 'server.py'` | PowerShell fora da pasta `src` | `cd "D:\redes 2\src"` |
| `ERRO: nao foi possivel abrir a porta UDP 5000` | outro programa (ou outro servidor seu) já usa a porta | feche o outro servidor, ou use `--port 5001` (e no cliente `--servers 127.0.0.1:5001`) |
| `SEM RESPOSTA (servidor fora do ar?)` | servidor desligado, IP/porta errados ou firewall | confira se o servidor está rodando, o IP (`ipconfig`) e a porta; veja a linha do firewall abaixo |
| Cliente em outra máquina não encontra o servidor | Firewall do Windows bloqueando | na máquina do servidor: Iniciar → "Firewall do Windows Defender" → "Permitir um aplicativo" → marque o Python em Privada e Pública. Ou rode o servidor de novo e aceite o aviso |
| `ping` entre as máquinas não responde | rede bloqueia comunicação entre dispositivos (comum em universidade) ou o ping está bloqueado no firewall | use o hotspot do celular ou um roteador próprio; o ping pode falhar mesmo com o nosso programa funcionando: teste o cliente assim mesmo |
| `autenticacao falhou: senha incorreta` | senhas diferentes no servidor e no cliente | use a mesma `--password` nos dois (padrão `redes2`) |
| `No module named matplotlib` | matplotlib não instalado | `python -m pip install matplotlib` |
| Wireshark não mostra pacotes locais | Npcap sem suporte a loopback ou interface errada | reinstale o Npcap marcando loopback; capture em "Adapter for loopback traffic capture" |
| Wireshark mostra só "UDP" | complemento não instalado | Parte 10.2 |
| Filtro `rudptp` fica vermelho | plugin não carregou | confira a aba Plugins (Parte 10.2); reabra o Wireshark |
| Aviso "there cannot be two protocols with the same name" | versão antiga do `rudp.lua` (nome `rudp`) | copie de novo o `rudp.lua` atual da pasta `wireshark` |
| Download muito lento | simulação ligada (`--rtt`/`--loss`) ou arquivo grande | normal; use `teste_2MB.bin` para testes rápidos |
| `nenhum pacote recebido ha 20 s` | o servidor caiu ou a rede caiu | ligue o servidor de novo e repita |

---

# Parte 16 — Folha de cola (decorar antes da apresentação)

1. **O quê:** transferência de arquivos confiável sobre **UDP**, ideia do **QUIC**, em **Python**.
2. **Camadas:** aplicação (senha, list, get, put, SHA-256) → **RUDP** (`connection.py`) → UDP.
3. **Cabeçalho de 18 bytes:** tipo, flags, seq, ack, janela, tamanho, checksum CRC-32. Dados até **1400 bytes** (cabe na Ethernet).
4. **Janela deslizante Selective Repeat**, **512 pacotes**; só o perdido é reenviado.
5. **ACK** = "recebi o X" + "tenho tudo até Y" + repete os 3 últimos.
6. **Perda detectada** por **3 pacotes posteriores confirmados** (rápida) ou **timeout**.
7. **Timeout = média do RTT + 4 × variação** (RFC 6298), dobra a cada nova tentativa, desiste após 12.
8. **Estragado:** CRC-32 por pacote → descarta e reenvia; **SHA-256** no arquivo inteiro.
9. **Regra de ouro:** velocidade ≈ **janela ÷ RTT**. RTT 4× maior → 4× mais lento.
10. **Resultados:** 26,5 → 7,1 → 1,4 → 0,53 MB/s nos cenários 1 a 4; todos com hash igual; retransmissão ≈ perda real.
11. **Perda derruba muito** porque trava a janela por ~2 RTTs a cada perda.
12. **Mini-CDN:** 5 PINGs, mediana, escolhe o menor RTT; impacto medido nas duas máquinas; CDNs fazem isso com DNS/anycast/medições.
13. **Limitações:** sem controle de congestionamento, senha em texto puro, limite do Python.

---

# Parte 17 — Bônus: o dashboard web

O enunciado oferece até 10 pontos de bônus (seção 8). Fizemos o **Dashboard Web**: uma
página que mostra **RTT, throughput, perdas, retransmissões e janela atual** enquanto
uma transferência acontece.

### 17.1 O que é, em palavras simples

É uma página de monitoramento, parecida com as de ferramentas de rede. O programa
(servidor ou cliente) abre uma porta de web (HTTP) no próprio computador. O navegador
pede os números a cada meio segundo e desenha os gráficos. Não precisa de internet nem de
instalar nada.

### 17.2 Como mostrar na apresentação

1. Abra um PowerShell na pasta `src` e ligue o servidor com o painel:

   ```powershell
   python server.py --dashboard
   ```

2. No navegador, abra `http://localhost:8080`. Aparece a página vazia, com "sem conexões".
3. Num segundo PowerShell, faça um download lento, com atraso e perda:

   ```powershell
   python client.py --rtt 100 --loss 0.05 get teste_80MB.bin
   ```

4. Volte ao navegador: os cartões e gráficos se mexem. Dura cerca de 1 minuto.

### 17.3 Como ler cada parte (para explicar ao professor)

| Parte da página | O que significa |
|---|---|
| **RTT suavizado** | o tempo de ida e volta médio, medido pelo servidor com os ACKs. Perto do RTT configurado (100 ms) |
| **RTO** (linha tracejada) | o tempo que o servidor espera antes de reenviar um pacote sem ACK |
| **Throughput** | velocidade da transferência, a cada 0,5 s. Oscila porque cada perda trava a janela |
| **Janela de envio** | quantos pacotes podem estar no ar de uma vez (512, fixo) |
| **Pacotes em voo** | quantos estão no ar agora, esperando ACK. Fica colado na janela (512) quando a rede é o gargalo |
| **Retransmissões** | quantos pacotes foram reenviados, separados em timeout e retransmissão rápida |
| **Taxa de perda estimada** | retransmissões ÷ pacotes enviados. Com 5 % de perda emulada fica perto de 5 % (nos nossos testes, 5,3 %) |

### 17.4 Cuidados e honestidade

- **Os números são reais:** vêm dos mesmos contadores usados nos experimentos. A página
  só desenha.
- **A janela não muda sozinha:** o nosso protocolo não tem controle de congestionamento.
  Se o professor perguntar "por que a janela fica reta?", é essa a resposta (já está nas
  limitações). O que varia é o número de pacotes em voo.
- **Quem mede o quê:** RTT, perdas e retransmissões são medidos por **quem envia** os
  dados. Num download, o servidor envia, então olhe o painel do **servidor**. O painel do
  cliente (`python client.py --dashboard ...`) mostra a vazão e os contadores de recepção
  (duplicados, fora de ordem, descartados por CRC) e é o certo para ver um **upload**.
- **Taxa de perda** é uma estimativa (inclui retransmissões desnecessárias).
- No cliente, o painel continua no ar depois do comando; **Ctrl + C** encerra.

### 17.5 Onde está o código

`src/dashboard.py` (a thread que lê os contadores e o servidor HTTP) e
`src/dashboard.html` (a página). Explicação técnica: `DOCUMENTO_EXPLICATIVO.md`, seção 23.

