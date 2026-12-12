#!/usr/bin/env bash
# Executa os testes automatizados (unidade + integração com processos reais).
# Os testes sobem sua própria cópia do sistema em portas de teste (15001-15004, 18000, 18080),
# então podem rodar mesmo com a demonstração aberta.
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1
if [ ! -x ".venv/bin/python" ]; then
    python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt || exit 1
fi
.venv/bin/python -m pytest -v "$@"
