# -*- coding: utf-8 -*-
"""
Circuit Breaker (disjuntor) — um por serviço de empresa.

Estados:
    CLOSED     operação normal; as chamadas passam. Cada falha incrementa o
               contador de falhas consecutivas; um sucesso zera o contador.
               Ao atingir ``limite_falhas`` falhas seguidas -> OPEN.
    OPEN       chamadas BLOQUEADAS (falham na hora, sem usar a rede) durante
               ``tempo_aberto_s``. Depois disso -> HALF_OPEN.
    HALF_OPEN  UMA chamada de teste é liberada (as demais continuam
               bloqueadas). Sucesso -> CLOSED; falha -> OPEN de novo
               (e o cronômetro do OPEN recomeça).

O relógio é injetável (``relogio``) para que os testes possam avançar o tempo
sem precisar esperar de verdade.
"""

import time

FECHADO = "CLOSED"
ABERTO = "OPEN"
SEMIABERTO = "HALF_OPEN"


class CircuitBreaker:
    def __init__(self, nome, limite_falhas=3, tempo_aberto_s=10.0, relogio=time.monotonic,
                 ao_transicionar=None, tempo_max_teste_s=10.0):
        self.nome = nome
        self.limite_falhas = limite_falhas
        self.tempo_aberto_s = tempo_aberto_s
        self.relogio = relogio
        self.ao_transicionar = ao_transicionar      # callback(cb, de, para, motivo)
        self.tempo_max_teste_s = tempo_max_teste_s  # protege contra teste "perdido"
        self._estado = FECHADO
        self.falhas_consecutivas = 0
        self.aberto_em = None
        self.teste_iniciado_em = None
        self.aberturas = 0
        self.chamadas_bloqueadas = 0
        self.ultima_transicao = None

    # ------------------------------------------------------------------
    def _transicionar(self, novo, motivo):
        anterior = self._estado
        if anterior == novo:
            return
        self._estado = novo
        self.ultima_transicao = {"de": anterior, "para": novo, "motivo": motivo,
                                 "instante": time.time()}
        if novo == ABERTO:
            self.aberto_em = self.relogio()
            self.aberturas += 1
            self.teste_iniciado_em = None
        elif novo == SEMIABERTO:
            self.teste_iniciado_em = None
        elif novo == FECHADO:
            self.aberto_em = None
            self.teste_iniciado_em = None
            self.falhas_consecutivas = 0
        if self.ao_transicionar:
            self.ao_transicionar(self, anterior, novo, motivo)

    def _atualizar(self):
        """Passa de OPEN para HALF_OPEN quando o tempo de espera termina."""
        if self._estado == ABERTO and self.relogio() - self.aberto_em >= self.tempo_aberto_s:
            self._transicionar(SEMIABERTO, "tempo de espera de {:.0f} s terminou".format(self.tempo_aberto_s))

    @property
    def estado(self):
        self._atualizar()
        return self._estado

    # ------------------------------------------------------------------
    def permitir_chamada(self):
        """
        Devolve (permitida, eh_teste). ``eh_teste`` é True quando a chamada é a
        tentativa de verificação do estado HALF_OPEN.
        """
        self._atualizar()
        if self._estado == FECHADO:
            return True, False
        if self._estado == SEMIABERTO:
            agora = self.relogio()
            teste_livre = (self.teste_iniciado_em is None or
                           agora - self.teste_iniciado_em > self.tempo_max_teste_s)
            if teste_livre:
                self.teste_iniciado_em = agora
                return True, True
        self.chamadas_bloqueadas += 1
        return False, False

    def registrar_sucesso(self):
        self._atualizar()
        if self._estado == SEMIABERTO:
            self._transicionar(FECHADO, "chamada de teste bem-sucedida: serviço recuperado")
        self.falhas_consecutivas = 0

    def registrar_falha(self, motivo="falha"):
        self._atualizar()
        self.falhas_consecutivas += 1
        if self._estado == SEMIABERTO:
            self._transicionar(ABERTO, "chamada de teste falhou ({})".format(motivo))
        elif self._estado == FECHADO and self.falhas_consecutivas >= self.limite_falhas:
            self._transicionar(ABERTO, "{} falhas consecutivas (último erro: {})".format(
                self.falhas_consecutivas, motivo))

    def resetar(self):
        self._transicionar(FECHADO, "reinicialização manual")
        self.falhas_consecutivas = 0

    def reabre_em_s(self):
        if self.estado != ABERTO:
            return 0.0
        return max(0.0, self.tempo_aberto_s - (self.relogio() - self.aberto_em))

    def resumo(self):
        estado = self.estado
        return {
            "estado": estado,
            "falhas_consecutivas": self.falhas_consecutivas,
            "limite_falhas": self.limite_falhas,
            "tempo_aberto_s": self.tempo_aberto_s,
            "reabre_em_s": round(self.reabre_em_s(), 1),
            "aberturas": self.aberturas,
            "chamadas_bloqueadas": self.chamadas_bloqueadas,
            "ultima_transicao": self.ultima_transicao,
        }
