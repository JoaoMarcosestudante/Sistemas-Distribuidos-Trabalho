# -*- coding: utf-8 -*-
"""
Registro de eventos e métricas do backend.

Todos os eventos ficam:
  * em memória (últimos 20000), consultáveis por GET /api/monitoramento/eventos;
  * em disco, no arquivo JSON Lines backend/logs/eventos.jsonl (um JSON por
    linha), que pode ser lido depois para o relatório experimental.

Persistência assíncrona (para não bloquear o event loop):
  registrar() só monta o evento, guarda na memória e o coloca numa fila, tudo
  sob o mesmo lock que atribui o id. Uma única thread escritora consome a fila
  e grava as linhas em lotes, com o arquivo aberto. Assim:
  * a ordem no arquivo é a ordem dos ids (enfileirar acontece sob o lock do id
    e só existe um escritor);
  * o painel continua vendo o evento na hora (a memória é atualizada antes);
  * encerrar() drena a fila e espera o escritor; eventos registrados depois
    do encerramento são gravados de forma síncrona, na ordem;
  * erros de disco não derrubam o backend nem matam a thread: o lote é
    tentado de novo e, se ainda falhar, é contado como não persistido e
    avisado no stderr (sem usar o próprio logger, para não haver recursão).

Campos de cada evento:
    id, momento (ISO 8601 com milissegundos), tipo, nivel, servico_id,
    servico, mensagem, dados (dicionário com tempo_ms, tentativa, status_http,
    circuito, categoria, ...).

Tipos de evento:
    sistema, consulta, chamada, tentativa_falhou, retry, timeout,
    chamada_bloqueada, circuito, disponibilidade, simulacao, reserva, configuracao
"""

import atexit
import datetime
import json
import os
import queue
import sys
import threading
import time
from collections import deque

MAX_EVENTOS_MEMORIA = 20000
MAX_TEMPOS = 60
MAX_LOTE_ESCRITA = 5000         # eventos gravados por escrita (um flush por lote)
INTERVALO_LOTE_S = 0.05         # o escritor junta eventos por até 50 ms antes de gravar: acorda
                                # ~20x/s em vez de uma vez por evento (menos disputa pelo GIL)
TENTATIVAS_ESCRITA = 3          # tentativas por lote antes de contá-lo como não persistido
_FIM = object()                 # marcador de fim da fila (encerramento)


class MetricasServico:
    def __init__(self):
        self.zerar()

    def zerar(self):
        self.chamadas = 0            # chamadas lógicas (podem ter várias tentativas)
        self.sucessos = 0
        self.falhas = 0
        self.timeouts = 0
        self.erros_comunicacao = 0
        self.erros_servico = 0       # HTTP 5xx
        self.tentativas = 0          # tentativas HTTP efetivamente enviadas
        self.retries = 0             # novas tentativas (tentativas - 1 por chamada)
        self.recuperadas_por_retry = 0
        self.bloqueadas = 0          # barradas pelo Circuit Breaker
        self.tempos_ms = deque(maxlen=MAX_TEMPOS)
        self.ultimo_tempo_ms = None
        self.ultima_categoria = None
        self.ultima_chamada_em = None

    def resumo(self):
        tempos = list(self.tempos_ms)
        ordenados = sorted(tempos)
        p95 = ordenados[min(len(ordenados) - 1, int(round(0.95 * (len(ordenados) - 1))))] if ordenados else None
        return {
            "chamadas": self.chamadas,
            "sucessos": self.sucessos,
            "falhas": self.falhas,
            "timeouts": self.timeouts,
            "erros_comunicacao": self.erros_comunicacao,
            "erros_servico": self.erros_servico,
            "tentativas": self.tentativas,
            "retries": self.retries,
            "recuperadas_por_retry": self.recuperadas_por_retry,
            "bloqueadas": self.bloqueadas,
            "taxa_sucesso": round(self.sucessos / self.chamadas, 3) if self.chamadas else None,
            "tempo_medio_ms": round(sum(tempos) / len(tempos), 1) if tempos else None,
            "tempo_p95_ms": round(p95, 1) if p95 is not None else None,
            "ultimo_tempo_ms": self.ultimo_tempo_ms,
            "ultima_categoria": self.ultima_categoria,
            "ultima_chamada_em": self.ultima_chamada_em,
            "historico_tempos_ms": tempos[-30:],
        }


class Registro:
    def __init__(self, pasta_logs, ids_servicos):
        self._trava = threading.Lock()
        self._eventos = deque(maxlen=MAX_EVENTOS_MEMORIA)
        self._proximo_id = 1
        self.metricas = {sid: MetricasServico() for sid in ids_servicos}
        self.geral = {"consultas": 0, "consultas_completas": 0, "consultas_parciais": 0,
                      "consultas_sem_servicos": 0, "reservas": 0, "cancelamentos": 0,
                      "iniciado_em": datetime.datetime.now().isoformat(timespec="seconds")}
        os.makedirs(pasta_logs, exist_ok=True)
        self.caminho_arquivo = os.path.join(pasta_logs, "eventos.jsonl")
        # ---- persistência assíncrona ----
        # Fila SEM limite: o pico medido nos experimentos foi de ~4.750 eventos em 280 s e
        # a escrita em lote leva microssegundos por evento, então ela não cresce na prática.
        # Uma fila limitada obrigaria a bloquear o event loop ou a descartar eventos.
        self._fila = queue.SimpleQueue()
        self._encerrado = False
        self._espera_retry_s = 0.2
        self._persistencia = {"gravados": 0, "nao_persistidos": 0, "erros_escrita": 0, "ultimo_erro": None}
        # daemon=True: instâncias que nunca chamam encerrar() (ex.: testes de unidade) não
        # travam a saída do interpretador. Para não abandonar eventos, encerrar() é chamado
        # explicitamente no fim do backend e também pelo atexit (rede de segurança).
        self._escritor = threading.Thread(target=self._laco_escritor, name="registro-escritor", daemon=True)
        self._escritor.start()
        atexit.register(self.encerrar)

    def registrar(self, tipo, mensagem, nivel="info", servico=None, **dados):
        agora = datetime.datetime.now()
        with self._trava:
            evento = {
                "id": self._proximo_id,
                "momento": agora.isoformat(timespec="milliseconds"),
                "tipo": tipo,
                "nivel": nivel,
                "servico_id": servico["id"] if servico else None,
                "servico": servico["nome"] if servico else None,
                "mensagem": mensagem,
                "dados": dados,
            }
            self._proximo_id += 1
            self._eventos.append(evento)
            if not self._encerrado:
                self._fila.put(evento)     # sob o lock: a ordem da fila é a ordem dos ids
            else:
                # Depois do encerramento (raro): espera o escritor terminar de drenar a fila
                # e grava direto, ainda sob o lock, para manter a ordem no arquivo.
                self._escritor.join(timeout=10)
                self._gravar_lote(None, [evento], fechar=True)
        marcador = {"info": " ", "aviso": "!", "erro": "X"}.get(nivel, " ")
        print("[{}] {} {:<17} {}{}".format(agora.strftime("%H:%M:%S.%f")[:-3], marcador, tipo,
                                          "[{}] ".format(servico["nome"]) if servico else "", mensagem),
              flush=True)
        return evento

    # ------------------------------------------------------------------
    # Thread escritora
    # ------------------------------------------------------------------
    def _laco_escritor(self):
        arquivo = None
        while True:
            try:
                lote = [self._fila.get()]
                if lote[0] is not _FIM:
                    time.sleep(INTERVALO_LOTE_S)
                while lote[-1] is not _FIM and len(lote) < MAX_LOTE_ESCRITA:
                    try:
                        lote.append(self._fila.get_nowait())
                    except queue.Empty:
                        break
                fim = lote[-1] is _FIM            # o marcador é sempre o último item da fila
                eventos = [e for e in lote if e is not _FIM]
                if eventos:
                    arquivo = self._gravar_lote(arquivo, eventos)
                if fim:
                    break
            except Exception as erro:            # a thread nunca pode morrer em silêncio
                self._avisar_stderr("erro inesperado no escritor do log: {!r}".format(erro))
        if arquivo is not None:
            try:
                arquivo.close()
            except OSError:
                pass

    def _gravar_lote(self, arquivo, eventos, fechar=False):
        """Grava os eventos (uma linha JSON cada) e faz flush. Devolve o arquivo aberto (ou None)."""
        texto = "".join(json.dumps(e, ensure_ascii=False, default=str) + "\n" for e in eventos)
        for tentativa in range(1, TENTATIVAS_ESCRITA + 1):
            try:
                if arquivo is None:
                    arquivo = open(self.caminho_arquivo, "a", encoding="utf-8")
                arquivo.write(texto)
                arquivo.flush()               # sem fsync por evento: o SO garante a escrita
                self._persistencia["gravados"] += len(eventos)
                if fechar:
                    arquivo.close()
                    arquivo = None
                return arquivo
            except OSError as erro:
                self._persistencia["erros_escrita"] += 1
                self._persistencia["ultimo_erro"] = "{}: {}".format(type(erro).__name__, erro)
                if arquivo is not None:
                    try:
                        arquivo.close()
                    except OSError:
                        pass
                    arquivo = None
                if tentativa < TENTATIVAS_ESCRITA:
                    time.sleep(self._espera_retry_s * tentativa)
        # Desistiu deste lote: os eventos continuam na memória (painel/API), mas não no disco.
        self._persistencia["nao_persistidos"] += len(eventos)
        self._avisar_stderr("{} evento(s) não gravados em {} ({})".format(
            len(eventos), self.caminho_arquivo, self._persistencia["ultimo_erro"]))
        return None

    @staticmethod
    def _avisar_stderr(texto):
        try:
            print("[registro] AVISO: " + texto, file=sys.stderr, flush=True)
        except Exception:
            pass

    def encerrar(self, timeout=10.0):
        """Drena a fila e espera o escritor. Idempotente; devolve True se tudo foi gravado."""
        with self._trava:
            if not self._encerrado:
                self._encerrado = True
                self._fila.put(_FIM)
        if threading.current_thread() is not self._escritor:
            self._escritor.join(timeout)
        if self._escritor.is_alive():
            self._avisar_stderr("o escritor do log não terminou em {:.0f} s ({} evento(s) pendentes)".format(
                timeout, self._fila.qsize()))
            return False
        return True

    def estado_persistencia(self):
        estado = dict(self._persistencia)
        estado["pendentes"] = self._fila.qsize()
        estado["escritor_ativo"] = self._escritor.is_alive()
        return estado

    def eventos(self, apos_id=0, limite=200, servico_id=None, tipo=None):
        with self._trava:
            lista = [e for e in self._eventos if e["id"] > apos_id
                     and (servico_id is None or e["servico_id"] == servico_id)
                     and (tipo is None or e["tipo"] == tipo)]
        # apos_id = 0: os MAIS RECENTES (uso do painel); apos_id > 0: os PRÓXIMOS em ordem (paginação)
        return lista[-limite:] if apos_id == 0 else lista[:limite]

    def ultimo_id(self):
        with self._trava:
            return self._proximo_id - 1

    def zerar_metricas(self):
        for m in self.metricas.values():
            m.zerar()
        for chave in self.geral:
            if chave != "iniciado_em":
                self.geral[chave] = 0
