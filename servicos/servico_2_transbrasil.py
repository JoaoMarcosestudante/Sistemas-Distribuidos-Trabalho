# -*- coding: utf-8 -*-
"""
Serviço 2 - TransBrasil (Trabalho 2: API REST/JSON)
===================================================

Processo independente que representa o sistema de vendas da empresa
"TransBrasil". Os dados de rotas, horários e preços são os MESMOS do
Trabalho 1 (trabalho1/servicos/servico_2_transbrasil.py); a diferença é que agora o
serviço é acessado por HTTP (REST/JSON) em vez de socket TCP puro.

Como executar (a partir da pasta do projeto, com o ambiente virtual ativo):
    python servicos/servico_2_transbrasil.py              -> porta 5002
    python servicos/servico_2_transbrasil.py --porta=15002

Documentação interativa da API: http://127.0.0.1:5002/docs
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from empresa_base import executar  # noqa: E402

# >>> DADOS DA EMPRESA (iguais aos do Trabalho 1)
# Cada viagem: (horário de saída, duração em minutos, preço em R$, assentos)
ROTAS = {
    ("maraba", "belem"): [
        ("06:30", 500, 215.00, 8),
        ("13:00", 510, 198.40, 20),
        ("21:30", 520, 229.90, 30),
    ],
    ("maraba", "parauapebas"): [
        ("07:00", 145, 61.50, 19),
        ("15:30", 150, 58.00, 27),
    ],
    ("belem", "maraba"): [
        ("06:00", 505, 222.00, 15),
        ("12:30", 510, 205.50, 9),
        ("22:00", 525, 212.80, 28),
    ],
}

CONFIG = {
    "id": 2,
    "nome": "TransBrasil",
    "sigla": "TB",
    "classe": "Executivo",
    "porta": 5002,
    "porta_original": 5002,
    "rotas": ROTAS,
    "horarios_genericos": ["07:15", "15:45"],
    "fator_preco_generico": 1.18,
}
# <<< FIM DOS DADOS DA EMPRESA

if __name__ == "__main__":
    executar(CONFIG)
