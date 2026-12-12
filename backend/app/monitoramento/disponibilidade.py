# -*- coding: utf-8 -*-
"""
Monitor de disponibilidade: a cada ``intervalo_monitor_s`` segundos o backend
pergunta a cada serviço, pela rota administrativa GET /admin/simulacao, se o
processo está no ar e qual simulação está ativa.

Este monitor serve ao PAINEL (observabilidade). Ele NÃO altera o Circuit
Breaker: quem abre e fecha o circuito são apenas as chamadas reais de
negócio, como no padrão clássico.
"""

import asyncio
import time

import httpx


class MonitorDisponibilidade:
    def __init__(self, cliente, registro, token, configuracao):
        self.cliente = cliente
        self.registro = registro
        self.token = token
        self.config = configuracao
        self.situacao = {sid: {"processo": "desconhecido", "simulacao": None, "queda_restante_s": 0,
                               "verificado_em": None, "latencia_monitor_ms": None, "contadores": None}
                         for sid in cliente.servicos}
        self._tarefa = None

    def iniciar(self):
        self._tarefa = asyncio.create_task(self._laco())

    async def parar(self):
        if self._tarefa:
            self._tarefa.cancel()
            try:
                await self._tarefa
            except asyncio.CancelledError:
                pass

    async def _laco(self):
        while True:
            await self.verificar_todos()
            await asyncio.sleep(self.config.intervalo_monitor_s)

    async def verificar_todos(self):
        await asyncio.gather(*(self.verificar(sid) for sid in self.cliente.servicos))

    async def verificar(self, servico_id):
        servico = self.cliente.servicos[servico_id]
        atual = self.situacao[servico_id]
        inicio = time.perf_counter()
        try:
            status, corpo = await self.cliente.chamar_admin(servico_id, "GET", "/admin/simulacao", self.token,
                                                            timeout=1.0)
            novo_processo = "online" if status == 200 else "erro_admin"
            atual["simulacao"] = corpo.get("simulacao") if status == 200 else None
            atual["queda_restante_s"] = corpo.get("queda_restante_s", 0) if status == 200 else 0
            atual["contadores"] = corpo.get("contadores") if status == 200 else None
        except httpx.HTTPError:
            novo_processo = "offline"
            atual["simulacao"] = None
        atual["latencia_monitor_ms"] = round((time.perf_counter() - inicio) * 1000, 1)
        atual["verificado_em"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        anterior = atual["processo"]
        atual["processo"] = novo_processo
        if anterior != novo_processo and anterior != "desconhecido":
            if novo_processo == "online":
                self.registro.registrar("disponibilidade", "Processo do serviço voltou a responder (porta aberta)",
                                        servico=servico, de=anterior, para=novo_processo)
            else:
                self.registro.registrar("disponibilidade", "Processo do serviço não responde ao monitor ({})".format(
                    novo_processo), nivel="erro", servico=servico, de=anterior, para=novo_processo)
        elif anterior == "desconhecido":
            self.registro.registrar("disponibilidade", "Situação inicial do processo: {}".format(novo_processo),
                                    nivel="info" if novo_processo == "online" else "erro", servico=servico,
                                    para=novo_processo)
