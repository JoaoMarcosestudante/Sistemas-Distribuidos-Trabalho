# -*- coding: utf-8 -*-
"""
Backend do Comparador de Passagens Rodoviárias (Trabalho 2)
===========================================================

Evolução do agregador TCP do Trabalho 1 (trabalho1/agregador/agregador.py):
continua sendo o componente que espalha a consulta para as 4 empresas e reúne
as respostas (padrão scatter-gather), mas agora:

  * recebe as requisições do FRONTEND por HTTP (API REST/JSON);
  * conversa com os 4 SERVIÇOS por HTTP (REST/JSON) em vez de sockets puros;
  * aplica timeout, retry com backoff e Circuit Breaker por serviço;
  * devolve resultados PARCIAIS quando parte das empresas falha;
  * registra eventos e métricas para o painel e para os experimentos;
  * encaminha reservas e cancelamentos para a empresa dona da viagem.

Rotas: veja docs/api.md ou http://127.0.0.1:8000/docs (Swagger gerado pelo FastAPI).
"""

import asyncio
import datetime
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import config
from app.dominio.agregacao import consolidar
from app.integracao.cliente_empresas import ClienteEmpresas
from app.monitoramento.disponibilidade import MonitorDisponibilidade
from app.monitoramento.registro import Registro
from app.resiliencia.circuit_breaker import ABERTO, SEMIABERTO

ENDERECOS_LOCAIS = {"127.0.0.1", "::1", "localhost", "testclient"}
MODOS = ("concorrente", "sequencial")
MODOS_SIMULACAO = ("normal", "latencia", "instavel", "indisponivel", "sem_resposta")


# ============================================================================
# CICLO DE VIDA
# ============================================================================
@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    resiliencia = config.ConfiguracaoResiliencia()
    registro = Registro(config.PASTA_LOGS, [s["id"] for s in config.SERVICOS])
    cliente = ClienteEmpresas(config.SERVICOS, resiliencia, registro)
    monitor = MonitorDisponibilidade(cliente, registro, config.TOKEN_SERVICOS, resiliencia)
    app.state.resiliencia = resiliencia
    app.state.registro = registro
    app.state.cliente = cliente
    app.state.monitor = monitor
    registro.registrar("sistema", "Backend iniciado em http://{}:{} | timeout={} s, tentativas={}, CB: {} falhas / {} s".format(
        config.HOST, config.PORTA, resiliencia.timeout_s, resiliencia.max_tentativas,
        resiliencia.cb_limite_falhas, resiliencia.cb_tempo_aberto_s), configuracao=resiliencia.como_dict(),
        servicos=[{"id": s["id"], "nome": s["nome"], "url": s["url"]} for s in config.SERVICOS])
    monitor.iniciar()
    yield
    await monitor.parar()
    await cliente.fechar()
    registro.registrar("sistema", "Backend encerrado")
    # grava no disco os eventos ainda na fila (inclusive o "Backend encerrado") e para o escritor
    await asyncio.to_thread(registro.encerrar)


app = FastAPI(
    title="Comparador de Passagens Rodoviárias — Backend",
    description="API REST/JSON do Trabalho 2 de Sistemas Distribuídos (UNIFESSPA). "
                "Consulta 4 empresas independentes com timeout, retry e Circuit Breaker.",
    version="2.0",
    lifespan=ciclo_de_vida,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ORIGENS_FRONTEND,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Admin-Token"],
)


def erro(status_http, mensagem, **extra):
    corpo = {"status": "erro", "mensagem": mensagem}
    corpo.update(extra)
    return JSONResponse(status_code=status_http, content=corpo)


def traduzir_erro(e):
    ctx = e.get("ctx") or {}
    tipo = e.get("type", "")
    mensagens = {
        "missing": "campo obrigatório",
        "string_too_short": "deve ter pelo menos {} caracteres".format(ctx.get("min_length")),
        "string_too_long": "deve ter no máximo {} caracteres".format(ctx.get("max_length")),
        "greater_than_equal": "deve ser maior ou igual a {}".format(ctx.get("ge")),
        "less_than_equal": "deve ser menor ou igual a {}".format(ctx.get("le")),
        "greater_than": "deve ser maior que {}".format(ctx.get("gt")),
        "int_parsing": "deve ser um número inteiro",
        "float_parsing": "deve ser um número",
        "json_invalid": "JSON inválido",
    }
    return mensagens.get(tipo, e.get("msg", "inválido"))


@app.exception_handler(RequestValidationError)
async def validacao_invalida(request: Request, exc: RequestValidationError):
    detalhes = []
    for e in exc.errors():
        campo = ".".join(str(p) for p in e.get("loc", []) if p not in ("body", "query"))
        detalhes.append("{}: {}".format(campo or "requisição", traduzir_erro(e)))
    return erro(422, "Dados inválidos: " + "; ".join(detalhes), detalhes=detalhes)


def data_iso(texto):
    try:
        return datetime.date.fromisoformat(texto)
    except (TypeError, ValueError):
        return None


# ============================================================================
# SAÚDE DO BACKEND
# ============================================================================
@app.get("/api/saude", tags=["sistema"])
async def saude(request: Request):
    return {"status": "ok", "componente": "backend", "versao": "2.0",
            "servicos_configurados": len(config.SERVICOS), "momento": datetime.datetime.now().isoformat(timespec="seconds")}


# ============================================================================
# PESQUISA DE VIAGENS
# ============================================================================
@app.get("/api/viagens", tags=["passagens"])
async def pesquisar_viagens(request: Request,
                            origem: str = Query("", max_length=60),
                            destino: str = Query("", max_length=60),
                            data: str = Query(""),
                            modo: str = Query("concorrente")):
    """Consulta as 4 empresas e devolve as viagens ordenadas por preço (resultado completo ou parcial)."""
    origem, destino, modo = origem.strip(), destino.strip(), modo.strip().lower()
    if not origem or not destino:
        return erro(400, "Informe a cidade de origem e a cidade de destino")
    if origem.lower() == destino.lower():
        return erro(400, "A origem e o destino devem ser diferentes")
    if data_iso(data) is None:
        return erro(400, "Data inválida. Use o formato AAAA-MM-DD")
    if modo not in MODOS:
        return erro(400, "Modo inválido. Use 'concorrente' ou 'sequencial'")

    cliente: ClienteEmpresas = request.app.state.cliente
    registro: Registro = request.app.state.registro
    consulta = {"origem": origem, "destino": destino, "data": data}
    consulta_id = uuid.uuid4().hex[:8]
    inicio = time.perf_counter()

    async def uma(sid):
        return await cliente.chamar(sid, "GET", "/api/viagens", "consultar_viagens", params=consulta,
                                    consulta_id=consulta_id)

    ids = [s["id"] for s in config.SERVICOS]
    if modo == "concorrente":
        resultados = await asyncio.gather(*(uma(sid) for sid in ids))
    else:
        resultados = [await uma(sid) for sid in ids]

    tempo_total = round((time.perf_counter() - inicio) * 1000, 1)
    resposta = consolidar(consulta, modo, resultados, tempo_total, consulta_id)

    registro.geral["consultas"] += 1
    chave = {"completo": "consultas_completas", "parcial": "consultas_parciais", "falha": "consultas_sem_servicos"}
    registro.geral[chave[resposta["status"]]] += 1
    registro.registrar(
        "consulta", "{} -> {} em {} ({}): {} | {}/{} empresas | {} viagens | {:.0f} ms".format(
            origem, destino, data, modo, resposta["status"].upper(), resposta["resumo"]["responderam"],
            resposta["resumo"]["consultados"], resposta["total_viagens"], tempo_total),
        nivel={"completo": "info", "parcial": "aviso", "falha": "erro"}[resposta["status"]],
        consulta_id=consulta_id, modo=modo, status=resposta["status"], tempo_total_ms=tempo_total,
        responderam=resposta["resumo"]["responderam"], total_viagens=resposta["total_viagens"],
        servicos={s["empresa_id"]: {"status": s["status"], "tempo_ms": s["tempo_ms"], "tentativas": s["tentativas"]}
                  for s in resposta["servicos"]})
    return resposta


# ============================================================================
# RESERVAS
# ============================================================================
class Passageiro(BaseModel):
    nome: str = Field(min_length=3, max_length=80)
    documento: str = Field(min_length=5, max_length=20)


class PedidoReserva(BaseModel):
    empresa_id: int = Field(ge=1, le=4)
    viagem_id: str = Field(min_length=5, max_length=120)
    origem: str = Field(min_length=2, max_length=60)
    destino: str = Field(min_length=2, max_length=60)
    data: str
    passageiro: Passageiro
    quantidade: int = Field(default=1, ge=1, le=5)


def resposta_falha_empresa(resultado, acao):
    empresa = resultado.servico["nome"]
    if resultado.categoria == "circuito_aberto":
        return erro(503, "{} está temporariamente bloqueada pelo Circuit Breaker após falhas recorrentes. "
                         "Tente novamente em alguns segundos.".format(empresa),
                    categoria=resultado.categoria, empresa=empresa, detalhe=resultado.resumo())
    if resultado.categoria == "timeout":
        return erro(504, "{} não respondeu a tempo ao pedido de {}. Nenhuma cobrança foi feita; tente novamente.".format(
            empresa, acao), categoria=resultado.categoria, empresa=empresa, detalhe=resultado.resumo())
    return erro(503, "Não foi possível falar com {} para {} ({}).".format(empresa, acao, resultado.mensagem),
                categoria=resultado.categoria, empresa=empresa, detalhe=resultado.resumo())


@app.post("/api/reservas", tags=["reservas"], status_code=201)
async def criar_reserva(pedido: PedidoReserva, request: Request):
    """Reserva assentos numa viagem. Usa Idempotency-Key para que um retry nunca crie reserva duplicada."""
    data = data_iso(pedido.data)
    if data is None:
        return erro(400, "Data inválida. Use o formato AAAA-MM-DD")
    if data < datetime.date.today():
        return erro(400, "Não é possível reservar viagens em datas passadas")
    cliente: ClienteEmpresas = request.app.state.cliente
    registro: Registro = request.app.state.registro
    chave = str(uuid.uuid4())     # a MESMA chave é reenviada em todas as tentativas
    corpo = pedido.model_dump(exclude={"empresa_id"})
    resultado = await cliente.chamar(pedido.empresa_id, "POST", "/api/reservas", "criar_reserva", json=corpo,
                                     headers={"Idempotency-Key": chave})
    if resultado.categoria == "ok":
        reserva = resultado.corpo["reserva"]
        registro.geral["reservas"] += 1
        registro.registrar("reserva", "Reserva {} confirmada ({} assento(s), R$ {:.2f})".format(
            reserva["localizador"], reserva["quantidade"], reserva["valor_total"]), servico=resultado.servico,
            localizador=reserva["localizador"], tentativas=resultado.tentativas, tempo_ms=resultado.tempo_ms)
        return JSONResponse(status_code=201, content={"status": "sucesso", "reserva": reserva,
                                                      "tentativas": resultado.tentativas,
                                                      "tempo_ms": resultado.tempo_ms})
    if resultado.categoria == "erro_negocio":
        return erro(resultado.status_http or 400, resultado.mensagem, empresa=resultado.servico["nome"],
                    detalhe=resultado.corpo)
    return resposta_falha_empresa(resultado, "reservar")


@app.get("/api/reservas/{empresa_id}/{localizador}", tags=["reservas"])
async def obter_reserva(empresa_id: int, localizador: str, request: Request):
    if empresa_id not in request.app.state.cliente.servicos:
        return erro(404, "Empresa inexistente")
    resultado = await request.app.state.cliente.chamar(empresa_id, "GET", "/api/reservas/" + localizador,
                                                       "consultar_reserva")
    if resultado.categoria == "ok":
        return {"status": "sucesso", "reserva": resultado.corpo["reserva"]}
    if resultado.categoria == "erro_negocio":
        return erro(resultado.status_http or 400, resultado.mensagem)
    return resposta_falha_empresa(resultado, "consultar a reserva")


@app.delete("/api/reservas/{empresa_id}/{localizador}", tags=["reservas"])
async def cancelar_reserva(empresa_id: int, localizador: str, request: Request):
    """Cancela uma reserva. DELETE é idempotente, então pode ser repetido com segurança pelo retry."""
    if empresa_id not in request.app.state.cliente.servicos:
        return erro(404, "Empresa inexistente")
    registro: Registro = request.app.state.registro
    resultado = await request.app.state.cliente.chamar(empresa_id, "DELETE", "/api/reservas/" + localizador,
                                                       "cancelar_reserva")
    if resultado.categoria == "ok":
        registro.geral["cancelamentos"] += 1
        registro.registrar("reserva", "Reserva {} cancelada".format(localizador.upper()), servico=resultado.servico,
                           localizador=localizador.upper())
        return {"status": "sucesso", "reserva": resultado.corpo["reserva"]}
    if resultado.categoria == "erro_negocio":
        return erro(resultado.status_http or 400, resultado.mensagem)
    return resposta_falha_empresa(resultado, "cancelar")


# ============================================================================
# MONITORAMENTO (somente leitura)
# ============================================================================
def disponibilidade_observada(situacao, metricas, circuito):
    """Resume, para o painel, como o BACKEND está enxergando o serviço."""
    if situacao["processo"] == "offline":
        return "fora_do_ar"
    if circuito["estado"] == ABERTO:
        return "circuito_aberto"
    if circuito["estado"] == SEMIABERTO:
        return "recuperando"
    modo = (situacao.get("simulacao") or {}).get("modo")
    if modo in ("indisponivel", "sem_resposta"):
        return "indisponivel"
    if modo == "instavel" or metricas["ultima_categoria"] not in (None, "ok", "erro_negocio"):
        return "instavel"
    if modo == "latencia" or (metricas["ultimo_tempo_ms"] or 0) > 1000:
        return "lento"
    return "disponivel"


@app.get("/api/monitoramento", tags=["monitoramento"])
async def monitoramento(request: Request):
    cliente: ClienteEmpresas = request.app.state.cliente
    registro: Registro = request.app.state.registro
    monitor: MonitorDisponibilidade = request.app.state.monitor
    servicos = []
    for s in config.SERVICOS:
        metricas = registro.metricas[s["id"]].resumo()
        circuito = cliente.circuitos[s["id"]].resumo()
        situacao = dict(monitor.situacao[s["id"]])
        servicos.append({
            "id": s["id"], "nome": s["nome"], "sigla": s["sigla"], "url": s["url"],
            "disponibilidade": disponibilidade_observada(situacao, metricas, circuito),
            "processo": situacao, "circuito": circuito, "metricas": metricas,
        })
    ruins = sum(1 for s in servicos if s["disponibilidade"] in ("fora_do_ar", "circuito_aberto", "indisponivel"))
    geral = "operacional" if ruins == 0 else ("degradado" if ruins < len(servicos) else "critico")
    return {
        "status_geral": geral,
        "servicos_saudaveis": len(servicos) - ruins,
        "servicos": servicos,
        "geral": registro.geral,
        "configuracao": request.app.state.resiliencia.como_dict(),
        "ultimo_evento_id": registro.ultimo_id(),
        "persistencia_log": registro.estado_persistencia(),
        "momento": datetime.datetime.now().isoformat(timespec="seconds"),
    }


@app.get("/api/monitoramento/eventos", tags=["monitoramento"])
async def eventos(request: Request, apos_id: int = 0, limite: int = Query(200, ge=1, le=5000),
                  servico_id: int | None = None, tipo: str | None = None):
    registro: Registro = request.app.state.registro
    return {"eventos": registro.eventos(apos_id, limite, servico_id, tipo), "ultimo_evento_id": registro.ultimo_id(),
            "arquivo_log": registro.caminho_arquivo}


# ============================================================================
# ADMINISTRAÇÃO E SIMULAÇÃO (somente localhost)
# ============================================================================
def verificar_admin(request: Request, token: str | None):
    cliente_ip = request.client.host if request.client else ""
    if cliente_ip not in ENDERECOS_LOCAIS:
        raise HTTPException(status_code=403, detail="Administração permitida apenas a partir do localhost")
    if config.TOKEN_ADMIN_BACKEND and token != config.TOKEN_ADMIN_BACKEND:
        raise HTTPException(status_code=401, detail="Token administrativo ausente ou inválido")


@app.exception_handler(HTTPException)
async def http_excecao(request: Request, exc: HTTPException):
    return erro(exc.status_code, str(exc.detail))


class ConfigSimulacao(BaseModel):
    modo: str = "normal"
    latencia_ms: int = Field(default=0, ge=0, le=60000)
    taxa_falha: float = Field(default=0.0, ge=0.0, le=1.0)
    falhas_programadas: int = Field(default=0, ge=0, le=100)


class PedidoQueda(BaseModel):
    duracao_s: float = Field(gt=0, le=600)
    abrupta: bool = True


class AlteracaoConfiguracao(BaseModel):
    timeout_s: float | None = None
    max_tentativas: int | None = None
    backoff_base_s: float | None = None
    orcamento_s: float | None = None
    cb_limite_falhas: int | None = None
    cb_tempo_aberto_s: float | None = None
    intervalo_monitor_s: float | None = None


def servico_ou_404(request, servico_id):
    servico = request.app.state.cliente.servicos.get(servico_id)
    if servico is None:
        raise HTTPException(status_code=404, detail="Serviço inexistente")
    return servico


@app.put("/api/admin/servicos/{servico_id}/simulacao", tags=["administração"])
async def alterar_simulacao(servico_id: int, nova: ConfigSimulacao, request: Request,
                            x_admin_token: str | None = Header(default=None)):
    """Ativa/desativa latência, instabilidade, indisponibilidade ou travamento NO PROCESSO do serviço."""
    verificar_admin(request, x_admin_token)
    servico = servico_ou_404(request, servico_id)
    if nova.modo not in MODOS_SIMULACAO:
        return erro(400, "Modo inválido. Use: " + ", ".join(MODOS_SIMULACAO))
    try:
        status, corpo = await request.app.state.cliente.chamar_admin(
            servico_id, "PUT", "/admin/simulacao", config.TOKEN_SERVICOS, json=nova.model_dump())
    except Exception as e:  # noqa: BLE001 - qualquer falha de rede vira 502 legível
        return erro(502, "Não foi possível falar com o serviço {} ({}). Ele está no ar?".format(
            servico["nome"], type(e).__name__))
    if status != 200:
        return erro(502, "O serviço recusou a alteração: {}".format(corpo.get("mensagem")))
    request.app.state.registro.registrar("simulacao", "Simulação alterada para modo '{}' (latência {} ms, taxa de falha {:.0%}, falhas programadas {})".format(
        nova.modo, nova.latencia_ms, nova.taxa_falha, nova.falhas_programadas), nivel="aviso", servico=servico,
        **nova.model_dump())
    await request.app.state.monitor.verificar(servico_id)
    return {"status": "sucesso", "servico": corpo}


@app.post("/api/admin/servicos/{servico_id}/queda", tags=["administração"])
async def derrubar_servico(servico_id: int, pedido: PedidoQueda, request: Request,
                           x_admin_token: str | None = Header(default=None)):
    """Queda REAL: o processo do serviço fecha a porta TCP por N segundos e depois a reabre sozinho."""
    verificar_admin(request, x_admin_token)
    servico = servico_ou_404(request, servico_id)
    try:
        status, corpo = await request.app.state.cliente.chamar_admin(
            servico_id, "POST", "/admin/queda", config.TOKEN_SERVICOS, json=pedido.model_dump())
    except Exception as e:  # noqa: BLE001
        return erro(502, "Não foi possível falar com o serviço {} ({}). Ele já está fora do ar?".format(
            servico["nome"], type(e).__name__))
    if status != 200:
        return erro(502, "O serviço recusou o pedido: {}".format(corpo.get("mensagem")))
    request.app.state.registro.registrar("simulacao", "Queda real ({}) solicitada: porta fechada por {:.0f} s".format(
        "abrupta" if pedido.abrupta else "graciosa", pedido.duracao_s), nivel="erro", servico=servico, duracao_s=pedido.duracao_s)
    return {"status": "sucesso", "servico": corpo}


@app.post("/api/admin/servicos/{servico_id}/circuito/resetar", tags=["administração"])
async def resetar_circuito(servico_id: int, request: Request, x_admin_token: str | None = Header(default=None)):
    verificar_admin(request, x_admin_token)
    servico_ou_404(request, servico_id)
    cb = request.app.state.cliente.circuitos[servico_id]
    cb.resetar()
    return {"status": "sucesso", "circuito": cb.resumo()}


@app.post("/api/admin/resetar", tags=["administração"])
async def resetar_tudo(request: Request, x_admin_token: str | None = Header(default=None)):
    """Zera métricas e fecha todos os circuitos (usado no início de cada experimento)."""
    verificar_admin(request, x_admin_token)
    for cb in request.app.state.cliente.circuitos.values():
        cb.resetar()
        cb.aberturas = 0
        cb.chamadas_bloqueadas = 0
    request.app.state.registro.zerar_metricas()
    request.app.state.registro.registrar("sistema", "Métricas zeradas e circuitos fechados (reset administrativo)")
    return {"status": "sucesso"}


@app.get("/api/admin/configuracao", tags=["administração"])
async def ver_configuracao(request: Request):
    return request.app.state.resiliencia.como_dict()


@app.put("/api/admin/configuracao", tags=["administração"])
async def alterar_configuracao(alteracao: AlteracaoConfiguracao, request: Request,
                               x_admin_token: str | None = Header(default=None)):
    verificar_admin(request, x_admin_token)
    resiliencia = request.app.state.resiliencia
    anterior = resiliencia.como_dict()
    candidata = config.ConfiguracaoResiliencia(**dict(anterior, **{
        k: v for k, v in alteracao.model_dump().items() if v is not None}))
    problemas = candidata.validar()
    if problemas:
        return erro(400, "; ".join(problemas))
    for chave, valor in candidata.como_dict().items():
        setattr(resiliencia, chave, valor)
    request.app.state.cliente.aplicar_configuracao()
    request.app.state.registro.registrar("configuracao", "Configuração de resiliência alterada",
                                         anterior=anterior, nova=resiliencia.como_dict())
    return resiliencia.como_dict()
