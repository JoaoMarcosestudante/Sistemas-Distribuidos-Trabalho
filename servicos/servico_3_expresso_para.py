# -*- coding: utf-8 -*-
"""
Serviço 3 - Expresso Pará (Trabalho 2: API REST/JSON)
=====================================================

Processo independente que representa o sistema de vendas da empresa
"Expresso Pará". Os dados de rotas, horários e preços são os MESMOS do
Trabalho 1 (trabalho1/servicos/servico_3_expresso_para.py); a diferença é que agora o
serviço é acessado por HTTP (REST/JSON) em vez de socket TCP puro.

Como executar (a partir da pasta do projeto, com o ambiente virtual ativo):
    python servicos/servico_3_expresso_para.py              -> porta 5003
    python servicos/servico_3_expresso_para.py --porta=15003

Documentação interativa da API: http://127.0.0.1:5003/docs
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from empresa_base import executar  # noqa: E402

# >>> DADOS DA EMPRESA (iguais aos do Trabalho 1)
# Cada viagem: (horário de saída, duração em minutos, preço em R$, assentos)
ROTAS = {
    ("maraba", "belem"): [
        ("08:00", 510, 189.90, 12),
        ("20:00", 525, 172.00, 9),
    ],
    ("maraba", "parauapebas"): [
        ("05:30", 160, 47.80, 11),
        ("10:00", 150, 53.40, 24),
        ("17:00", 155, 50.00, 6),
    ],
    ("belem", "maraba"): [
        ("09:00", 510, 192.30, 13),
        ("21:00", 520, 176.40, 18),
        ("23:00", 535, 169.90, 7),
    ],
}

CONFIG = {
    "id": 3,
    "nome": "Expresso Pará",
    "sigla": "EP",
    "classe": "Semileito",
    "porta": 5003,
    "porta_original": 5003,
    "rotas": ROTAS,
    "horarios_genericos": ["05:45", "11:30", "20:15"],
    "fator_preco_generico": 1.05,
}
# <<< FIM DOS DADOS DA EMPRESA

if __name__ == "__main__":
    executar(CONFIG)
