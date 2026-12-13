# Mecanismos de tolerância a falhas

Toda chamada do backend a uma empresa passa por `ClienteEmpresas.chamar`
([`backend/app/integracao/cliente_empresas.py`](../backend/app/integracao/cliente_empresas.py)), que aplica
**nesta ordem**: Circuit Breaker → timeout → retry → registro. A consolidação
([`agregacao.py`](../backend/app/dominio/agregacao.py)) transforma as falhas individuais em **resultado parcial**.

```mermaid
flowchart TD
    A["Chamada ao serviço X"] --> B{"Circuit Breaker de X<br/>permite?"}
    B -- "OPEN" --> BL["Bloqueia na hora<br/>categoria = circuito_aberto<br/>(nenhum pacote vai para a rede)"]
    B -- "CLOSED ou<br/>HALF_OPEN (teste)" --> T["Tentativa HTTP<br/>timeout = 2 s"]
    T --> R{"Resultado"}
    R -- "2xx" --> OK["sucesso → CB.registrar_sucesso()"]
    R -- "4xx (negócio)" --> NEG["serviço respondeu → sucesso para o CB<br/>(sem retry)"]
    R -- "timeout" --> TO["falha (sem retry)"]
    R -- "conexão recusada/interrompida<br/>ou HTTP 500/502/503/504" --> TR{"restam tentativas<br/>e orçamento?<br/>(não se for teste HALF_OPEN)"}
    TR -- "sim" --> W["espera backoff<br/>0,2 s → 0,4 s (+ jitter)"] --> T
    TR -- "não" --> FAIL["falha → CB.registrar_falha()"]
    TO --> FAIL
    OK & NEG & FAIL & BL --> LOG["evento no log estruturado<br/>+ métricas do serviço"]
    LOG --> CONS["Consolidação: junta quem respondeu<br/>status = completo / parcial / falha"]
```

## 1. Timeout

| Parâmetro | Valor padrão | Variável de ambiente |
|---|---|---|
| Tempo máximo por **tentativa** (conexão + resposta) | **2,0 s** | `TIMEOUT_S` |
| Orçamento total de **uma chamada** (todas as tentativas + esperas) | **3,5 s** | `ORCAMENTO_CHAMADA_S` |

**Por que 2 s:**
- Em funcionamento normal cada empresa responde em **≈ 2–15 ms** neste ambiente (experimento 1). Mesmo
  com a latência típica de um sistema real pela Internet (centenas de ms), 2 s é uma folga de mais de 10×
  sobre o esperado, então só um serviço realmente doente o estoura.
- Do lado do passageiro, cerca de **1 s** é o limite em que a espera ainda parece fluida e cerca de **10 s**
  é quando a atenção se perde (limites de tempo de resposta de Nielsen). Com 2 s por empresa em paralelo, a
  pior consulta (uma empresa travada) termina em ≈ 2 s, bem abaixo do limite de 10 s.
- É o mesmo valor do Trabalho 1, o que permite comparar os dois trabalhos.
- O orçamento de 3,5 s impede que retries somados a esperas ultrapassem o que a interface considera
  aceitável, mesmo no pior caso.

O valor pode ser alterado em tempo de execução no painel técnico (“Parâmetros de tolerância a falhas”) ou por
`PUT /api/admin/configuracao`. O experimento 2 mostra o efeito: com atraso de 2.500 ms ou 3.000 ms o tempo
total fica preso em ≈ 2.000 ms, e a consulta chega como parcial.

## 2. Retry (novas tentativas)

| Parâmetro | Valor | Variável |
|---|---|---|
| Tentativas por chamada | **3** (1 original + 2 novas) | `RETRY_MAX_TENTATIVAS` |
| Espera antes da 2ª tentativa | **0,2 s** (+ até 50 ms aleatórios) | `RETRY_BACKOFF_S` |
| Espera antes da 3ª tentativa | **0,4 s** (backoff exponencial ×2) | — |
| Limite absoluto | orçamento de 3,5 s por chamada | `ORCAMENTO_CHAMADA_S` |

**Quando há nova tentativa** (falhas **transitórias**, que costumam passar sozinhas):
- conexão recusada (`ConnectError`), reiniciada ou interrompida (`ReadError`, `RemoteProtocolError`). É o
  caso típico de um processo reiniciando ou de uma conexão *keep-alive* que morreu no pool;
- HTTP **503** (indisponível), **502**, **504** e **500**.

**Quando NÃO há nova tentativa:**
- **Timeout:** o serviço já consumiu 2 s. Repetir multiplicaria a espera do passageiro (até 6 s) e
  aumentaria a carga sobre um serviço que provavelmente está sobrecarregado.
- **HTTP 4xx** (viagem inexistente, assentos insuficientes, dados inválidos): repetir daria o mesmo resultado.
- **Circuito OPEN:** a chamada nem é feita.
- **Chamada de teste do HALF_OPEN:** apenas 1 tentativa, porque o objetivo é sondar o serviço, não insistir nele.

**Depois que as tentativas acabam:** a chamada é marcada como falha (`indisponivel`, `erro_servico` ou
`erro_comunicacao`), conta **uma** falha para o Circuit Breaker e a empresa aparece no resultado parcial com
o motivo e o número de tentativas.

**Jitter:** até 50 ms aleatórios evitam que várias consultas simultâneas repitam todas no mesmo instante.

**Retry seguro em reservas:** `POST /api/reservas` não é naturalmente idempotente. O backend gera uma
`Idempotency-Key` (UUID) por pedido e a reenvia **igual** em todas as tentativas; o serviço guarda a resposta
por chave e, se receber a mesma chave de novo, devolve a reserva já criada em vez de criar outra (teste
`test_reserva_com_retry_nao_duplica`). `DELETE` (cancelar) é idempotente por natureza.

## 3. Circuit Breaker (disjuntor)

Um disjuntor **independente para cada empresa**
([`circuit_breaker.py`](../backend/app/resiliencia/circuit_breaker.py)).

| Parâmetro | Valor | Variável |
|---|---|---|
| Falhas **consecutivas** para abrir | **3** | `CB_LIMITE_FALHAS` |
| Tempo em OPEN antes de testar | **10 s** | `CB_TEMPO_ABERTO_S` |
| Chamadas de teste no HALF_OPEN | **1** (as outras continuam bloqueadas) | — |

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> CLOSED: sucesso (zera falhas)\nou falha < 3 seguidas
    CLOSED --> OPEN: 3ª falha consecutiva
    OPEN --> OPEN: chamadas bloqueadas\n(falham na hora, sem rede)
    OPEN --> HALF_OPEN: passaram 10 s
    HALF_OPEN --> CLOSED: chamada de teste OK
    HALF_OPEN --> OPEN: chamada de teste falhou\n(cronômetro recomeça)
```

**O que conta como falha:** timeout, erro de comunicação, HTTP 5xx e resposta inválida, contados **uma vez
por chamada lógica** (depois dos retries). Erros 4xx de negócio contam como sucesso, porque o serviço está
vivo e respondendo.

**Por que 3 falhas e 10 s:**
- Três falhas seguidas, cada uma já tendo esgotado 3 tentativas, indicam uma falha **persistente**, e não um
  soluço: são 9 tentativas HTTP malsucedidas. Com 1 falha o circuito abriria por qualquer instabilidade
  passageira; com muitas, o sistema continuaria pagando timeouts por tempo demais.
- Com o circuito aberto, a consulta deixa de esperar o serviço doente: no experimento 4 o tempo gasto com a
  empresa cai de centenas de ms (retries) ou 2 s (timeout) para **≈ 0 ms** (bloqueio imediato), e o serviço
  doente deixa de receber carga e ganha tempo para se recuperar.
- 10 s é tempo suficiente para um processo reiniciar e curto o bastante para não deixar uma empresa recuperada
  fora das buscas por muito tempo. O experimento 6 compara 10 s com 3 s e mostra esse equilíbrio.

**HALF_OPEN “preguiçoso”:** a passagem de OPEN para HALF_OPEN acontece na primeira vez que alguém olha o
circuito depois de 10 s (uma consulta, ou o painel lendo o estado). A **chamada de teste é a próxima consulta
real** de um passageiro. Para evitar que o circuito fique preso, se uma chamada de teste se perder, outra é
liberada depois de 10 s.

**Observação:** o monitor de disponibilidade do painel, que consulta `/admin/simulacao` a cada 2 s, **não**
abre nem fecha o circuito. Assim o painel pode mostrar ao mesmo tempo “processo no ar” e “circuito OPEN”, que
é justamente o momento em que o serviço voltou mas o backend ainda está esperando o tempo de teste.

## 3.1 Isolamento entre empresas (bulkhead)

Cada empresa tem o **seu próprio pool de conexões HTTP** (até 50 conexões). Assim, um serviço lento que prende
conexões não esgota as conexões usadas para falar com as outras empresas. Se o pool de uma empresa ficar
cheio por excesso de carga no **próprio backend**, a falha é classificada como `sobrecarga_backend`: não há
retry e ela **não conta para o Circuit Breaker**, porque o serviço não teve culpa. O experimento 5 mostra o
efeito dessa escolha no desempenho.

## 4. Resultados parciais e degradação controlada

A consulta **nunca** falha por causa de uma empresa. O backend sempre responde HTTP 200 com:

| `status` | Quando | O que o usuário vê |
|---|---|---|
| `completo` | as 4 responderam | todas as viagens |
| `parcial` | 1 a 3 responderam | as viagens disponíveis e um **aviso amarelo** com quem falhou e por quê |
| `falha` | nenhuma respondeu | aviso vermelho “Nenhuma empresa respondeu”; a aplicação continua de pé |

Cada empresa aparece em `servicos[]` com `status` (`respondeu`, `timeout`, `fora_do_ar`, `indisponivel`, `erro`,
`circuito_aberto`), tempo, tentativas, estado do circuito e mensagem. A interface mostra um cartão por empresa
com essas informações.

Na **reserva**, que depende de uma empresa específica, a degradação é uma mensagem clara (HTTP 503/504) dizendo
qual empresa está fora e que nada foi cobrado; as outras funções continuam disponíveis.

## 5. Registro de falhas

Eventos estruturados (JSON) em memória (últimos 20.000, em `GET /api/monitoramento/eventos`) e em disco
(`backend/logs/eventos.jsonl`, um JSON por linha). Os experimentos salvam também
`experimentos/resultados/eventos_experimentos.jsonl`.

**Gravação em disco sem bloquear o event loop.**
- `registrar()` monta o evento, guarda na memória e o coloca numa fila, sob o mesmo lock que atribui o `id`.
  Uma **thread escritora** única grava as linhas em lotes, a cada ≈ 50 ms, com o arquivo aberto e um
  `flush` por lote.
- **Ordem:** a ordem no arquivo é sempre a ordem dos `id`s, porque a entrada na fila acontece sob o lock do
  `id` e há um só escritor.
- **Painel:** continua vendo cada evento na hora, porque a memória é atualizada antes da fila.
- **Encerramento:** o backend esvazia a fila e espera o escritor; "Backend encerrado" é sempre a última
  linha.
- **Falhas de disco:** não derrubam o backend nem a thread. O lote é tentado 3 vezes; se ainda falhar, os
  eventos são contados como não persistidos e o problema é avisado no `stderr`.
- **Diagnóstico:** o estado da gravação aparece em `GET /api/monitoramento`, no campo `persistencia_log`
  (gravados, pendentes, não persistidos, erros).

**Por que mudar:** gravar de forma síncrona exigia abrir e fechar o arquivo a cada evento, dentro do event
loop. No Windows isso custava ≈ 1,1 ms por evento. Com o custo de disco do Windows emulado, a troca para
gravação assíncrona levou 25 consultas simultâneas de 410 ms para 258 ms (vazão de 47,6 para 81,8
consultas/s). No Linux, onde o disco é barato, o efeito ficou dentro da variação normal das medições.

| Campo exigido pelo enunciado | Onde está |
|---|---|
| serviço consultado | `servico_id`, `servico` |
| data e horário da solicitação | `momento` (ISO 8601 com milissegundos) |
| tempo de resposta | `dados.tempo_ms`, `dados.tempos_tentativas_ms` |
| ocorrência de timeout | evento `timeout`; `dados.categoria = "timeout"` |
| erros de comunicação | evento `tentativa_falhou` com `dados.categoria` e `dados.status_http` |
| tentativas de recuperação | eventos `retry` (próxima tentativa, espera), `dados.tentativas`; transições `circuito` HALF_OPEN → CLOSED |
| situação de disponibilidade | evento `disponibilidade` (monitor); `dados.disponivel` em cada `chamada` |
| estado do Circuit Breaker | `dados.circuito_antes`, `dados.circuito`; eventos `circuito` e `chamada_bloqueada` |

Exemplo real de linha (uma chamada que se recuperou por retry):

```json
{"id": 412, "momento": "2026-12-11T22:10:31.418", "tipo": "chamada", "nivel": "info", "servico_id": 1,
 "servico": "Viação Marabá", "mensagem": "GET /api/viagens -> OK em 641 ms (3 tentativas) — recuperada por retry",
 "dados": {"operacao": "consultar_viagens", "consulta_id": "3f9a1c2e", "categoria": "ok", "status_http": 200,
           "tempo_ms": 641.3, "tentativas": 3, "tempos_tentativas_ms": [3.1, 2.8, 4.0],
           "circuito_antes": "CLOSED", "circuito": "CLOSED", "teste_half_open": false, "disponivel": true}}
```

Além dos eventos, cada serviço tem **métricas** em `GET /api/monitoramento`: chamadas, sucessos, falhas,
timeouts, erros de comunicação, tentativas, retries, recuperadas por retry, bloqueadas pelo circuito, tempo
médio, p95, último tempo e histórico.

## 6. Simulação de falhas (nos processos dos serviços)

Os controles alteram de verdade o comportamento do processo; não são apenas indicadores visuais.

| Modo / ação | Efeito real no serviço | Como o backend reage |
|---|---|---|
| `normal` | responde normalmente | — |
| `latencia` (ms) | `asyncio.sleep(ms)` antes de responder | tempo maior; acima de 2 s vira timeout |
| `instavel` (% e ms) | cada requisição falha com 503 na probabilidade escolhida | retry recupera a maior parte |
| `indisponivel` | responde **HTTP 503** imediatamente | retry ×3, depois falha; 3 falhas abrem o circuito |
| `sem_resposta` | aceita a conexão e **trava** (não responde) | timeout de 2 s |
| `falhas_programadas` (N) | as próximas N requisições recebem 503 | demonstra retry de forma determinística |
| **queda real** (s) | o processo **fecha a porta TCP** e a reabre sozinho depois de N s; por padrão a queda é **abrupta** (as conexões em andamento são cortadas) | conexão recusada → retry → falha; o serviço volta **sem reiniciar o backend** |
| **Normal** (recuperação) | volta ao funcionamento normal | o circuito testa e fecha |

Interface: aba **Painel técnico**, um cartão por serviço. API: `PUT /api/admin/servicos/{id}/simulacao`,
`POST /api/admin/servicos/{id}/queda`.
