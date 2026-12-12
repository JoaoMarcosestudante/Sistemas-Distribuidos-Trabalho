# -*- coding: utf-8 -*-
"""
Base comum dos 4 serviços de empresas (Trabalho 2: REST/JSON)
=============================================================

Este módulo é uma BIBLIOTECA: ele não roda sozinho. Cada empresa tem o seu
próprio arquivo (viacao_maraba.py, transbrasil.py, ...) com os seus dados e
chama ``executar(CONFIG)``. Assim, cada empresa continua sendo um PROCESSO
INDEPENDENTE, com a sua porta, o seu estado em memória e a sua API HTTP,
exatamente como os 4 serviços TCP do Trabalho 1.

A lógica de domínio (normalização de cidades, viagens cadastradas, viagens
genéricas para rotas não cadastradas, assentos variando por dia) foi trazida
do Trabalho 1 (trabalho1/servicos/servico_N_*.py) sem alterações de regra.

Endpoints de negócio (sujeitos à simulação de falhas):
    GET    /api/saude
    GET    /api/viagens?origem=...&destino=...&data=AAAA-MM-DD
    POST   /api/reservas                 (cabeçalho opcional Idempotency-Key)
    GET    /api/reservas/{localizador}
    DELETE /api/reservas/{localizador}

Endpoints de administração/simulação (somente localhost + X-Admin-Token):
    GET    /admin/simulacao
    PUT    /admin/simulacao              (modo, latencia_ms, taxa_falha, falhas_programadas)
    POST   /admin/queda                  (fecha a porta TCP de verdade por N segundos)
"""

import asyncio
import datetime
import os
import random
import string
import sys
import time
import uuid

import uvicorn
from fastapi import FastAPI, Header, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

# ============================================================================
# CONFIGURAÇÕES GERAIS (podem ser alteradas por variáveis de ambiente)
# ============================================================================
HOST_PADRAO = os.environ.get("SERVICOS_HOST", "127.0.0.1")
TOKEN_ADMIN = os.environ.get("ADMIN_TOKEN", "sd-2026-demo")
ENDERECOS_LOCAIS = {"127.0.0.1", "::1", "localhost", "testclient"}

MODOS_SIMULACAO = ("normal", "latencia", "instavel", "indisponivel", "sem_resposta")
TEMPO_SEM_RESPOSTA_S = 120     # no modo "sem_resposta" o serviço "trava" por este tempo

_ACENTUADOS = "áàâãäéèêëíìîïóòôõöúùûüçñÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑ"
_SEM_ACENTO = "aaaaaeeeeiiiiooooouuuucnAAAAAEEEEIIIIOOOOOUUUUCN"
_TABELA_ACENTOS = str.maketrans(_ACENTUADOS, _SEM_ACENTO)


# ============================================================================
# REGRAS DE DOMÍNIO (herdadas do Trabalho 1)
# ============================================================================
def normalizar(texto):
    """Minúsculas, sem acentos e sem espaços extras ('Marabá' -> 'maraba')."""
    return " ".join(str(texto).translate(_TABELA_ACENTOS).lower().split())


def data_valida(texto):
    try:
        datetime.date.fromisoformat(str(texto))
        return True
    except ValueError:
        return False


def somar_minutos(data, horario, minutos):
    """Devolve (data_chegada, horario_chegada) somando 'minutos' à saída."""
    inicio = datetime.datetime.fromisoformat("{}T{}".format(data, horario))
    fim = inicio + datetime.timedelta(minutes=minutos)
    return fim.date().isoformat(), fim.strftime("%H:%M")


def gerar_viagens_genericas(config, origem, destino):
    """Viagens para rotas não cadastradas (mesma fórmula do Trabalho 1)."""
    semente = sum(ord(c) for c in normalizar(origem) + "->" + normalizar(destino))
    duracao_base = 120 + (semente * 7) % 480          # entre 2h e 10h
    viagens = []
    for indice, saida in enumerate(config["horarios_genericos"]):
        duracao = duracao_base + indice * 10
        preco = round((duracao * 0.33 + 15 + indice * 7.5) * config["fator_preco_generico"], 2)
        assentos = (semente + indice * 11 + config["porta_original"]) % 35 + 3
        viagens.append((saida, duracao, preco, assentos))
    return viagens


def slug_cidade(texto):
    return "".join(c if c.isalnum() else "_" for c in normalizar(texto))


# ============================================================================
# ESTADO DO SERVIÇO (em memória, exclusivo deste processo)
# ============================================================================
class EstadoServico:
    def __init__(self, config):
        self.config = config
        self.simulacao = {
            "modo": "normal",
            "latencia_ms": 0,
            "taxa_falha": 0.0,
            "falhas_programadas": 0,
        }
        self.queda_ate = 0.0          # time.time() até quando a porta fica fechada
        self.iniciado_em = time.time()
        self.reservas = {}            # localizador -> reserva
        self.ocupacao = {}            # viagem_id -> assentos reservados
        self.idempotencia = {}        # Idempotency-Key -> (status_http, corpo)
        self.contadores = {"requisicoes": 0, "respondidas": 0, "falhas_simuladas": 0}

    # ---------------- catálogo de viagens ----------------
    def viagens(self, origem, destino, data):
        cfg = self.config
        chave = (normalizar(origem), normalizar(destino))
        dados = cfg["rotas"].get(chave) or gerar_viagens_genericas(cfg, origem, destino)
        dia = datetime.date.fromisoformat(data).day
        resultado = []
        for saida, duracao, preco, assentos in dados:
            viagem_id = "{}:{}:{}:{}:{}".format(cfg["sigla"], slug_cidade(origem), slug_cidade(destino),
                                                data, saida.replace(":", ""))
            data_chegada, chegada = somar_minutos(data, saida, duracao)
            capacidade = max(0, assentos - (dia % 4))      # regra do Trabalho 1
            livres = max(0, capacidade - self.ocupacao.get(viagem_id, 0))
            resultado.append({
                "id": viagem_id,
                "origem": origem,
                "destino": destino,
                "data_saida": data,
                "saida": saida,
                "data_chegada": data_chegada,
                "chegada": chegada,
                "duracao_min": duracao,
                "preco": preco,
                "assentos_disponiveis": livres,
                "classe": cfg["classe"],
            })
        return resultado

    def localizar_viagem(self, viagem_id, origem, destino, data):
        for v in self.viagens(origem, destino, data):
            if v["id"] == viagem_id:
                return v
        return None


# ============================================================================
# MODELOS DE ENTRADA
# ============================================================================
class Passageiro(BaseModel):
    nome: str = Field(min_length=3, max_length=80)
    documento: str = Field(min_length=5, max_length=20)


class PedidoReserva(BaseModel):
    viagem_id: str = Field(min_length=5, max_length=120)
    origem: str = Field(min_length=2, max_length=60)
    destino: str = Field(min_length=2, max_length=60)
    data: str
    passageiro: Passageiro
    quantidade: int = Field(default=1, ge=1, le=5)


class ConfigSimulacao(BaseModel):
    modo: str = "normal"
    latencia_ms: int = Field(default=0, ge=0, le=60000)
    taxa_falha: float = Field(default=0.0, ge=0.0, le=1.0)
    falhas_programadas: int = Field(default=0, ge=0, le=100)


class PedidoQueda(BaseModel):
    duracao_s: float = Field(gt=0, le=600)
    # abrupta=True simula um travamento/crash: as conexões em andamento são cortadas.
    # abrupta=False simula um desligamento "educado": termina o que estava em andamento.
    abrupta: bool = True


# ============================================================================
# APLICAÇÃO FASTAPI DE UMA EMPRESA
# ============================================================================
def criar_app(config):
    estado = EstadoServico(config)
    app = FastAPI(title="Serviço {} ({})".format(config["id"], config["nome"]),
                  description="API REST/JSON da empresa simulada {}".format(config["nome"]),
                  version="2.0")
    app.state.estado = estado

    def log(mensagem):
        print("[{}] {}".format(time.strftime("%H:%M:%S"), mensagem), flush=True)

    def erro(status_http, mensagem, **extra):
        corpo = {"servico": config["nome"], "empresa_id": config["id"], "status": "erro",
                 "mensagem": mensagem}
        corpo.update(extra)
        return JSONResponse(status_code=status_http, content=corpo)

    # ---------------- simulação de falhas (middleware) ----------------
    @app.middleware("http")
    async def simular_falhas(request: Request, call_next):
        if not request.url.path.startswith("/api/"):
            return await call_next(request)          # /admin e /docs nunca são afetados
        estado.contadores["requisicoes"] += 1
        sim = estado.simulacao
        modo = sim["modo"]

        if modo == "sem_resposta":
            log("SIMULAÇÃO sem_resposta: segurando {} {}".format(request.method, request.url.path))
            await asyncio.sleep(TEMPO_SEM_RESPOSTA_S)
            return erro(504, "Serviço travado (simulação)")
        if modo == "indisponivel":
            estado.contadores["falhas_simuladas"] += 1
            log("SIMULAÇÃO indisponível: 503 para {} {}".format(request.method, request.url.path))
            return erro(503, "Serviço indisponível (simulação)")
        if sim["falhas_programadas"] > 0:
            sim["falhas_programadas"] -= 1
            estado.contadores["falhas_simuladas"] += 1
            log("SIMULAÇÃO falha programada: 503 (restam {})".format(sim["falhas_programadas"]))
            return erro(503, "Falha temporária (simulação programada)")
        if modo == "instavel" and random.random() < sim["taxa_falha"]:
            estado.contadores["falhas_simuladas"] += 1
            log("SIMULAÇÃO instável: 503 para {} {}".format(request.method, request.url.path))
            return erro(503, "Falha temporária (simulação de instabilidade)")
        if sim["latencia_ms"] > 0 and modo in ("latencia", "instavel"):
            await asyncio.sleep(sim["latencia_ms"] / 1000.0)

        resposta = await call_next(request)
        estado.contadores["respondidas"] += 1
        return resposta

    # ---------------- proteção das rotas administrativas ----------------
    def acesso_admin_negado(request, token):
        cliente = request.client.host if request.client else ""
        if cliente not in ENDERECOS_LOCAIS:
            return erro(403, "Administração permitida apenas a partir do localhost")
        if token != TOKEN_ADMIN:
            return erro(401, "Token administrativo ausente ou inválido")
        return None

    # ---------------- endpoints de negócio ----------------
    @app.get("/api/saude")
    async def saude():
        return {"servico": config["nome"], "empresa_id": config["id"], "status": "ok",
                "porta": config["porta"], "ativo_ha_s": round(time.time() - estado.iniciado_em, 1)}

    @app.get("/api/viagens")
    async def consultar_viagens(origem: str = Query(""), destino: str = Query(""),
                                data: str = Query("")):
        inicio = time.perf_counter()
        origem, destino, data = origem.strip(), destino.strip(), data.strip()
        if not origem or not destino:
            return erro(400, "Origem e destino são obrigatórios")
        if normalizar(origem) == normalizar(destino):
            return erro(400, "Origem e destino não podem ser iguais")
        if not data_valida(data):
            return erro(400, "Data inválida. Use o formato AAAA-MM-DD")
        viagens = estado.viagens(origem, destino, data)
        log("GET /api/viagens {} -> {} em {}: {} viagem(ns)".format(origem, destino, data, len(viagens)))
        return {
            "servico": config["nome"],
            "empresa_id": config["id"],
            "origem": origem,
            "destino": destino,
            "data": data,
            "viagens": viagens,
            "status": "sucesso" if viagens else "sem_resultados",
            "tempo_processamento_ms": round((time.perf_counter() - inicio) * 1000, 2),
        }

    @app.post("/api/reservas", status_code=201)
    async def criar_reserva(pedido: PedidoReserva,
                            idempotency_key: str | None = Header(default=None)):
        # Idempotência: um retry do backend com a mesma chave NÃO cria outra reserva
        if idempotency_key and idempotency_key in estado.idempotencia:
            status_http, corpo = estado.idempotencia[idempotency_key]
            log("POST /api/reservas repetido (Idempotency-Key {}): devolvendo resposta original"
                .format(idempotency_key[:8]))
            return JSONResponse(status_code=status_http, content=dict(corpo, repetida=True))

        if not data_valida(pedido.data):
            return erro(400, "Data inválida. Use o formato AAAA-MM-DD")
        viagem = estado.localizar_viagem(pedido.viagem_id, pedido.origem, pedido.destino, pedido.data)
        if viagem is None:
            return erro(404, "Viagem não encontrada nesta empresa")
        if viagem["assentos_disponiveis"] < pedido.quantidade:
            return erro(409, "Assentos insuficientes", assentos_disponiveis=viagem["assentos_disponiveis"])

        localizador = config["sigla"] + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        while localizador in estado.reservas:
            localizador = config["sigla"] + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        estado.ocupacao[viagem["id"]] = estado.ocupacao.get(viagem["id"], 0) + pedido.quantidade
        reserva = {
            "localizador": localizador,
            "situacao": "confirmada",
            "empresa": config["nome"],
            "empresa_id": config["id"],
            "viagem": dict(viagem, assentos_disponiveis=viagem["assentos_disponiveis"] - pedido.quantidade),
            "passageiro": pedido.passageiro.model_dump(),
            "quantidade": pedido.quantidade,
            "valor_total": round(viagem["preco"] * pedido.quantidade, 2),
            "criada_em": datetime.datetime.now().isoformat(timespec="seconds"),
        }
        estado.reservas[localizador] = reserva
        corpo = {"servico": config["nome"], "empresa_id": config["id"], "status": "sucesso",
                 "reserva": reserva}
        if idempotency_key:
            estado.idempotencia[idempotency_key] = (201, corpo)
        log("POST /api/reservas: {} confirmada ({} assento(s) em {})".format(
            localizador, pedido.quantidade, viagem["id"]))
        return JSONResponse(status_code=201, content=corpo)

    @app.get("/api/reservas/{localizador}")
    async def obter_reserva(localizador: str):
        reserva = estado.reservas.get(localizador.upper())
        if reserva is None:
            return erro(404, "Reserva não encontrada")
        return {"servico": config["nome"], "empresa_id": config["id"], "status": "sucesso",
                "reserva": reserva}

    @app.delete("/api/reservas/{localizador}")
    async def cancelar_reserva(localizador: str):
        reserva = estado.reservas.get(localizador.upper())
        if reserva is None:
            return erro(404, "Reserva não encontrada")
        if reserva["situacao"] != "cancelada":       # cancelar duas vezes é idempotente
            reserva["situacao"] = "cancelada"
            reserva["cancelada_em"] = datetime.datetime.now().isoformat(timespec="seconds")
            vid = reserva["viagem"]["id"]
            estado.ocupacao[vid] = max(0, estado.ocupacao.get(vid, 0) - reserva["quantidade"])
            log("DELETE /api/reservas/{}: cancelada".format(reserva["localizador"]))
        return {"servico": config["nome"], "empresa_id": config["id"], "status": "sucesso",
                "reserva": reserva}

    # ---------------- endpoints administrativos ----------------
    def estado_simulacao():
        restante = max(0.0, estado.queda_ate - time.time())
        return {
            "servico": config["nome"], "empresa_id": config["id"], "porta": config["porta"],
            "simulacao": dict(estado.simulacao),
            "queda_restante_s": round(restante, 1),
            "contadores": dict(estado.contadores),
            "reservas_ativas": sum(1 for r in estado.reservas.values() if r["situacao"] == "confirmada"),
            "ativo_ha_s": round(time.time() - estado.iniciado_em, 1),
        }

    @app.get("/admin/simulacao")
    async def ver_simulacao(request: Request, x_admin_token: str | None = Header(default=None)):
        negado = acesso_admin_negado(request, x_admin_token)
        return negado or estado_simulacao()

    @app.put("/admin/simulacao")
    async def configurar_simulacao(nova: ConfigSimulacao, request: Request,
                                   x_admin_token: str | None = Header(default=None)):
        negado = acesso_admin_negado(request, x_admin_token)
        if negado:
            return negado
        if nova.modo not in MODOS_SIMULACAO:
            return erro(400, "Modo inválido. Use: " + ", ".join(MODOS_SIMULACAO))
        anterior = dict(estado.simulacao)
        estado.simulacao.update(nova.model_dump())
        log("SIMULAÇÃO alterada: {} -> {}".format(anterior, estado.simulacao))
        return estado_simulacao()

    @app.post("/admin/queda")
    async def simular_queda(pedido: PedidoQueda, request: Request,
                            x_admin_token: str | None = Header(default=None)):
        negado = acesso_admin_negado(request, x_admin_token)
        if negado:
            return negado
        estado.queda_ate = time.time() + pedido.duracao_s
        log("QUEDA REAL ({}) solicitada: porta {} ficará fechada por {:.1f}s".format(
            "abrupta" if pedido.abrupta else "graciosa", config["porta"], pedido.duracao_s))
        servidor = getattr(app.state, "servidor_uvicorn", None)
        if servidor is not None:
            # Responde primeiro e só então encerra o servidor HTTP (fecha a porta)
            def derrubar():
                if pedido.abrupta:
                    # Crash: corta na hora TODAS as conexões TCP abertas (o cliente recebe
                    # "connection reset"), inclusive as requisições que ainda estão em andamento.
                    servidor.force_exit = True
                    for conexao in list(servidor.server_state.connections):
                        transporte = getattr(conexao, "transport", None)
                        if transporte is not None:
                            transporte.abort()
                servidor.should_exit = True
            asyncio.get_running_loop().call_later(0.2, derrubar)
        return dict(estado_simulacao(), mensagem="Porta será fechada por {:.1f}s".format(pedido.duracao_s))

    return app


# ============================================================================
# EXECUÇÃO DO PROCESSO
# ============================================================================
def _porta_da_linha_de_comando(config):
    porta = int(os.environ.get("SERVICO_PORTA_{}".format(config["id"]), config["porta"]))
    for arg in sys.argv[1:]:
        if arg.startswith("--porta="):
            porta = int(arg.split("=", 1)[1])
    return porta


def executar(config):
    """
    Sobe o servidor HTTP da empresa. Se uma "queda real" for pedida pelo
    /admin/queda, o servidor é encerrado (a porta é FECHADA, e novas conexões
    recebem "connection refused"), o processo espera o tempo pedido e então
    reabre a porta sozinho: é a recuperação automática do serviço.
    """
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    config = dict(config)
    config["porta"] = _porta_da_linha_de_comando(config)
    app = criar_app(config)
    estado = app.state.estado

    print("=" * 66)
    print("  SERVIÇO {}: {}  (REST/JSON)".format(config["id"], config["nome"]))
    print("  http://{}:{}/api/viagens   |   documentação: /docs".format(HOST_PADRAO, config["porta"]))
    print("  Ctrl+C para encerrar")
    print("=" * 66, flush=True)

    while True:
        servidor = uvicorn.Server(uvicorn.Config(
            app, host=HOST_PADRAO, port=config["porta"], log_level="warning",
            timeout_graceful_shutdown=1))
        app.state.servidor_uvicorn = servidor
        try:
            servidor.run()
        except KeyboardInterrupt:
            break
        if estado.queda_ate <= time.time():
            break                      # encerramento normal (Ctrl+C)
        print("[{}] SERVIÇO FORA DO AR: porta {} fechada por {:.1f}s".format(
            time.strftime("%H:%M:%S"), config["porta"], estado.queda_ate - time.time()), flush=True)
        try:
            while time.time() < estado.queda_ate:
                time.sleep(0.1)
        except KeyboardInterrupt:
            break
        print("[{}] SERVIÇO DE VOLTA AO AR na porta {}".format(time.strftime("%H:%M:%S"), config["porta"]),
              flush=True)
    print("Serviço {} encerrado.".format(config["nome"]))
