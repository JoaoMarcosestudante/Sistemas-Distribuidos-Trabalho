# Rota Certa — Comparador e Reserva de Passagens Rodoviárias (Trabalho 2 · Sistemas Distribuídos 2026)

Aplicação Web distribuída que **compara e reserva** passagens de ônibus consultando **4 empresas independentes**.
É a evolução do Trabalho 1 (sockets TCP), agora com **REST/JSON**, interface Web e **tolerância a falhas**:
timeout, retry com backoff, Circuit Breaker, resultados parciais, registro estruturado de falhas e simulação
de falhas reais.

```
Navegador ──HTTP──► Frontend :8080 (HTML/CSS/JS)
     │
     └──REST/JSON──► Backend :8000 (FastAPI: agregação + resiliência + monitoramento)
                        ├──REST/JSON──► Serviço 1 · Viação Marabá      :5001
                        ├──REST/JSON──► Serviço 2 · TransBrasil         :5002
                        ├──REST/JSON──► Serviço 3 · Expresso Pará       :5003
                        └──REST/JSON──► Serviço 4 · Rodoviária Sul      :5004
```

## 1. Pré-requisitos

- **Python 3.10 ou superior** (testado com 3.14). Nada mais: as dependências são instaladas automaticamente.
- Linux, macOS ou Windows. Navegador moderno.

## 2. Executar (um comando)

| Sistema | Iniciar | Encerrar |
|---|---|---|
| Linux / macOS | `./iniciar.sh` | `./parar.sh` |
| Windows | `iniciar.bat` | `parar.bat` |

Na primeira execução o script cria o ambiente virtual `.venv` e instala o `requirements.txt`. Depois abre
**uma janela de terminal por processo** (4 serviços, backend e frontend), espera as portas ficarem prontas e abre
o navegador.

- Sem interface gráfica (ou com `./iniciar.sh --fundo`), os processos rodam em segundo plano e os logs vão
  para `logs/*.log`.
- `ABRIR_NAVEGADOR=0 ./iniciar.sh` não abre o navegador.

| Endereço | O que é |
|---|---|
| http://127.0.0.1:8080 | **Aplicação Web**: buscar, reservar, painel técnico, experimentos |
| http://127.0.0.1:8080/#painel | Painel técnico: estado dos serviços, Circuit Breaker, simulação de falhas e log |
| http://127.0.0.1:8000/docs | Documentação interativa (Swagger) da API do backend |
| http://127.0.0.1:5001/docs … 5004/docs | API de cada empresa |

### Execução manual (opcional, um terminal por linha)

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt   # Windows: .venv\Scripts\pip
.venv/bin/python servicos/servico_1_viacao_maraba.py
.venv/bin/python servicos/servico_2_transbrasil.py
.venv/bin/python servicos/servico_3_expresso_para.py
.venv/bin/python servicos/servico_4_rodoviaria_sul.py
.venv/bin/python backend/executar.py
.venv/bin/python frontend/servidor.py
```

## 3. Testes automatizados

```bash
./executar_testes.sh          # Windows: executar_testes.bat   (ou: .venv/bin/python -m pytest -v)
```

Os testes sobem **sua própria cópia** do sistema em portas separadas (15001–15004, 18000, 18080), então podem
rodar com a aplicação principal aberta. Cobrem:

- **unidade:** os 3 estados do Circuit Breaker, retry, timeout, orçamento, idempotência, configuração e a gravação assíncrona do log de eventos;
- **integração** (processos reais): consulta normal, timeout, latência, HTTP 503, queda real com recuperação,
  todos fora, retry recuperando, ciclo completo do Circuit Breaker, reservas (inclusive retry sem duplicar),
  validações, 20 requisições simultâneas, registro de eventos, CORS e proteção das rotas administrativas.

## 4. Experimentos (os 6 exigidos)

Com o sistema rodando (`./iniciar.sh`):

```bash
./executar_experimentos.sh    # Windows: executar_experimentos.bat   (≈ 5 minutos)
```

O script executa os experimentos de verdade contra os processos, salva os CSV em `experimentos/resultados/`,
gera os gráficos SVG em `experimentos/graficos/` e as tabelas em `experimentos/RELATORIO.md`. A análise está em
[`docs/relatorio_experimental.md`](docs/relatorio_experimental.md). Os gráficos também aparecem na aba
**Experimentos** da aplicação.

Opções: `--experimentos 1,4`, `--rapido`, `--repeticoes N`.

## 5. Como simular falhas e observar o Circuit Breaker

No **Painel técnico**, cada empresa tem um cartão com os controles abaixo. Eles mudam o comportamento real do
processo:

| Controle | Efeito |
|---|---|
| **Normal** | funcionamento normal (recuperação) |
| **Latência** (ms) | o serviço demora N ms para responder (acima de 2.000 ms → timeout) |
| **Instável** (%) | uma fração das requisições falha com HTTP 503 |
| **Indisponível (503)** | responde 503 a tudo |
| **Sem resposta** | aceita a conexão e não responde (timeout) |
| **Derrubar processo por N s** | fecha a porta TCP de verdade e volta sozinho |
| **Falhar próximas N** | as N próximas requisições recebem 503 (demonstra o retry) |
| **Fechar circuito** | reseta o Circuit Breaker manualmente |

Também é possível **fechar a janela** de um serviço (Ctrl+C) e abri-la de novo.

**Ver o Circuit Breaker funcionando:** em um serviço, clique em **Indisponível (503)** → **Disparar 5 consultas**.
O circuito vai para **OPEN** na 3ª falha e as consultas seguintes são bloqueadas sem esperar. Clique em
**Normal**, espere a contagem de 10 s (o estado vai para **HALF-OPEN**) e clique em **Disparar consulta de teste**:
o estado volta para **CLOSED**. Roteiro completo: [`docs/roteiro_demonstracao.md`](docs/roteiro_demonstracao.md).

## 6. Parâmetros de resiliência (padrões)

| Parâmetro | Valor | Variável de ambiente |
|---|---|---|
| Timeout por tentativa | 2,0 s | `TIMEOUT_S` |
| Tentativas (retry) | 3, backoff 0,2 s → 0,4 s | `RETRY_MAX_TENTATIVAS`, `RETRY_BACKOFF_S` |
| Orçamento por chamada | 3,5 s | `ORCAMENTO_CHAMADA_S` |
| Circuit Breaker | abre com 3 falhas seguidas; testa após 10 s | `CB_LIMITE_FALHAS`, `CB_TEMPO_ABERTO_S` |

Esses valores também podem ser alterados em tempo de execução pelo painel. As justificativas estão em
[`docs/tolerancia_a_falhas.md`](docs/tolerancia_a_falhas.md).

## 7. Documentação

| Documento | Conteúdo |
|---|---|
| [`GUIA_DO_PROJETO.md`](GUIA_DO_PROJETO.md) | **Guia completo para estudar e apresentar**: uso da plataforma, testes, experimentos e perguntas prováveis |
| [`docs/requisitos.md`](docs/requisitos.md) | Diagrama de casos de uso, 13 requisitos funcionais, 9 não funcionais e critérios de aceite |
| [`docs/arquitetura.md`](docs/arquitetura.md) | Arquitetura, componentes, diagramas de sequência, comparação com o Trabalho 1 e motivo da escolha de REST |
| [`docs/tolerancia_a_falhas.md`](docs/tolerancia_a_falhas.md) | Timeout, retry, diagrama de estados do Circuit Breaker, resultados parciais e formato do log |
| [`docs/api.md`](docs/api.md) | Todos os endpoints e os formatos das mensagens JSON |
| [`docs/relatorio_experimental.md`](docs/relatorio_experimental.md) | Os 6 experimentos: metodologia, resultados, gráficos e análise |
| [`docs/roteiro_demonstracao.md`](docs/roteiro_demonstracao.md) | Roteiro da apresentação, passo a passo |
| [`docs/enunciado/`](docs/enunciado/) | Enunciado do professor |

## 8. Estrutura

```
├── servicos/            4 empresas (FastAPI) + empresa_base.py (lógica comum, simulação de falhas)
├── backend/app/         API (main.py), resiliencia/ (Circuit Breaker), integracao/ (cliente com timeout/retry),
│                        dominio/ (consolidação), monitoramento/ (log estruturado, métricas, disponibilidade)
├── frontend/            interface Web (HTML/CSS/JS sem build) + servidor.py
├── tests/               testes de unidade e integração (pytest)
├── experimentos/        executar_experimentos.py, gerar_graficos.py, resultados/, graficos/, RELATORIO.md
├── docs/                documentação
├── trabalho1/           Trabalho 1 original, preservado
└── iniciar.sh/.bat · parar.sh/.bat · executar_testes.sh/.bat · executar_experimentos.sh/.bat
```

## 9. O Trabalho 1

O código original (sockets TCP, agregador e cliente de terminal) foi movido sem alterações para
[`trabalho1/`](trabalho1/) e continua executável por `trabalho1/start.sh`. As rotas, os horários, os preços e a
regra de assentos das 4 empresas foram reaproveitados nos novos serviços: as mesmas buscas dão os mesmos preços.
A comparação está em [`docs/arquitetura.md`](docs/arquitetura.md).
