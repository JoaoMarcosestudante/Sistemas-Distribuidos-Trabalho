# Guia completo do projeto — Trabalho 2 de Sistemas Distribuídos (2026)

> **Para quem é este arquivo:** para o integrante do grupo que vai **apresentar** o trabalho e para o
> assistente de IA (por exemplo, o Claude) que vai ajudá-lo a estudar. Ele resume **tudo o que foi feito**,
> como **rodar**, como **usar cada tela**, como **executar os testes e os experimentos** e como **responder às
> perguntas** do professor.

---

## 0. Instruções para o assistente de IA que estiver lendo este arquivo

Você vai ensinar um estudante a **entender, executar, testar e apresentar** este projeto. Siga esta ordem:

1. **Comece pela visão geral** (seções 1 e 2): o que o sistema faz e como os 6 processos conversam. Confirme
   que o estudante entendeu antes de seguir.
2. **Faça o estudante rodar o sistema** na máquina dele (seção 3). Peça que ele cole a saída do terminal se
   algo der errado e use a seção 11 (problemas comuns) para resolver.
3. **Percorra a interface tela por tela** (seção 4), pedindo que ele execute cada ação e descreva o que viu.
4. **Explique os mecanismos de tolerância a falhas** (seção 5) com demonstrações práticas no Painel técnico.
   Para cada mecanismo: o que é, por que existe, que valor usamos, onde está no código e como demonstrar.
5. **Rode os testes** (seção 6) e explique o que cada grupo de testes verifica.
6. **Rode os experimentos** (seção 7) e ajude a interpretar os gráficos com os números reais.
7. **Ensaie a apresentação** com o roteiro (seção 8) e faça perguntas de professor (seção 9) para treinar.

Regras para você, assistente:
- Os números citados aqui foram **medidos de verdade**. Não invente valores; se o estudante rodar de novo, os
  números dele podem variar um pouco, e isso é normal.
- Quando precisar de detalhes, leia os arquivos indicados (os caminhos são relativos à raiz do projeto). Os
  documentos mais completos estão em `docs/`.
- Fale em português, com linguagem simples, e confira o entendimento com perguntas curtas.

---

## 1. O que é o projeto (em uma frase)

**Rota Certa** é uma aplicação Web que **compara e reserva passagens de ônibus** consultando **4 empresas
diferentes ao mesmo tempo**. Cada empresa é um serviço independente. O sistema continua funcionando quando
alguma delas fica lenta, cai ou volta a funcionar.

### Contexto acadêmico

- **Trabalho 1 (T1):** o mesmo comparador feito com **sockets TCP** e um cliente de terminal. Continua no projeto,
  sem alterações, na pasta `trabalho1/`.
- **Trabalho 2 (T2, este):** o professor pediu para evoluir o T1 com estes itens:
  - aplicação **Web** (frontend + backend);
  - **pelo menos 4 serviços independentes**;
  - comunicação **REST/JSON** (ou SOAP; escolhemos REST);
  - **tolerância a falhas**: timeout, retry, Circuit Breaker, resultados parciais e registro de falhas;
  - **simulação de falhas**: normal, latência, indisponibilidade e recuperação;
  - **≥ 10 requisitos funcionais e ≥ 6 não funcionais**;
  - **6 experimentos** com tabelas e **≥ 3 gráficos**;
  - **documentação** com diagramas;
  - uma **demonstração** ao vivo.
- O enunciado original está em `docs/enunciado/TRABALHO_2_SISTEMAS_DISTRIBUIDOS_2026.md`.

### O que reaproveitamos do T1

As **rotas, horários, preços e a regra de assentos** das 4 empresas foram copiados do T1 para os novos serviços.
Por isso a mesma busca devolve os mesmos preços. Exemplo: Marabá → Belém dá 11 viagens, e a mais barata é a
Rodoviária Sul, a R$ 165,00. O T1 também tinha consulta **sequencial** e **concorrente**; mantivemos as duas para
comparação.

---

## 2. Arquitetura: os 6 processos

```
Navegador ──HTTP──► Frontend :8080 (HTML/CSS/JavaScript puro)
     │
     └──REST/JSON──► Backend :8000 (Python + FastAPI)
                        ├──REST/JSON──► Serviço 1 · Viação Marabá   :5001
                        ├──REST/JSON──► Serviço 2 · TransBrasil      :5002
                        ├──REST/JSON──► Serviço 3 · Expresso Pará    :5003
                        └──REST/JSON──► Serviço 4 · Rodoviária Sul   :5004
```

| Processo | Porta | Arquivo para iniciar | Papel |
|---|---|---|---|
| Serviço 1 – Viação Marabá | 5001 | `servicos/servico_1_viacao_maraba.py` | Empresa: viagens e reservas |
| Serviço 2 – TransBrasil | 5002 | `servicos/servico_2_transbrasil.py` | Empresa |
| Serviço 3 – Expresso Pará | 5003 | `servicos/servico_3_expresso_para.py` | Empresa |
| Serviço 4 – Rodoviária Sul | 5004 | `servicos/servico_4_rodoviaria_sul.py` | Empresa |
| Backend | 8000 | `backend/executar.py` | Recebe as buscas, chama as 4 empresas **em paralelo**, aplica a tolerância a falhas, junta os resultados e registra tudo |
| Frontend | 8080 | `frontend/servidor.py` | Serve a página Web |

**Fluxo de uma busca:**
1. O navegador chama `GET :8000/api/viagens?origem=Marabá&destino=Belém&data=...`.
2. O backend chama `GET :500X/api/viagens` nas 4 empresas **ao mesmo tempo**.
3. Cada chamada passa por: Circuit Breaker → timeout → retry → registro no log.
4. O backend junta as viagens que chegaram, ordena por preço, marca a mais econômica e a mais rápida e
   informa quais empresas falharam e por quê.
5. A resposta tem `status` igual a `completo` (4/4), `parcial` (1 a 3) ou `falha` (0). **A busca nunca dá erro
   por causa de uma empresa.**

**Tecnologias:**
- Python 3.10+, FastAPI e Uvicorn (servidores HTTP);
- httpx assíncrono (cliente HTTP do backend);
- Pydantic (validação dos dados);
- pytest (testes);
- HTML, CSS e JavaScript sem framework (frontend);
- gráficos SVG gerados por um script Python próprio.

**Onde está cada coisa no código:**

| Pasta / arquivo | O que tem |
|---|---|
| `servicos/empresa_base.py` | Lógica comum das empresas: geração de viagens, reservas, **simulação de falhas**, **queda real** |
| `backend/app/main.py` | Rotas da API do backend |
| `backend/app/config.py` | Parâmetros (timeout, retry, Circuit Breaker), todos alteráveis por variável de ambiente |
| `backend/app/resiliencia/circuit_breaker.py` | **Circuit Breaker** (3 estados) |
| `backend/app/integracao/cliente_empresas.py` | **Timeout + retry + classificação das falhas** + uso do Circuit Breaker |
| `backend/app/dominio/agregacao.py` | Consolidação: resultado **completo/parcial/falha** |
| `backend/app/monitoramento/registro.py` | **Log estruturado** e métricas por serviço |
| `backend/app/monitoramento/disponibilidade.py` | Monitor que verifica a cada 2 s se cada processo está no ar |
| `frontend/` | `index.html`, `css/estilo.css` e `js/` (busca, reservas, painel, experimentos) |
| `tests/` | Testes automatizados |
| `experimentos/` | Scripts dos 6 experimentos, resultados (CSV), gráficos (SVG) e `RELATORIO.md` |
| `docs/` | Documentação completa (ver seção 10) |

---

## 3. Como instalar e rodar

### Pré-requisitos

- **Python 3.10 ou superior** (`python3 --version`). Mais nada: as bibliotecas são instaladas automaticamente.
- Linux, macOS ou Windows, e um navegador moderno.

### Subir tudo com um comando

| Sistema | Iniciar | Encerrar |
|---|---|---|
| Linux / macOS | `./iniciar.sh` | `./parar.sh` |
| Windows | `iniciar.bat` (duplo clique ou no terminal) | `parar.bat` |

O que o script faz:
1. Cria o ambiente virtual `.venv` e instala o `requirements.txt`. Isso só acontece na 1ª vez e precisa de
   internet.
2. Abre **6 janelas de terminal**, uma por processo. Cada janela mostra o log daquele processo, o que é ótimo
   para a apresentação.
3. Espera todas as portas ficarem prontas e abre o navegador em http://127.0.0.1:8080.

Variações:
- `./iniciar.sh --fundo`: sem janelas; os logs vão para `logs/*.log`. Útil em servidor ou WSL sem interface
  gráfica.
- `ABRIR_NAVEGADOR=0 ./iniciar.sh`: não abre o navegador.

### Endereços úteis

| Endereço | O que é |
|---|---|
| http://127.0.0.1:8080 | A aplicação |
| http://127.0.0.1:8080/#painel | Painel técnico (direto) |
| http://127.0.0.1:8000/docs | **Swagger** do backend: dá para testar cada rota pelo navegador |
| http://127.0.0.1:5001/docs (até 5004) | Swagger de cada empresa |

### Rodar manualmente (para mostrar que são processos separados)

Abra 6 terminais na pasta do projeto, com o ambiente virtual criado:

```bash
.venv/bin/python servicos/servico_1_viacao_maraba.py
.venv/bin/python servicos/servico_2_transbrasil.py
.venv/bin/python servicos/servico_3_expresso_para.py
.venv/bin/python servicos/servico_4_rodoviaria_sul.py
.venv/bin/python backend/executar.py
.venv/bin/python frontend/servidor.py
```

No Windows, troque `.venv/bin/python` por `.venv\Scripts\python`.

---

## 4. Como usar a plataforma (tela por tela)

### 4.1 Aba “Buscar passagens”

1. Escolha a **origem**, o **destino** e a **data**. Há sugestões de cidades; a rota mais completa é
   **Marabá → Belém** (também há Marabá → Parauapebas e Belém → Marabá, e outras cidades geram viagens genéricas).
   O botão ⇄ inverte origem e destino.
2. Escolha o modo:
   - **Concorrente** (padrão): consulta as 4 empresas ao mesmo tempo;
   - **Sequencial**: uma depois da outra, como no T1.
3. Clique em **Buscar**. Enquanto espera aparece um cronômetro.
4. O resultado mostra:
   - um **alerta** no topo: verde se completo; amarelo se **parcial**, com quais empresas falharam e por quê;
     vermelho se nenhuma respondeu;
   - **cartões por empresa**: situação (respondeu, tempo esgotado, fora do ar, indisponível, bloqueada pelo
     circuito), tempo em ms, número de tentativas e estado do circuito;
   - a **lista de viagens** ordenada por preço, com destaque para a mais econômica e a mais rápida, filtros e
     ordenação.
5. **Reservar:** clique em “Reservar” em uma viagem, preencha nome, documento e quantidade (1 a 5) e confirme.
   A empresa gera um **localizador** (ex.: `VMOCG8O7`) e os assentos disponíveis diminuem.

### 4.2 Aba “Minhas reservas”

- Lista as reservas feitas neste navegador (ficam salvas no `localStorage`).
- **Consultar:** busca a reserva na empresa e mostra a situação atual.
- **Cancelar:** é preciso clicar duas vezes para confirmar; os assentos voltam para a viagem.
- Se a empresa estiver fora do ar, aparece uma mensagem clara dizendo que nada foi alterado.

### 4.3 Aba “Painel técnico” (a mais importante na apresentação)

Atualiza a cada 1 segundo. Tem:

- **Situação geral**: quantas empresas estão saudáveis.
- **Um cartão por empresa** com:
  - **disponibilidade**: disponível, lento, instável, indisponível, fora do ar, circuito aberto ou recuperando;
  - **processo**: online ou offline, segundo o monitor que verifica a cada 2 s;
  - **diagrama do Circuit Breaker** com os 3 estados (CLOSED verde, OPEN vermelho, HALF-OPEN amarelo), o
    contador de falhas seguidas e a contagem regressiva para o próximo teste;
  - **métricas**: chamadas, sucessos, falhas, timeouts, retries, recuperadas por retry, bloqueadas, tempo médio,
    p95 e um mini-gráfico;
  - **botões de simulação** (mudam o processo de verdade, não só a tela):

    | Botão | O que acontece no serviço |
    |---|---|
    | **Normal** | Volta ao normal (recuperação) |
    | **Latência** + campo “Atraso (ms)” | Demora N ms para responder. Acima de 2.000 ms, o backend dá timeout |
    | **Instável** + campo “%” | Uma parte das requisições recebe HTTP 503 |
    | **Indisponível (503)** | Responde 503 a tudo |
    | **Sem resposta** | Aceita a conexão e nunca responde (gera timeout) |
    | **Derrubar processo por N s** | Fecha a porta TCP de verdade (*crash*) e reabre sozinho depois de N s |
    | **Falhar próximas N** | As próximas N requisições recebem 503 (ótimo para mostrar o retry) |
    | **Aplicar valores** | Aplica os valores digitados nos campos |
    | **Fechar circuito** | Reseta o Circuit Breaker daquela empresa manualmente |
- **Botões gerais:**
  - **Disparar 5 consultas** e **Disparar consulta de teste**: geram tráfego sem sair do painel;
  - **Restaurar tudo ao normal**: todas as empresas no modo normal, circuitos fechados e métricas zeradas.
- **Parâmetros de tolerância a falhas**: um formulário para mudar timeout, tentativas, backoff, orçamento,
  limite de falhas e tempo do circuito **sem reiniciar nada**.
- **Registro de eventos**: o log estruturado ao vivo, com filtros por empresa e por tipo (`chamada`, `timeout`,
  `tentativa_falhou`, `retry`, `circuito`, `chamada_bloqueada`, `disponibilidade`…).

### 4.4 Aba “Experimentos”

Mostra os 7 gráficos gerados pelos experimentos e tem um link para o relatório com as tabelas. Se a aba estiver
vazia, rode os experimentos (seção 7).

---

## 5. Os mecanismos de tolerância a falhas (o coração do trabalho)

Detalhes completos em `docs/tolerancia_a_falhas.md`. Resumo:

### 5.1 Timeout: 2 s por tentativa

- **O que é:** o tempo máximo que o backend espera cada empresa.
- **Por que 2 s:**
  - normalmente cada empresa responde em ≈ 5–8 ms, então 2 s é uma folga enorme;
  - para o usuário, até ≈ 1 s parece fluido e acima de ≈ 10 s ele perde a atenção;
  - é o mesmo valor do T1, o que permite comparar.
- **Orçamento de 3,5 s:** limite total de uma chamada, somando todas as tentativas e esperas.
- **Timeout não é repetido:** repetir faria o usuário esperar até 6 s e sobrecarregaria um serviço que já está
  lento.
- **Como demonstrar:** no Serviço 3, coloque Latência 3000 e busque. Depois de ≈ 2 s aparece “Tempo esgotado” e
  o resultado vem parcial.

### 5.2 Retry: até 3 tentativas com backoff de 0,2 s → 0,4 s

- **Repete** falhas passageiras: conexão recusada ou cortada, HTTP 500, 502, 503 e 504.
- **Não repete:**
  - timeout;
  - erros de negócio 4xx (ex.: “sem assentos”), porque repetir daria o mesmo erro;
  - circuito aberto;
  - a chamada de teste do HALF-OPEN.
- **Jitter:** até 50 ms aleatórios, para muitas consultas não repetirem no mesmo instante.
- **Reserva segura:** cada reserva leva uma `Idempotency-Key` (UUID) que é reenviada igual em todas as tentativas.
  A empresa reconhece a chave e **não cria reserva duplicada**.
- **Como demonstrar:** no Serviço 1, use **Falhar próximas 2** e busque. A Viação Marabá responde na 3ª tentativa
  (“recuperada por retry”), e o log mostra `tentativa_falhou` → `retry` → `chamada OK`.

### 5.3 Circuit Breaker: 3 falhas seguidas abrem; testa depois de 10 s

```
CLOSED ──3 falhas seguidas──► OPEN ──passaram 10 s──► HALF_OPEN ──teste OK──► CLOSED
                                ▲                          │
                                └──────teste falhou────────┘
```

- **CLOSED:** normal; as chamadas passam.
- **OPEN:** as chamadas são **bloqueadas na hora**, sem ir para a rede (≈ 0 ms). Assim o serviço doente não
  recebe carga e o usuário não espera à toa.
- **HALF_OPEN:** depois de 10 s, **uma única** chamada de teste é liberada. Se der certo, o circuito fecha; se
  falhar, volta para OPEN por mais 10 s.
- Há **um circuito por empresa**.
- **Erros 4xx não contam como falha**, porque o serviço está vivo.
- **Por que 3 e 10 s:**
  - 3 falhas seguidas, cada uma já com 3 tentativas, significam 9 tentativas sem sucesso: a falha é
    persistente;
  - 10 s dá tempo para um processo reiniciar sem deixar uma empresa recuperada de fora por muito tempo;
  - o experimento 6 compara 10 s com 3 s.
- **Como demonstrar:** veja o roteiro, partes 15 a 20.

### 5.4 Resultados parciais

A busca sempre responde com o que estiver disponível e explica o que faltou. Exemplo de aviso: “TransBrasil
está fora do ar (conexão recusada) após 3 tentativas”.

### 5.5 Registro de falhas (log estruturado)

- Cada evento é um JSON com: `momento` (data e hora), `servico`, `tipo`, `mensagem` e `dados`. Os `dados`
  incluem tempo, tentativas, categoria do erro, status HTTP, estado do circuito antes e depois e se o serviço
  estava disponível.
- Onde ver:
  - no Painel técnico;
  - em `GET /api/monitoramento/eventos`;
  - no arquivo `backend/logs/eventos.jsonl`.
- A gravação no arquivo é feita por uma thread separada, em lotes, para não travar as buscas. A ordem dos
  eventos é preservada, e no encerramento tudo o que estava pendente é gravado. Detalhes em
  `docs/tolerancia_a_falhas.md`, seção 5.

### 5.6 Isolamento entre empresas (bulkhead)

- Cada empresa tem seu próprio pool de conexões HTTP no backend, então uma empresa lenta não “rouba” conexões
  das outras.
- Se o problema for sobrecarga do **próprio backend**, a falha é marcada como `sobrecarga_backend` e **não**
  abre o circuito da empresa.

---

## 6. Testes automatizados

### Como rodar

```bash
./executar_testes.sh        # Windows: executar_testes.bat
# ou: .venv/bin/python -m pytest -v
```

- Leva ≈ 25 segundos. Resultado atual: **50 passed**.
- Os testes sobem **uma cópia própria do sistema** em outras portas (15001–15004, 18000, 18080), com timeout de
  1 s e circuito de 2 s para ficarem rápidos. **Podem rodar com a aplicação principal aberta.**
- Para rodar um teste só: `.venv/bin/python -m pytest -v -k circuit_breaker`.

### O que é testado

**Testes de unidade** (`tests/test_unidade_resiliencia.py`, 25 casos, sem rede):

| Grupo | Testes |
|---|---|
| Circuit Breaker | abre após o limite; sucesso zera o contador; OPEN bloqueia; HALF-OPEN libera só 1 teste; teste OK fecha; teste com falha reabre e reinicia o cronômetro; transições registradas |
| Retry / timeout | recupera falha transitória; respeita o limite; repete conexão recusada; **não** repete timeout; erro 4xx não é falha nem é repetido; circuito aberto não usa a rede; resposta que não é JSON é inválida; sobrecarga local não abre o circuito |
| Configuração | valores inválidos são rejeitados |
| Registro de eventos (log) | gravação em ordem de `id` com várias threads; formato da linha JSONL; `registrar()` não espera o disco; o encerramento esvazia a fila e pode ser chamado de novo; evento depois do encerramento também é gravado; falha de disco não derruba nem mata o escritor |

**Testes de integração** (`tests/test_integracao.py`, 25 testes, com os 6 processos reais):

| Grupo | O que verifica |
|---|---|
| Comunicação | o frontend serve a página e aponta para o backend; CORS; cada serviço responde por REST; o admin exige token; o frontend não expõe arquivos indevidos |
| Busca | consulta normal com as 4 empresas (11 viagens); modo sequencial dá o mesmo conteúdo; validação dos parâmetros |
| Falhas | timeout não trava a consulta; latência aumenta o tempo; 503 gera resultado parcial; todos fora e a aplicação ainda responde; falhas aparecem no log |
| Retry | recupera falhas temporárias; respeita o limite |
| Circuit Breaker | **ciclo completo** CLOSED → OPEN → HALF-OPEN → OPEN/CLOSED |
| Queda real | o processo cai e volta sem reiniciar o backend; a queda **abrupta** corta a requisição em andamento; o desligamento **gracioso** deixa terminar |
| Reservas | reservar, consultar e cancelar; retry **não duplica** (Idempotency-Key); empresa fora devolve erro claro; validações |
| Carga e monitoramento | 20 requisições simultâneas; o painel reflete o estado real |

### Testes manuais (critérios de aceite)

Em `docs/requisitos.md`, seção “Critérios de aceite” (CA01–CA10), há um passo a passo para testar na interface.
Exemplos:
- **CA01:** buscar Marabá → Belém → 11 viagens, a mais econômica é a Rodoviária Sul (R$ 165).
- **CA04:** derrubar a TransBrasil → “Fora do ar”, resultado parcial com 3 empresas.
- **CA05/CA06:** Rodoviária Sul indisponível → o circuito abre na 3ª falha; ao restaurar, HALF-OPEN → CLOSED.
- **CA07:** “Falhar próximas 2” na Viação Marabá → responde na 3ª tentativa.

### Testar a API na mão

Pelo Swagger (http://127.0.0.1:8000/docs) ou com `curl`:

```bash
curl "http://127.0.0.1:8000/api/viagens?origem=Marab%C3%A1&destino=Bel%C3%A9m&data=2026-12-25"
curl -X PUT http://127.0.0.1:8000/api/admin/servicos/2/simulacao \
     -H "Content-Type: application/json" -d '{"modo":"indisponivel"}'
curl -X POST http://127.0.0.1:8000/api/admin/servicos/2/queda \
     -H "Content-Type: application/json" -d '{"duracao_s":10}'
curl http://127.0.0.1:8000/api/monitoramento
```

Use uma data futura. Todos os endpoints estão documentados em `docs/api.md`.

---

## 7. Experimentos (os 6 exigidos pelo professor)

### Como rodar

Com o sistema no ar (`./iniciar.sh`):

```bash
./executar_experimentos.sh      # Windows: executar_experimentos.bat   (≈ 5 minutos)
```

O script gera:
- `experimentos/resultados/*.csv` (dados brutos);
- `experimentos/graficos/*.svg` (7 gráficos);
- `experimentos/RELATORIO.md` (tabelas).

A análise escrita está em `docs/relatorio_experimental.md`. Os gráficos também aparecem na aba Experimentos.

Opções:
- `.venv/bin/python experimentos/executar_experimentos.py --experimentos 1,4` roda só alguns;
- `--rapido` faz menos repetições.

Para regerar só os gráficos: `.venv/bin/python experimentos/gerar_graficos.py`.

### Resultados medidos (execução de 11/12/2026)

| # | Experimento | O que foi feito | Resultado principal |
|---|---|---|---|
| 1 | Funcionamento normal | 20 buscas em cada modo | Concorrente **7,5 ms** × sequencial **15,1 ms**; 40/40 completas, 11 viagens |
| 2 | Latência | Atraso de 0 a 3.000 ms no Serviço 3; depois em todos | O tempo acompanha o atraso até 1.900 ms; **com 2.500 ou 3.000 ms fica preso em ≈ 2.005 ms** (timeout) → parcial com 9 viagens. Com 1,5 s em todos: concorrente 1,5 s × sequencial **6,0 s** |
| 3 | Indisponibilidade | 503, processo derrubado, 2 empresas fora, queda durante a consulta | Todas as consultas responderam (parciais). Média ≈ 250 ms, porque depois de 3 falhas o circuito abre e o custo cai para ≈ 0. Queda **abrupta** durante a consulta → parcial em ≈ 1,3 s; **graciosa** → completa |
| 4 | Circuit Breaker | Serviço 4 com 503, uma consulta a cada 0,5 s, restaurado em t = 17,4 s | CLOSED→OPEN (t = 3,0 s) → HALF_OPEN→OPEN (13,3 s, teste falhou) → HALF_OPEN→CLOSED (23,6 s). Aberto: **0 ms** gastos com o S4 em 39 consultas |
| 5 | Simultâneas | 1 a 100 clientes, 200 ms de latência em cada empresa | **573/573 completas**. Vazão máxima ≈ **61 consultas/s** (25 clientes); com 100 clientes a média é 1,9 s (o backend, um único processo, vira o gargalo) |
| 6 | Recuperação | Serviço 1 derrubado por 8 s; circuito de 10 s × 3 s | Volta sozinho, **sem reiniciar o backend**. Percebido 5,9 s depois da volta (CB 10 s) ou 1,7 s (CB 3 s) |

**Uma história boa para contar:**
- O experimento 5 revelou um gargalo no backend.
- Com análise de desempenho (cProfile), descobrimos a causa: um único pool de conexões grande e uma busca de
  módulo repetida a cada requisição.
- A correção foi um pool por empresa (padrão *bulkhead*), mais a dependência `sniffio`.
- Resultado: a vazão subiu de ≈ 21 para ≈ 61 consultas/s.

---

## 8. Roteiro da apresentação

O roteiro completo, em 5 partes (uma por integrante, ≈ 12 min), está em **`docs/roteiro_demonstracao.md`**.
Resumo:

1. **Arquitetura + funcionamento normal:** mostrar os 6 terminais e fazer uma busca completa (11 viagens). No F12
   (aba Rede), mostrar a chamada JSON do frontend ao backend.
2. **Latência e timeout:**
   - S3 com 1.500 ms: a busca fica lenta, mas vem completa;
   - comparar com o modo sequencial;
   - S3 com 3.000 ms: timeout de 2 s e resultado parcial.
3. **Queda e resultado parcial:**
   - fechar a janela do Serviço 2 (ou usar “Derrubar processo”);
   - a busca vem parcial;
   - mostrar `retry` no log.
4. **Circuit Breaker:**
   - S4 “Indisponível” e depois “Disparar 5 consultas”: OPEN na 3ª falha e as seguintes bloqueadas (≈ 0 ms);
   - colocar “Normal” e esperar a contagem: HALF-OPEN;
   - “Disparar consulta de teste”: CLOSED.
5. **Reserva + experimentos + conclusão:**
   - fazer uma reserva e cancelar;
   - mostrar os gráficos;
   - fechar com a ideia: *“timeout limita a espera, retry absorve falhas passageiras, o Circuit Breaker isola
     falhas persistentes e o resultado parcial mantém o usuário atendido.”*

**Antes de começar:** clicar em **“Restaurar tudo ao normal”** no painel. Se algo der errado no meio, o mesmo
botão resolve.

---

## 9. Perguntas prováveis do professor (com respostas)

| Pergunta | Resposta curta |
|---|---|
| Por que REST e não SOAP? | Leve, nativo em JSON, fácil de consumir no navegador (fetch) e documentado automaticamente (Swagger/OpenAPI). Detalhes em `docs/arquitetura.md`. |
| Os serviços são realmente independentes? | Sim: processos, portas e estados separados. Nenhum importa código do outro em tempo de execução; só conversam por HTTP. Dá para fechar um e o resto continua. |
| A simulação de falha é “de mentira”? | Não. A latência é um `sleep` real, o 503 é uma resposta HTTP real, e a “queda” fecha a porta TCP (o cliente recebe *connection refused*). Também é possível fechar a janela do processo. |
| Por que o timeout não é repetido? | Porque já se gastaram 2 s; repetir triplicaria a espera e sobrecarregaria um serviço lento. |
| O retry não pode duplicar uma reserva? | Não: a `Idempotency-Key` é igual em todas as tentativas e a empresa devolve a reserva já criada. Há um teste para isso. |
| O que acontece se todas as empresas caírem? | A busca responde com `status: falha` e uma mensagem; a aplicação não cai. |
| Qual a diferença entre o monitor e o Circuit Breaker? | O monitor só **observa** (a cada 2 s, para o painel). O Circuit Breaker **decide** se as chamadas reais passam. Por isso o painel pode mostrar “processo online” e “circuito OPEN” ao mesmo tempo. |
| Por que 3 falhas e 10 s? | Ver a seção 5.3; o experimento 6 mostra o compromisso entre 10 s e 3 s. |
| Qual a principal limitação? | Tudo roda em uma máquina (sem latência de rede real, só a simulada); o backend é um único processo; os circuitos ficam em memória (com vários backends seria preciso estado compartilhado). |
| O que mudou em relação ao T1? | Sockets TCP → HTTP/REST/JSON; terminal → Web; sem tolerância a falhas → timeout, retry, CB, parcial e log; agora há reservas, painel, testes e experimentos automatizados. |
| As rotas de simulação são seguras? | Só aceitam requisições do próprio computador (localhost); as dos serviços exigem também o cabeçalho `X-Admin-Token`. |

---

## 10. Mapa da documentação

| Arquivo | Conteúdo |
|---|---|
| `README.md` | Visão geral e comandos |
| `docs/requisitos.md` | Diagrama de casos de uso, RF01–RF13, RNF01–RNF09, critérios de aceite CA01–CA10 |
| `docs/arquitetura.md` | Componentes, diagrama de arquitetura, diagramas de sequência (busca e reserva), comparação com o T1, por que REST |
| `docs/tolerancia_a_falhas.md` | Timeout, retry, diagrama de estados do Circuit Breaker, resultados parciais, campos do log, modos de simulação |
| `docs/api.md` | Todos os endpoints com exemplos de JSON |
| `docs/relatorio_experimental.md` | Os 6 experimentos com gráficos, tabelas e análise |
| `docs/roteiro_demonstracao.md` | Roteiro da apresentação |
| `experimentos/RELATORIO.md` | Tabelas completas geradas automaticamente |
| `docs/enunciado/` | Enunciado do professor |

Os diagramas estão em **Mermaid**: o GitHub desenha automaticamente ao abrir os `.md`.

---

## 11. Problemas comuns

| Sintoma | Solução |
|---|---|
| `python3: command not found` / `py` não encontrado | Instale o Python 3.10+ (no Windows, marque “Add Python to PATH”). |
| Erro ao instalar dependências | Precisa de internet na 1ª vez. Tente de novo; ou `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`. |
| Linux sem `python3-venv` | `sudo apt install python3-venv` |
| “Endereço já em uso” / porta ocupada | Já há uma cópia rodando: `./parar.sh` (ou `parar.bat`) e inicie de novo. |
| As janelas não abrem (WSL, servidor) | Use `./iniciar.sh --fundo`; os logs ficam em `logs/`. |
| Painel mostra “Backend inacessível” | A janela do backend foi fechada: rode `./iniciar.sh` de novo. |
| Uma empresa não volta | Rode o arquivo dela de novo e use “Fechar circuito” no painel. |
| Estado confuso depois de muitos testes | Painel → **Restaurar tudo ao normal**. |
| Aba Experimentos vazia | Rode `./executar_experimentos.sh` com o sistema no ar. |
| Mensagens `CancelledError` no terminal de um serviço | Normal depois de uma queda **abrupta**: é o processo cortando a requisição em andamento. |
| Busca sem viagens | Use uma data **futura** e cidades da lista (Marabá → Belém é a rota mais completa). |

---

## 12. Resumo do que foi entregue (checklist do enunciado)

- [x] Aplicação Web com frontend (8080) e backend (8000) separados
- [x] 4 serviços independentes (5001–5004), cada um em seu processo
- [x] Comunicação REST/JSON em todas as camadas, com Swagger/OpenAPI
- [x] Timeout (2 s), retry (3× com backoff), Circuit Breaker (3 estados), resultados parciais, registro de falhas
- [x] Simulação de falhas real: normal, latência, instável, indisponível, sem resposta, queda real e recuperação
- [x] 13 requisitos funcionais e 9 não funcionais (o mínimo era 10 e 6)
- [x] 6 experimentos com dados reais, tabelas e 7 gráficos (o mínimo era 3)
- [x] Diagramas: casos de uso, arquitetura, sequência e estados do Circuit Breaker
- [x] Endpoints e formatos de mensagem documentados
- [x] 50 testes automatizados passando
- [x] Scripts de um comando para Linux/macOS e Windows
- [x] Roteiro de demonstração
- [x] Trabalho 1 preservado em `trabalho1/`
