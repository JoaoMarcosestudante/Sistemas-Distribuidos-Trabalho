# Relatório experimental — Trabalho 2 (gerado automaticamente)

> Gerado por `experimentos/gerar_graficos.py` a partir dos CSVs em `experimentos/resultados/`. Todos os números abaixo foram medidos na execução real do sistema; nenhum valor foi digitado à mão. A análise e a discussão estão em [`docs/relatorio_experimental.md`](../docs/relatorio_experimental.md).

**Execução:** 2026-12-11T22:15:45 · Python 3.14.9 · Linux-6.16.3-76061603-generic-x86_64-with-glibc2.44 · 16 CPUs · data consultada 2026-12-25 · duração 279.9 s · 4750 eventos do backend registrados.

**Configuração de resiliência:** timeout 2.0 s por tentativa · 3 tentativas · backoff inicial 0.2 s · orçamento 3.5 s por chamada · Circuit Breaker abre com 3 falhas seguidas e fica aberto 10.0 s.

## Experimento 1 — Funcionamento normal

![](graficos/grafico_1_tempo_por_servico.svg)

| Modo | Consultas | Total médio (ms) | Mín. | Máx. | Viação Marabá (ms) | TransBrasil (ms) | Expresso Pará (ms) | Rodoviária Sul (ms) | Viagens | 4/4 responderam |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| concorrente | 20 | 7,5 | 6,6 | 11,2 | 6,3 | 5,9 | 5,6 | 5,7 | 11 | 20/20 |
| sequencial | 20 | 15,1 | 13,2 | 17,1 | 3,9 | 3,9 | 3,3 | 3,2 | 11 | 20/20 |

## Experimento 2 — Latência da rede

![](graficos/grafico_2_latencia.svg)

| Atraso em | Modo | Atraso (ms) | Total médio (ms) | S3 médio (ms) | Responderam | Viagens | Situação do S3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 serviço (S3) | concorrente | 0 | 7,5 | 4,5 | 4,0 | 11,0 | respondeu ×5 |
| 1 serviço (S3) | concorrente | 250 | 257,3 | 256,1 | 4,0 | 11,0 | respondeu ×5 |
| 1 serviço (S3) | concorrente | 500 | 507,4 | 506,2 | 4,0 | 11,0 | respondeu ×5 |
| 1 serviço (S3) | concorrente | 1000 | 1.009,6 | 1.005,6 | 4,0 | 11,0 | respondeu ×5 |
| 1 serviço (S3) | concorrente | 1500 | 1.506,9 | 1.505,7 | 4,0 | 11,0 | respondeu ×5 |
| 1 serviço (S3) | concorrente | 1900 | 1.907,4 | 1.906,1 | 4,0 | 11,0 | respondeu ×5 |
| 1 serviço (S3) | concorrente | 2500 | 2.006,9 | 2.005,6 | 3,0 | 9,0 | timeout ×5 |
| 1 serviço (S3) | concorrente | 3000 | 2.005,0 | 2.003,9 | 3,0 | 9,0 | timeout ×5 |
| 4 serviços | concorrente | 0 | 7,4 | 5,7 | 4,0 | 11,0 | respondeu ×5 |
| 4 serviços | concorrente | 250 | 259,7 | 257,8 | 4,0 | 11,0 | respondeu ×5 |
| 4 serviços | concorrente | 500 | 508,8 | 506,9 | 4,0 | 11,0 | respondeu ×5 |
| 4 serviços | concorrente | 1000 | 1.009,1 | 1.007,4 | 4,0 | 11,0 | respondeu ×5 |
| 4 serviços | concorrente | 1500 | 1.510,4 | 1.508,8 | 4,0 | 11,0 | respondeu ×5 |
| 4 serviços | sequencial | 0 | 15,2 | 3,6 | 4,0 | 11,0 | respondeu ×5 |
| 4 serviços | sequencial | 250 | 1.022,2 | 255,3 | 4,0 | 11,0 | respondeu ×5 |
| 4 serviços | sequencial | 500 | 2.025,5 | 505,7 | 4,0 | 11,0 | respondeu ×5 |
| 4 serviços | sequencial | 1000 | 4.025,3 | 1.006,2 | 4,0 | 11,0 | respondeu ×5 |
| 4 serviços | sequencial | 1500 | 6.024,4 | 1.505,3 | 4,0 | 11,0 | respondeu ×5 |

## Experimento 3 — Serviço indisponível

![](graficos/grafico_3_indisponibilidade.svg)

| Cenário | Consultas | Parciais | Responderam (média) | Viagens | Total médio (ms) | Situação do S2 | Falhas do S2 no log |
|---|---:|---:|---:|---:|---:|---:|---:|
| A_todos_disponiveis | 8 | 0/8 | 4,0 | 11,0 | 8,6 | respondeu ×8 | — |
| B_servico2_http503 | 8 | 8/8 | 3,0 | 8,0 | 250,9 | indisponivel ×3, circuito_aberto ×5 | 8/8 |
| C_servico2_processo_derrubado | 8 | 8/8 | 3,0 | 8,0 | 252,0 | fora_do_ar ×3, circuito_aberto ×5 | 8/8 |
| D_servicos_2_e_4_http503 | 8 | 8/8 | 2,0 | 5,0 | 255,8 | indisponivel ×3, circuito_aberto ×5 | 8/8 |
| E_queda_abrupta_durante_a_consulta | 5 | 5/5 | 3,0 | 8,0 | 1.453,8 | fora_do_ar ×5 | 5/5 |
| F_desligamento_gracioso_durante_a_consulta | 5 | 0/5 | 4,0 | 11,0 | 1.508,8 | respondeu ×5 | — |

## Experimento 4 — Falhas recorrentes e Circuit Breaker

![](graficos/grafico_4_circuit_breaker.svg)

**Transições registradas pelo backend (Serviço 4):**

| t (s) | De | Para | Motivo |
|---|---:|---:|---:|
| 3,00 | CLOSED | OPEN | 3 falhas consecutivas (último erro: indisponivel) |
| 13,27 | OPEN | HALF_OPEN | tempo de espera de 10 s terminou |
| 13,28 | HALF_OPEN | OPEN | chamada de teste falhou (indisponivel) |
| 23,57 | OPEN | HALF_OPEN | tempo de espera de 10 s terminou |
| 23,58 | HALF_OPEN | CLOSED | chamada de teste bem-sucedida: serviço recuperado |

**Consultas durante o experimento:**

| t (s) | Serviço 4 | Circuito antes | Circuito depois | Situação S4 | Tentativas | Tempo S4 (ms) | Teste HALF-OPEN | Consulta | Total (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0,0 | falhando | CLOSED | CLOSED | indisponivel | 3 | 659,3 |  | parcial | 660,6 |
| 1,2 | falhando | CLOSED | CLOSED | indisponivel | 3 | 682,1 |  | parcial | 683,4 |
| 2,4 | falhando | CLOSED | OPEN | indisponivel | 3 | 631,2 |  | parcial | 632,5 |
| 3,5 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 7,4 |
| 4,0 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 7,3 |
| 4,5 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,5 |
| 5,0 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 10,9 |
| 5,6 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,8 |
| 6,1 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,5 |
| 6,6 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,1 |
| 7,1 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,9 |
| 7,6 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,2 |
| 8,1 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,2 |
| 8,6 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 5,7 |
| 9,2 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 7,1 |
| 9,7 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 7,3 |
| 10,2 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 5,8 |
| 10,7 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,8 |
| 11,2 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,4 |
| 11,7 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,6 |
| 12,2 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,0 |
| 12,8 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,1 |
| 13,3 | falhando | HALF_OPEN | OPEN | indisponivel | 1 | 2,7 | sim | parcial | 6,9 |
| 13,8 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,5 |
| 14,3 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 7,1 |
| 14,8 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,4 |
| 15,3 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,6 |
| 15,8 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 5,8 |
| 16,4 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,3 |
| 16,9 | falhando | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,0 |
| 17,4 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,4 |
| 17,9 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 5,5 |
| 18,4 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,2 |
| 18,9 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,5 |
| 19,4 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,4 |
| 20,0 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,2 |
| 20,5 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 5,8 |
| 21,0 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,0 |
| 21,5 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,3 |
| 22,0 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,6 |
| 22,5 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,1 |
| 23,1 | restaurado | OPEN | OPEN | circuito_aberto | 0 | 0,0 |  | parcial | 6,1 |
| 23,6 | restaurado | HALF_OPEN | CLOSED | respondeu | 1 | 4,6 | sim | completo | 8,2 |
| 24,1 | restaurado | CLOSED | CLOSED | respondeu | 1 | 3,8 |  | completo | 6,9 |
| 24,6 | restaurado | CLOSED | CLOSED | respondeu | 1 | 3,8 |  | completo | 7,2 |
| 25,1 | restaurado | CLOSED | CLOSED | respondeu | 1 | 5,8 |  | completo | 7,3 |
| 25,6 | restaurado | CLOSED | CLOSED | respondeu | 1 | 3,9 |  | completo | 6,9 |
| 26,1 | restaurado | CLOSED | CLOSED | respondeu | 1 | 4,8 |  | completo | 6,7 |

## Experimento 5 — Múltiplas requisições simultâneas

![](graficos/grafico_5_simultaneas.svg)

![](graficos/grafico_6_vazao.svg)

| Clientes | Requisições | Atendidas | Completas (4/4) | Falhas | Duração (s) | Vazão (consultas/s) | Médio (ms) | Mediana (ms) | p95 (ms) | Máx. (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3 | 3 | 3 | 0 | 0,65 | 4,6 | 212,1 | 212,3 | 212,3 | 212,3 |
| 5 | 15 | 15 | 15 | 0 | 0,70 | 21,5 | 223,4 | 219,9 | 242,1 | 245,4 |
| 10 | 30 | 30 | 30 | 0 | 0,77 | 38,9 | 234,5 | 226,9 | 279,8 | 281,0 |
| 25 | 75 | 75 | 75 | 0 | 1,24 | 60,7 | 312,6 | 288,1 | 465,3 | 562,8 |
| 50 | 150 | 150 | 150 | 0 | 2,91 | 51,5 | 799,0 | 766,5 | 1.600,1 | 1.661,1 |
| 100 | 300 | 300 | 300 | 0 | 6,84 | 43,9 | 1.938,6 | 1.536,2 | 4.256,8 | 5.959,1 |

## Experimento 6 — Recuperação do serviço

![](graficos/grafico_7_recuperacao.svg)

| Variante | CB aberto (s) | Queda início (s) | Porta reabre (s) | 1ª resposta após a queda (s) | Atraso de recuperação (s) | Backend reiniciado? |
|---|---:|---:|---:|---:|---:|---:|
| cb_10s | 10 | 1,04 | 9,04 | 14,93 | 5,89 | não |
| cb_3s | 3 | 1,04 | 9,04 | 10,78 | 1,74 | não |

**Linha do tempo (cb_10s):**

| t (s) | Fase | Monitor | Circuito | Situação S1 | Tentativas | Tempo S1 (ms) | Consulta |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0,0 | antes | online | CLOSED | respondeu | 1 | 11,9 | completo |
| 0,5 | antes | online | CLOSED | respondeu | 1 | 11,3 | completo |
| 1,0 | queda | online | CLOSED | respondeu | 1 | 8,5 | completo |
| 1,6 | queda | online | CLOSED | fora_do_ar | 3 | 679,8 | parcial |
| 2,8 | queda | offline | CLOSED | fora_do_ar | 3 | 663,4 | parcial |
| 3,9 | queda | offline | OPEN | fora_do_ar | 3 | 657,1 | parcial |
| 5,1 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 5,6 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 6,1 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 6,6 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 7,2 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 7,7 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 8,2 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 8,7 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 9,2 | depois | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 9,7 | depois | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 10,2 | depois | online | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 10,8 | depois | online | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 11,3 | depois | online | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 11,8 | depois | online | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 12,4 | depois | online | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 12,9 | depois | online | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 13,4 | depois | online | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 13,9 | depois | online | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 14,4 | depois | online | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 14,9 | depois | online | CLOSED | respondeu | 1 | 7,4 | completo |
| 15,4 | depois | online | CLOSED | respondeu | 1 | 6,3 | completo |
| 16,0 | depois | online | CLOSED | respondeu | 1 | 5,7 | completo |
| 16,5 | depois | online | CLOSED | respondeu | 1 | 5,3 | completo |
| 17,0 | depois | online | CLOSED | respondeu | 1 | 6,2 | completo |

**Linha do tempo (cb_3s):**

| t (s) | Fase | Monitor | Circuito | Situação S1 | Tentativas | Tempo S1 (ms) | Consulta |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0,0 | antes | online | CLOSED | respondeu | 1 | 5,0 | completo |
| 0,5 | antes | online | CLOSED | respondeu | 1 | 4,3 | completo |
| 1,0 | queda | online | CLOSED | respondeu | 1 | 6,0 | completo |
| 1,6 | queda | online | CLOSED | fora_do_ar | 3 | 688,8 | parcial |
| 2,8 | queda | online | CLOSED | fora_do_ar | 3 | 672,3 | parcial |
| 3,9 | queda | offline | OPEN | fora_do_ar | 3 | 686,7 | parcial |
| 5,1 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 5,6 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 6,2 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 6,7 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 7,2 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 7,7 | queda | offline | OPEN | fora_do_ar | 1 | 4,3 | parcial |
| 8,2 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 8,7 | queda | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 9,2 | depois | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 9,8 | depois | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 10,3 | depois | offline | OPEN | circuito_aberto | 0 | 0,0 | parcial |
| 10,8 | depois | offline | CLOSED | respondeu | 1 | 7,5 | completo |
| 11,3 | depois | online | CLOSED | respondeu | 1 | 6,5 | completo |
| 11,8 | depois | online | CLOSED | respondeu | 1 | 5,8 | completo |
| 12,3 | depois | online | CLOSED | respondeu | 1 | 6,7 | completo |
| 12,8 | depois | online | CLOSED | respondeu | 1 | 6,2 | completo |
