# Documento de Requisitos — Trabalho 2

**Disciplina:** Sistemas Distribuídos (UNIFESSPA / FACSI) · **Professor:** Gleison de Oliveira Medeiros
**Tema 2:** Comparador de Passagens Rodoviárias — evolução Web com reserva de passagens
**Grupo II:** André · João Marcos · João Lucas · Vitor Emanuel · Gustavo Carvalho
**Versão:** 2.0 (substitui a versão 1.0 do Trabalho 1, preservada em [`trabalho1/docs/documento_de_requisitos.md`](../trabalho1/docs/documento_de_requisitos.md))

---

## 1. Problema

Quem viaja de ônibus entre cidades do Pará precisa consultar o site de cada empresa separadamente para
comparar horários e preços e, depois, reservar o assento no sistema daquela empresa. No Trabalho 1 o grupo
resolveu a parte da **comparação** com um agregador TCP de terminal. No Trabalho 2 a solução vira uma
**aplicação Web distribuída**: o passageiro pesquisa, compara e **reserva** pelo navegador, e a aplicação
continua funcionando quando uma ou mais empresas estão lentas, instáveis ou fora do ar.

## 2. Objetivo

Construir uma aplicação Web com **frontend**, **backend** e **quatro serviços independentes** (as empresas),
comunicando-se por **REST/JSON sobre HTTP**, com **timeout, retry, Circuit Breaker, resultados parciais e
registro de falhas**, além de recursos para **simular falhas** e **executar experimentos** reprodutíveis.

## 3. Escopo

**Dentro do escopo**
- Pesquisa de viagens por origem, destino e data nas 4 empresas (modos concorrente e sequencial).
- Comparação: ordenação por preço, horário ou duração; destaque da mais econômica e da mais rápida.
- Reserva de assentos, consulta e cancelamento de reservas, feitos no serviço da empresa dona da viagem.
- Tolerância a falhas: timeout, retry com backoff, Circuit Breaker por serviço, degradação controlada.
- Painel técnico com estado real dos serviços, dos circuitos, métricas e eventos.
- Simulação controlada de falhas: latência, instabilidade, indisponibilidade (503), travamento e queda real do processo.
- Seis experimentos automatizados com CSV, gráficos e relatório.

**Fora do escopo**
- Pagamento, emissão de bilhete e autenticação de passageiros.
- Banco de dados persistente (os dados de cada empresa ficam na memória do seu processo, como no Trabalho 1).
- Integração com empresas reais (empresas e preços são simulados para fins acadêmicos).

## 4. Atores

| Ator | Tipo | Descrição |
|---|---|---|
| **Passageiro** | Humano | Pesquisa viagens, compara, reserva e cancela pela interface Web. |
| **Operador / Avaliador** | Humano | Usa o painel técnico para observar o sistema, provocar falhas e executar experimentos. |
| **Backend** | Sistema | Recebe as requisições do frontend, consulta as empresas com tolerância a falhas e consolida as respostas. |
| **Serviço de Empresa** (×4) | Sistema | Sistema de vendas de uma empresa: informa viagens e gerencia as reservas dos seus ônibus. |

## 5. Diagrama de casos de uso (atualizado)

```mermaid
flowchart LR
    P(["👤 Passageiro"])
    O(["🛠️ Operador / Avaliador"])
    B(["🖥️ Backend"])
    S(["🚌 Serviço de Empresa ×4"])

    subgraph Sistema["Rota Certa — Comparador de Passagens Rodoviárias (Web)"]
        UC1(("UC01 Pesquisar viagens"))
        UC2(("UC02 Comparar e filtrar resultados"))
        UC3(("UC03 Ver resultado parcial e avisos"))
        UC4(("UC04 Reservar passagem"))
        UC5(("UC05 Consultar / cancelar reserva"))
        UC6(("UC06 Consultar empresas com timeout, retry e Circuit Breaker"))
        UC7(("UC07 Monitorar serviços e circuitos"))
        UC8(("UC08 Simular falhas nos serviços"))
        UC9(("UC09 Ajustar parâmetros de resiliência"))
        UC10(("UC10 Executar experimentos"))
    end

    P --- UC1
    P --- UC2
    P --- UC4
    P --- UC5
    O --- UC7
    O --- UC8
    O --- UC9
    O --- UC10
    UC1 -. include .-> UC6
    UC4 -. include .-> UC6
    UC5 -. include .-> UC6
    UC1 -. extend .-> UC3
    B --- UC6
    S --- UC6
    S --- UC8
```

| Caso de uso | Resumo |
|---|---|
| UC01 Pesquisar viagens | O passageiro informa origem, destino e data; o backend consulta as 4 empresas. |
| UC02 Comparar e filtrar | Resultados ordenados por preço (ou horário/duração), com filtro por empresa e destaques. |
| UC03 Resultado parcial | Se uma empresa falha, o passageiro vê as demais e um aviso dizendo qual falhou e por quê. |
| UC04 Reservar passagem | O passageiro informa nome, documento e quantidade; a empresa confirma e devolve um localizador. |
| UC05 Consultar/cancelar | O passageiro consulta a situação da reserva ou a cancela; os assentos voltam a ficar livres. |
| UC06 Consultar empresas | O backend chama cada serviço por HTTP com timeout, retry e Circuit Breaker, registrando tudo. |
| UC07 Monitorar | O painel mostra disponibilidade, estado do circuito, métricas e eventos, atualizados a cada segundo. |
| UC08 Simular falhas | O operador ativa latência, instabilidade, 503, travamento ou queda real em um serviço específico. |
| UC09 Ajustar parâmetros | O operador altera timeout, tentativas, backoff e limites do Circuit Breaker em tempo de execução. |
| UC10 Experimentos | O avaliador executa os 6 experimentos e obtém CSVs, gráficos e relatório. |

## 6. Requisitos Funcionais

| ID | Requisito | Onde é atendido |
|---|---|---|
| **RF01** | O sistema deve disponibilizar uma interface Web para pesquisar, comparar e reservar passagens. | `frontend/` (servido na porta 8080) |
| **RF02** | O sistema deve receber as solicitações do frontend e validar origem, destino, data e modo (e os dados do passageiro na reserva). | `backend/app/main.py` — `GET /api/viagens`, `POST /api/reservas` |
| **RF03** | O backend deve consultar quatro serviços independentes, um por empresa, cada um em seu processo e porta. | `servicos/servico_[1-4]_*.py` (5001–5004); `ClienteEmpresas` |
| **RF04** | A comunicação frontend↔backend e backend↔serviços deve usar REST com mensagens JSON sobre HTTP. | `docs/api.md`; `httpx` (backend) e `fetch` (frontend) |
| **RF05** | O backend deve consolidar as respostas: juntar as viagens, ordenar por preço, destacar a mais econômica e a mais rápida e informar o tempo total. | `backend/app/dominio/agregacao.py` |
| **RF06** | O sistema deve identificar serviços indisponíveis, distinguindo timeout, conexão recusada, HTTP 503, erro interno e circuito aberto. | `ClienteEmpresas.chamar`, `STATUS_SERVICO` |
| **RF07** | O sistema deve apresentar resultados parciais com a indicação de quais empresas não responderam e o motivo. | campos `status`, `parcial`, `servicos[]`, `avisos[]`; alerta na interface |
| **RF08** | O sistema deve permitir simular, em cada serviço e durante a execução, funcionamento normal, latência artificial, instabilidade, indisponibilidade, travamento e queda real com recuperação automática. | `PUT /admin/simulacao`, `POST /admin/queda` (serviços); painel técnico |
| **RF09** | O backend deve repetir automaticamente chamadas com falha transitória (limite de tentativas, backoff) e aplicar um Circuit Breaker por serviço (CLOSED, OPEN e HALF-OPEN). | `backend/app/integracao/cliente_empresas.py`, `backend/app/resiliencia/circuit_breaker.py` |
| **RF10** | O backend deve registrar, para cada chamada, o serviço, a data e hora, o tempo de resposta, timeouts, erros, tentativas, recuperações, disponibilidade e o estado do circuito. | `backend/app/monitoramento/registro.py` → `backend/logs/eventos.jsonl` e `GET /api/monitoramento/eventos` |
| **RF11** | O sistema deve permitir reservar assentos, consultar e cancelar reservas na empresa dona da viagem, sem reservas duplicadas em caso de retry. | `POST/GET/DELETE /api/reservas…`; `Idempotency-Key` |
| **RF12** | O sistema deve oferecer um painel de monitoramento com disponibilidade, circuito, métricas e eventos reais, e permitir alterar os parâmetros de resiliência. | aba “Painel técnico”; `GET /api/monitoramento`; `PUT /api/admin/configuracao` |
| **RF13** | O sistema deve manter a consulta sequencial e concorrente do Trabalho 1 para fins de comparação. | parâmetro `modo` de `GET /api/viagens` |

## 7. Requisitos Não Funcionais

| ID | Requisito | Categoria | Como é verificado |
|---|---|---|---|
| **RNF01** | Frontend e backend devem ser processos independentes (portas 8080 e 8000), comunicando-se apenas por HTTP. | Arquitetura | `frontend/servidor.py` só entrega arquivos; testes `test_frontend_*` e CORS |
| **RNF02** | Os quatro serviços devem executar de forma independente: cada um com processo, porta e estado próprios; a queda de um não afeta os outros. | Independência | `test_queda_real_e_recuperacao…`, experimentos 3 e 6 |
| **RNF03** | Toda troca de dados entre componentes deve usar REST/JSON (UTF-8); nenhum componente importa código de outro em tempo de execução. | Interoperabilidade | `docs/api.md`; Swagger em `/docs` de cada processo |
| **RNF04** | Cada chamada a um serviço deve ter timeout (padrão 2 s por tentativa e 3,5 s por chamada), configurável. Nenhuma consulta pode esperar indefinidamente. | Desempenho / Confiabilidade | `test_timeout_individual…`; experimento 2 |
| **RNF05** | A falha de um ou mais serviços não deve interromper a aplicação: o usuário recebe os dados disponíveis (degradação controlada). | Disponibilidade | `test_servico_indisponivel…`, `test_todos_os_servicos_fora…`; experimento 3 |
| **RNF06** | O sistema deve permitir experimentos reprodutíveis de desempenho e tolerância a falhas, com CSV, gráficos e relatório gerados a partir de dados reais. | Testabilidade | `./executar_experimentos.sh` |
| **RNF07** | O backend deve atender várias consultas simultâneas sem bloquear (E/S assíncrona) e consultar as 4 empresas em paralelo. | Escalabilidade | `test_multiplas_requisicoes_simultaneas`; experimento 5 |
| **RNF08** | As rotas de administração/simulação devem aceitar apenas requisições do localhost; as dos serviços exigem também token (`X-Admin-Token`). O backend pode exigir token com `BACKEND_ADMIN_TOKEN`. | Segurança | `test_admin_dos_servicos_exige_token` |
| **RNF09** | A interface deve ser responsiva (computador e celular), em português, e nunca mostrar dados que não vieram dos serviços. | Usabilidade | verificação manual; CSS com *breakpoints* 1020 px e 720 px |

## 8. Restrições

- **R01:** Python 3.10+ (testado em 3.14) com FastAPI, Uvicorn e httpx; frontend em HTML, CSS e JavaScript sem frameworks nem CDN (funciona offline).
- **R02:** Portas: serviços 5001–5004, backend 8000, frontend 8080 (todas configuráveis por variável de ambiente).
- **R03:** Sem banco de dados: viagens e reservas ficam na memória de cada serviço; reiniciar um serviço apaga as reservas dele.
- **R04:** Empresas, horários e preços são simulados (os mesmos do Trabalho 1).
- **R05:** Código, mensagens e documentação em português (pt-BR).

## 9. Critérios de aceitação

| # | Cenário | Resultado esperado | Requisitos |
|---|---|---|---|
| CA01 | Pesquisar Marabá → Belém com tudo no ar. | 11 viagens das 4 empresas, ordenadas por preço, mais econômica destacada, “4 de 4 empresas responderam”. | RF01–RF05 |
| CA02 | Colocar latência de 1.500 ms no Expresso Pará e pesquisar. | Resultado completo; o tempo do Expresso Pará e o total ficam ≈ 1,5 s; o painel mostra “Com latência”. | RF08, RNF04 |
| CA03 | Colocar latência acima do timeout (ex.: 3.000 ms) ou o modo “Sem resposta”. | A empresa aparece como “Tempo esgotado” após ≈ 2 s; as outras 3 são mostradas. | RF06, RF07, RNF04 |
| CA04 | Derrubar o processo da TransBrasil. | “Fora do ar (conexão recusada)”; resultado parcial com 3 empresas; falha no log. | RF06, RF07, RF10, RNF05 |
| CA05 | Deixar a Rodoviária Sul indisponível e fazer 4 pesquisas. | Após 3 falhas o circuito vai para OPEN; a 4ª consulta é bloqueada sem chamar o serviço. | RF09 |
| CA06 | Restaurar a Rodoviária Sul e esperar 10 s. | O circuito passa a HALF-OPEN; a próxima consulta é o teste; com sucesso volta para CLOSED. | RF09 |
| CA07 | Programar 2 falhas na Viação Marabá e pesquisar. | A Viação Marabá responde na 3ª tentativa (“recuperada por retry”). | RF09, RF10 |
| CA08 | Reservar uma viagem e depois cancelar. | Localizador gerado; os assentos diminuem; no cancelamento voltam a aumentar. | RF11 |
| CA09 | Reservar com uma falha programada na empresa. | O retry reenvia com a mesma `Idempotency-Key` e só UMA reserva é criada. | RF09, RF11 |
| CA10 | Executar `./executar_experimentos.sh`. | CSVs, 7 gráficos SVG e `experimentos/RELATORIO.md` gerados. | RNF06 |
