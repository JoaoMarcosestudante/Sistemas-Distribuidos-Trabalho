# -*- coding: utf-8 -*-
"""
Inicia o backend (FastAPI + Uvicorn).

Como executar (a partir da pasta do projeto, com o ambiente virtual ativo):
    python backend/executar.py            -> http://127.0.0.1:8000
    Documentação interativa (Swagger):       http://127.0.0.1:8000/docs
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import uvicorn  # noqa: E402

from app import config  # noqa: E402

if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    print("=" * 70)
    print("  BACKEND - COMPARADOR DE PASSAGENS RODOVIÁRIAS (REST/JSON)")
    print("  http://{}:{}/api   |   Swagger: http://{}:{}/docs".format(config.HOST, config.PORTA, config.HOST, config.PORTA))
    print("  Serviços consultados:")
    for s in config.SERVICOS:
        print("    {} - {:<15} {}".format(s["id"], s["nome"], s["url"]))
    print("  Log estruturado: {}".format(os.path.join(config.PASTA_LOGS, "eventos.jsonl")))
    print("  Ctrl+C para encerrar")
    print("=" * 70, flush=True)
    try:
        uvicorn.run("app.main:app", host=config.HOST, port=config.PORTA, log_level="warning")
    except KeyboardInterrupt:
        pass
