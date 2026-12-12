# -*- coding: utf-8 -*-
"""
Cliente HTTP resiliente para os serviços das empresas.

Toda chamada do backend a um serviço passa por ``ClienteEmpresas.chamar``,
que aplica, NESTA ORDEM:

  1. Circuit Breaker   — se o circuito do serviço estiver OPEN, a chamada é
                         bloqueada na hora (nenhum pacote vai para a rede).
  2. Timeout           — cada tentativa tem no máximo ``timeout_s`` segundos
                         (conexão + envio + resposta).
  3. Retry             — falhas TRANSITÓRIAS são repetidas até
                         ``max_tentativas`` vezes, com backoff exponencial
                         (0,2 s, 0,4 s, ...) e limitado por ``orcamento_s``.
  4. Registro          — cada tentativa, retry, timeout, bloqueio e transição
                         de circuito vira um evento no log estruturado.

Classificação das falhas (o que conta para retry e para o Circuit Breaker):

  categoria           exemplo                         retry?  conta no CB?
  ------------------  ------------------------------  ------  ------------
  erro_comunicacao    conexão recusada / resetada       sim       sim
  indisponivel        HTTP 503                          sim       sim
  erro_servico        HTTP 500, 502, 504                sim       sim
  timeout             sem resposta em timeout_s         NÃO       sim
  resposta_invalida   corpo que não é JSON              não       sim
  sobrecarga_backend  fila do pool LOCAL esgotada       não       não (a culpa é do backend)
  erro_negocio        HTTP 4xx (viagem inexistente...)  não       não (o serviço respondeu)
  ok                  HTTP 2xx                          -         sucesso

Timeout não é repetido de propósito: um serviço que já demorou ``timeout_s``
provavelmente está sobrecarregado ou travado; repetir multiplicaria o tempo
de espera do passageiro e aumentaria a carga sobre o serviço doente.
"""

import asyncio
import random
import time
from dataclasses import dataclass, field

import httpx

from app.resiliencia.circuit_breaker import ABERTO, CircuitBreaker

STATUS_TRANSITORIOS = {500, 502, 503, 504}


@dataclass
class ResultadoChamada:
    servico: dict
    categoria: str                      # ok, erro_negocio, timeout, erro_comunicacao, ...
    status_http: int | None = None
    corpo: dict | None = None
    mensagem: str = ""
    tentativas: int = 0
    tempo_ms: float = 0.0
    tempos_tentativas_ms: list = field(default_factory=list)
    circuito_antes: str = ""
    circuito_depois: str = ""
    teste_half_open: bool = False

    @property
    def respondeu(self):
        """True quando o serviço respondeu de forma válida (2xx ou 4xx de negócio)."""
        return self.categoria in ("ok", "erro_negocio")

    def resumo(self):
        return {
            "empresa_id": self.servico["id"],
            "empresa": self.servico["nome"],
            "categoria": self.categoria,
            "status_http": self.status_http,
            "mensagem": self.mensagem,
            "tentativas": self.tentativas,
            "tempo_ms": self.tempo_ms,
            "tempos_tentativas_ms": self.tempos_tentativas_ms,
            "circuito": self.circuito_depois,
            "teste_half_open": self.teste_half_open,
        }


class ClienteEmpresas:
    def __init__(self, servicos, configuracao, registro, transporte=None):
        self.servicos = {s["id"]: s for s in servicos}
        self.config = configuracao
        self.registro = registro
        self.circuitos = {
            s["id"]: CircuitBreaker(s["nome"], configuracao.cb_limite_falhas, configuracao.cb_tempo_aberto_s,
                                    ao_transicionar=self._ao_transicionar)
            for s in servicos
        }
        # Bulkhead: um cliente HTTP (pool de conexões) SEPARADO para cada empresa.
        # Assim um serviço lento não ocupa as conexões dos outros, e cada pool fica
        # pequeno (o algoritmo do pool do httpcore fica caro com pools muito grandes).
        self.http = {
            s["id"]: httpx.AsyncClient(
                transport=transporte,
                limits=httpx.Limits(max_connections=50, max_keepalive_connections=50),
            )
            for s in servicos
        }

    async def fechar(self):
        for cliente in self.http.values():
            await cliente.aclose()

    def aplicar_configuracao(self):
        """Propaga mudanças de configuração para os circuitos já existentes."""
        for cb in self.circuitos.values():
            cb.limite_falhas = self.config.cb_limite_falhas
            cb.tempo_aberto_s = self.config.cb_tempo_aberto_s

    # ------------------------------------------------------------------
    def _ao_transicionar(self, cb, de, para, motivo):
        servico = next(s for s in self.servicos.values() if s["nome"] == cb.nome)
        nivel = "erro" if para == ABERTO else ("aviso" if para == "HALF_OPEN" else "info")
        self.registro.registrar("circuito", "Circuit Breaker {} -> {}: {}".format(de, para, motivo),
                                nivel=nivel, servico=servico, de=de, para=para, motivo=motivo,
                                falhas_consecutivas=cb.falhas_consecutivas)

    @staticmethod
    def _classificar_excecao(erro):
        if isinstance(erro, httpx.PoolTimeout):
            return "sobrecarga_backend"      # fila do pool LOCAL cheia: não é culpa do serviço
        if isinstance(erro, httpx.TimeoutException):
            return "timeout"
        return "erro_comunicacao"

    @staticmethod
    def _descrever_excecao(erro, timeout_s):
        if isinstance(erro, httpx.PoolTimeout):
            return "backend sobrecarregado: nenhuma conexão livre no pool para este serviço"
        if isinstance(erro, httpx.ConnectTimeout):
            return "tempo limite de {:.1f} s excedido ao conectar".format(timeout_s)
        if isinstance(erro, httpx.TimeoutException):
            return "tempo limite de {:.1f} s excedido (serviço não respondeu)".format(timeout_s)
        if isinstance(erro, httpx.ConnectError):
            return "conexão recusada (serviço fora do ar)"
        if isinstance(erro, httpx.RemoteProtocolError):
            return "conexão encerrada pelo serviço durante a resposta"
        if isinstance(erro, (httpx.ReadError, httpx.WriteError)):
            return "conexão interrompida ({})".format(type(erro).__name__)
        return "falha de comunicação ({})".format(type(erro).__name__)

    # ------------------------------------------------------------------
    async def chamar(self, servico_id, metodo, caminho, operacao, params=None, json=None,
                     headers=None, consulta_id=None):
        servico = self.servicos[servico_id]
        cb = self.circuitos[servico_id]
        metricas = self.registro.metricas[servico_id]
        cfg = self.config
        resultado = ResultadoChamada(servico=servico, categoria="erro_comunicacao")
        resultado.circuito_antes = cb.estado

        permitida, eh_teste = cb.permitir_chamada()
        if not permitida:
            metricas.bloqueadas += 1
            resultado.categoria = "circuito_aberto"
            resultado.mensagem = "chamada bloqueada pelo Circuit Breaker (circuito {}, nova verificação em {:.1f} s)".format(
                cb.estado, cb.reabre_em_s())
            resultado.circuito_depois = cb.estado
            self.registro.registrar("chamada_bloqueada", resultado.mensagem, nivel="aviso", servico=servico,
                                    operacao=operacao, consulta_id=consulta_id, circuito=cb.estado,
                                    reabre_em_s=round(cb.reabre_em_s(), 1))
            return resultado

        resultado.teste_half_open = eh_teste
        if eh_teste:
            self.registro.registrar("circuito", "HALF_OPEN: enviando chamada de teste ao serviço",
                                    nivel="aviso", servico=servico, operacao=operacao, consulta_id=consulta_id)
        # No HALF_OPEN só existe UMA tentativa: não faz sentido insistir num serviço em observação
        max_tentativas = 1 if eh_teste else max(1, cfg.max_tentativas)
        url = servico["url"].rstrip("/") + caminho
        inicio = time.perf_counter()
        prazo = inicio + cfg.orcamento_s

        for tentativa in range(1, max_tentativas + 1):
            restante = prazo - time.perf_counter()
            timeout = min(cfg.timeout_s, max(0.05, restante))
            resultado.tentativas = tentativa
            metricas.tentativas += 1
            t0 = time.perf_counter()
            pode_repetir = False
            try:
                resposta = await self.http[servico_id].request(metodo, url, params=params, json=json, headers=headers,
                                                   timeout=httpx.Timeout(timeout, pool=max(0.05, restante)))
                resultado.status_http = resposta.status_code
                try:
                    corpo = resposta.json()
                except ValueError:
                    corpo = None
                resultado.corpo = corpo if isinstance(corpo, dict) else None
                mensagem_servico = (resultado.corpo or {}).get("mensagem", "")
                if resposta.status_code in STATUS_TRANSITORIOS:
                    resultado.categoria = "indisponivel" if resposta.status_code == 503 else "erro_servico"
                    resultado.mensagem = "HTTP {}: {}".format(resposta.status_code, mensagem_servico or "erro no serviço")
                    pode_repetir = True
                elif resultado.corpo is None:
                    resultado.categoria = "resposta_invalida"
                    resultado.mensagem = "resposta não é um objeto JSON válido"
                elif 400 <= resposta.status_code < 500:
                    resultado.categoria = "erro_negocio"
                    resultado.mensagem = mensagem_servico or "requisição recusada pelo serviço"
                elif resposta.status_code >= 300:
                    resultado.categoria = "erro_servico"
                    resultado.mensagem = "HTTP {} inesperado".format(resposta.status_code)
                else:
                    resultado.categoria = "ok"
                    resultado.mensagem = ""
            except httpx.HTTPError as erro:
                resultado.categoria = self._classificar_excecao(erro)
                resultado.mensagem = self._descrever_excecao(erro, timeout)
                resultado.status_http = None
                pode_repetir = resultado.categoria == "erro_comunicacao"
            tempo_tentativa = round((time.perf_counter() - t0) * 1000, 1)
            resultado.tempos_tentativas_ms.append(tempo_tentativa)

            if resultado.respondeu:
                break

            # ---- a tentativa falhou: registra e decide se haverá retry ----
            if resultado.categoria == "timeout":
                metricas.timeouts += 1
                self.registro.registrar("timeout", "Tentativa {}/{}: {}".format(
                    tentativa, max_tentativas, resultado.mensagem), nivel="erro", servico=servico,
                    operacao=operacao, consulta_id=consulta_id, tentativa=tentativa,
                    tempo_ms=tempo_tentativa, timeout_s=round(timeout, 2))
            else:
                self.registro.registrar("tentativa_falhou", "Tentativa {}/{}: {}".format(
                    tentativa, max_tentativas, resultado.mensagem), nivel="aviso", servico=servico,
                    operacao=operacao, consulta_id=consulta_id, tentativa=tentativa,
                    tempo_ms=tempo_tentativa, categoria=resultado.categoria, status_http=resultado.status_http)

            if not pode_repetir or tentativa >= max_tentativas:
                break
            espera = cfg.backoff_base_s * (2 ** (tentativa - 1)) + random.uniform(0, 0.05)
            if time.perf_counter() + espera + 0.05 >= prazo:
                self.registro.registrar("retry", "Sem novas tentativas: orçamento de {:.1f} s da chamada esgotado".format(
                    cfg.orcamento_s), nivel="aviso", servico=servico, operacao=operacao, consulta_id=consulta_id)
                break
            metricas.retries += 1
            self.registro.registrar("retry", "Nova tentativa ({}/{}) em {:.0f} ms após '{}'".format(
                tentativa + 1, max_tentativas, espera * 1000, resultado.categoria), nivel="aviso",
                servico=servico, operacao=operacao, consulta_id=consulta_id, proxima_tentativa=tentativa + 1,
                espera_ms=round(espera * 1000), motivo=resultado.categoria)
            await asyncio.sleep(espera)

        resultado.tempo_ms = round((time.perf_counter() - inicio) * 1000, 1)

        # ---- atualiza Circuit Breaker e métricas ----
        metricas.chamadas += 1
        metricas.tempos_ms.append(resultado.tempo_ms)
        metricas.ultimo_tempo_ms = resultado.tempo_ms
        metricas.ultima_categoria = resultado.categoria
        metricas.ultima_chamada_em = time.strftime("%Y-%m-%dT%H:%M:%S")
        if resultado.respondeu:
            metricas.sucessos += 1
            if resultado.tentativas > 1:
                metricas.recuperadas_por_retry += 1
            cb.registrar_sucesso()
        elif resultado.categoria == "sobrecarga_backend":
            # A requisição nem saiu do backend: o serviço não pode ser culpado (o CB não muda).
            metricas.falhas += 1
            if eh_teste:
                cb.teste_iniciado_em = None   # libera outra chamada de teste
        else:
            metricas.falhas += 1
            if resultado.categoria in ("erro_comunicacao",):
                metricas.erros_comunicacao += 1
            elif resultado.categoria in ("indisponivel", "erro_servico", "resposta_invalida"):
                metricas.erros_servico += 1
            cb.registrar_falha(resultado.categoria)
        resultado.circuito_depois = cb.estado

        nivel = "info" if resultado.respondeu else "erro"
        texto = "{} {} -> {} em {:.0f} ms ({} tentativa{})".format(
            metodo, caminho, "OK" if resultado.categoria == "ok" else resultado.categoria.upper(),
            resultado.tempo_ms, resultado.tentativas, "s" if resultado.tentativas > 1 else "")
        if resultado.respondeu and resultado.tentativas > 1:
            texto += " — recuperada por retry"
        self.registro.registrar("chamada", texto, nivel=nivel, servico=servico, operacao=operacao,
                                consulta_id=consulta_id, categoria=resultado.categoria,
                                status_http=resultado.status_http, tempo_ms=resultado.tempo_ms,
                                tentativas=resultado.tentativas, tempos_tentativas_ms=resultado.tempos_tentativas_ms,
                                circuito_antes=resultado.circuito_antes, circuito=resultado.circuito_depois,
                                teste_half_open=eh_teste, disponivel=resultado.respondeu)
        return resultado

    # ------------------------------------------------------------------
    async def chamar_admin(self, servico_id, metodo, caminho, token, json=None, timeout=1.5):
        """Chamada administrativa direta (sem retry/CB): controla a simulação do serviço."""
        servico = self.servicos[servico_id]
        url = servico["url"].rstrip("/") + caminho
        resposta = await self.http[servico_id].request(metodo, url, json=json, headers={"X-Admin-Token": token},
                                           timeout=httpx.Timeout(timeout))
        try:
            corpo = resposta.json()
        except ValueError:
            corpo = {"mensagem": resposta.text[:200]}
        return resposta.status_code, corpo
