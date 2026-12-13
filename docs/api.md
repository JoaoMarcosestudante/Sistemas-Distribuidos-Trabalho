# Endpoints REST e formatos das mensagens

Protocolo: **HTTP/1.1 com corpo JSON em UTF-8** (`Content-Type: application/json`).
Cada processo publica a especificação **OpenAPI** gerada pelo FastAPI, com documentação interativa:

| Processo | Swagger (interativo) | Contrato OpenAPI |
|---|---|---|
| Backend | http://127.0.0.1:8000/docs | http://127.0.0.1:8000/openapi.json |
| Serviço 1 | http://127.0.0.1:5001/docs | http://127.0.0.1:5001/openapi.json |
| Serviço 2 | http://127.0.0.1:5002/docs | http://127.0.0.1:5002/openapi.json |
| Serviço 3 | http://127.0.0.1:5003/docs | http://127.0.0.1:5003/openapi.json |
| Serviço 4 | http://127.0.0.1:5004/docs | http://127.0.0.1:5004/openapi.json |

Todas as respostas de erro seguem o formato `{"status": "erro", "mensagem": "texto legível", ...}`.

---

## 1. Backend (porta 8000) — usado pelo frontend

### 1.1 Passagens

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/saude` | O backend está no ar? |
| GET | `/api/viagens?origem=&destino=&data=AAAA-MM-DD&modo=concorrente\|sequencial` | Consulta as 4 empresas e consolida |

**Exemplo:** `GET /api/viagens?origem=Marabá&destino=Belém&data=2026-12-25&modo=concorrente`

```json
{
  "consulta_id": "3f9a1c2e",
  "status": "parcial",
  "parcial": true,
  "consulta": {"origem": "Marabá", "destino": "Belém", "data": "2026-12-25", "modo": "concorrente"},
  "viagens": [
    {"id": "RS:maraba:belem:2026-12-25:0730", "empresa_id": 4, "empresa": "Rodoviária Sul",
     "origem": "Marabá", "destino": "Belém", "data_saida": "2026-12-25", "saida": "07:30",
     "data_chegada": "2026-12-25", "chegada": "16:30", "duracao_min": 540, "preco": 165.0,
     "assentos_disponiveis": 4, "classe": "Convencional"}
  ],
  "total_viagens": 8,
  "mais_economica": {"id": "RS:maraba:belem:2026-12-25:0730", "preco": 165.0, "...": "..."},
  "mais_rapida": {"id": "TB:maraba:belem:2026-12-25:0630", "duracao_min": 500, "...": "..."},
  "servicos": [
    {"empresa_id": 1, "empresa": "Viação Marabá", "status": "respondeu", "categoria": "ok", "status_http": 200,
     "tempo_ms": 8.4, "tentativas": 1, "tempos_tentativas_ms": [8.4], "circuito": "CLOSED",
     "teste_half_open": false, "quantidade_viagens": 3, "mensagem": ""},
    {"empresa_id": 2, "empresa": "TransBrasil", "status": "indisponivel", "categoria": "indisponivel",
     "status_http": 503, "tempo_ms": 655.1, "tentativas": 3, "tempos_tentativas_ms": [3.2, 2.9, 3.1],
     "circuito": "CLOSED", "teste_half_open": false, "quantidade_viagens": 0,
     "mensagem": "HTTP 503: Serviço indisponível (simulação)"}
  ],
  "resumo": {"consultados": 4, "responderam": 3, "falharam": 1},
  "avisos": ["TransBrasil informou indisponibilidade (HTTP 503) — HTTP 503: Serviço indisponível (simulação)"],
  "tempo_total_ms": 657.3
}
```

| Campo | Valores |
|---|---|
| `status` | `completo` (4/4), `parcial` (1 a 3), `falha` (0). A resposta é **sempre HTTP 200** quando os parâmetros são válidos. |
| `servicos[].status` | `respondeu`, `timeout`, `fora_do_ar` (conexão recusada), `indisponivel` (HTTP 503), `erro`, `circuito_aberto` |
| `servicos[].circuito` | `CLOSED`, `OPEN`, `HALF_OPEN` (estado **depois** da chamada) |
| `servicos[].teste_half_open` | `true` se esta foi a chamada de teste do HALF-OPEN |

Erros de validação → **HTTP 400** (`origem`/`destino` vazios ou iguais, data fora do formato, modo inválido).

### 1.2 Reservas

| Método | Rota | Descrição |
|---|---|---|
| POST | `/api/reservas` | Reserva assentos (repassa à empresa com `Idempotency-Key`) |
| GET | `/api/reservas/{empresa_id}/{localizador}` | Consulta a reserva na empresa |
| DELETE | `/api/reservas/{empresa_id}/{localizador}` | Cancela (idempotente) |

**Requisição `POST /api/reservas`:**

```json
{
  "empresa_id": 4,
  "viagem_id": "RS:maraba:belem:2026-12-25:0730",
  "origem": "Marabá", "destino": "Belém", "data": "2026-12-25",
  "passageiro": {"nome": "Maria Silva", "documento": "12345678900"},
  "quantidade": 2
}
```

**Resposta 201:**

```json
{
  "status": "sucesso",
  "tentativas": 1,
  "tempo_ms": 5.1,
  "reserva": {
    "localizador": "RS9HWNJR", "situacao": "confirmada", "empresa": "Rodoviária Sul", "empresa_id": 4,
    "viagem": {"id": "RS:maraba:belem:2026-12-25:0730", "saida": "07:30", "chegada": "16:30",
               "assentos_disponiveis": 2, "preco": 165.0, "...": "..."},
    "passageiro": {"nome": "Maria Silva", "documento": "12345678900"},
    "quantidade": 2, "valor_total": 330.0, "criada_em": "2026-12-11T21:46:43"
  }
}
```

| HTTP | Quando |
|---|---|
| 201 | reserva confirmada |
| 400 | data inválida ou no passado |
| 404 | viagem inexistente nessa empresa / reserva não encontrada |
| 409 | assentos insuficientes (`assentos_disponiveis` no corpo) |
| 422 | dados do passageiro inválidos (nome < 3 caracteres, documento < 5, quantidade fora de 1–5) |
| 503 | empresa fora do ar, indisponível ou com circuito aberto (`categoria` no corpo) |
| 504 | empresa não respondeu a tempo |

### 1.3 Monitoramento (somente leitura)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/monitoramento` | Situação geral + por serviço: disponibilidade, processo, simulação ativa, circuito e métricas |
| GET | `/api/monitoramento/eventos?apos_id=0&limite=200&servico_id=&tipo=` | Eventos do log estruturado. `apos_id=0` devolve os mais recentes; `apos_id>0` devolve os **seguintes**, em ordem (paginação) |

Trecho de `GET /api/monitoramento`:

```json
{
  "status_geral": "degradado",
  "servicos_saudaveis": 3,
  "servicos": [{
    "id": 4, "nome": "Rodoviária Sul", "url": "http://127.0.0.1:5004",
    "disponibilidade": "circuito_aberto",
    "processo": {"processo": "online", "simulacao": {"modo": "indisponivel", "latencia_ms": 0,
                 "taxa_falha": 0.0, "falhas_programadas": 0}, "verificado_em": "2026-12-11T22:01:14"},
    "circuito": {"estado": "OPEN", "falhas_consecutivas": 3, "limite_falhas": 3, "tempo_aberto_s": 10.0,
                 "reabre_em_s": 6.4, "aberturas": 1, "chamadas_bloqueadas": 2,
                 "ultima_transicao": {"de": "CLOSED", "para": "OPEN", "motivo": "3 falhas consecutivas (último erro: indisponivel)"}},
    "metricas": {"chamadas": 4, "sucessos": 1, "falhas": 3, "timeouts": 0, "retries": 6, "bloqueadas": 2,
                 "taxa_sucesso": 0.25, "tempo_medio_ms": 500.2, "tempo_p95_ms": 686.0, "historico_tempos_ms": [7.1, 655.3, 684.9, 686.0]}
  }],
  "geral": {"consultas": 6, "consultas_completas": 1, "consultas_parciais": 5, "reservas": 0, "cancelamentos": 0},
  "configuracao": {"timeout_s": 2.0, "max_tentativas": 3, "backoff_base_s": 0.2, "orcamento_s": 3.5,
                   "cb_limite_falhas": 3, "cb_tempo_aberto_s": 10.0, "intervalo_monitor_s": 2.0}
}
```

O campo `persistencia_log` mostra o estado da gravação do log em disco:
`{"gravados", "pendentes", "nao_persistidos", "erros_escrita", "ultimo_erro", "escritor_ativo"}`.

`disponibilidade` (visão do backend): `disponivel`, `lento`, `instavel`, `indisponivel`, `fora_do_ar`,
`circuito_aberto`, `recuperando` (HALF-OPEN).

### 1.4 Administração e simulação (somente localhost)

| Método | Rota | Corpo | Descrição |
|---|---|---|---|
| PUT | `/api/admin/servicos/{id}/simulacao` | `{"modo": "normal\|latencia\|instavel\|indisponivel\|sem_resposta", "latencia_ms": 0, "taxa_falha": 0.0, "falhas_programadas": 0}` | Repassa ao serviço (altera o processo de verdade) |
| POST | `/api/admin/servicos/{id}/queda` | `{"duracao_s": 20, "abrupta": true}` | Queda real: o serviço fecha a porta por N s e a reabre sozinho |
| POST | `/api/admin/servicos/{id}/circuito/resetar` | — | Fecha o circuito manualmente |
| POST | `/api/admin/resetar` | — | Fecha todos os circuitos e zera as métricas |
| GET / PUT | `/api/admin/configuracao` | `{"timeout_s": 2.0, "max_tentativas": 3, "backoff_base_s": 0.2, "orcamento_s": 3.5, "cb_limite_falhas": 3, "cb_tempo_aberto_s": 10}` | Lê / altera os parâmetros de resiliência em tempo de execução |

Requisições de fora do localhost → **403**. Se `BACKEND_ADMIN_TOKEN` estiver definido, sem o cabeçalho
`X-Admin-Token` correto → **401**.

---

## 2. Serviços das empresas (portas 5001–5004) — usados pelo backend

### 2.1 Negócio (afetados pela simulação de falhas)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/saude` | `{"servico", "empresa_id", "status": "ok", "porta", "ativo_ha_s"}` |
| GET | `/api/viagens?origem=&destino=&data=` | Viagens da empresa para a rota e a data |
| POST | `/api/reservas` (cabeçalho `Idempotency-Key`) | Cria reserva |
| GET | `/api/reservas/{localizador}` | Consulta reserva |
| DELETE | `/api/reservas/{localizador}` | Cancela reserva (idempotente) |

**`GET /api/viagens` (formato evoluído do Trabalho 1):**

```json
{
  "servico": "Viação Marabá", "empresa_id": 1,
  "origem": "Marabá", "destino": "Belém", "data": "2026-12-25",
  "viagens": [
    {"id": "VM:maraba:belem:2026-12-25:0700", "origem": "Marabá", "destino": "Belém",
     "data_saida": "2026-12-25", "saida": "07:00", "data_chegada": "2026-12-25", "chegada": "15:30",
     "duracao_min": 510, "preco": 179.9, "assentos_disponiveis": 17, "classe": "Convencional"}
  ],
  "status": "sucesso",
  "tempo_processamento_ms": 0.12
}
```

| Campo do Trabalho 1 | Campo do Trabalho 2 | Mudança |
|---|---|---|
| `fonte` | `servico` + `empresa_id` | identificador numérico para rotear reservas |
| `saida`, `chegada` | + `data_saida`, `data_chegada` | a chegada no dia seguinte fica explícita |
| `assentos` | `assentos_disponiveis` | descontadas as reservas feitas |
| — | `id`, `classe` | `id` identifica a viagem para reservar |
| `tempo_resposta_ms` | `tempo_processamento_ms` | o tempo de rede passa a ser medido pelo backend |

Respostas de erro do serviço: **400** (parâmetros), **404**, **409**, **422**; na simulação, **503**
(`indisponivel`, `instavel`, `falhas_programadas`). No modo `sem_resposta` o serviço não responde.

### 2.2 Administração do serviço (localhost + `X-Admin-Token`)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/admin/simulacao` | Simulação ativa, contadores, reservas ativas, tempo no ar |
| PUT | `/admin/simulacao` | Altera a simulação (mesmo corpo do backend) |
| POST | `/admin/queda` | `{"duracao_s": N, "abrupta": true}`: fecha a porta TCP por N s e reabre sozinho |

As rotas `/admin/*` **não** são afetadas pela simulação: um serviço “travado” continua aceitando comandos para
voltar ao normal.
