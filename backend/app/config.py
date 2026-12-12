# -*- coding: utf-8 -*-
"""
Configuração do backend (todas as opções aceitam variável de ambiente).

Valores de tolerância a falhas e a justificativa de cada um estão em
docs/tolerancia_a_falhas.md. Os parâmetros de resiliência também podem ser
alterados em tempo de execução por PUT /api/admin/configuracao.
"""

import os
from dataclasses import asdict, dataclass


def _env(nome, padrao, tipo=str):
    valor = os.environ.get(nome)
    return padrao if valor in (None, "") else tipo(valor)


HOST = _env("BACKEND_HOST", "127.0.0.1")
PORTA = _env("BACKEND_PORTA", 8000, int)

# Token compartilhado com os serviços para as rotas /admin deles
TOKEN_SERVICOS = _env("ADMIN_TOKEN", "sd-2026-demo")
# Se definido, o painel precisa enviar este token para usar /api/admin no backend
TOKEN_ADMIN_BACKEND = _env("BACKEND_ADMIN_TOKEN", "")

ORIGENS_FRONTEND = [o.strip() for o in _env(
    "FRONTEND_ORIGENS", "http://127.0.0.1:8080,http://localhost:8080").split(",") if o.strip()]

PASTA_LOGS = _env("BACKEND_PASTA_LOGS", os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "logs"))

SERVICOS = [
    {"id": 1, "nome": "Viação Marabá",  "sigla": "VM", "url": _env("SERVICO_URL_1", "http://127.0.0.1:5001")},
    {"id": 2, "nome": "TransBrasil",    "sigla": "TB", "url": _env("SERVICO_URL_2", "http://127.0.0.1:5002")},
    {"id": 3, "nome": "Expresso Pará",  "sigla": "EP", "url": _env("SERVICO_URL_3", "http://127.0.0.1:5003")},
    {"id": 4, "nome": "Rodoviária Sul", "sigla": "RS", "url": _env("SERVICO_URL_4", "http://127.0.0.1:5004")},
]


@dataclass
class ConfiguracaoResiliencia:
    # Tempo máximo de espera por TENTATIVA a cada serviço (segundos)
    timeout_s: float = _env("TIMEOUT_S", 2.0, float)
    # Total de tentativas por chamada (1 original + 2 novas tentativas)
    max_tentativas: int = _env("RETRY_MAX_TENTATIVAS", 3, int)
    # Espera antes da 2ª tentativa; dobra a cada nova tentativa (backoff exponencial)
    backoff_base_s: float = _env("RETRY_BACKOFF_S", 0.2, float)
    # Orçamento total de uma chamada (todas as tentativas + esperas) por serviço
    orcamento_s: float = _env("ORCAMENTO_CHAMADA_S", 3.5, float)
    # Circuit Breaker: falhas consecutivas para abrir e tempo aberto antes do HALF-OPEN
    cb_limite_falhas: int = _env("CB_LIMITE_FALHAS", 3, int)
    cb_tempo_aberto_s: float = _env("CB_TEMPO_ABERTO_S", 10.0, float)
    # Intervalo do monitor de disponibilidade (não interfere no Circuit Breaker)
    intervalo_monitor_s: float = _env("MONITOR_INTERVALO_S", 2.0, float)

    def validar(self):
        erros = []
        if not 0.1 <= self.timeout_s <= 30:
            erros.append("timeout_s deve estar entre 0,1 e 30")
        if not 1 <= self.max_tentativas <= 5:
            erros.append("max_tentativas deve estar entre 1 e 5")
        if not 0 <= self.backoff_base_s <= 5:
            erros.append("backoff_base_s deve estar entre 0 e 5")
        if not 0.1 <= self.orcamento_s <= 60:
            erros.append("orcamento_s deve estar entre 0,1 e 60")
        if not 1 <= self.cb_limite_falhas <= 50:
            erros.append("cb_limite_falhas deve estar entre 1 e 50")
        if not 1 <= self.cb_tempo_aberto_s <= 600:
            erros.append("cb_tempo_aberto_s deve estar entre 1 e 600")
        if not 0.5 <= self.intervalo_monitor_s <= 60:
            erros.append("intervalo_monitor_s deve estar entre 0,5 e 60")
        return erros

    def como_dict(self):
        return asdict(self)
