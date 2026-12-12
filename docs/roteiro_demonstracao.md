# Roteiro de demonstração (≈ 12 minutos)

Roteiro pensado para que **todos os integrantes falem** e para que o professor **veja** cada mecanismo
acontecendo. Os passos seguem a ordem exigida no item 12 do enunciado. Não é preciso alterar código.

## Antes de começar (2 min antes da apresentação)

1. Na pasta do projeto: `./iniciar.sh` (Linux/macOS) ou `iniciar.bat` (Windows).
   Abrem **6 janelas**, uma por processo: 4 serviços, backend e frontend.
2. No navegador, abra **duas abas**:
   - Aba A: http://127.0.0.1:8080 (Buscar passagens)
   - Aba B: http://127.0.0.1:8080/#painel (Painel técnico)
3. No painel, clique em **“Restaurar tudo ao normal”**. Os 4 cartões devem mostrar *Disponível* e *CLOSED*.
4. Deixe as janelas dos terminais visíveis (de preferência lado a lado): elas mostram os logs de cada processo.

---

## Parte 1 — Arquitetura e funcionamento normal (Integrante 1)

| # | Ação | O que mostrar / falar |
|---|---|---|
| 1 | Mostrar as 6 janelas de terminal | “Seis processos independentes, cada um na sua porta: 5001–5004 são as empresas, 8000 é o backend e 8080 é o frontend.” |
| 2 | Aba A: **Buscar** Marabá → Belém | **Interface Web funcionando** (item 5). |
| 3 | Apontar o alerta verde/métricas: *11 viagens · 4 de 4 empresas · X ms* | **Consulta com todos os serviços** (item 8). A mais econômica (R$ 165,00, Rodoviária Sul) aparece destacada. |
| 4 | Abrir as ferramentas do navegador (F12 → Rede) e repetir a busca | **Frontend → backend**: `GET :8000/api/viagens` com resposta JSON (item 6). |
| 5 | Mostrar os terminais dos 4 serviços | Cada um registrou `GET /api/viagens`: **backend → serviços** por HTTP (item 7). Opcional: abrir http://127.0.0.1:5001/docs. |

## Parte 2 — Latência artificial e timeout (Integrante 2)

| # | Ação | O que mostrar / falar |
|---|---|---|
| 6 | Aba B: no **Serviço 3 (Expresso Pará)**, Atraso = `1500` → botão **Latência** | O cartão fica amarelo (“Com latência”). |
| 7 | Aba A: Buscar | Demora ≈ 1,5 s (o cronômetro aparece). Resultado **completo**; o Expresso Pará mostra ≈ 1.500 ms. **Latência artificial** (item 9). |
| 8 | Aba A: marcar **Sequencial** e buscar | Comparação com o Trabalho 1: o modo sequencial soma os tempos; o concorrente espera só o mais lento. Voltar para **Concorrente**. |
| 9 | Aba B: Serviço 3 → Atraso `3000` → **Aplicar valores**; buscar na Aba A | Após **2 s** o backend desiste: “Tempo esgotado”, **resultado parcial** com 3 empresas. Explicar a escolha do **timeout de 2 s**. |
| 10 | Aba B: Serviço 3 → **Normal** | Recuperação imediata. |

## Parte 3 — Interrupção de um serviço e resultados parciais (Integrante 3)

| # | Ação | O que mostrar / falar |
|---|---|---|
| 11 | **Fechar a janela** (ou Ctrl+C) do **Serviço 2 – TransBrasil** | Interrupção real de um processo (item 10). No painel, em até 2 s: “processo fora do ar”. |
| 12 | Aba A: Buscar | **Resultado parcial** (item 11): alerta amarelo “TransBrasil está fora do ar (conexão recusada) após 3 tentativas”; as viagens das outras 3 aparecem normalmente. |
| 13 | Aba B: registro de eventos | Mostrar `tentativa_falhou` → `retry` (200 ms, 400 ms) → `chamada … ERRO_COMUNICACAO`: **retry** e **registro de falhas**. |
| 14 | Reabrir o Serviço 2: `python servicos/servico_2_transbrasil.py` (com o ambiente virtual) **ou** rodar `./iniciar.sh` de novo | O processo volta. (Se o circuito tiver aberto, ver a parte 4.) |

> Alternativa sem fechar janelas: no cartão do Serviço 2 use **“Derrubar processo por 20 s”**. É uma queda
> real (a porta TCP é fechada) e o serviço volta sozinho depois.

## Parte 4 — Circuit Breaker e recuperação (Integrante 4)

| # | Ação | O que mostrar / falar |
|---|---|---|
| 15 | Aba B: **Serviço 4 (Rodoviária Sul)** → **Indisponível (503)** | O serviço passa a responder 503. |
| 16 | Aba B: **“Disparar 5 consultas”** | Nas 3 primeiras o S4 falha (cada uma com 3 tentativas). Na 3ª o diagrama muda para **OPEN** (vermelho, pulsando) e as falhas seguidas ficam em 3/3. A 4ª e a 5ª são **“Bloqueada (circuito aberto)”**, com tempo ≈ 0 ms: o backend nem chama o serviço (item 12). |
| 17 | Mostrar a contagem regressiva “nova verificação em X s” e o log `chamada_bloqueada` | **Bloqueio temporário** das chamadas. |
| 18 | Aba B: Serviço 4 → **Normal** (o serviço volta, mas o circuito continua OPEN) | “O serviço já voltou, mas o backend ainda não sabe: ele espera o tempo do circuito.” |
| 19 | Esperar a contagem chegar a 0 → o estado vai para **HALF-OPEN** (amarelo) | Explicar: a próxima consulta será o teste. |
| 20 | **“Disparar consulta de teste”** | A chamada de teste dá certo → **CLOSED** (verde). Log: `HALF_OPEN -> CLOSED: chamada de teste bem-sucedida`. **Recuperação após a falha** (item 13), **sem reiniciar o backend**. |

> Variante (falha no teste): no passo 18 deixe o serviço em 503; quando o circuito chegar a HALF-OPEN,
> dispare uma consulta: o teste falha e o circuito volta para **OPEN** por mais 10 s.

## Parte 5 — Reserva, experimentos e conclusão (Integrante 5)

| # | Ação | O que mostrar / falar |
|---|---|---|
| 21 | Aba A: Buscar → **Reservar** a viagem mais barata → nome + documento → Confirmar | Localizador gerado pela empresa; os assentos diminuem. **Minhas reservas** → Cancelar. |
| 22 | (opcional) Aba B: Serviço 1 → **Falhar próximas 2** → reservar uma viagem da Viação Marabá | A reserva sai na 3ª tentativa; graças à **Idempotency-Key**, não há reserva duplicada. |
| 23 | Aba **Experimentos** | Os gráficos gerados pelos 6 experimentos. Comentar 2 ou 3 resultados (ver `docs/relatorio_experimental.md`). |
| 24 | Fechamento | Timeout limita a espera, retry absorve falhas passageiras, o Circuit Breaker isola falhas persistentes e o resultado parcial mantém o usuário atendido. |

## Se algo der errado durante a apresentação

| Sintoma | Ação |
|---|---|
| Painel mostra “Backend inacessível” | A janela do backend foi fechada: `./iniciar.sh` de novo (os processos que já estão no ar continuam, porque as portas já estão em uso). |
| Um serviço não volta | Rodar o arquivo dele de novo; no painel, “Fechar circuito”. |
| Estado confuso depois de muitos testes | Painel → **Restaurar tudo ao normal** (modo normal nos 4 serviços, circuitos fechados, métricas zeradas). |
| Encerrar tudo | `./parar.sh` (ou `parar.bat`). |
