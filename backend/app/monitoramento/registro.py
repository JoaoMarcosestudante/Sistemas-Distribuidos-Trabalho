# -*- coding: utf-8 -*-
"""
Registro de eventos e métricas do backend.

Todos os eventos ficam:
  * em memória (últimos 3000), consultáveis por GET /api/monitoramento/eventos;
  * em disco, no arquivo JSON Lines backend/logs/eventos.jsonl (um JSON por
    linha), que pode ser lido depois para o relatório experimental.

Campos de cada evento:
    id, momento (ISO 8601 com milissegundos), tipo, nivel, servico_id,
    servico, mensagem, dados (dicionário com tempo_ms, tentativa, status_http,
    circuito, categoria, ...).

Tipos de evento:
    sistema, consulta, chamada, tentativa_falhou, retry, timeout,
    chamada_bloqueada, circuito, disponibilidade, simulacao, reserva, configuracao
"""

import datetime
import json
import os
import threading
from collections import deque

MAX_EVENTOS_MEMORIA = 20000
MAX_TEMPOS = 60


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
            try:
                with open(self.caminho_arquivo, "a", encoding="utf-8") as arquivo:
                    arquivo.write(json.dumps(evento, ensure_ascii=False) + "\n")
            except OSError:
                pass   # o log em disco nunca pode derrubar o backend
        marcador = {"info": " ", "aviso": "!", "erro": "X"}.get(nivel, " ")
        print("[{}] {} {:<17} {}{}".format(agora.strftime("%H:%M:%S.%f")[:-3], marcador, tipo,
                                          "[{}] ".format(servico["nome"]) if servico else "", mensagem),
              flush=True)
        return evento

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
