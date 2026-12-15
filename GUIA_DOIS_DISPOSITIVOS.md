# Guia: mini-CDN com dois computadores reais

Este guia cobre a **seção 6 (Mini-CDN)** do enunciado e a parte da **seção 7** sobre a
"evidência do processo de seleção do servidor". Siga na ordem, sem pular passos.

> **Situação:** testado em **15/12/2026** com um PC (Windows 11, cabo) e um notebook
> (Arch Linux, Wi-Fi) no mesmo roteador, **sem alterar o código**. Os resultados estão em
> [`RESULTADOS_2_MAQUINAS.md`](RESULTADOS_2_MAQUINAS.md). Este guia
> serve para refazer o teste, por exemplo na apresentação.
>
> **Cuidado que vimos na prática:** confira se os dois IPs começam igual. O notebook
> estava no Wi-Fi de outro aparelho (IP `10.x`) e não alcançava o PC (`192.168.0.x`).

---

## 1. O que o enunciado pede

> "Cada grupo deverá executar duas instâncias do servidor em máquinas diferentes. O
> cliente deverá medir o RTT para os servidores e selecionar automaticamente aquele que
> apresentar menor atraso."

O relatório precisa responder:

1. **Qual servidor foi escolhido?**
2. **Qual o impacto no desempenho?**
3. **Como esse mecanismo se relaciona com o processo de mapeamento usado por CDNs?**

E a seção 7 pede **evidências do processo de seleção do servidor** (capturas do
Wireshark).

### Como o nosso cliente escolhe

1. Recebe a lista de servidores: `--servers IP_A:5000,IP_B:5000`.
2. Manda **5 PINGs** para cada servidor. O servidor devolve cada um na hora, como
   **PONG**.
3. RTT de cada PING = horário da chegada do PONG − horário do envio do PING.
4. Usa a **mediana** das 5 medidas. Um PING sem resposta em 2 s conta como perdido.
5. Conecta (SYN) **só** no servidor de menor RTT mediano. Servidor que não responde é
   ignorado.

---

## 2. O que vocês precisam

### Computadores

**Configuração recomendada: 3 computadores.**

| Papel | Computador | O que roda |
|---|---|---|
| Servidor A | computador 1 | `python server.py` |
| Servidor B | computador 2 | `python server.py` |
| Cliente | computador 3 | `python client.py --servers ...` e o Wireshark |

**Com só 2 computadores:** o computador 2 roda o servidor B **e** o cliente. Os dois
servidores continuam em máquinas diferentes, como o enunciado pede. Mas o RTT até o
servidor da própria máquina é quase zero, então o cliente **sempre** escolherá o
servidor B. O resultado é válido, só que previsível: se usarem 2 computadores, digam
isso no relatório.

### Rede

- **Os três precisam estar na mesma rede** (o mesmo Wi-Fi ou roteador).
- **Redes de universidade (inclusive eduroam) costumam bloquear a comunicação entre
  computadores** ("isolamento de clientes"). Use o **roteador de casa** ou o
  **hotspot (roteador) do celular** de alguém, e conecte os três computadores nele.
- Desligue **VPNs** durante o teste.

### Em cada computador

1. **Python 3.8+** instalado (README, seção 2.1).
2. **O projeto** baixado (README, seção 2.3).
3. Nos computadores **servidores (A e B)**: o arquivo de teste na pasta `server_files`.
   Rode, dentro da pasta `src`:

   ```powershell
   python -c "import os; f=open(r'..\server_files\teste_80MB.bin','wb'); [f.write(os.urandom(1048576)) for _ in range(80)]; f.close()"
   ```

   Para comparar o hash, o melhor é ter **o mesmo arquivo nos dois servidores**: crie
   no A e copie para o `server_files` do B (pen drive, por exemplo). Criando
   separado, os hashes de A e B serão diferentes, mas cada download continua sendo
   conferido contra o hash do servidor de onde veio.
4. No computador **cliente**: o **Wireshark** com o nosso plugin (README, seção 2.4).

---

## 3. Descobrir o IP dos servidores

Em **cada servidor (A e B)**, abra o PowerShell e rode:

```powershell
ipconfig
```

Procure o bloco da placa em uso, **Adaptador de Rede sem Fio Wi-Fi** ou **Adaptador
Ethernet**, e a linha **Endereço IPv4**. Por exemplo:

```
Adaptador de Rede sem Fio Wi-Fi:
   Endereço IPv4. . . . . . . .  . . . . . . . : 192.168.0.15
```

Anote:

| | IP |
|---|---|
| Servidor A | ______________ |
| Servidor B | ______________ |

(Linux: `ip addr`; macOS: `ipconfig getifaddr en0`.)

Os dois IPs devem começar igual (por exemplo, `192.168.0.x` e `192.168.0.y`). Se um começa
com `192.168.0.` e o outro com `10.0.0.`, eles estão em redes diferentes: volte à seção 2.

---

## 4. Liberar o firewall nos servidores

O Windows bloqueia conexões que chegam de outros computadores. Em **A e B**:

1. Na primeira vez que rodar `python server.py` (seção 5), aparece a janela do
   **Firewall do Windows Defender**. Clique em **Permitir acesso**.
2. Se a rede estiver como **Pública**, marque também **Redes públicas** nessa janela,
   **ou** mude a rede para **Privada**: **Configurações → Rede e Internet → Wi-Fi** (ou
   Ethernet) **→** clique no nome da rede **→ Tipo de perfil de rede: Privada**.

**Se a janela não apareceu, ou se clicaram em "Cancelar":** abra o PowerShell **como
administrador** (botão direito no menu Iniciar → **Terminal (Administrador)**) e libere
a porta UDP 5000:

```powershell
New-NetFirewallRule -DisplayName "TP Redes RUDP" -Direction Inbound -Protocol UDP -LocalPort 5000 -Action Allow
```

Depois do trabalho, para remover essa regra (também como administrador):

```powershell
Remove-NetFirewallRule -DisplayName "TP Redes RUDP"
```

(Linux com ufw: `sudo ufw allow 5000/udp`. macOS: aceite o aviso "permitir conexões
de entrada" para o Python.)

**Antivírus de terceiros** (Avast, Kaspersky etc.) podem ter firewall próprio: se nada
funcionar, liberem o Python nele também.

---

## 5. Ligar os dois servidores

Em **A** e em **B**, na pasta `src`:

```powershell
python server.py --verbose
```

Saída esperada:

```
Servidor RUDP ouvindo em 0.0.0.0:5000
Pasta de arquivos: ...\server_files
```

Deixe os dois rodando. Cada conexão que chegar aparece nessa janela (por exemplo,
`192.168.0.30:51234 conectado`). Isso também serve de evidência de qual servidor
atendeu o cliente.

---

## 6. Testar cada servidor separadamente

No **cliente**, na pasta `src` (troque pelos IPs anotados):

```powershell
python client.py --servers 192.168.0.15:5000 list
```

```powershell
python client.py --servers 192.168.0.22:5000 list
```

Cada um deve mostrar `Autenticado.` e a lista de arquivos (com o `teste_80MB.bin`).

- `SEM RESPOSTA (servidor fora do ar?)` → seção 10.
- **Não usem o `ping` do Windows para testar.** O Windows bloqueia o ping por padrão,
  então ele pode falhar mesmo com tudo funcionando. O teste que vale é este, com o
  nosso cliente.

---

## 7. A seleção automática, com captura no Wireshark

Esta é a evidência principal. Faça tudo no **computador cliente**.

### 7.1 Começar a captura

1. Abra o Wireshark.
2. Dê dois cliques na placa de rede em uso: **Wi-Fi** (ou **Ethernet**). **Não** use
   "Adapter for loopback": o tráfego agora sai pela placa de rede.
3. Na barra de filtro, digite e aperte Enter:

   ```
   rudptp
   ```

### 7.2 Rodar o cliente com os dois servidores

```powershell
python client.py --servers 192.168.0.15:5000,192.168.0.22:5000 get teste_80MB.bin
```

O cliente imprime a medição e a escolha, neste formato (os números serão os de vocês):

```
Medindo RTT dos servidores (PING/PONG)...
  192.168.0.15:5000  -> RTT mediano     X.X ms (min ..., max ..., 0/5 perdidos)
  192.168.0.22:5000  -> RTT mediano     Y.Y ms (min ..., max ..., 0/5 perdidos)
==> Servidor escolhido: ...:5000 (menor RTT: ... ms)
```

Depois vêm o download, os dois hashes e as métricas.

**Tire print dessa tela** e salve a saída num arquivo, que é a evidência em texto:

```powershell
python client.py --servers 192.168.0.15:5000,192.168.0.22:5000 get teste_80MB.bin | Tee-Object -FilePath ..\capturas\05_selecao_2maquinas_cliente.txt
```

### 7.3 Parar e salvar a captura

1. No Wireshark, botão **quadrado vermelho** (parar).
2. **Arquivo → Salvar como** → pasta `capturas` do projeto, nome
   `04_selecao_servidor_2maquinas.pcapng`.

### 7.4 O que mostrar na captura

Troque o filtro para ver só PING (tipo 7), PONG (tipo 8) e SYN (tipo 1):

```
rudptp.type == 7 || rudptp.type == 8 || rudptp.type == 1
```

Devem aparecer, **nesta ordem**:

1. 5 **PING** do cliente para o servidor A e 5 **PONG** de A de volta;
2. 5 **PING** para o servidor B e 5 **PONG** de B;
3. **um único SYN**, indo **só para o servidor escolhido**.

**Para ver o RTT de cada PING:** clique no primeiro PING de um servidor e aperte
**Ctrl + T** (*Set/Unset Time Reference*, "referência de tempo"). A coluna de tempo do
PONG seguinte passa a mostrar quanto ele demorou. Outra forma: **Ctrl + Alt + 6** (*View →
Time Display Format → Seconds Since Previous Displayed Packet*), que mostra o tempo
desde o pacote anterior da lista. Com o filtro acima, é o tempo entre cada PING e o seu
PONG.

**Para ver só um servidor**, use filtros como:

```
ip.addr == 192.168.0.15 && rudptp
```

Tire os prints (tecla **Print Screen**, ou **Windows + Shift + S**) e salve-os em
`capturas` com nomes como:

- `print_04_selecao_ping_pong.png` (PINGs, PONGs e o SYN para o escolhido);
- `print_04b_rtt_servidor_A.png` e `print_04c_rtt_servidor_B.png` (tempos de resposta).

### 7.5 Mostrar que a ordem da lista não importa

Rode de novo com os servidores **invertidos** na lista:

```powershell
python client.py --servers 192.168.0.22:5000,192.168.0.15:5000 list
```

O escolhido deve continuar sendo o de menor RTT, e não o primeiro da lista. Se os dois
RTTs forem quase iguais, a escolha pode mudar de uma execução para outra (o menor da
vez ganha). Isso é o comportamento correto: anotem o que aconteceu.

---

## 8. Medir o impacto no desempenho

Para responder "qual o impacto no desempenho?", baixe **o mesmo arquivo** de cada
servidor, **separadamente** (passando um IP só):

```powershell
python client.py --servers 192.168.0.15:5000 get teste_80MB.bin | Tee-Object -FilePath ..\capturas\06_download_servidor_A.txt
```

```powershell
python client.py --servers 192.168.0.22:5000 get teste_80MB.bin | Tee-Object -FilePath ..\capturas\07_download_servidor_B.txt
```

Repita cada um **3 vezes** e anote os valores que o cliente imprime:

| Servidor | Execução | RTT (PING) | Throughput | Tempo | Retransmissões | Hash igual? |
|---|---|---|---|---|---|---|
| A (IP: ________) | 1 | | | | | |
| A | 2 | | | | | |
| A | 3 | | | | | |
| B (IP: ________) | 1 | | | | | |
| B | 2 | | | | | |
| B | 3 | | | | | |
| **Escolhido automaticamente** | — | | | | | |

**Como interpretar:** com janela fixa, a velocidade máxima é aproximadamente
**janela ÷ RTT**. O servidor de menor RTT tende a ser mais rápido, e os cenários 1 e 2
dos nossos experimentos mostram isso: 25 ms → 26,7 MB/s, 100 ms → 7,1 MB/s.

Numa rede local os dois RTTs costumam ser pequenos e parecidos (poucos ms). Aí a
diferença de velocidade também pode ser pequena, ou a velocidade pode ficar limitada
pelo Wi-Fi. **Isso é um resultado válido**: relatem os números como foram medidos e
expliquem. Uma diferença **real** de RTT aparece, por exemplo, quando um servidor está
no **cabo** e o outro no **Wi-Fi**, ou quando um está **longe do roteador**. Anotem no
relatório como cada computador estava conectado.

Retransmissões **acima de zero** nesse teste são perdas **reais** da rede (aqui não há
perda emulada).

---

## 9. O que vai no relatório

Preencham com o que foi medido:

**Montagem do teste:** quantos computadores; sistema de cada um; tipo de rede (roteador
de casa / hotspot); cada um no cabo ou no Wi-Fi; IPs.

**1. Qual servidor foi escolhido?** "O cliente mediu RTT mediano de ___ ms para o
servidor A (___) e ___ ms para o B (___) e escolheu o ___." Coloquem o print da saída
do cliente (7.2) e o da captura com o SYN indo só para o escolhido (7.4).

**2. Qual o impacto no desempenho?** A tabela da seção 8, com média de cada servidor,
mais a comparação com a teoria (janela ÷ RTT).

**3. Relação com o mapeamento das CDNs:** está explicada no `DOCUMENTO_EXPLICATIVO.md`,
seção 17.3. Em resumo: uma CDN precisa mapear cada usuário para um servidor bom (perto,
pouco carregado). Ela faz isso pelo **DNS** (o IP devolvido depende de onde o usuário
está), por **anycast** (vários servidores com o mesmo IP; o roteamento leva ao mais
próximo) e por **medições** de rede e de carga. O nosso cliente faz a versão mais
simples: ele mesmo mede o RTT e escolhe. A diferença é que, na CDN, a decisão é do
provedor e considera também a carga dos servidores.

**Evidências (seção 7 do enunciado):** `04_selecao_servidor_2maquinas.pcapng`, os
prints da seção 7.4 e o texto `05_selecao_2maquinas_cliente.txt`.

Depois de tudo, enviem os arquivos novos da pasta `capturas` para o repositório
(README, seção 11).

---

## 10. Problemas comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `SEM RESPOSTA (servidor fora do ar?)` para um servidor | firewall bloqueando | seção 4 (regra de firewall como administrador) |
| | IP errado | rode `ipconfig` de novo no servidor; o IP pode mudar ao reconectar |
| | computadores em redes diferentes | confira se os IPs começam igual (seção 3) |
| | rede da universidade isola os computadores | use o hotspot do celular ou um roteador próprio |
| | servidor não está rodando | veja se a janela do servidor mostra `ouvindo em 0.0.0.0:5000` |
| | VPN ligada | desligue a VPN |
| `nenhum servidor respondeu` | nenhum dos dois respondeu | resolva cada servidor separadamente (seção 6) |
| `ERRO: arquivo nao encontrado` | o arquivo não está no `server_files` daquele servidor | crie ou copie o arquivo (seção 2) |
| `ERRO: autenticacao falhou` | um servidor foi ligado com outra senha | ligue os dois sem `--password` (padrão `redes2`) ou passe a mesma senha no cliente |
| O Wireshark não mostra nada | interface errada | capture na placa **Wi-Fi/Ethernet** do cliente, não no loopback |
| O Wireshark mostra só "UDP" | plugin não instalado neste computador | README, seção 2.4, passo 3 |
| Os dois RTTs são quase iguais | rede local rápida | é um resultado válido (seção 8); para uma diferença real, um servidor no cabo e outro no Wi-Fi |
| `nenhum pacote recebido ha 20 s` no meio do download | o Wi-Fi caiu ou o servidor foi fechado | aproximem os computadores do roteador e repitam |

---

## 11. Checklist

- [ ] Três (ou dois) computadores na mesma rede, com Python e o projeto.
- [ ] `teste_80MB.bin` no `server_files` dos dois servidores.
- [ ] Firewall liberado nos dois servidores (seção 4).
- [ ] Cada servidor responde sozinho (seção 6).
- [ ] Seleção automática com captura no Wireshark, salva como `.pcapng` (seção 7).
- [ ] Prints: saída do cliente, PING/PONG/SYN no Wireshark, tempos de resposta.
- [ ] Teste com a ordem da lista invertida (7.5).
- [ ] Tabela de impacto preenchida, 3 execuções por servidor (seção 8).
- [ ] Montagem do teste anotada (rede, cabo/Wi-Fi, IPs) para o relatório.
- [ ] Arquivos novos enviados ao repositório.
- [ ] No dia da apresentação: repetir as seções 5 a 7 ao vivo.
