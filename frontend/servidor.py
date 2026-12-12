# -*- coding: utf-8 -*-
"""
Servidor do FRONTEND (processo independente do backend).

Serve os arquivos estáticos da interface Web (HTML, CSS e JavaScript) na
porta 8080. A interface roda no navegador e conversa com o backend
(http://127.0.0.1:8000) por HTTP/JSON; este servidor NÃO acessa o backend
nem os serviços: ele só entrega os arquivos.

Também publica, somente para leitura, os gráficos e o relatório gerados
pelos experimentos (pasta experimentos/), para a aba "Experimentos".

Usa apenas a biblioteca padrão do Python.

Como executar (a partir da pasta do projeto):
    python frontend/servidor.py            -> http://127.0.0.1:8080
Variáveis de ambiente opcionais:
    FRONTEND_HOST, FRONTEND_PORTA, BACKEND_URL
"""

import http.server
import json
import os
import sys
from functools import partial

PASTA = os.path.dirname(os.path.abspath(__file__))
PASTA_EXPERIMENTOS = os.path.join(os.path.dirname(PASTA), "experimentos")
HOST = os.environ.get("FRONTEND_HOST", "127.0.0.1")
PORTA = int(os.environ.get("FRONTEND_PORTA", "8080"))
BACKEND_URL = os.environ.get("BACKEND_URL", "http://127.0.0.1:8000")


class Manipulador(http.server.SimpleHTTPRequestHandler):
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map, **{
        ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".svg": "image/svg+xml", ".html": "text/html; charset=utf-8", ".md": "text/markdown; charset=utf-8",
        ".csv": "text/csv; charset=utf-8", ".json": "application/json; charset=utf-8",
    })

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        caminho = self.path.split("?", 1)[0]
        if caminho == "/js/config.js":
            corpo ="window.CONFIG = " + json.dumps({"BACKEND_URL": BACKEND_URL}) + ";\n"
            dados = corpo.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)
            return
        if caminho == "/api/experimentos/indice":
            self._indice_experimentos()
            return
        super().do_GET()

    def translate_path(self, path):
        caminho = path.split("?", 1)[0].split("#", 1)[0]
        if caminho.startswith("/experimentos/"):
            relativo = caminho[len("/experimentos/"):]
            alvo = os.path.normpath(os.path.join(PASTA_EXPERIMENTOS, relativo))
            # só entrega arquivos de dentro de experimentos/graficos e experimentos/resultados
            permitidas = (os.path.join(PASTA_EXPERIMENTOS, "graficos"), os.path.join(PASTA_EXPERIMENTOS, "resultados"),
                          os.path.join(PASTA_EXPERIMENTOS, "RELATORIO.md"))
            if any(alvo == p or alvo.startswith(p + os.sep) for p in permitidas):
                return alvo
            return os.path.join(PASTA, "__inexistente__")
        return super().translate_path(path)

    def _indice_experimentos(self):
        def listar(sub, extensoes):
            pasta = os.path.join(PASTA_EXPERIMENTOS, sub)
            if not os.path.isdir(pasta):
                return []
            return sorted(f for f in os.listdir(pasta) if f.endswith(extensoes))
        indice = {
            "graficos": listar("graficos", (".svg", ".png")),
            "resultados": listar("resultados", (".csv", ".json")),
            "relatorio": os.path.exists(os.path.join(PASTA_EXPERIMENTOS, "RELATORIO.md")),
        }
        dados = json.dumps(indice).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def log_message(self, formato, *args):
        sys.stdout.write("[frontend] %s - %s\n" % (self.address_string(), formato % args))
        sys.stdout.flush()


def main():
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    servidor = http.server.ThreadingHTTPServer((HOST, PORTA), partial(Manipulador, directory=PASTA))
    print("=" * 66)
    print("  FRONTEND - COMPARADOR DE PASSAGENS RODOVIÁRIAS")
    print("  Abra no navegador: http://{}:{}".format(HOST, PORTA))
    print("  Backend utilizado: {}".format(BACKEND_URL))
    print("  Ctrl+C para encerrar")
    print("=" * 66, flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
