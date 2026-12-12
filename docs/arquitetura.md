# Arquitetura — Trabalho 2

## 1. Visão geral e evolução em relação ao Trabalho 1

| | Trabalho 1 | Trabalho 2 |
|---|---|---|
| Interface | Cliente de terminal (`cliente.py`) | **Frontend Web** (HTML/CSS/JS) servido na porta 8080 |
| Componente central | Agregador TCP na porta 6000 | **Backend FastAPI** na porta 8000 (API REST) |
| Empresas | 4 servidores TCP (5001–5004) | **4 APIs REST FastAPI** (5001–5004), com os **mesmos dados** |
| Protocolo | JSON delimitado por `\n` sobre socket TCP | **HTTP/1.1 + JSON** (REST) |
| Concorrência | 1 thread por cliente e 1 por serviço | E/S assíncrona (`asyncio`): `asyncio.gather` dispara as 4 chamadas juntas |
| Falhas | Timeout de 2 s | Timeout + **retry com backoff** + **Circuit Breaker** + **resultado parcial** + **log estruturado** |
| Operações | Consultar | Consultar, **reservar, consultar reserva, cancelar** |
| Simulação | Latência e queda (controle por TCP) | Painel Web: latência, instabilidade, 503, travamento, falhas programadas e **queda real** |

O padrão continua sendo o **scatter-gather** do Trabalho 1: o backend espalha a consulta para as 4 empresas
e junta as respostas. O código do Trabalho 1 está preservado, intacto, em [`trabalho1/`](../trabalho1/).

**O que foi reaproveitado:** as tabelas de rotas, horários, preços e assentos de cada empresa; a regra de
viagens genéricas para rotas não cadastradas; a normalização de nomes de cidades (sem acento e sem
diferença entre maiúsculas e minúsculas); a variação de assentos por dia; a consolidação (ordenar por preço,
mais econômica); os modos sequencial e concorrente; o timeout de 2 s; e a queda real da porta (`simular_queda`).

## 2. Componentes e processos

São **6 processos independentes** (7 com os testes ou experimentos), cada um com sua porta:

| Processo | Arquivo | Porta | Responsabilidade |
|---|---|---|---|
| Frontend | `frontend/servidor.py` + `frontend/` | 8080 | Entrega HTML, CSS e JS. Quem conversa com o backend é o navegador. |
| Backend | `backend/executar.py` → `backend/app/` | 8000 | Valida, consulta as empresas com resiliência, consolida, registra eventos, encaminha reservas, expõe monitoramento e administração. |
| Serviço 1 — Viação Marabá | `servicos/servico_1_viacao_maraba.py` | 5001 | API da empresa: viagens e reservas; simulação de falhas. |
| Serviço 2 — TransBrasil | `servicos/servico_2_transbrasil.py` | 5002 | idem |
| Serviço 3 — Expresso Pará | `servicos/servico_3_expresso_para.py` | 5003 | idem |
| Serviço 4 — Rodoviária Sul | `servicos/servico_4_rodoviaria_sul.py` | 5004 | idem |

Os quatro serviços usam a mesma biblioteca (`servicos/empresa_base.py`), mas cada arquivo é um **processo
separado** com seus próprios dados, porta e estado: as reservas de uma empresa existem só na memória dela, e a
queda de uma não afeta as outras. Isso equivale a quatro empresas que usam o mesmo framework.

### Organização do backend

```
backend/app/
├── main.py                     # rotas REST (viagens, reservas, monitoramento, admin)
├── config.py                   # portas, URLs dos serviços e parâmetros de resiliência
├── dominio/agregacao.py        # consolidação (ordenação, mais econômica/rápida, parcial)
├── integracao/cliente_empresas.py   # cliente HTTP resiliente: CB -> timeout -> retry -> registro
├── resiliencia/circuit_breaker.py   # máquina de estados CLOSED / OPEN / HALF_OPEN
└── monitoramento/
    ├── registro.py             # eventos (memória + backend/logs/eventos.jsonl) e métricas por serviço
    └── disponibilidade.py      # monitor periódico dos processos (só para o painel)
```

## 3. Diagrama da arquitetura distribuída

```mermaid
flowchart LR
    subgraph Navegador["Navegador do usuário"]
        UI["Interface Web<br/>Buscar · Reservas · Painel · Experimentos<br/>(HTML + CSS + JS)"]
    end

    subgraph FE["Processo Frontend :8080"]
        ST["servidor.py<br/>arquivos estáticos"]
    end

    subgraph BE["Processo Backend :8000 (FastAPI + asyncio)"]
        direction TB
        R["Rotas REST<br/>/api/viagens · /api/reservas<br/>/api/monitoramento · /api/admin"]
        AG["Consolidação<br/>(scatter-gather)"]
        CL["ClienteEmpresas<br/>Circuit Breaker → Timeout → Retry"]
        CB1["CB S1"]:::cb
        CB2["CB S2"]:::cb
        CB3["CB S3"]:::cb
        CB4["CB S4"]:::cb
        LOG[("eventos.jsonl<br/>+ métricas")]
        MON["Monitor de<br/>disponibilidade"]
        R --> AG --> CL
        CL --- CB1 & CB2 & CB3 & CB4
        CL --> LOG
        MON --> LOG
    end

    subgraph SV["Serviços das empresas (processos independentes)"]
        S1["Viação Marabá<br/>:5001"]
        S2["TransBrasil<br/>:5002"]
        S3["Expresso Pará<br/>:5003"]
        S4["Rodoviária Sul<br/>:5004"]
    end

    UI -- "GET páginas" --> ST
    UI -- "HTTP/JSON (fetch)" --> R
    CB1 -- "HTTP/JSON" --> S1
    CB2 -- "HTTP/JSON" --> S2
    CB3 -- "HTTP/JSON" --> S3
    CB4 -- "HTTP/JSON" --> S4
    MON -. "GET /admin/simulacao" .-> S1 & S2 & S3 & S4
    EXP["experimentos/<br/>executar_experimentos.py"] -- "HTTP/JSON" --> R

    classDef cb fill:#fff4d9,stroke:#a86400
```

Fluxo principal: **Frontend → Backend → 4 serviços independentes → Backend → Frontend.**

## 4. Diagrama de sequência — pesquisa de viagens com uma empresa falhando

```mermaid
sequenceDiagram
    autonumber
    actor P as Passageiro
    participant UI as Frontend (navegador)
    participant B as Backend :8000
    participant S1 as Viação Marabá :5001
    participant S2 as TransBrasil :5002
    participant S3 as Expresso Pará :5003
    participant S4 as Rodoviária Sul :5004

    P->>UI: origem, destino, data → "Buscar"
    UI->>B: GET /api/viagens?origem=Marabá&destino=Belém&data=…&modo=concorrente
    B->>B: valida parâmetros e gera consulta_id

    par asyncio.gather (as 4 chamadas ao mesmo tempo)
        B->>S1: GET /api/viagens (timeout 2 s)
        S1-->>B: 200 {"viagens":[…], "status":"sucesso"}
    and
        B->>S2: GET /api/viagens (tentativa 1)
        S2-->>B: 503 Serviço indisponível
        Note over B: falha transitória → retry após 0,2 s
        B->>S2: GET /api/viagens (tentativa 2)
        S2-->>B: 503
        Note over B: retry após 0,4 s
        B->>S2: GET /api/viagens (tentativa 3)
        S2-->>B: 503
        Note over B: tentativas esgotadas → CB S2 conta 1 falha
    and
        B->>S3: GET /api/viagens
        Note over S3: latência de 3 s
        Note over B: 2 s sem resposta → timeout (sem retry)
    and
        B->>S4: GET /api/viagens
        S4-->>B: 200 {"viagens":[…]}
    end

    B->>B: consolida S1 + S4, ordena por preço, status = "parcial"
    B->>B: registra eventos (chamada, retry, timeout, consulta)
    B-->>UI: 200 {"status":"parcial", "viagens":[…], "servicos":[…], "avisos":[…]}
    UI-->>P: viagens de 2 empresas + aviso "TransBrasil indisponível, Expresso Pará não respondeu a tempo"
```

## 5. Diagrama de sequência — reserva com retry idempotente

```mermaid
sequenceDiagram
    autonumber
    actor P as Passageiro
    participant UI as Frontend
    participant B as Backend
    participant S as Serviço da empresa

    P->>UI: "Reservar" + nome, documento, quantidade
    UI->>B: POST /api/reservas {empresa_id, viagem_id, passageiro, …}
    B->>B: gera Idempotency-Key = uuid4
    B->>S: POST /api/reservas (Idempotency-Key: k)
    S--xB: falha transitória (503 / conexão interrompida)
    B->>S: POST /api/reservas (MESMA Idempotency-Key: k)
    S->>S: se k já foi processada, devolve a resposta original; senão, reserva
    S-->>B: 201 {"reserva": {"localizador": "VM7K2Q9A", …}}
    B-->>UI: 201 {"reserva": …, "tentativas": 2}
    UI-->>P: "Reserva confirmada! Localizador VM7K2Q9A"
```

## 6. Escolha do protocolo: REST/JSON (Alternativa A)

**Decisão:** todos os componentes conversam por **HTTP com mensagens JSON (REST)**.

**Motivos:**
1. **Continuidade:** o Trabalho 1 já usava JSON; os formatos das mensagens foram mantidos e ampliados.
2. **O navegador fala HTTP/JSON nativamente** (`fetch`), sem bibliotecas SOAP no frontend.
3. **Semântica dos métodos HTTP:** `GET` (consultar, seguro e repetível), `POST` (criar reserva, com
   `Idempotency-Key` para permitir retry), `DELETE` (cancelar, idempotente), `PUT` (substituir a configuração
   de simulação). A política de retry usa essa semântica.
4. **Os códigos de status HTTP carregam a classificação da falha:** 503/502/504/500 são transitórios e
   permitem retry; 4xx são erros de negócio, que não são repetidos nem abrem o circuito.
5. **Contrato documentado e testável:** o FastAPI gera automaticamente a especificação **OpenAPI** de cada
   processo (`/docs` e `/openapi.json`), que cumpre o papel do WSDL no SOAP.

**Comunicação real:** cada chamada atravessa a pilha TCP/IP até outro processo (`httpx.AsyncClient` → Uvicorn).
Não há `import` de código entre os componentes em tempo de execução, e a queda de um processo provoca
“connection refused” de verdade.

## 7. Concorrência

- **Backend:** um único processo Uvicorn com laço de eventos `asyncio`. Uma consulta concorrente cria as 4
  chamadas com `asyncio.gather`, e o tempo total fica próximo do serviço mais lento, limitado pelo timeout.
  Várias consultas de usuários diferentes são intercaladas pelo laço de eventos (experimento 5), sem uma
  thread por cliente.
- **Serviços:** também assíncronos; a latência simulada usa `asyncio.sleep`, então um serviço “lento” continua
  atendendo outras requisições e as rotas `/admin`.
- **Pool de conexões HTTP:** `httpx.AsyncClient` com até 400 conexões e *keep-alive*. Quando um serviço cai,
  as conexões mantidas no pool ficam inválidas, o que gera erros de comunicação que o retry trata.

## 8. Segurança das rotas administrativas

- **Serviços:** `/admin/*` só aceita requisições de `127.0.0.1`/`::1` **e** com o cabeçalho
  `X-Admin-Token` (padrão `sd-2026-demo`, alterável pela variável `ADMIN_TOKEN`). Por padrão os serviços
  escutam apenas em `127.0.0.1`.
- **Backend:** `/api/admin/*` só aceita requisições do localhost. Se `BACKEND_ADMIN_TOKEN` for definido, o
  painel passa a pedir esse token. O CORS libera apenas a origem do frontend (`http://127.0.0.1:8080`).
- Os controles de simulação **não devem ser expostos numa implantação pública**; foram feitos para a
  demonstração local.

Detalhes de timeout, retry e Circuit Breaker: [`tolerancia_a_falhas.md`](tolerancia_a_falhas.md).
Endpoints e mensagens: [`api.md`](api.md).
