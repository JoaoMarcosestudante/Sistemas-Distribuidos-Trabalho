#!/usr/bin/env bash
# Executa os 6 experimentos (sistema precisa estar no ar: ./iniciar.sh) e gera gráficos + relatório.
# Argumentos extras são repassados ao script (ex.: --rapido  ou  --experimentos 1,4).
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1
PY="$DIR/.venv/bin/python"
[ -x "$PY" ] || { echo "Ambiente não preparado. Rode ./iniciar.sh primeiro."; exit 1; }
"$PY" experimentos/executar_experimentos.py "$@" && "$PY" experimentos/gerar_graficos.py
