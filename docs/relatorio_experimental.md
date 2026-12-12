# Relatório experimental

Todos os números deste documento foram **medidos** com o sistema real em execução: 6 processos e chamadas HTTP
de verdade. Nenhum valor foi estimado ou digitado à mão. Os dados brutos estão em `experimentos/resultados/*.csv`,
as tabelas completas em [`experimentos/RELATORIO.md`](../experimentos/RELATORIO.md) e os gráficos em
`experimentos/graficos/`.

Para reproduzir: `./iniciar.sh`, depois `./executar_experimentos.sh` (≈ 5 min). Como os tempos dependem da máquina,
uma nova execução dá valores um pouco diferentes, mas o comportamento descrito se mantém.

## Ambiente e metodologia

| Item | Valor |
|---|---|
| Execução | 11/12/2026 22:15, duração 280 s, 4.750 eventos registrados pelo backend |
| Máquina | Linux 6.16 x86-64, 16 CPUs, Python 3.14.9; todos os processos em `127.0.0.1` |
| Consulta usada | Marabá → Belém, data de hoje + 14 dias (11 viagens quando as 4 empresas respondem) |
| Configuração | timeout 2,0 s/tentativa · 3 tentativas · backoff 0,2 s → 0,4 s · orçamento 3,5 s · CB: 3 falhas, 10 s aberto |
| Medições | `tempo_total_ms` medido pelo backend; por empresa, `servicos[].tempo_ms`. No E5 também o tempo no cliente. |
| Repetições | E1: 20 consultas por modo; E2/E3: 5 a 8 por ponto; E4/E6: uma consulta a cada ≈ 0,5 s |

Antes de cada cenário o script restaura os 4 serviços (modo normal), fecha os circuitos e zera as métricas pela
API de administração. As falhas são provocadas pelos **controles de simulação dos próprios serviços**:
latência real (`asyncio.sleep`), HTTP 503 e fechamento real da porta TCP.

> Como o localhost não tem latência de rede, os tempos em funcionamento normal (≈ 5–8 ms) representam o custo de
> processamento e HTTP. A latência de uma rede real é reproduzida com a latência artificial no experimento 2.

---

## Experimento 1 — Funcionamento normal

![Experimento 1](../experimentos/graficos/grafico_1_tempo_por_servico.svg)

| Modo | Total médio | Mín. | Máx. | Empresas | Viagens |
|---|---:|---:|---:|---:|---:|
| Concorrente | **7,5 ms** | 6,6 | 11,2 | 4/4 em 20/20 | 11 |
| Sequencial (como no T1) | **15,1 ms** | 13,2 | 17,1 | 4/4 em 20/20 | 11 |

No modo concorrente, cada empresa respondeu em média em 5,6 a 6,3 ms.

**Análise.**
- As 40 consultas foram **completas** e devolveram exatamente as mesmas 11 viagens. A mais econômica é sempre a
  Rodoviária Sul, a R$ 165,00, o mesmo resultado do Trabalho 1: a lógica e os dados foram preservados.
- O modo concorrente levou cerca de **metade** do tempo do sequencial. As 4 chamadas saem juntas
  (`asyncio.gather`), e o tempo total fica próximo do tempo da empresa mais lenta, não da soma dos quatro.
- No modo concorrente cada chamada isolada parece um pouco mais lenta (≈ 6 ms contra ≈ 3,6 ms no sequencial),
  porque as 4 disputam o mesmo event loop. Mesmo assim, o total é menor.

## Experimento 2 — Latência da rede

![Experimento 2](../experimentos/graficos/grafico_2_latencia.svg)

**Cenário A:** atraso apenas no Serviço 3 (Expresso Pará), modo concorrente, 5 consultas por ponto. Neste
experimento o limite do Circuit Breaker foi elevado para 50, para medir o **timeout isoladamente**, sem o circuito
abrir no meio.

| Atraso no S3 (ms) | 0 | 250 | 500 | 1.000 | 1.500 | 1.900 | **2.500** | **3.000** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tempo total médio (ms) | 7,5 | 257 | 507 | 1.010 | 1.507 | 1.907 | **2.007** | **2.005** |
| Situação do S3 | ok | ok | ok | ok | ok | ok | **timeout** | **timeout** |
| Viagens | 11 | 11 | 11 | 11 | 11 | 11 | **9** | **9** |

**Cenário B:** o mesmo atraso nos 4 serviços, concorrente × sequencial.

| Atraso por serviço (ms) | 0 | 250 | 500 | 1.000 | 1.500 |
|---|---:|---:|---:|---:|---:|
| Concorrente (ms) | 7,4 | 260 | 509 | 1.009 | 1.510 |
| Sequencial (ms) | 15,2 | 1.022 | 2.026 | 4.025 | 6.024 |
| Razão sequencial ÷ concorrente | 2,0× | 3,9× | 4,0× | 4,0× | 4,0× |

**Análise.**
- Até 1.900 ms, a consulta espera o serviço lento: o tempo total acompanha o atraso, com ≈ 7 ms de sobrecarga.
- A partir de 2.000 ms entra o **timeout**. Com 2.500 ms ou 3.000 ms de atraso, o tempo total fica **preso em
  ≈ 2.005 ms**, independentemente do atraso. O backend desiste do S3 e devolve um **resultado parcial** com as
  9 viagens das outras 3 empresas. O timeout não é repetido (ver `tolerancia_a_falhas.md`), por isso o total não
  passa de 2 s.
- No sequencial, o tempo cresce com a **soma** dos atrasos (4 × atraso). No concorrente, cresce com o **maior**
  atraso. Com 1,5 s por serviço, o modo sequencial levaria 6 s, acima do limite de ≈ 10 s de atenção do usuário
  se houvesse mais empresas, enquanto o concorrente leva 1,5 s. Isso justifica o modo concorrente como padrão.

## Experimento 3 — Serviço indisponível

![Experimento 3](../experimentos/graficos/grafico_3_indisponibilidade.svg)

| Cenário | Consultas parciais | Empresas que responderam | Viagens | Total médio | Situação do S2 |
|---|---:|---:|---:|---:|---|
| A — todos no ar | 0/8 | 4,0 | 11 | 8,6 ms | respondeu ×8 |
| B — S2 responde HTTP 503 | 8/8 | 3,0 | 8 | 251 ms | indisponível ×3, depois circuito aberto ×5 |
| C — processo do S2 derrubado (porta fechada) | 8/8 | 3,0 | 8 | 252 ms | fora do ar ×3, depois circuito aberto ×5 |
| D — S2 e S4 com 503 | 8/8 | 2,0 | 5 | 256 ms | indisponível ×3, depois circuito aberto ×5 |
| E — S2 **cai (crash)** durante a consulta | 5/5 | 3,0 | 8 | 1.454 ms | fora do ar ×5 (3 tentativas) |
| F — S2 **desliga de forma graciosa** durante a consulta | 0/5 | 4,0 | 11 | 1.509 ms | respondeu ×5 |

**Análise.**
- Em **todos** os cenários de falha a aplicação continuou respondendo, com as viagens disponíveis e a indicação
  de quais empresas falharam e por quê. Nenhuma consulta terminou em erro.
- Em B, C e D as 3 primeiras consultas levaram ≈ 650 ms: 3 tentativas com backoff de 200 ms e 400 ms. Na 3ª
  falha o circuito abriu, e as 5 consultas seguintes bloquearam o S2 na hora (≈ 7 ms no total). Por isso a média
  fica em ≈ 250 ms: o Circuit Breaker reduziu o custo da falha em ≈ 99%.
- **D:** duas empresas fora não somam os tempos, porque as chamadas são paralelas (256 ms contra 251 ms).
- **E (crash):** o S2 tinha 1,5 s de latência e o processo caiu ≈ 0,6 s depois do início da consulta. A conexão
  em andamento foi **cortada** (`RemoteProtocolError`). O retry tentou de novo e encontrou a porta **fechada**
  (conexão recusada) e, depois de 3 tentativas, a consulta terminou como **parcial** em ≈ 1,2–1,3 s, sem esperar
  o timeout. Uma das 5 rodadas levou 2,2 s.
- **F (contraste):** em um desligamento **gracioso** o servidor termina a requisição que já estava em andamento,
  então a consulta saiu **completa**. A diferença entre E e F mostra que o sistema trata corretamente os dois
  tipos de parada.
- Em todos os cenários de falha a ocorrência aparece no **log estruturado** (coluna “Falhas do S2 no log”:
  8/8 e 5/5 em `experimentos/RELATORIO.md`).

## Experimento 4 — Falhas recorrentes e Circuit Breaker

![Experimento 4](../experimentos/graficos/grafico_4_circuit_breaker.svg)

O S4 passou a responder 503 e o script fez uma consulta a cada ≈ 0,5 s. Em t = 17,4 s o S4 foi restaurado.

| t (s) | Transição registrada pelo backend | Motivo |
|---:|---|---|
| 3,00 | CLOSED → **OPEN** | 3 falhas consecutivas (HTTP 503) |
| 13,27 | OPEN → HALF_OPEN | passaram os 10 s |
| 13,28 | HALF_OPEN → **OPEN** | chamada de teste falhou (o S4 ainda estava com 503) |
| 23,57 | OPEN → HALF_OPEN | passaram mais 10 s |
| 23,58 | HALF_OPEN → **CLOSED** | chamada de teste bem-sucedida |

| Fase | Consultas | Tempo gasto com o S4 | Tempo total da consulta |
|---|---:|---:|---:|
| CLOSED com falhas (retry ×3) | 3 | 631–682 ms | 633–683 ms |
| OPEN (bloqueadas, sem rede) | 39 | **0 ms** | 5,5–10,9 ms |
| Testes HALF_OPEN | 2 | 2,7 ms (falhou) e 4,6 ms (sucesso) | 6,9 e 8,2 ms |
| CLOSED depois da recuperação | 5 | 3,8–5,8 ms | 6,7–7,3 ms |

**Análise.**
- Os **três estados** e as **quatro transições** aparecem em sequência, incluindo o caso em que o teste falha
  (HALF_OPEN → OPEN) e o caso em que dá certo (HALF_OPEN → CLOSED).
- Com o circuito aberto, o S4 **não recebeu nenhuma requisição** em 39 consultas. Isso tira carga do serviço
  doente e reduz o tempo da consulta de ≈ 650 ms para ≈ 6 ms.
- Custo do mecanismo: o S4 voltou em t = 17,4 s, mas o backend só o reincluiu em t = 23,6 s, no próximo teste.
  Durante esses ≈ 6 s, os usuários viram resultados parciais mesmo com o serviço saudável. É o compromisso
  inerente ao Circuit Breaker, quantificado no experimento 6.
- O HALF_OPEN libera **uma** chamada: o teste usou 1 tentativa e as demais consultas daquele instante continuaram
  bloqueadas.

## Experimento 5 — Múltiplas requisições simultâneas

![Experimento 5 — tempo](../experimentos/graficos/grafico_5_simultaneas.svg)
![Experimento 5 — vazão](../experimentos/graficos/grafico_6_vazao.svg)

N clientes (threads) fazem 3 consultas cada, ao mesmo tempo. Cada serviço tem 200 ms de latência artificial,
o que simula uma rede real, então o piso teórico é ≈ 200 ms.

| Clientes | Consultas | Atendidas | Completas | Vazão (consultas/s) | Médio | Mediana | p95 | Máx. |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3 | 3 | 3 | 4,6 | 212 ms | 212 | 212 | 212 |
| 5 | 15 | 15 | 15 | 21,5 | 223 ms | 220 | 242 | 245 |
| 10 | 30 | 30 | 30 | 38,9 | 235 ms | 227 | 280 | 281 |
| 25 | 75 | 75 | 75 | **60,7** | 313 ms | 288 | 465 | 563 |
| 50 | 150 | 150 | 150 | 51,5 | 799 ms | 767 | 1.600 | 1.661 |
| 100 | 300 | 300 | 300 | 43,9 | 1.939 ms | 1.536 | 4.257 | 5.959 |

**Análise.**
- **Todas as 573 consultas foram atendidas e todas foram completas.** Não houve erro, nem timeout, nem
  abertura indevida de circuito sob carga.
- Até 10 clientes o tempo fica perto do piso de 200 ms: a concorrência assíncrona do backend sobrepõe as esperas
  de rede. A vazão cresce quase linearmente até ≈ **61 consultas/s** (≈ 240 chamadas HTTP/s aos serviços) com
  25 clientes.
- Acima disso o **backend vira o gargalo**: é um único processo Python, um event loop em um só núcleo. A vazão
  cai um pouco (52 e 44/s) e o tempo cresce com a fila (p95 de 1,6 s com 50 clientes e de 4,3 s com 100). O
  tempo **no cliente** e o tempo **no backend** crescem juntos, o que confirma que a espera acontece dentro do
  backend e não nos serviços.
- **Otimização guiada pelo experimento.** Na primeira execução (mesmo cenário), o backend usava um único pool de
  conexões e saturava antes: 25 clientes → 21,3/s e 960 ms; 50 → 18,1/s e 2.458 ms; 100 → 35,9/s e 2.482 ms.
  Um *profiling* (`cProfile`) mostrou o tempo gasto no algoritmo do pool do `httpcore` (que fica caro com
  centenas de conexões) e em uma busca de módulo (`sniffio`) repetida a cada requisição. Com **um pool por
  empresa** (padrão *bulkhead*, que também isola as empresas entre si) e a dependência `sniffio` instalada, a
  vazão máxima subiu de ≈ 21 para ≈ 61 consultas/s e o tempo médio com 50 clientes caiu de 2,5 s para 0,8 s.
- Se o pool local ficar sem conexões livres, a falha é classificada como `sobrecarga_backend` e **não conta
  contra o Circuit Breaker da empresa**, para não culpar o serviço por um gargalo do próprio backend
  (teste `test_sobrecarga_local_do_pool_nao_abre_o_circuito`).
- Próximo passo de escalabilidade (fora do escopo): vários *workers* do uvicorn. Isso exigiria estado
  compartilhado (por exemplo Redis) para os circuitos e as métricas, que hoje ficam em memória.

## Experimento 6 — Recuperação do serviço

![Experimento 6](../experimentos/graficos/grafico_7_recuperacao.svg)

O S1 é derrubado de verdade (porta fechada) por 8 s e o processo reabre a porta sozinho, **sem reiniciar o
backend**. O experimento foi feito com dois tempos de Circuit Breaker, consultando a cada ≈ 0,5 s.

| Variante | Queda | Porta reabre | Circuito abre | 1ª resposta do S1 após a queda | Atraso de recuperação |
|---|---:|---:|---:|---:|---:|
| CB aberto por **10 s** | t = 1,0 s | t = 9,0 s | t ≈ 3,9 s | t = **14,9 s** | **5,9 s** |
| CB aberto por **3 s** | t = 1,0 s | t = 9,0 s | t ≈ 3,9 s | t = **10,8 s** | **1,7 s** |

**Análise.**
- Nas duas variantes o sistema **se recuperou sozinho**. A primeira consulta depois do reinício já saiu completa
  (S1 com 1 tentativa, ≈ 7 ms), e o backend continuou no ar o tempo todo.
- A sequência observada foi: 3 consultas com retry e conexão recusada (≈ 660–690 ms) → circuito abre →
  consultas bloqueadas (0 ms) → teste HALF_OPEN → circuito fecha.
- **Compromisso do tempo de abertura:**
  - Com **3 s**, o backend testa o serviço com mais frequência. Houve um teste malsucedido em t = 7,7 s, ainda
    durante a queda, que custou só 4 ms porque o teste usa 1 tentativa e a conexão foi recusada na hora. A
    recuperação foi percebida **1,7 s** depois da volta.
  - Com **10 s**, há menos testes contra um serviço possivelmente sobrecarregado, mas a recuperação demorou
    **5,9 s** para ser percebida.
- Mantivemos **10 s como padrão** porque, em um serviço real sobrecarregado, testes frequentes atrapalham a
  recuperação. O valor pode ser alterado em tempo de execução no painel (ou por `CB_TEMPO_ABERTO_S`). Os testes
  automatizados usam 2 s.
- O **monitor de disponibilidade** do painel (verificação a cada 2 s, sem efeito no circuito) mostrou o processo
  “online” em t = 10,2 s, enquanto o circuito ainda estava OPEN. O painel mostra essas duas informações lado a lado.

---

## Conclusões

1. **Timeout** limita a espera do usuário: um serviço lento nunca faz a consulta passar de ≈ 2 s (E2).
2. **Retry com backoff** absorve falhas transitórias sem que o usuário perceba. Nos testes, 2 falhas programadas
   foram recuperadas na 3ª tentativa. Falhas persistentes custam no máximo ≈ 650 ms por chamada (E3, E4).
3. O **Circuit Breaker** transforma uma falha persistente de ≈ 650 ms por consulta em ≈ 0 ms, poupa o serviço
   doente e o testa automaticamente para reincluí-lo (E4, E6).
4. **Resultados parciais** mantêm a aplicação útil em todos os cenários: nenhuma das consultas dos 6 experimentos
   resultou em erro para o usuário (E3).
5. **Concorrência** entre as chamadas às empresas reduz o tempo da consulta de soma para máximo (2× a 4× mais
   rápido, E1, E2) e permite ≈ 60 consultas/s em um único processo (E5).
6. A **recuperação** ocorre sem intervenção e sem reiniciar o backend. O tempo até a recuperação é controlado pelo
   tempo de abertura do circuito (E6).

**Limitações dos experimentos:** tudo roda em uma única máquina (localhost), então não há perda de pacotes nem
latência de rede real além da simulada. O E5 usa um único processo do backend. As repetições são poucas (5 a 20
por ponto); as tendências são claras, mas os valores podem variar alguns por cento entre execuções.
