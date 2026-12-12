# -*- coding: utf-8 -*-
"""
Experimentos do Trabalho 2 — Comparador de Passagens Rodoviárias
================================================================

Executa os 6 experimentos obrigatórios contra o sistema REAL em execução
(4 serviços + backend), usando apenas as APIs públicas e administrativas:

  1  Funcionamento normal ............ exp1_funcionamento_normal.csv
  2  Latência da rede ................ exp2_latencia.csv
  3  Serviço indisponível ............ exp3_indisponibilidade.csv
  4  Falhas recorrentes e Circuit Breaker  exp4_circuit_breaker.csv
  5  Múltiplas requisições simultâneas    exp5_simultaneas.csv (+ exp5_requisicoes.csv)
  6  Recuperação do serviço .......... exp6_recuperacao.csv

Também grava:
  resultados/resumo.json             estatísticas calculadas a partir dos CSVs
  resultados/eventos_experimentos.jsonl  todos os eventos do backend gerados durante a execução

Nenhum número é inventado: tudo vem das respostas do backend e dos
tempos medidos aqui. Depois de executar, gere gráficos e relatório com:
    python experimentos/gerar_graficos.py

Uso (com serviços e backend no ar):
    python experimentos/executar_experimentos.py                 -> todos (≈ 4 min)
    python experimentos/executar_experimentos.py --experimentos 1,4
    python experimentos/executar_experimentos.py --rapido        -> menos repetições (≈ 2 min)
"""

import argparse
import concurrent.futures
import csv
import datetime
import json
import os
import platform
import statistics
import sys
import threading
import time

import httpx

PASTA = os.path.dirname(os.path.abspath(__file__))
PASTA_RESULTADOS = os.path.join(PASTA, "resultados")
NOMES = {1: "Viação Marabá", 2: "TransBrasil", 3: "Expresso Pará", 4: "Rodoviária Sul"}
CONFIG_PADRAO = {"timeout_s": 2.0, "max_tentativas": 3, "backoff_base_s": 0.2, "orcamento_s": 3.5,
                 "cb_limite_falhas": 3, "cb_tempo_aberto_s": 10.0}


# ============================================================================
# APOIO
# ============================================================================
class Sistema:
    def __init__(self, url_backend):
        self.url = url_backend.rstrip("/")
        self.http = httpx.Client(base_url=self.url, timeout=30)
        self.data = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()

    def consultar(self, modo="concorrente", origem="Marabá", destino="Belém", cliente=None):
        http = cliente or self.http
        inicio = time.perf_counter()
        r = http.get("/api/viagens", params={"origem": origem, "destino": destino, "data": self.data, "modo": modo})
        r.raise_for_status()
        corpo = r.json()
        corpo["_tempo_cliente_ms"] = round((time.perf_counter() - inicio) * 1000, 1)
        return corpo

    def simular(self, sid, modo="normal", latencia_ms=0, taxa_falha=0.0, falhas_programadas=0):
        r = self.http.put("/api/admin/servicos/{}/simulacao".format(sid), json={
            "modo": modo, "latencia_ms": latencia_ms, "taxa_falha": taxa_falha, "falhas_programadas": falhas_programadas})
        if r.status_code != 200:
            raise RuntimeError("falha ao configurar serviço {}: {}".format(sid, r.text))

    def derrubar(self, sid, duracao_s, abrupta=True):
        r = self.http.post("/api/admin/servicos/{}/queda".format(sid), json={"duracao_s": duracao_s, "abrupta": abrupta})
        if r.status_code != 200:
            raise RuntimeError("falha ao derrubar serviço {}: {}".format(sid, r.text))

    def configurar(self, **valores):
        cfg = dict(CONFIG_PADRAO, **valores)
        r = self.http.put("/api/admin/configuracao", json=cfg)
        if r.status_code != 200:
            raise RuntimeError("configuração recusada: " + r.text)

    def resetar(self):
        self.http.post("/api/admin/resetar")

    def monitoramento(self):
        return self.http.get("/api/monitoramento").json()

    def ultimo_evento(self):
        return self.http.get("/api/monitoramento/eventos", params={"limite": 1}).json()["ultimo_evento_id"]

    def eventos_desde(self, evento_id):
        """Todos os eventos com id > evento_id (paginando de 5000 em 5000)."""
        eventos = []
        while True:
            lote = self.http.get("/api/monitoramento/eventos", params={"apos_id": evento_id, "limite": 5000}).json()["eventos"]
            if not lote:
                return eventos
            eventos.extend(lote)
            evento_id = lote[-1]["id"]

    def esperar_servico_no_ar(self, sid, limite_s=40):
        fim = time.time() + limite_s
        while time.time() < fim:
            try:
                self.simular(sid, "normal")
                return True
            except RuntimeError:
                time.sleep(0.3)
        raise RuntimeError("serviço {} não voltou em {} s".format(sid, limite_s))

    def restaurar_tudo(self):
        for sid in NOMES:
            self.esperar_servico_no_ar(sid)
        self.configurar()
        self.resetar()


def por_empresa(resposta):
    return {s["empresa_id"]: s for s in resposta["servicos"]}


def gravar_csv(nome, linhas):
    if not linhas:
        return
    os.makedirs(PASTA_RESULTADOS, exist_ok=True)
    caminho = os.path.join(PASTA_RESULTADOS, nome)
    colunas = list(linhas[0].keys())
    for linha in linhas[1:]:
        for c in linha:
            if c not in colunas:
                colunas.append(c)
    with open(caminho, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=colunas)
        escritor.writeheader()
        escritor.writerows(linhas)
    print("   -> {} ({} linhas)".format(os.path.relpath(caminho), len(linhas)))


def titulo(texto):
    print("\n" + "=" * 74 + "\n  " + texto + "\n" + "=" * 74, flush=True)


def linha_servicos(resposta, prefixo=""):
    linha = {}
    for sid, s in por_empresa(resposta).items():
        linha["{}status_s{}".format(prefixo, sid)] = s["status"]
        linha["{}tempo_s{}_ms".format(prefixo, sid)] = s["tempo_ms"]
        linha["{}tentativas_s{}".format(prefixo, sid)] = s["tentativas"]
        linha["{}viagens_s{}".format(prefixo, sid)] = s["quantidade_viagens"]
    return linha


def p95(valores):
    if not valores:
        return None
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, int(round(0.95 * (len(ordenados) - 1))))]


# ============================================================================
# EXPERIMENTO 1 — FUNCIONAMENTO NORMAL
# ============================================================================
def experimento_1(sis, repeticoes):
    titulo("EXPERIMENTO 1 — Funcionamento normal ({} consultas por modo)".format(repeticoes))
    sis.restaurar_tudo()
    sis.consultar()          # aquecimento (abre conexões keep-alive), não entra na amostra
    linhas = []
    for modo in ("concorrente", "sequencial"):
        for i in range(1, repeticoes + 1):
            r = sis.consultar(modo)
            linha = {"modo": modo, "rodada": i, "status": r["status"], "responderam": r["resumo"]["responderam"],
                     "viagens": r["total_viagens"], "tempo_total_ms": r["tempo_total_ms"],
                     "tempo_cliente_ms": r["_tempo_cliente_ms"]}
            linha.update(linha_servicos(r))
            linhas.append(linha)
        tempos = [l["tempo_total_ms"] for l in linhas if l["modo"] == modo]
        print("   {:<12} tempo total médio {:7.1f} ms | viagens {} | 4/4 em {}/{} consultas".format(
            modo, statistics.mean(tempos), linhas[-1]["viagens"],
            sum(1 for l in linhas if l["modo"] == modo and l["responderam"] == 4), repeticoes))
    gravar_csv("exp1_funcionamento_normal.csv", linhas)
    return linhas


# ============================================================================
# EXPERIMENTO 2 — LATÊNCIA DA REDE
# ============================================================================
def experimento_2(sis, repeticoes):
    titulo("EXPERIMENTO 2 — Latência da rede")
    linhas = []
    # Para isolar o efeito da latência e do timeout, o Circuit Breaker é "afrouxado"
    # (50 falhas para abrir). O comportamento do disjuntor é medido no experimento 4.
    sis.restaurar_tudo()
    sis.configurar(cb_limite_falhas=50)
    sis.consultar()

    print("   Cenário A: atraso só no Serviço 3 (Expresso Pará), modo concorrente")
    for atraso in (0, 250, 500, 1000, 1500, 1900, 2500, 3000):
        sis.simular(3, "latencia" if atraso else "normal", latencia_ms=atraso)
        for i in range(1, repeticoes + 1):
            r = sis.consultar("concorrente")
            linha = {"cenario": "um_servico_lento", "modo": "concorrente", "atraso_ms": atraso, "rodada": i,
                     "status": r["status"], "responderam": r["resumo"]["responderam"], "viagens": r["total_viagens"],
                     "tempo_total_ms": r["tempo_total_ms"]}
            linha.update(linha_servicos(r))
            linhas.append(linha)
        amostra = [l for l in linhas if l["cenario"] == "um_servico_lento" and l["atraso_ms"] == atraso]
        print("     atraso {:5d} ms -> total médio {:7.1f} ms | S3: {} | viagens {}".format(
            atraso, statistics.mean(l["tempo_total_ms"] for l in amostra), amostra[-1]["status_s3"], amostra[-1]["viagens"]))
    sis.simular(3, "normal")

    print("   Cenário B: o mesmo atraso nos 4 serviços, modos concorrente e sequencial")
    for atraso in (0, 250, 500, 1000, 1500):
        for sid in NOMES:
            sis.simular(sid, "latencia" if atraso else "normal", latencia_ms=atraso)
        for modo in ("concorrente", "sequencial"):
            for i in range(1, repeticoes + 1):
                r = sis.consultar(modo)
                linha = {"cenario": "todos_lentos", "modo": modo, "atraso_ms": atraso, "rodada": i,
                         "status": r["status"], "responderam": r["resumo"]["responderam"], "viagens": r["total_viagens"],
                         "tempo_total_ms": r["tempo_total_ms"]}
                linha.update(linha_servicos(r))
                linhas.append(linha)
            amostra = [l for l in linhas if l["cenario"] == "todos_lentos" and l["atraso_ms"] == atraso and l["modo"] == modo]
            print("     atraso {:5d} ms | {:<11} -> total médio {:7.1f} ms".format(
                atraso, modo, statistics.mean(l["tempo_total_ms"] for l in amostra)))
    gravar_csv("exp2_latencia.csv", linhas)
    sis.restaurar_tudo()
    return linhas


# ============================================================================
# EXPERIMENTO 3 — SERVIÇO INDISPONÍVEL
# ============================================================================
def experimento_3(sis, repeticoes):
    titulo("EXPERIMENTO 3 — Serviço indisponível")
    linhas = []

    def registrar(cenario, rodada, r, eventos):
        ids_falha = set()
        for e in eventos:
            dados = e.get("dados", {})
            if dados.get("consulta_id") != r["consulta_id"]:
                continue
            if e["tipo"] in ("tentativa_falhou", "timeout", "chamada_bloqueada") or (
                    e["tipo"] == "chamada" and not dados.get("disponivel")):
                ids_falha.add(e["servico_id"])
        linha = {"cenario": cenario, "rodada": rodada, "status": r["status"], "responderam": r["resumo"]["responderam"],
                 "viagens": r["total_viagens"], "tempo_total_ms": r["tempo_total_ms"],
                 "avisos": " | ".join(r["avisos"]), "falhas_registradas_no_log": ",".join(str(i) for i in sorted(ids_falha))}
        linha.update(linha_servicos(r))
        linhas.append(linha)
        return linha

    def rodar(cenario, preparar, n, intervalo=0.3):
        sis.restaurar_tudo()
        sis.consultar()
        preparar()
        time.sleep(0.3)
        for i in range(1, n + 1):
            marco = sis.ultimo_evento()
            r = sis.consultar()
            registrar(cenario, i, r, sis.eventos_desde(marco))
            time.sleep(intervalo)
        amostra = [l for l in linhas if l["cenario"] == cenario]
        print("   {:<28} {}/{} parciais | responderam(médio) {:.1f} | total médio {:7.1f} ms | S2: {}".format(
            cenario, sum(1 for l in amostra if l["status"] == "parcial"), n,
            statistics.mean(l["responderam"] for l in amostra), statistics.mean(l["tempo_total_ms"] for l in amostra),
            "/".join(sorted({l["status_s2"] for l in amostra}))))

    n = max(repeticoes, 8)
    rodar("A_todos_disponiveis", lambda: None, n)
    rodar("B_servico2_http503", lambda: sis.simular(2, "indisponivel"), n)
    rodar("C_servico2_processo_derrubado", lambda: sis.derrubar(2, 30), n)
    sis.esperar_servico_no_ar(2)
    rodar("D_servicos_2_e_4_http503", lambda: (sis.simular(2, "indisponivel"), sis.simular(4, "indisponivel")), n)

    # Cenários E e F: o serviço cai DURANTE a consulta (a requisição já estava em andamento).
    #   E = queda abrupta (crash): a conexão em andamento é cortada.
    #   F = desligamento gracioso: o servidor fecha a porta mas termina a requisição em andamento.
    for cenario, abrupta in (("E_queda_abrupta_durante_a_consulta", True), ("F_desligamento_gracioso_durante_a_consulta", False)):
        print("   {}  (Serviço 2 com 1,5 s de latência cai 0,4 s depois de a consulta começar)".format(cenario))
        for i in range(1, min(n, 5) + 1):
            sis.restaurar_tudo()
            sis.consultar()
            sis.simular(2, "latencia", latencia_ms=1500)
            marco = sis.ultimo_evento()
            resultado = {}
            t = threading.Thread(target=lambda: resultado.update(sis.consultar()))
            t.start()
            time.sleep(0.4)
            sis.derrubar(2, 3, abrupta=abrupta)
            t.join()
            linha = registrar(cenario, i, resultado, sis.eventos_desde(marco))
            print("     rodada {}: {} | S2 {} após {} tentativa(s) | total {:.0f} ms".format(
                i, linha["status"], linha["status_s2"], linha["tentativas_s2"], linha["tempo_total_ms"]))
            sis.esperar_servico_no_ar(2)
    gravar_csv("exp3_indisponibilidade.csv", linhas)
    sis.restaurar_tudo()
    return linhas


# ============================================================================
# EXPERIMENTO 4 — FALHAS RECORRENTES E CIRCUIT BREAKER
# ============================================================================
def experimento_4(sis, _repeticoes):
    titulo("EXPERIMENTO 4 — Falhas recorrentes e Circuit Breaker (Serviço 4, ≈ 30 s)")
    sis.restaurar_tudo()
    sis.consultar()
    cb_tempo = CONFIG_PADRAO["cb_tempo_aberto_s"]
    marco = sis.ultimo_evento()
    inicio = time.time()
    sis.simular(4, "indisponivel")
    restaurado_em = None
    linhas = []
    fechou_em = None
    while True:
        t_rel = time.time() - inicio
        # O serviço volta a funcionar 1,5 tempo de espera depois do início: o 1º HALF_OPEN ainda
        # encontra o serviço fora (volta para OPEN) e o 2º o encontra recuperado (vai para CLOSED).
        if restaurado_em is None and t_rel >= 1.5 * cb_tempo + 2:
            sis.simular(4, "normal")
            restaurado_em = round(t_rel, 2)
            print("   t={:5.1f} s  >>> Serviço 4 restaurado (modo normal)".format(t_rel))
        cb_antes = sis.monitoramento()["servicos"][3]["circuito"]["estado"]
        r = sis.consultar()
        s4 = por_empresa(r)[4]
        linha = {"t_s": round(t_rel, 2), "servico_4": "restaurado" if restaurado_em else "falhando",
                 "circuito_antes": cb_antes, "circuito_depois": s4["circuito"], "status_s4": s4["status"],
                 "tentativas_s4": s4["tentativas"], "tempo_s4_ms": s4["tempo_ms"], "teste_half_open": s4["teste_half_open"],
                 "status_consulta": r["status"], "responderam": r["resumo"]["responderam"],
                 "tempo_total_ms": r["tempo_total_ms"]}
        linhas.append(linha)
        if cb_antes != s4["circuito"] or s4["teste_half_open"]:
            print("   t={:5.1f} s  {:<9} -> {:<9} S4={:<16} tentativas={} {}".format(
                t_rel, cb_antes, s4["circuito"], s4["status"], s4["tentativas"],
                "(chamada de teste)" if s4["teste_half_open"] else ""))
        if restaurado_em and s4["circuito"] == "CLOSED" and fechou_em is None:
            fechou_em = t_rel
        if fechou_em is not None and t_rel - fechou_em >= 2.5:
            break
        if t_rel > 6 * cb_tempo:
            print("   (limite de tempo atingido)")
            break
        time.sleep(0.5)
    eventos = [e for e in sis.eventos_desde(marco) if e["servico_id"] == 4 and e["tipo"] == "circuito" and "de" in e["dados"]]
    transicoes = [{"t_s": round((datetime.datetime.fromisoformat(e["momento"]).timestamp() - inicio), 2),
                   "de": e["dados"]["de"], "para": e["dados"]["para"], "motivo": e["dados"]["motivo"]} for e in eventos]
    gravar_csv("exp4_circuit_breaker.csv", linhas)
    gravar_csv("exp4_transicoes.csv", transicoes)
    sis.restaurar_tudo()
    return linhas, transicoes, restaurado_em


# ============================================================================
# EXPERIMENTO 5 — MÚLTIPLAS REQUISIÇÕES SIMULTÂNEAS
# ============================================================================
def experimento_5(sis, repeticoes, niveis=(1, 5, 10, 25, 50, 100)):
    titulo("EXPERIMENTO 5 — Múltiplas requisições simultâneas (atraso de 200 ms em cada serviço)")
    sis.restaurar_tudo()
    for sid in NOMES:
        sis.simular(sid, "latencia", latencia_ms=200)
    sis.consultar()
    consultas_por_cliente = 3
    linhas, requisicoes = [], []
    for n in niveis:
        barreira = threading.Barrier(n)

        def cliente(indice):
            resultados = []
            with httpx.Client(base_url=sis.url, timeout=30) as http:
                barreira.wait()
                for k in range(consultas_por_cliente):
                    try:
                        r = sis.consultar(cliente=http)
                        resultados.append({"clientes": n, "cliente": indice, "consulta": k + 1, "ok": True,
                                           "status": r["status"], "responderam": r["resumo"]["responderam"],
                                           "tempo_cliente_ms": r["_tempo_cliente_ms"],
                                           "tempo_backend_ms": r["tempo_total_ms"]})
                    except Exception as e:  # noqa: BLE001
                        resultados.append({"clientes": n, "cliente": indice, "consulta": k + 1, "ok": False,
                                           "status": type(e).__name__, "responderam": 0, "tempo_cliente_ms": None,
                                           "tempo_backend_ms": None})
            return resultados

        inicio = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:
            lotes = list(pool.map(cliente, range(n)))
        duracao = time.perf_counter() - inicio
        reqs = [r for lote in lotes for r in lote]
        requisicoes.extend(reqs)
        tempos = [r["tempo_cliente_ms"] for r in reqs if r["ok"]]
        completas = sum(1 for r in reqs if r["ok"] and r["status"] == "completo")
        linha = {"clientes_simultaneos": n, "requisicoes": len(reqs), "atendidas": sum(1 for r in reqs if r["ok"]),
                 "completas_4de4": completas, "falhas": sum(1 for r in reqs if not r["ok"]),
                 "duracao_total_s": round(duracao, 3), "vazao_req_s": round(len(reqs) / duracao, 2),
                 "tempo_medio_ms": round(statistics.mean(tempos), 1) if tempos else None,
                 "tempo_mediana_ms": round(statistics.median(tempos), 1) if tempos else None,
                 "tempo_p95_ms": round(p95(tempos), 1) if tempos else None,
                 "tempo_max_ms": round(max(tempos), 1) if tempos else None,
                 "tempo_min_ms": round(min(tempos), 1) if tempos else None}
        linhas.append(linha)
        print("   {:4d} clientes x {} consultas: {:4d}/{:<4d} atendidas | completas {:4d} | médio {:7.1f} ms | p95 {:7.1f} ms | {:6.1f} req/s".format(
            n, consultas_por_cliente, linha["atendidas"], linha["requisicoes"], completas, linha["tempo_medio_ms"] or 0,
            linha["tempo_p95_ms"] or 0, linha["vazao_req_s"]))
    gravar_csv("exp5_simultaneas.csv", linhas)
    gravar_csv("exp5_requisicoes.csv", requisicoes)
    sis.restaurar_tudo()
    return linhas


# ============================================================================
# EXPERIMENTO 6 — RECUPERAÇÃO DO SERVIÇO
# ============================================================================
def experimento_6(sis, _repeticoes):
    titulo("EXPERIMENTO 6 — Recuperação do serviço (Serviço 1 derrubado por 8 s)")
    linhas, resumo = [], []
    for variante, cb_tempo in (("cb_10s", 10.0), ("cb_3s", 3.0)):
        sis.restaurar_tudo()
        sis.configurar(cb_tempo_aberto_s=cb_tempo)
        sis.consultar()
        inicio = time.time()
        queda_s = 8.0
        derrubado_em = None
        volta_porta = None
        primeira_resposta = None
        while True:
            t_rel = time.time() - inicio
            if derrubado_em is None and t_rel >= 1.0:
                sis.derrubar(1, queda_s)
                derrubado_em = t_rel
            mon = sis.monitoramento()["servicos"][0]
            r = sis.consultar()
            s1 = por_empresa(r)[1]
            fase = "antes" if derrubado_em is None else ("queda" if t_rel < derrubado_em + queda_s else "depois")
            if fase == "depois" and volta_porta is None and mon["processo"]["processo"] == "online":
                volta_porta = t_rel
            if fase != "antes" and t_rel > derrubado_em + 0.5 and s1["status"] == "respondeu" and primeira_resposta is None:
                primeira_resposta = t_rel
            linhas.append({"variante": variante, "t_s": round(t_rel, 2), "fase": fase,
                           "processo_monitor": mon["processo"]["processo"], "circuito": s1["circuito"],
                           "status_s1": s1["status"], "tentativas_s1": s1["tentativas"], "tempo_s1_ms": s1["tempo_ms"],
                           "status_consulta": r["status"], "responderam": r["resumo"]["responderam"],
                           "tempo_total_ms": r["tempo_total_ms"]})
            if primeira_resposta is not None and t_rel - primeira_resposta > 2:
                break
            if t_rel > 40:
                break
            time.sleep(0.5)
        fim_queda = derrubado_em + queda_s
        resumo.append({"variante": variante, "cb_tempo_aberto_s": cb_tempo, "queda_inicio_s": round(derrubado_em, 2),
                       "queda_fim_programado_s": round(fim_queda, 2),
                       "primeira_resposta_apos_queda_s": round(primeira_resposta, 2) if primeira_resposta else None,
                       "atraso_recuperacao_s": round(primeira_resposta - fim_queda, 2) if primeira_resposta else None,
                       "backend_reiniciado": "não"})
        print("   {}: queda {:.1f}–{:.1f} s | backend voltou a obter resposta em t={} s (atraso de {} s após a porta reabrir)".format(
            variante, derrubado_em, fim_queda, resumo[-1]["primeira_resposta_apos_queda_s"], resumo[-1]["atraso_recuperacao_s"]))
    gravar_csv("exp6_recuperacao.csv", linhas)
    gravar_csv("exp6_resumo.csv", resumo)
    sis.restaurar_tudo()
    return linhas


# ============================================================================
# PRINCIPAL
# ============================================================================
def verificar_sistema(sis):
    try:
        m = sis.monitoramento()
    except httpx.HTTPError:
        print("ERRO: o backend não respondeu em {}. Inicie o sistema primeiro (./iniciar.sh).".format(sis.url))
        sys.exit(1)
    time.sleep(0.1)
    fora = [s["nome"] for s in m["servicos"] if s["processo"]["processo"] != "online"]
    if fora:
        print("Aguardando o monitor do backend confirmar os serviços...")
        time.sleep(3)
        m = sis.monitoramento()
        fora = [s["nome"] for s in m["servicos"] if s["processo"]["processo"] != "online"]
    if fora:
        print("ERRO: serviços fora do ar: {}. Inicie os 4 serviços antes dos experimentos.".format(", ".join(fora)))
        sys.exit(1)


def main():
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="Experimentos do Trabalho 2")
    parser.add_argument("--backend", default=os.environ.get("BACKEND_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--experimentos", default="1,2,3,4,5,6", help="lista separada por vírgula (ex.: 1,4)")
    parser.add_argument("--repeticoes", type=int, default=None)
    parser.add_argument("--rapido", action="store_true", help="menos repetições e menos níveis de carga")
    args = parser.parse_args()
    repeticoes = args.repeticoes or (3 if args.rapido else 5)
    escolhidos = [int(x) for x in args.experimentos.split(",") if x.strip()]

    sis = Sistema(args.backend)
    verificar_sistema(sis)
    os.makedirs(PASTA_RESULTADOS, exist_ok=True)
    marco = sis.ultimo_evento()
    inicio = time.time()
    metadados = {"executado_em": datetime.datetime.now().isoformat(timespec="seconds"),
                 "python": platform.python_version(), "sistema_operacional": platform.platform(),
                 "processadores": os.cpu_count(), "backend": sis.url, "data_consultada": sis.data,
                 "repeticoes": repeticoes, "configuracao_padrao": CONFIG_PADRAO, "experimentos": escolhidos}
    try:
        if 1 in escolhidos:
            experimento_1(sis, repeticoes * 4)
        if 2 in escolhidos:
            experimento_2(sis, repeticoes)
        if 3 in escolhidos:
            experimento_3(sis, repeticoes)
        if 4 in escolhidos:
            experimento_4(sis, repeticoes)
        if 5 in escolhidos:
            experimento_5(sis, repeticoes, (1, 5, 10, 25, 50) if args.rapido else (1, 5, 10, 25, 50, 100))
        if 6 in escolhidos:
            experimento_6(sis, repeticoes)
    finally:
        try:
            sis.restaurar_tudo()
        except Exception:  # noqa: BLE001
            print("AVISO: não foi possível restaurar todos os serviços ao modo normal.")
        eventos = sis.eventos_desde(marco)
        with open(os.path.join(PASTA_RESULTADOS, "eventos_experimentos.jsonl"), "w", encoding="utf-8") as arquivo:
            for e in eventos:
                arquivo.write(json.dumps(e, ensure_ascii=False) + "\n")
        metadados["duracao_s"] = round(time.time() - inicio, 1)
        metadados["eventos_registrados"] = len(eventos)
        caminho_meta = os.path.join(PASTA_RESULTADOS, "metadados.json")
        anteriores = {}
        if os.path.exists(caminho_meta):
            try:
                with open(caminho_meta, encoding="utf-8") as arquivo:
                    anteriores = json.load(arquivo)
            except ValueError:
                anteriores = {}
        execucoes = anteriores.get("execucoes", []) + [metadados]
        with open(caminho_meta, "w", encoding="utf-8") as arquivo:
            json.dump({"ultima_execucao": metadados, "execucoes": execucoes[-10:]}, arquivo, ensure_ascii=False, indent=2)
    print("\nConcluído em {:.0f} s. {} eventos do backend salvos em experimentos/resultados/eventos_experimentos.jsonl".format(
        time.time() - inicio, metadados["eventos_registrados"]))
    print("Agora gere os gráficos e o relatório:  python experimentos/gerar_graficos.py")


if __name__ == "__main__":
    main()
