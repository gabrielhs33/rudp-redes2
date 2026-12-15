# Mini-CDN com duas máquinas reais: resultados (15/12/2026)

Material para o relatório (seções 6 e 7 do enunciado). Todos os números abaixo foram
medidos. As capturas, os prints e as saídas completas dos comandos **não são publicados
no repositório**: ficam com o grupo e as imagens estão no relatório.

## 1. Montagem

| | Máquina 1 (PC) | Máquina 2 (notebook) |
|---|---|---|
| Papel | servidor A, cliente e Wireshark | servidor B |
| Sistema | Windows 11, Python 3.14.2 | Linux (Arch), Python 3.14.10 |
| Conexão | cabo (Ethernet) | Wi-Fi |
| IP | 192.168.0.5 | 192.168.0.10 |

Os dois no mesmo roteador (192.168.0.1). O código rodou **sem nenhuma alteração** nos
dois sistemas. Sem emulação de rede, salvo quando indicado.

Arquivo de teste: `teste_cdn_80MB.bin` (80 MB), idêntico nas duas máquinas
(SHA-256 `5ae2a8896f9eb5f11a84c1dd2a6510b22a8675b02f6c299811a8ee9d630c9aaa`).

## 2. Qual servidor foi escolhido?

| Servidor | RTT mediano (PING) |
|---|---|
| A, 192.168.0.5 (mesma máquina do cliente) | **0,1 ms** (min 0,1; máx 0,2) |
| B, 192.168.0.10 (notebook, Wi-Fi) | 2,7 ms (min 2,5; máx 3,6) |

**Escolhido: A**, nas duas ordens da lista (`B,A` e `A,B`): vale o menor RTT, não a
posição.

**Limitação a declarar:** com 2 computadores, o servidor A está na própria máquina do
cliente, então a escolha é previsível. Com um terceiro computador só como cliente, os
dois servidores seriam alcançados pela rede.

## 3. Qual o impacto no desempenho?

Download do mesmo arquivo de 80 MB, de cada servidor separadamente:

| Servidor | Execução | Tempo | Throughput | Retransmissões | Hash |
|---|---|---|---|---|---|
| A | 1 | 3,15 s | 26,64 MB/s | 0 | igual |
| A | 2 | 3,41 s | 24,62 MB/s | 0 | igual |
| A | 3 | 3,38 s | 24,84 MB/s | 0 | igual |
| **A (média)** | | **3,31 s** | **25,37 MB/s** | 0 | |
| B | 1 | 14,39 s | 5,83 MB/s | 147 | igual |
| B | 2 | 16,08 s | 5,22 MB/s | 497 | igual |
| B | 3 | 14,51 s | 5,78 MB/s | 91 | igual |
| **B (média)** | | **14,99 s** | **5,61 MB/s** | 245 | |

O servidor escolhido (A) entregou cerca de **4,5 vezes mais throughput**. Atenção ao
interpretar: a comparação é entre tráfego local (dentro do PC) e a rede Wi-Fi, e não
entre dois servidores remotos.

## 4. Achado: retransmissões desnecessárias no Wi-Fi

Sem perda emulada, todas as retransmissões nos downloads de B foram **por timeout**.
Num 4º download, o receptor contou **229 pacotes duplicados para 229 retransmissões**
: os originais tinham chegado. Nada se perdeu; o
Wi-Fi atrasou pacotes além do tempo limite (mínimo de 200 ms).

No **upload** de 80 MB do PC para B: 22,76 s,
3,68 MB/s e **8.439 retransmissões** (8.411 por timeout). Indício de que também eram
desnecessárias: o PC recebeu 68.322 ACKs para 60.162 pacotes de dados, cerca de 8.160 a
mais, e o receptor manda um ACK para cada chegada, inclusive repetida. A contagem de
duplicados no receptor não foi feita nesse caso.

**Consequência:** a "taxa de perda observada" (retransmissões ÷ pacotes) **superestima**
a perda real em Wi-Fi. **Melhorias possíveis:** timeout mínimo maior ou adaptativo à
variação do atraso, e controle de congestionamento (a janela fixa de 512 pacotes enche a
fila do Wi-Fi e aumenta o RTT de cerca de 3 ms para mais de 100 ms).

## 5. Capturas do Wireshark entre as duas máquinas

| Evidência | O que foi visto |
|---|---|
| Seleção do servidor | 5 PING/PONG com cada servidor; o SYN vai só para o escolhido |
| ACKs | 1.567 DATA e 1.567 ACK, com o histórico redundante |
| Retransmissões (5 % de perda emulada no cliente) | 71: 4 por timeout e 67 rápidas |

A captura dos ACKs também tem 56 retransmissões, mesmo sem perda emulada (atrasos do
Wi-Fi, como na seção 4). O tráfego até o servidor A passa pela interface de loopback e o
até o servidor B pela placa de rede: as duas foram capturadas juntas e ordenadas por
horário.

## 6. Testes de erro contra o servidor no notebook

| Teste | Resultado |
|---|---|
| Senha errada | `ERRO: autenticacao falhou: senha incorreta` |
| Arquivo inexistente | `ERRO: arquivo nao encontrado` |
| 3 % dos pacotes corrompidos | arquivo chegou íntegro (hash igual) |
| Um dos servidores fora do ar | `SEM RESPOSTA`, e o cliente usou o outro |

## 7. Dashboard (bônus)

O painel foi usado nas duas situações: no cliente, após o upload de 80 MB pela rede real
para o notebook; e no servidor, após um download com 100 ms de RTT e 5 % de perda
emulados.

## 8. Relação com o mapeamento das CDNs

Ver `DOCUMENTO_EXPLICATIVO.md`, seção 17.3.
