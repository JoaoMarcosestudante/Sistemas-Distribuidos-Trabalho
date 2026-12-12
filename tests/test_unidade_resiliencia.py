# -*- coding: utf-8 -*-
"""
Testes de unidade do Circuit Breaker e da política de timeout/retry.

O Circuit Breaker é testado com um relógio falso (sem esperar de verdade).
O cliente resiliente é testado com httpx.MockTransport, que simula respostas
e erros de rede de forma determinística.
"""

import asyncio

import httpx
import pytest

from app.config import ConfiguracaoResiliencia
from app.integracao.cliente_empresas import ClienteEmpresas
from app.monitoramento.registro import Registro
from app.resiliencia.circuit_breaker import ABERTO, FECHADO, SEMIABERTO, CircuitBreaker


class Relogio:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


# ============================================================================
# CIRCUIT BREAKER
# ============================================================================
def test_cb_abre_apos_limite_de_falhas_consecutivas():
    cb = CircuitBreaker("S", limite_falhas=3, tempo_aberto_s=10, relogio=Relogio())
    for _ in range(2):
        cb.registrar_falha()
        assert cb.estado == FECHADO
    cb.registrar_falha()
    assert cb.estado == ABERTO
    assert cb.aberturas == 1


def test_cb_sucesso_zera_contador_de_falhas():
    cb = CircuitBreaker("S", limite_falhas=3, relogio=Relogio())
    cb.registrar_falha()
    cb.registrar_falha()
    cb.registrar_sucesso()
    cb.registrar_falha()
    cb.registrar_falha()
    assert cb.estado == FECHADO       # as falhas não foram consecutivas


def test_cb_aberto_bloqueia_chamadas():
    relogio = Relogio()
    cb = CircuitBreaker("S", limite_falhas=1, tempo_aberto_s=10, relogio=relogio)
    cb.registrar_falha()
    relogio.t += 5
    assert cb.permitir_chamada() == (False, False)
    assert cb.chamadas_bloqueadas == 1
    assert 4.9 <= cb.reabre_em_s() <= 5.1


def test_cb_half_open_libera_uma_unica_chamada_de_teste():
    relogio = Relogio()
    cb = CircuitBreaker("S", limite_falhas=1, tempo_aberto_s=10, relogio=relogio)
    cb.registrar_falha()
    relogio.t += 10
    assert cb.estado == SEMIABERTO
    assert cb.permitir_chamada() == (True, True)     # chamada de teste
    assert cb.permitir_chamada() == (False, False)   # demais continuam bloqueadas


def test_cb_half_open_sucesso_fecha_circuito():
    relogio = Relogio()
    cb = CircuitBreaker("S", limite_falhas=1, tempo_aberto_s=10, relogio=relogio)
    cb.registrar_falha()
    relogio.t += 10
    cb.permitir_chamada()
    cb.registrar_sucesso()
    assert cb.estado == FECHADO
    assert cb.falhas_consecutivas == 0


def test_cb_half_open_falha_reabre_e_reinicia_cronometro():
    relogio = Relogio()
    cb = CircuitBreaker("S", limite_falhas=1, tempo_aberto_s=10, relogio=relogio)
    cb.registrar_falha()
    relogio.t += 10
    cb.permitir_chamada()
    cb.registrar_falha()
    assert cb.estado == ABERTO
    assert cb.aberturas == 2
    relogio.t += 9
    assert cb.estado == ABERTO                       # cronômetro recomeçou
    relogio.t += 1
    assert cb.estado == SEMIABERTO


def test_cb_registra_transicoes():
    transicoes = []
    relogio = Relogio()
    cb = CircuitBreaker("S", limite_falhas=1, tempo_aberto_s=1, relogio=relogio,
                        ao_transicionar=lambda c, de, para, motivo: transicoes.append((de, para)))
    cb.registrar_falha()
    relogio.t += 1
    cb.permitir_chamada()
    cb.registrar_sucesso()
    assert transicoes == [(FECHADO, ABERTO), (ABERTO, SEMIABERTO), (SEMIABERTO, FECHADO)]


# ============================================================================
# CLIENTE RESILIENTE (timeout + retry + CB) com transporte simulado
# ============================================================================
SERVICO = [{"id": 1, "nome": "Teste", "sigla": "T", "url": "http://servico-falso"}]


def criar_cliente(tmp_path, manipulador, **config):
    cfg = ConfiguracaoResiliencia()
    cfg.timeout_s, cfg.max_tentativas, cfg.backoff_base_s, cfg.orcamento_s = 0.5, 3, 0.01, 3.0
    cfg.cb_limite_falhas, cfg.cb_tempo_aberto_s = 3, 10
    for chave, valor in config.items():
        setattr(cfg, chave, valor)
    registro = Registro(str(tmp_path), [1])
    return ClienteEmpresas(SERVICO, cfg, registro, transporte=httpx.MockTransport(manipulador)), registro


def executar(coro):
    return asyncio.run(coro)


def test_retry_recupera_falha_transitoria(tmp_path):
    chamadas = {"n": 0}

    def manipulador(request):
        chamadas["n"] += 1
        if chamadas["n"] < 3:
            return httpx.Response(503, json={"mensagem": "fora"})
        return httpx.Response(200, json={"viagens": []})

    cliente, registro = criar_cliente(tmp_path, manipulador)
    r = executar(cliente.chamar(1, "GET", "/api/viagens", "teste"))
    assert r.categoria == "ok"
    assert r.tentativas == 3
    assert registro.metricas[1].recuperadas_por_retry == 1
    assert cliente.circuitos[1].estado == FECHADO


def test_retry_tem_limite_de_tentativas(tmp_path):
    chamadas = {"n": 0}

    def manipulador(request):
        chamadas["n"] += 1
        return httpx.Response(503, json={"mensagem": "fora"})

    cliente, _ = criar_cliente(tmp_path, manipulador, max_tentativas=3)
    r = executar(cliente.chamar(1, "GET", "/api/viagens", "teste"))
    assert r.categoria == "indisponivel"
    assert chamadas["n"] == 3          # nunca mais que max_tentativas


def test_conexao_recusada_e_repetida(tmp_path):
    chamadas = {"n": 0}

    def manipulador(request):
        chamadas["n"] += 1
        raise httpx.ConnectError("recusada", request=request)

    cliente, _ = criar_cliente(tmp_path, manipulador)
    r = executar(cliente.chamar(1, "GET", "/api/viagens", "teste"))
    assert r.categoria == "erro_comunicacao"
    assert chamadas["n"] == 3


def test_timeout_nao_e_repetido(tmp_path):
    chamadas = {"n": 0}

    def manipulador(request):
        chamadas["n"] += 1
        raise httpx.ReadTimeout("lento", request=request)

    cliente, registro = criar_cliente(tmp_path, manipulador)
    r = executar(cliente.chamar(1, "GET", "/api/viagens", "teste"))
    assert r.categoria == "timeout"
    assert chamadas["n"] == 1
    assert registro.metricas[1].timeouts == 1


def test_erro_de_negocio_nao_e_falha_nem_repetido(tmp_path):
    chamadas = {"n": 0}

    def manipulador(request):
        chamadas["n"] += 1
        return httpx.Response(404, json={"mensagem": "Reserva não encontrada"})

    cliente, _ = criar_cliente(tmp_path, manipulador, cb_limite_falhas=1)
    r = executar(cliente.chamar(1, "GET", "/api/reservas/X", "teste"))
    assert r.categoria == "erro_negocio"
    assert r.respondeu
    assert chamadas["n"] == 1
    assert cliente.circuitos[1].estado == FECHADO


def test_circuito_aberto_bloqueia_sem_usar_a_rede(tmp_path):
    chamadas = {"n": 0}

    def manipulador(request):
        chamadas["n"] += 1
        return httpx.Response(503, json={})

    cliente, registro = criar_cliente(tmp_path, manipulador, max_tentativas=1, cb_limite_falhas=2)
    for _ in range(2):
        executar(cliente.chamar(1, "GET", "/api/viagens", "teste"))
    assert cliente.circuitos[1].estado == ABERTO
    antes = chamadas["n"]
    r = executar(cliente.chamar(1, "GET", "/api/viagens", "teste"))
    assert r.categoria == "circuito_aberto"
    assert r.tentativas == 0
    assert chamadas["n"] == antes          # nenhuma requisição saiu
    assert registro.metricas[1].bloqueadas == 1


def test_resposta_nao_json_e_invalida(tmp_path):
    cliente, _ = criar_cliente(tmp_path, lambda req: httpx.Response(200, text="<html>oops</html>"))
    r = executar(cliente.chamar(1, "GET", "/api/viagens", "teste"))
    assert r.categoria == "resposta_invalida"


@pytest.mark.parametrize("valores, valido", [
    ({"timeout_s": 2.0}, True),
    ({"timeout_s": 0}, False),
    ({"max_tentativas": 9}, False),
    ({"cb_limite_falhas": 0}, False),
])
def test_validacao_da_configuracao(valores, valido):
    cfg = ConfiguracaoResiliencia(**valores)
    assert (cfg.validar() == []) is valido


def test_sobrecarga_local_do_pool_nao_abre_o_circuito(tmp_path):
    def manipulador(request):
        raise httpx.PoolTimeout("sem conexões livres no pool")

    cliente, registro = criar_cliente(tmp_path, manipulador, cb_limite_falhas=1)
    r = executar(cliente.chamar(1, "GET", "/api/viagens", "teste"))
    assert r.categoria == "sobrecarga_backend"
    assert r.tentativas == 1                       # não é repetida
    assert cliente.circuitos[1].estado == FECHADO  # a culpa não é do serviço
    assert registro.metricas[1].falhas == 1
