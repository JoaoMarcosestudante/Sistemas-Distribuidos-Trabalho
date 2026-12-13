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


# ============================================================================
# REGISTRO DE EVENTOS (persistência assíncrona em eventos.jsonl)
# ============================================================================
import json as _json
import threading as _threading
import time as _time

SERVICO_TESTE = {"id": 1, "nome": "Viação Marabá"}


def _linhas(registro):
    with open(registro.caminho_arquivo, encoding="utf-8") as arquivo:
        return [_json.loads(linha) for linha in arquivo]


def test_registro_grava_em_ordem_de_id_com_varias_threads(tmp_path, capsys):
    registro = Registro(str(tmp_path), [1])

    def produzir():
        for i in range(250):
            registro.registrar("chamada", "evento {}".format(i), servico=SERVICO_TESTE, tempo_ms=1.5)

    threads = [_threading.Thread(target=produzir) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert registro.encerrar()
    linhas = _linhas(registro)
    assert [e["id"] for e in linhas] == list(range(1, 1001))      # completo e na ordem dos ids
    assert linhas == registro.eventos(apos_id=0, limite=5000)     # idêntico ao que está na memória
    assert registro.estado_persistencia()["gravados"] == 1000


def test_registro_mantem_o_formato_da_linha_jsonl(tmp_path, capsys):
    registro = Registro(str(tmp_path), [1])
    evento = registro.registrar("chamada", "Conexão recusada", nivel="erro", servico=SERVICO_TESTE,
                                tempo_ms=2.5, tentativas=3)
    registro.encerrar()
    with open(registro.caminho_arquivo, encoding="utf-8") as arquivo:
        assert arquivo.read() == _json.dumps(evento, ensure_ascii=False) + "\n"   # UTF-8, uma linha por evento


def test_registrar_nao_espera_o_disco_e_o_evento_ja_esta_na_memoria(tmp_path, capsys):
    registro = Registro(str(tmp_path), [1])
    liberar = _threading.Event()
    gravar_original = registro._gravar_lote

    def gravar_lento(arquivo, eventos, fechar=False):
        liberar.wait(5)                      # simula um disco travado
        return gravar_original(arquivo, eventos, fechar)

    registro._gravar_lote = gravar_lento
    inicio = _time.perf_counter()
    for i in range(50):
        registro.registrar("chamada", "evento {}".format(i), servico=SERVICO_TESTE)
    assert _time.perf_counter() - inicio < 0.5         # não bloqueou esperando o disco
    assert registro.ultimo_id() == 50
    assert len(registro.eventos(apos_id=0, limite=100)) == 50   # o painel já enxerga tudo
    liberar.set()
    assert registro.encerrar()
    assert [e["id"] for e in _linhas(registro)] == list(range(1, 51))


def test_encerrar_drena_a_fila_e_e_idempotente(tmp_path, capsys):
    registro = Registro(str(tmp_path), [1])
    for i in range(300):
        registro.registrar("chamada", "evento {}".format(i))
    registro.registrar("sistema", "Backend encerrado")
    assert registro.encerrar()
    assert registro.encerrar()                          # segunda chamada não trava nem falha
    linhas = _linhas(registro)
    assert len(linhas) == 301 and linhas[-1]["mensagem"] == "Backend encerrado"
    assert registro.estado_persistencia()["escritor_ativo"] is False


def test_evento_depois_do_encerramento_tambem_e_gravado_em_ordem(tmp_path, capsys):
    registro = Registro(str(tmp_path), [1])
    registro.registrar("sistema", "antes")
    registro.encerrar()
    registro.registrar("sistema", "depois 1")
    registro.registrar("sistema", "depois 2")
    assert [e["mensagem"] for e in _linhas(registro)] == ["antes", "depois 1", "depois 2"]


def test_falha_de_disco_nao_derruba_nem_mata_o_escritor(tmp_path, capsys):
    registro = Registro(str(tmp_path), [1])
    registro._espera_retry_s = 0.01
    caminho_bom = registro.caminho_arquivo
    registro.caminho_arquivo = str(tmp_path)            # um diretório: abrir para escrita falha
    registro.registrar("chamada", "perdido no disco")   # não levanta exceção
    for _ in range(200):
        if registro.estado_persistencia()["nao_persistidos"]:
            break
        _time.sleep(0.01)
    estado = registro.estado_persistencia()
    assert estado["nao_persistidos"] == 1 and estado["erros_escrita"] == 3
    assert estado["escritor_ativo"] is True             # a thread continua viva
    assert "não gravados" in capsys.readouterr().err    # o problema foi avisado (não é silencioso)
    assert registro.eventos(apos_id=0)[-1]["mensagem"] == "perdido no disco"   # segue na memória
    registro.caminho_arquivo = caminho_bom              # o disco "voltou"
    registro.registrar("chamada", "gravado depois")
    assert registro.encerrar()
    assert [e["mensagem"] for e in _linhas(registro)] == ["gravado depois"]
