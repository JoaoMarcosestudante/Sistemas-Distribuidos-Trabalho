# -*- coding: utf-8 -*-
"""
Serviço 1 - Viação Marabá (Trabalho 2: API REST/JSON)
=====================================================

Processo independente que representa o sistema de vendas da empresa
"Viação Marabá". Os dados de rotas, horários e preços são os MESMOS do
Trabalho 1 (trabalho1/servicos/servico_1_viacao_maraba.py); a diferença é que agora o
serviço é acessado por HTTP (REST/JSON) em vez de socket TCP puro.

Como executar (a partir da pasta do projeto, com o ambiente virtual ativo):
    python servicos/servico_1_viacao_maraba.py              -> porta 5001
    python servicos/servico_1_viacao_maraba.py --porta=15001

Documentação interativa da API: http://127.0.0.1:5001/docs
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from empresa_base import executar  # noqa: E402

# >>> DADOS DA EMPRESA (iguais aos do Trabalho 1)
# Cada viagem: (horário de saída, duração em minutos, preço em R$, assentos)
ROTAS = {
    ("maraba", "belem"): [
        ("07:00", 510, 179.90, 18),
        ("08:00", 505, 189.90, 12),
        ("19:00", 530, 168.50, 25),
    ],
    ("maraba", "parauapebas"): [
        ("06:00", 150, 52.00, 30),
        ("12:00", 155, 49.90, 22),
        ("18:00", 150, 55.00, 14),
    ],
    ("belem", "maraba"): [
        ("07:30", 515, 184.00, 21),
        ("20:00", 530, 171.90, 10),
    ],
}

CONFIG = {
    "id": 1,
    "nome": "Viação Marabá",
    "sigla": "VM",
    "classe": "Convencional",
    "porta": 5001,
    "porta_original": 5001,
    "rotas": ROTAS,
    "horarios_genericos": ["06:30", "14:00", "21:00"],
    "fator_preco_generico": 1.00,
}
# <<< FIM DOS DADOS DA EMPRESA

if __name__ == "__main__":
    executar(CONFIG)
