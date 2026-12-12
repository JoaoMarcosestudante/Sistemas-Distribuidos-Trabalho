#!/usr/bin/env bash
# ============================================================================
#  Rota Certa - Comparador de Passagens Rodoviárias (Trabalho 2)
#  Sobe os 6 processos independentes:
#     4 serviços REST (5001-5004)  ->  backend REST (8000)  ->  frontend (8080)
#
#  Uso:
#     ./iniciar.sh            abre cada processo em um terminal próprio (se houver
#                             terminal gráfico); senão, roda em segundo plano
#     ./iniciar.sh --fundo    força segundo plano (logs em logs/*.log)
#  Para encerrar:  ./parar.sh
# ============================================================================
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1

MODO_FUNDO=0
[ "${1:-}" = "--fundo" ] && MODO_FUNDO=1

# ---------------------------------------------------------------- ambiente Python
if command -v python3 >/dev/null 2>&1; then PY_SISTEMA=python3
elif command -v python >/dev/null 2>&1; then PY_SISTEMA=python
else echo "ERRO: Python 3.10+ não encontrado."; exit 1; fi

if [ ! -x ".venv/bin/python" ]; then
    echo "Criando ambiente virtual em .venv (somente na primeira vez)..."
    "$PY_SISTEMA" -m venv .venv || { echo "ERRO: não foi possível criar o venv (no Debian/Ubuntu: sudo apt install python3-venv)"; exit 1; }
fi
PY="$DIR/.venv/bin/python"
if ! "$PY" -c "import fastapi, uvicorn, httpx, sniffio" >/dev/null 2>&1; then
    echo "Instalando dependências (requirements.txt)..."
    "$PY" -m pip install -q --upgrade pip >/dev/null 2>&1
    "$PY" -m pip install -q -r requirements.txt || { echo "ERRO ao instalar dependências."; exit 1; }
fi

mkdir -p "$DIR/logs"

# ---------------------------------------------------------------- terminal disponível
TERMINAL=""
if [ "$MODO_FUNDO" = "0" ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    for t in gnome-terminal konsole xfce4-terminal mate-terminal x-terminal-emulator xterm; do
        if command -v "$t" >/dev/null 2>&1; then TERMINAL="$t"; break; fi
    done
fi
if [ "$MODO_FUNDO" = "0" ] && [ -z "$TERMINAL" ] && [ "$(uname)" = "Darwin" ]; then TERMINAL="osascript"; fi
[ -z "$TERMINAL" ] && MODO_FUNDO=1

abrir() {
    local titulo="$1" arquivo="$2"
    local nome="${3:-$(basename "$arquivo" .py)}"
    local cmd="cd \"$DIR\" && \"$PY\" \"$arquivo\"; echo; echo 'Processo encerrado. Pressione Enter para fechar.'; read"
    if [ "$MODO_FUNDO" = "1" ]; then
        nohup "$PY" "$arquivo" > "$DIR/logs/$nome.log" 2>&1 &
        echo "$!" > "$DIR/logs/$nome.pid"
        printf "  %-34s PID %-7s log: logs/%s.log\n" "$titulo" "$!" "$nome"
        return
    fi
    case "$TERMINAL" in
        gnome-terminal) gnome-terminal --title="$titulo" -- bash -c "$cmd" >/dev/null 2>&1 ;;
        konsole) konsole --new-tab -p tabtitle="$titulo" -e bash -c "$cmd" >/dev/null 2>&1 & ;;
        xfce4-terminal) xfce4-terminal --title="$titulo" -x bash -c "$cmd" >/dev/null 2>&1 & ;;
        mate-terminal) mate-terminal --title="$titulo" -- bash -c "$cmd" >/dev/null 2>&1 & ;;
        x-terminal-emulator|xterm) "$TERMINAL" -T "$titulo" -e bash -c "$cmd" >/dev/null 2>&1 & ;;
        osascript) osascript -e "tell application \"Terminal\" to do script \"cd '$DIR' && '$PY' '$arquivo'\"" >/dev/null ;;
    esac
    echo "  $titulo  (terminal próprio)"
}

esperar_porta() {
    "$PY" - "$1" <<'EOF'
import socket, sys, time
porta = int(sys.argv[1]); fim = time.time() + 20
while time.time() < fim:
    try:
        socket.create_connection(("127.0.0.1", porta), timeout=0.3).close(); sys.exit(0)
    except OSError:
        time.sleep(0.2)
sys.exit(1)
EOF
}

echo "=============================================================="
echo "  Rota Certa - Comparador de Passagens Rodoviárias (Trabalho 2)"
echo "=============================================================="
echo "Serviços das empresas (REST/JSON):"
abrir "Servico 1 - Viacao Maraba (5001)"  "servicos/servico_1_viacao_maraba.py"
abrir "Servico 2 - TransBrasil (5002)"    "servicos/servico_2_transbrasil.py"
abrir "Servico 3 - Expresso Para (5003)"  "servicos/servico_3_expresso_para.py"
abrir "Servico 4 - Rodoviaria Sul (5004)" "servicos/servico_4_rodoviaria_sul.py"
for p in 5001 5002 5003 5004; do esperar_porta $p || echo "  AVISO: a porta $p não abriu (veja o terminal/log do serviço)"; done
echo "Backend:"
abrir "Backend REST (8000)" "backend/executar.py" "backend"
echo "Frontend:"
abrir "Frontend Web (8080)" "frontend/servidor.py" "frontend"
esperar_porta 8000 || echo "  AVISO: o backend não abriu a porta 8000"
esperar_porta 8080 || echo "  AVISO: o frontend não abriu a porta 8080"

echo
echo "Pronto! Abra no navegador:  http://127.0.0.1:8080"
echo "   API do backend (Swagger): http://127.0.0.1:8000/docs"
echo "   Painel técnico:           http://127.0.0.1:8080/#painel"
echo
echo "Experimentos:  ./executar_experimentos.sh      Testes:  ./executar_testes.sh"
echo "Encerrar tudo: ./parar.sh"
if command -v xdg-open >/dev/null 2>&1 && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && [ "${ABRIR_NAVEGADOR:-1}" = "1" ]; then
    xdg-open "http://127.0.0.1:8080" >/dev/null 2>&1 &
fi
