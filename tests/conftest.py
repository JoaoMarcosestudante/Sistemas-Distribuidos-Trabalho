# -*- coding: utf-8 -*-
"""
Infraestrutura dos testes de integração.

Sobe PROCESSOS REAIS (os 4 serviços, o backend e o servidor do frontend) em
portas próprias de teste (15001-15004, 18000 e 18080), para não colidir com uma
demonstração que esteja rodando nas portas oficiais. Ao final, encerra tudo.
"""

import os
import socket
import subprocess
import sys
import time

import httpx
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "backend"))

PORTAS_SERVICOS = {1: 15001, 2: 15002, 3: 15003, 4: 15004}
PORTA_BACKEND = 18000
PORTA_FRONTEND = 18080
BACKEND = "http://127.0.0.1:{}".format(PORTA_BACKEND)
FRONTEND = "http://127.0.0.1:{}".format(PORTA_FRONTEND)
TOKEN = "token-de-teste"
ARQUIVOS = {
    1: "servicos/servico_1_viacao_maraba.py",
    2: "servicos/servico_2_transbrasil.py",
    3: "servicos/servico_3_expresso_para.py",
    4: "servicos/servico_4_rodoviaria_sul.py",
}


def _esperar_porta(porta, limite=15.0):
    fim = time.time() + limite
    while time.time() < fim:
        try:
            with socket.create_connection(("127.0.0.1", porta), timeout=0.3):
                return True
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("porta {} não abriu a tempo".format(porta))


@pytest.fixture(scope="session")
def sistema(tmp_path_factory):
    pasta_logs = tmp_path_factory.mktemp("logs")
    env = dict(os.environ, ADMIN_TOKEN=TOKEN, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    for sid, porta in PORTAS_SERVICOS.items():
        env["SERVICO_PORTA_{}".format(sid)] = str(porta)
        env["SERVICO_URL_{}".format(sid)] = "http://127.0.0.1:{}".format(porta)
    env.update({
        "BACKEND_PORTA": str(PORTA_BACKEND),
        "BACKEND_PASTA_LOGS": str(pasta_logs),
        "FRONTEND_PORTA": str(PORTA_FRONTEND),
        "FRONTEND_ORIGENS": FRONTEND,
        "BACKEND_URL": BACKEND,
        # valores menores que os de produção para os testes serem rápidos
        "TIMEOUT_S": "1.0",
        "CB_TEMPO_ABERTO_S": "2",
        "MONITOR_INTERVALO_S": "0.5",
    })
    processos = []
    saida = open(os.path.join(str(pasta_logs), "processos.log"), "w")
    try:
        for sid, arquivo in ARQUIVOS.items():
            processos.append(subprocess.Popen([sys.executable, os.path.join(RAIZ, arquivo)], cwd=RAIZ, env=env,
                                              stdout=saida, stderr=subprocess.STDOUT))
        for porta in PORTAS_SERVICOS.values():
            _esperar_porta(porta)
        processos.append(subprocess.Popen([sys.executable, os.path.join(RAIZ, "backend", "executar.py")], cwd=RAIZ,
                                          env=env, stdout=saida, stderr=subprocess.STDOUT))
        processos.append(subprocess.Popen([sys.executable, os.path.join(RAIZ, "frontend", "servidor.py")], cwd=RAIZ,
                                          env=env, stdout=saida, stderr=subprocess.STDOUT))
        _esperar_porta(PORTA_BACKEND)
        _esperar_porta(PORTA_FRONTEND)
        yield {"backend": BACKEND, "frontend": FRONTEND, "token": TOKEN, "portas": PORTAS_SERVICOS,
               "logs": str(pasta_logs)}
    finally:
        for p in processos:
            p.terminate()
        for p in processos:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
        saida.close()


@pytest.fixture
def api(sistema):
    """Cliente HTTP do backend; antes de cada teste restaura todos os serviços e zera os circuitos."""
    with httpx.Client(base_url=sistema["backend"], timeout=15) as cliente:
        for sid in PORTAS_SERVICOS:
            _restaurar_servico(cliente, sid)
        cliente.put("/api/admin/configuracao", json={"timeout_s": 1.0, "max_tentativas": 3, "backoff_base_s": 0.1,
                                                     "orcamento_s": 3.0, "cb_limite_falhas": 3, "cb_tempo_aberto_s": 2})
        cliente.post("/api/admin/resetar")
        yield cliente
        for sid in PORTAS_SERVICOS:
            _restaurar_servico(cliente, sid)


def _restaurar_servico(cliente, sid):
    # o serviço pode estar com a porta fechada por um teste de queda: espera voltar
    for _ in range(100):
        r = cliente.put("/api/admin/servicos/{}/simulacao".format(sid),
                        json={"modo": "normal", "latencia_ms": 0, "taxa_falha": 0, "falhas_programadas": 0})
        if r.status_code == 200:
            return
        time.sleep(0.1)
    raise RuntimeError("serviço {} não voltou".format(sid))


def data_futura(dias=10):
    import datetime
    return (datetime.date.today() + datetime.timedelta(days=dias)).isoformat()


def consultar(cliente, origem="Marabá", destino="Belém", modo="concorrente", dias=10):
    r = cliente.get("/api/viagens", params={"origem": origem, "destino": destino, "data": data_futura(dias),
                                            "modo": modo})
    assert r.status_code == 200, r.text
    return r.json()


def por_empresa(resposta):
    return {s["empresa_id"]: s for s in resposta["servicos"]}
