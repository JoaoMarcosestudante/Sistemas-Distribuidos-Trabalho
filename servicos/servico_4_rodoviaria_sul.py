# -*- coding: utf-8 -*-
"""
Serviço 4 - Rodoviária Sul (Trabalho 2: API REST/JSON)
======================================================

Processo independente que representa o sistema de vendas da empresa
"Rodoviária Sul". Os dados de rotas, horários e preços são os MESMOS do
Trabalho 1 (trabalho1/servicos/servico_4_rodoviaria_sul.py); a diferença é que agora o
serviço é acessado por HTTP (REST/JSON) em vez de socket TCP puro.

Como executar (a partir da pasta do projeto, com o ambiente virtual ativo):
    python servicos/servico_4_rodoviaria_sul.py              -> porta 5004
    python servicos/servico_4_rodoviaria_sul.py --porta=15004

Documentação interativa da API: http://127.0.0.1:5004/docs
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from empresa_base import executar  # noqa: E402

# >>> DADOS DA EMPRESA (iguais aos do Trabalho 1)
# Cada viagem: (horário de saída, duração em minutos, preço em R$, assentos)
ROTAS = {
    ("maraba", "belem"): [
        ("07:30", 540, 165.00, 5),
        ("14:00", 515, 182.75, 16),
        ("22:00", 535, 199.00, 22),
    ],
    ("maraba", "parauapebas"): [
        ("09:00", 165, 45.90, 33),
        ("16:00", 160, 48.50, 17),
    ],
    ("belem", "maraba"): [
        ("08:30", 545, 180.00, 26),
        ("19:30", 540, 166.70, 12),
    ],
}

CONFIG = {
    "id": 4,
    "nome": "Rodoviária Sul",
    "sigla": "RS",
    "classe": "Convencional",
    "porta": 5004,
    "porta_original": 5004,
    "rotas": ROTAS,
    "horarios_genericos": ["08:00", "18:30", "23:30"],
    "fator_preco_generico": 0.95,
}
# <<< FIM DOS DADOS DA EMPRESA

if __name__ == "__main__":
    executar(CONFIG)
