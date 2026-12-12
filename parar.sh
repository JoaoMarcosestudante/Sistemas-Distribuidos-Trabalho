#!/usr/bin/env bash
# Encerra os 6 processos do Trabalho 2 (serviços, backend e frontend).
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1
for f in logs/*.pid; do
    [ -f "$f" ] || continue
    kill "$(cat "$f")" 2>/dev/null
    rm -f "$f"
done
# Processos abertos em terminais próprios
pkill -f "[s]ervicos/servico_[1-4]_" 2>/dev/null
pkill -f "[b]ackend/executar.py" 2>/dev/null
pkill -f "[f]rontend/servidor.py" 2>/dev/null
echo "Processos do Trabalho 2 encerrados."
