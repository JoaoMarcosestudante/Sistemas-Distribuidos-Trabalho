# -*- coding: utf-8 -*-
"""
Testes de integração com PROCESSOS REAIS e HTTP real:
frontend (servidor estático) -> backend (FastAPI) -> 4 serviços (FastAPI).

Cobre os cenários exigidos no Trabalho 2: consulta normal, timeout, retry,
indisponibilidade, resultado parcial, abertura do Circuit Breaker, bloqueio,
HALF_OPEN, recuperação, queda real do processo, reservas e concorrência.
"""

import concurrent.futures
import time

import httpx

from conftest import PORTAS_SERVICOS, TOKEN, consultar, data_futura, por_empresa


# ============================================================================
# COMUNICAÇÃO ENTRE OS COMPONENTES
# ============================================================================
def test_frontend_serve_a_interface_e_aponta_para_o_backend(sistema):
    html = httpx.get(sistema["frontend"] + "/")
    assert html.status_code == 200
    assert "Rota Certa" in html.text and "js/api.js" in html.text
    config = httpx.get(sistema["frontend"] + "/js/config.js")
    assert sistema["backend"] in config.text
    for recurso in ("/css/estilo.css", "/js/busca.js", "/js/painel.js", "/js/reservas.js"):
        assert httpx.get(sistema["frontend"] + recurso).status_code == 200


def test_frontend_nao_expoe_arquivos_fora_da_pasta_de_experimentos(sistema):
    r = httpx.get(sistema["frontend"] + "/experimentos/../backend/app/config.py")
    assert r.status_code == 404


def test_backend_aceita_requisicoes_do_frontend_cors(sistema):
    r = httpx.options(sistema["backend"] + "/api/viagens", headers={
        "Origin": sistema["frontend"], "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") == sistema["frontend"]
    r = httpx.get(sistema["backend"] + "/api/saude", headers={"Origin": "http://site-estranho.com"})
    assert "access-control-allow-origin" not in r.headers


def test_cada_servico_responde_diretamente_por_rest(sistema):
    for sid, porta in PORTAS_SERVICOS.items():
        r = httpx.get("http://127.0.0.1:{}/api/viagens".format(porta),
                      params={"origem": "Marabá", "destino": "Belém", "data": data_futura()})
        assert r.status_code == 200
        corpo = r.json()
        assert corpo["empresa_id"] == sid and corpo["status"] == "sucesso" and corpo["viagens"]


def test_admin_dos_servicos_exige_token(sistema):
    porta = PORTAS_SERVICOS[1]
    assert httpx.get("http://127.0.0.1:{}/admin/simulacao".format(porta)).status_code == 401
    r = httpx.get("http://127.0.0.1:{}/admin/simulacao".format(porta), headers={"X-Admin-Token": TOKEN})
    assert r.status_code == 200


# ============================================================================
# CONSULTA NORMAL
# ============================================================================
def test_consulta_normal_quatro_empresas(api):
    r = consultar(api)
    assert r["status"] == "completo"
    assert r["resumo"] == {"consultados": 4, "responderam": 4, "falharam": 0}
    assert {v["empresa_id"] for v in r["viagens"]} == {1, 2, 3, 4}
    precos = [v["preco"] for v in r["viagens"]]
    assert precos == sorted(precos)
    assert r["mais_economica"]["preco"] == min(precos)
    assert r["total_viagens"] == 11          # mesma quantidade do Trabalho 1 para Marabá -> Belém


def test_consulta_sequencial_retorna_o_mesmo_conteudo(api):
    a = consultar(api, modo="concorrente")
    b = consultar(api, modo="sequencial")
    assert [v["id"] for v in a["viagens"]] == [v["id"] for v in b["viagens"]]


def test_validacao_da_pesquisa(api):
    assert api.get("/api/viagens", params={"origem": "", "destino": "Belém", "data": data_futura()}).status_code == 400
    assert api.get("/api/viagens", params={"origem": "Belém", "destino": "belém", "data": data_futura()}).status_code == 400
    assert api.get("/api/viagens", params={"origem": "A", "destino": "B", "data": "31/12/2026"}).status_code == 400


# ============================================================================
# TIMEOUT, INDISPONIBILIDADE E RESULTADO PARCIAL
# ============================================================================
def test_timeout_individual_nao_trava_a_consulta(api):
    api.put("/api/admin/servicos/3/simulacao", json={"modo": "sem_resposta"})
    inicio = time.perf_counter()
    r = consultar(api)
    duracao = time.perf_counter() - inicio
    s = por_empresa(r)
    assert s[3]["status"] == "timeout"
    assert s[3]["tentativas"] == 1                   # timeout não é repetido
    assert r["status"] == "parcial" and r["resumo"]["responderam"] == 3
    assert duracao < 2.5                             # timeout de teste = 1 s


def test_latencia_artificial_aumenta_o_tempo_do_servico(api):
    api.put("/api/admin/servicos/2/simulacao", json={"modo": "latencia", "latencia_ms": 600})
    r = consultar(api)
    s = por_empresa(r)
    assert s[2]["status"] == "respondeu"
    assert s[2]["tempo_ms"] >= 600
    assert r["tempo_total_ms"] >= 600


def test_servico_indisponivel_gera_resultado_parcial(api):
    api.put("/api/admin/servicos/2/simulacao", json={"modo": "indisponivel"})
    r = consultar(api)
    s = por_empresa(r)
    assert r["status"] == "parcial" and r["parcial"] is True
    assert s[2]["status"] == "indisponivel"
    assert s[2]["tentativas"] == 3                   # 503 é transitório: houve retry
    assert all(s[i]["status"] == "respondeu" for i in (1, 3, 4))
    assert 2 not in {v["empresa_id"] for v in r["viagens"]}
    assert any("TransBrasil" in a for a in r["avisos"])


def test_todos_os_servicos_fora_ainda_responde(api):
    for sid in PORTAS_SERVICOS:
        api.put("/api/admin/servicos/{}/simulacao".format(sid), json={"modo": "indisponivel"})
    r = consultar(api)
    assert r["status"] == "falha"
    assert r["viagens"] == [] and r["resumo"]["responderam"] == 0


def test_falhas_sao_registradas_no_log(api):
    api.put("/api/admin/servicos/4/simulacao", json={"modo": "indisponivel"})
    ultimo = api.get("/api/monitoramento/eventos", params={"limite": 1}).json()["ultimo_evento_id"]
    consultar(api)
    eventos = api.get("/api/monitoramento/eventos", params={"apos_id": ultimo, "servico_id": 4}).json()["eventos"]
    tipos = [e["tipo"] for e in eventos]
    assert "tentativa_falhou" in tipos and "retry" in tipos and "chamada" in tipos
    chamada = [e for e in eventos if e["tipo"] == "chamada"][-1]
    for campo in ("tempo_ms", "tentativas", "circuito", "categoria", "status_http"):
        assert campo in chamada["dados"]
    assert chamada["momento"] and chamada["servico"] == "Rodoviária Sul"


# ============================================================================
# RETRY
# ============================================================================
def test_retry_recupera_falhas_temporarias(api):
    api.put("/api/admin/servicos/1/simulacao", json={"modo": "normal", "falhas_programadas": 2})
    r = consultar(api)
    s = por_empresa(r)
    assert s[1]["status"] == "respondeu"
    assert s[1]["tentativas"] == 3
    m = api.get("/api/monitoramento").json()["servicos"][0]["metricas"]
    assert m["retries"] == 2 and m["recuperadas_por_retry"] == 1


def test_retry_respeita_o_limite_de_tentativas(api):
    api.put("/api/admin/servicos/1/simulacao", json={"modo": "normal", "falhas_programadas": 10})
    s = por_empresa(consultar(api))
    assert s[1]["status"] == "indisponivel" and s[1]["tentativas"] == 3
    restantes = httpx.get("http://127.0.0.1:{}/admin/simulacao".format(PORTAS_SERVICOS[1]),
                          headers={"X-Admin-Token": TOKEN}).json()["simulacao"]["falhas_programadas"]
    assert restantes == 7                            # exatamente 3 requisições chegaram ao serviço


# ============================================================================
# CIRCUIT BREAKER
# ============================================================================
def estado_cb(api, sid):
    return api.get("/api/monitoramento").json()["servicos"][sid - 1]["circuito"]


def test_circuit_breaker_ciclo_completo(api):
    api.put("/api/admin/servicos/4/simulacao", json={"modo": "indisponivel"})
    # 1) três consultas com falha -> OPEN
    for _ in range(3):
        consultar(api)
    assert estado_cb(api, 4)["estado"] == "OPEN"
    # 2) com o circuito aberto as chamadas são bloqueadas sem ir à rede
    contador_antes = httpx.get("http://127.0.0.1:{}/admin/simulacao".format(PORTAS_SERVICOS[4]),
                               headers={"X-Admin-Token": TOKEN}).json()["contadores"]["requisicoes"]
    s = por_empresa(consultar(api))
    assert s[4]["status"] == "circuito_aberto" and s[4]["tentativas"] == 0
    contador_depois = httpx.get("http://127.0.0.1:{}/admin/simulacao".format(PORTAS_SERVICOS[4]),
                                headers={"X-Admin-Token": TOKEN}).json()["contadores"]["requisicoes"]
    assert contador_depois == contador_antes
    # 3) após o tempo de espera: HALF_OPEN; teste falha (serviço ainda fora) -> OPEN de novo
    time.sleep(2.1)
    assert estado_cb(api, 4)["estado"] == "HALF_OPEN"
    s = por_empresa(consultar(api))
    assert s[4]["teste_half_open"] is True and s[4]["tentativas"] == 1
    assert estado_cb(api, 4)["estado"] == "OPEN"
    # 4) serviço recupera; após o tempo de espera, o teste passa -> CLOSED
    api.put("/api/admin/servicos/4/simulacao", json={"modo": "normal"})
    time.sleep(2.1)
    s = por_empresa(consultar(api))
    assert s[4]["status"] == "respondeu" and s[4]["teste_half_open"] is True
    cb = estado_cb(api, 4)
    assert cb["estado"] == "CLOSED" and cb["aberturas"] == 2
    # as transições ficaram registradas
    transicoes = [(e["dados"]["de"], e["dados"]["para"]) for e in
                  api.get("/api/monitoramento/eventos", params={"servico_id": 4, "tipo": "circuito"}).json()["eventos"]
                  if "de" in e["dados"]]
    assert transicoes[-4:] == [("CLOSED", "OPEN"), ("OPEN", "HALF_OPEN"), ("HALF_OPEN", "OPEN"),
                               ("OPEN", "HALF_OPEN")] or transicoes[-5:] == [
        ("CLOSED", "OPEN"), ("OPEN", "HALF_OPEN"), ("HALF_OPEN", "OPEN"), ("OPEN", "HALF_OPEN"), ("HALF_OPEN", "CLOSED")]


# ============================================================================
# QUEDA REAL DO PROCESSO E RECUPERAÇÃO
# ============================================================================
def test_queda_real_e_recuperacao_sem_reiniciar_o_backend(api):
    r = api.post("/api/admin/servicos/2/queda", json={"duracao_s": 1.5})
    assert r.status_code == 200
    time.sleep(0.5)
    s = por_empresa(consultar(api))
    assert s[2]["status"] == "fora_do_ar"            # conexão recusada de verdade
    assert s[2]["tentativas"] >= 2
    time.sleep(1.8)                                   # porta reaberta pelo próprio processo
    api.post("/api/admin/servicos/2/circuito/resetar")
    s = por_empresa(consultar(api))
    assert s[2]["status"] == "respondeu"


def _queda_durante_a_consulta(api, abrupta):
    """S2 demora 800 ms; ~0,5 s depois de a consulta começar, o processo cai."""
    api.put("/api/admin/servicos/2/simulacao", json={"modo": "latencia", "latencia_ms": 800})
    with concurrent.futures.ThreadPoolExecutor(1) as executor:
        futuro = executor.submit(lambda: consultar(httpx.Client(base_url=str(api.base_url), timeout=15)))
        time.sleep(0.3)
        api.post("/api/admin/servicos/2/queda", json={"duracao_s": 2.0, "abrupta": abrupta})
        return por_empresa(futuro.result())


def test_queda_abrupta_corta_a_requisicao_em_andamento(api):
    s = _queda_durante_a_consulta(api, abrupta=True)
    assert s[2]["status"] == "fora_do_ar"            # conexão cortada; retries encontram a porta fechada
    assert s[2]["tentativas"] >= 2
    assert all(s[i]["status"] == "respondeu" for i in (1, 3, 4))


def test_desligamento_gracioso_termina_a_requisicao_em_andamento(api):
    s = _queda_durante_a_consulta(api, abrupta=False)
    assert s[2]["status"] == "respondeu"


# ============================================================================
# RESERVAS
# ============================================================================
def pedido_reserva(viagem, quantidade=1):
    return {"empresa_id": viagem["empresa_id"], "viagem_id": viagem["id"], "origem": viagem["origem"],
            "destino": viagem["destino"], "data": viagem["data_saida"], "quantidade": quantidade,
            "passageiro": {"nome": "Passageiro Teste", "documento": "12345678900"}}


def test_reserva_consulta_e_cancelamento(api):
    r = consultar(api, origem="Marabá", destino="Parauapebas", dias=20)
    viagem = [v for v in r["viagens"] if v["empresa_id"] == 3][0]
    criada = api.post("/api/reservas", json=pedido_reserva(viagem, 2))
    assert criada.status_code == 201, criada.text
    reserva = criada.json()["reserva"]
    assert reserva["situacao"] == "confirmada" and reserva["valor_total"] == round(viagem["preco"] * 2, 2)
    # os assentos foram realmente ocupados no serviço da empresa
    depois = [v for v in consultar(api, origem="Marabá", destino="Parauapebas", dias=20)["viagens"]
              if v["id"] == viagem["id"]][0]
    assert depois["assentos_disponiveis"] == viagem["assentos_disponiveis"] - 2
    obtida = api.get("/api/reservas/3/" + reserva["localizador"]).json()["reserva"]
    assert obtida["localizador"] == reserva["localizador"]
    cancelada = api.delete("/api/reservas/3/" + reserva["localizador"]).json()["reserva"]
    assert cancelada["situacao"] == "cancelada"
    final = [v for v in consultar(api, origem="Marabá", destino="Parauapebas", dias=20)["viagens"]
             if v["id"] == viagem["id"]][0]
    assert final["assentos_disponiveis"] == viagem["assentos_disponiveis"]


def test_reserva_com_retry_nao_duplica(api):
    r = consultar(api, origem="Belém", destino="Marabá", dias=21)
    viagem = [v for v in r["viagens"] if v["empresa_id"] == 1][0]
    api.put("/api/admin/servicos/1/simulacao", json={"modo": "normal", "falhas_programadas": 1})
    criada = api.post("/api/reservas", json=pedido_reserva(viagem))
    assert criada.status_code == 201 and criada.json()["tentativas"] == 2
    depois = [v for v in consultar(api, origem="Belém", destino="Marabá", dias=21)["viagens"] if v["id"] == viagem["id"]][0]
    assert depois["assentos_disponiveis"] == viagem["assentos_disponiveis"] - 1


def test_reserva_com_empresa_fora_retorna_erro_claro(api):
    r = consultar(api, dias=22)
    viagem = [v for v in r["viagens"] if v["empresa_id"] == 2][0]
    api.put("/api/admin/servicos/2/simulacao", json={"modo": "indisponivel"})
    resp = api.post("/api/reservas", json=pedido_reserva(viagem))
    assert resp.status_code == 503
    assert "TransBrasil" in resp.json()["mensagem"]


def test_reserva_validacoes(api):
    r = consultar(api, dias=23)
    viagem = r["viagens"][0]
    pedido = pedido_reserva(viagem)
    pedido["passageiro"]["nome"] = "A"
    assert api.post("/api/reservas", json=pedido).status_code == 422
    pedido = pedido_reserva(viagem)
    pedido["data"] = "2020-01-01"
    assert api.post("/api/reservas", json=pedido).status_code == 400
    pedido = pedido_reserva(viagem)
    pedido["viagem_id"] = "XX:inexistente"
    assert api.post("/api/reservas", json=pedido).status_code == 404
    pedido = pedido_reserva(viagem, 5)
    pedido["quantidade"] = viagem["assentos_disponiveis"] + 1 if viagem["assentos_disponiveis"] < 5 else 5
    if viagem["assentos_disponiveis"] < 5:
        assert api.post("/api/reservas", json=pedido).status_code == 409


# ============================================================================
# CONCORRÊNCIA
# ============================================================================
def test_multiplas_requisicoes_simultaneas(api):
    for sid in PORTAS_SERVICOS:
        api.put("/api/admin/servicos/{}/simulacao".format(sid), json={"modo": "latencia", "latencia_ms": 300})
    url = api.base_url

    def uma(_):
        with httpx.Client(base_url=url, timeout=15) as c:
            inicio = time.perf_counter()
            r = consultar(c)
            return r["status"], time.perf_counter() - inicio

    inicio = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
        resultados = list(pool.map(uma, range(20)))
    total = time.perf_counter() - inicio
    assert all(status == "completo" for status, _ in resultados)
    # 20 consultas simultâneas de ~300 ms terminam juntas, e não em 20 x 300 ms
    assert total < 3.0


def test_painel_de_monitoramento_reflete_o_estado_real(api):
    api.put("/api/admin/servicos/3/simulacao", json={"modo": "latencia", "latencia_ms": 200})
    consultar(api)
    m = api.get("/api/monitoramento").json()
    s3 = m["servicos"][2]
    assert s3["processo"]["processo"] == "online"
    assert s3["processo"]["simulacao"]["modo"] == "latencia"
    assert s3["disponibilidade"] == "lento"
    assert s3["metricas"]["chamadas"] >= 1 and s3["metricas"]["ultimo_tempo_ms"] >= 200
    assert m["configuracao"]["timeout_s"] == 1.0
