# -*- coding: utf-8 -*-
"""
Gera os gráficos (SVG) e o relatório (RELATORIO.md) a partir dos CSVs
produzidos por executar_experimentos.py. Usa apenas a biblioteca padrão.

    python experimentos/gerar_graficos.py

Os gráficos são SVG: abrem no navegador, no GitHub e podem ser inseridos no
Word/Google Docs/LibreOffice. Cada marca tem uma dica (<title>) com o valor
exato ao passar o mouse, e todas as tabelas com os números estão no
relatório (visão em tabela de cada gráfico).

Cores: paleta categórica de referência validada para daltonismo (azul,
laranja, verde-água) e paleta de status (bom/atenção/grave/crítico) sempre
acompanhada de rótulo — a cor nunca carrega a informação sozinha.
"""

import csv
import json
import os
import statistics
import sys

PASTA = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(PASTA, "resultados")
GRAF = os.path.join(PASTA, "graficos")

# ---------------------------------------------------------------- estilo
SUPERFICIE = "#ffffff"
TINTA = "#191919"
TINTA_2 = "#666666"
GRADE = "#e7e7e7"
EIXO = "#c2c2c2"
SERIE = ["#257de0", "#f47230", "#00b894"]                 # slots 1-3 (validados em todos os pares)
STATUS = {"bom": "#0aac23", "atencao": "#fbb315", "grave": "#f18a59", "critico": "#dc3c3d"}
FONTE = "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
NOMES = {1: "Viação Marabá", 2: "TransBrasil", 3: "Expresso Pará", 4: "Rodoviária Sul"}


def ler(nome):
    caminho = os.path.join(RES, nome)
    if not os.path.exists(caminho):
        return None
    with open(caminho, newline="", encoding="utf-8") as arquivo:
        return list(csv.DictReader(arquivo))


def f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def br(v, casas=1):
    if v is None:
        return "—"
    texto = "{:,.{}f}".format(v, casas)
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def media(vs):
    vs = [v for v in vs if v is not None]
    return statistics.mean(vs) if vs else None


def escala(maximo, divisoes=5):
    if maximo <= 0:
        return [0, 1]
    bruto = maximo / divisoes
    pot = 1.0
    while pot * 10 <= bruto:
        pot *= 10
    while pot > bruto:
        pot /= 10
    passo = pot
    for m in (1, 2, 2.5, 5, 10):
        if m * pot >= bruto:
            passo = m * pot
            break
    n = int(-(-maximo // passo))
    return [passo * i for i in range(n + 1)]


class Svg:
    def __init__(self, titulo, subtitulo, largura=820, altura=460):
        self.l, self.a, self.titulo = largura, altura, titulo
        self.p = ['<rect width="{}" height="{}" fill="{}"/>'.format(largura, altura, SUPERFICIE)]
        self.texto(24, 34, titulo, 17, TINTA, peso=650)
        self.texto(24, 55, subtitulo, 12.5, TINTA_2)

    def add(self, s):
        self.p.append(s)

    def texto(self, x, y, t, tam=12, cor=TINTA_2, ancora="start", peso=400, extra=""):
        self.add('<text x="{:.1f}" y="{:.1f}" font-size="{}" fill="{}" text-anchor="{}" font-weight="{}"{}>{}</text>'.format(
            x, y, tam, cor, ancora, peso, extra, esc(t)))

    def legenda(self, itens, x=24, y=80, forma="quadrado"):
        for nome, cor in itens:
            if forma == "linha":
                self.add('<line x1="{}" y1="{}" x2="{}" y2="{}" stroke="{}" stroke-width="2.5" stroke-linecap="round"/>'.format(
                    x, y - 4, x + 16, y - 4, cor))
                x += 22
            else:
                self.add('<rect x="{}" y="{}" width="12" height="12" rx="3" fill="{}"/>'.format(x, y - 10, cor))
                x += 18
            self.texto(x, y, nome, 12, TINTA)
            x += 22 + len(nome) * 6.6

    def eixo_y(self, x0, y0, y1, maximo, x_fim, rotulo, fmt=lambda v: br(v, 0)):
        marcas = escala(maximo)
        topo = marcas[-1]
        for m in marcas:
            y = y1 - (m / topo) * (y1 - y0)
            self.add('<line x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}" stroke="{}" stroke-width="1"/>'.format(
                x0, x_fim, y, y, GRADE if m else EIXO))
            self.texto(x0 - 8, y + 4, fmt(m), 11, TINTA_2, "end")
        self.texto(x0 - 52, (y0 + y1) / 2, rotulo, 11.5, TINTA_2, "middle",
                   extra=' transform="rotate(-90 {:.1f} {:.1f})"'.format(x0 - 52, (y0 + y1) / 2))
        return topo

    def salvar(self, nome):
        os.makedirs(GRAF, exist_ok=True)
        corpo = ('<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
                 'font-family="{f}" role="img" aria-label="{t}">\n<title>{t}</title>\n{c}\n</svg>\n').format(
            w=self.l, h=self.a, f=esc(FONTE), t=esc(self.titulo), c="\n".join(self.p))
        with open(os.path.join(GRAF, nome), "w", encoding="utf-8") as arquivo:
            arquivo.write(corpo)
        print("   gráfico: experimentos/graficos/" + nome)
        return nome


def barra(x, y, w, h, r=4):
    """Barra vertical com cantos arredondados só no topo (ponta de dados)."""
    if h <= 0:
        return ""
    r = min(r, h, w / 2)
    return ("M{x:.1f},{yb:.1f} L{x:.1f},{yr:.1f} Q{x:.1f},{y:.1f} {xr:.1f},{y:.1f} L{xwr:.1f},{y:.1f} "
            "Q{xw:.1f},{y:.1f} {xw:.1f},{yr:.1f} L{xw:.1f},{yb:.1f} Z").format(
        x=x, y=y, yb=y + h, yr=y + r, xr=x + r, xw=x + w, xwr=x + w - r)


def barra_h(x, y, w, h, r=4):
    """Barra horizontal com cantos arredondados só na ponta direita."""
    if w <= 0:
        return ""
    r = min(r, w, h / 2)
    return ("M{x:.1f},{y:.1f} L{xr:.1f},{y:.1f} Q{xw:.1f},{y:.1f} {xw:.1f},{yr:.1f} L{xw:.1f},{ybr:.1f} "
            "Q{xw:.1f},{yb:.1f} {xr:.1f},{yb:.1f} L{x:.1f},{yb:.1f} Z").format(
        x=x, y=y, xw=x + w, xr=x + w - r, yr=y + r, yb=y + h, ybr=y + h - r)


# ============================================================================
# GRÁFICOS
# ============================================================================
def grafico_1(linhas):
    """Tempo de resposta de cada serviço em funcionamento normal (modo concorrente)."""
    conc = [l for l in linhas if l["modo"] == "concorrente"]
    dados = []
    for sid in NOMES:
        tempos = [f(l["tempo_s{}_ms".format(sid)]) for l in conc]
        dados.append((NOMES[sid], media(tempos), min(tempos), max(tempos)))
    total = media([f(l["tempo_total_ms"]) for l in conc])
    svg = Svg("Experimento 1 — Tempo de resposta de cada serviço (funcionamento normal)",
              "Média de {} consultas concorrentes Marabá → Belém; traço = mínimo–máximo. Tempo total médio da consulta: {} ms".format(
                  len(conc), br(total)), altura=380)
    x0, x1, y0 = 170, 760, 90
    maximo = max(d[3] for d in dados) * 1.1
    marcas = escala(maximo)
    topo = marcas[-1]
    alt_linha = 56
    for m in marcas:
        x = x0 + m / topo * (x1 - x0)
        svg.add('<line x1="{:.1f}" x2="{:.1f}" y1="{}" y2="{}" stroke="{}"/>'.format(x, x, y0, y0 + alt_linha * 4, GRADE if m else EIXO))
        svg.texto(x, y0 + alt_linha * 4 + 18, br(m, 0) + " ms", 11, TINTA_2, "middle")
    for i, (nome, med, mn, mx) in enumerate(dados):
        y = y0 + i * alt_linha + 14
        svg.texto(x0 - 12, y + 18, nome, 12.5, TINTA, "end", 600)
        w = med / topo * (x1 - x0)
        svg.add('<path d="{}" fill="{}"><title>{}: média {} ms (mín. {} · máx. {})</title></path>'.format(
            barra_h(x0, y, w, 26), SERIE[0], esc(nome), br(med), br(mn), br(mx)))
        xa, xb = x0 + mn / topo * (x1 - x0), x0 + mx / topo * (x1 - x0)
        svg.add('<line x1="{:.1f}" x2="{:.1f}" y1="{:.1f}" y2="{:.1f}" stroke="{}" stroke-width="1.5"/>'.format(xa, xb, y + 13, y + 13, TINTA))
        for xx in (xa, xb):
            svg.add('<line x1="{:.1f}" x2="{:.1f}" y1="{:.1f}" y2="{:.1f}" stroke="{}" stroke-width="1.5"/>'.format(xx, xx, y + 8, y + 18, TINTA))
        svg.texto(xb + 8, y + 17, br(med) + " ms", 12, TINTA, peso=600)
    svg.texto(x0, y0 + alt_linha * 4 + 40, "Tempo de resposta medido pelo backend (ms)", 11.5, TINTA_2)
    return svg.salvar("grafico_1_tempo_por_servico.svg")


def grafico_linhas(nome_arquivo, titulo, subtitulo, series, rotulo_x, rotulo_y, linha_ref=None, xs_categoricos=False,
                   altura=460):
    """Gráfico de linhas genérico: series = [(nome, [(x, y), ...]), ...]."""
    svg = Svg(titulo, subtitulo, largura=860, altura=altura)
    svg.legenda([(n, SERIE[i]) for i, (n, _) in enumerate(series)], forma="linha")
    x0, x1, y0, y1 = 90, 610, 100, altura - 70
    todos_x = sorted({x for _, pts in series for x, _ in pts})
    maximo_y = max(max(y for _, y in pts) for _, pts in series)
    if linha_ref:
        maximo_y = max(maximo_y, linha_ref[0] * 1.05)
    topo = svg.eixo_y(x0, y0, y1, maximo_y * 1.05, x1, rotulo_y)

    def px(x):
        if xs_categoricos:
            return x0 + todos_x.index(x) / max(1, len(todos_x) - 1) * (x1 - x0)
        return x0 + (x - todos_x[0]) / max(1e-9, todos_x[-1] - todos_x[0]) * (x1 - x0)

    def py(y):
        return y1 - y / topo * (y1 - y0)

    for x in todos_x:
        svg.texto(px(x), y1 + 18, br(x, 0), 11, TINTA_2, "middle")
    svg.texto((x0 + x1) / 2, y1 + 40, rotulo_x, 11.5, TINTA_2, "middle")
    if linha_ref:
        valor, texto = linha_ref
        svg.add('<line x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}" stroke="{}" stroke-width="1.5" stroke-dasharray="5 4"/>'.format(
            x0, x1, py(valor), py(valor), STATUS["critico"]))
        svg.texto(x0 + 6, py(valor) - 6, texto, 11, STATUS["critico"], peso=600)
    rotulos_y = []
    for i, (nome, pts) in enumerate(series):
        cor = SERIE[i]
        caminho = " ".join("{}{:.1f},{:.1f}".format("M" if k == 0 else "L", px(x), py(y)) for k, (x, y) in enumerate(pts))
        svg.add('<path d="{}" fill="none" stroke="{}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'.format(caminho, cor))
        for x, y in pts:
            svg.add('<circle cx="{:.1f}" cy="{:.1f}" r="4.5" fill="{}" stroke="{}" stroke-width="2"><title>{} — {} {}: {} ms</title></circle>'.format(
                px(x), py(y), cor, SUPERFICIE, esc(nome), esc(rotulo_x.split(" (")[0]), br(x, 0), br(y)))
        xf, yf = pts[-1]
        rotulos_y.append([py(yf), nome, br(yf, 0) + " ms", cor])
    # rótulos diretos no fim das linhas, afastados para não colidir
    rotulos_y.sort()
    for k in range(1, len(rotulos_y)):
        if rotulos_y[k][0] - rotulos_y[k - 1][0] < 30:
            rotulos_y[k][0] = rotulos_y[k - 1][0] + 30
    for y, nome, valor, cor in rotulos_y:
        svg.add('<rect x="{}" y="{:.1f}" width="10" height="3" rx="1.5" fill="{}"/>'.format(x1 + 12, y - 5, cor))
        svg.texto(x1 + 28, y, nome, 11.5, TINTA, peso=600)
        svg.texto(x1 + 28, y + 14, valor, 11, TINTA_2)
    return svg.salvar(nome_arquivo)


def grafico_2(linhas):
    def serie(cenario, modo):
        pts = []
        for atraso in sorted({int(l["atraso_ms"]) for l in linhas if l["cenario"] == cenario and l["modo"] == modo}):
            amostra = [f(l["tempo_total_ms"]) for l in linhas if l["cenario"] == cenario and l["modo"] == modo
                       and int(l["atraso_ms"]) == atraso]
            pts.append((atraso, media(amostra)))
        return pts
    series = [("1 serviço lento · concorrente", serie("um_servico_lento", "concorrente")),
              ("4 serviços lentos · concorrente", serie("todos_lentos", "concorrente")),
              ("4 serviços lentos · sequencial", serie("todos_lentos", "sequencial"))]
    return grafico_linhas("grafico_2_latencia.svg", "Experimento 2 — Efeito da latência artificial no tempo total",
                          "Tempo médio da consulta (backend) por atraso injetado; a linha tracejada é o timeout por serviço",
                          series, "Atraso artificial por serviço (ms)", "Tempo total da consulta (ms)",
                          linha_ref=(2000, "timeout = 2.000 ms"))


def grafico_3(linhas):
    """Small multiples: empresas que responderam e tempo total, por cenário."""
    rotulos = {"A_todos_disponiveis": "A · todos no ar", "B_servico2_http503": "B · S2 com HTTP 503",
               "C_servico2_processo_derrubado": "C · S2 processo derrubado", "D_servicos_2_e_4_http503": "D · S2 e S4 com 503",
               "E_queda_abrupta_durante_a_consulta": "E · S2 cai (crash) na consulta",
               "F_desligamento_gracioso_durante_a_consulta": "F · S2 desliga (gracioso)"}
    cenarios = [c for c in rotulos if any(l["cenario"] == c for l in linhas)]
    dados = []
    for c in cenarios:
        amostra = [l for l in linhas if l["cenario"] == c]
        dados.append((rotulos[c], media([f(l["responderam"]) for l in amostra]), media([f(l["tempo_total_ms"]) for l in amostra]),
                      media([f(l["viagens"]) for l in amostra]), len(amostra)))
    svg = Svg("Experimento 3 — Serviço indisponível: a consulta continua com resultado parcial",
              "Média por cenário. Esquerda: empresas que responderam (de 4). Direita: tempo total da consulta.", altura=110 + 52 * len(dados))
    altura_linha, y0 = 52, 92
    paineis = [(200, 420, "Empresas que responderam", 4, lambda v: br(v, 1) + " de 4", 1),
               (600, 800, "Tempo total (ms)", max(d[2] for d in dados) * 1.15, lambda v: br(v, 0) + " ms", 2)]
    for xa, xb, titulo_painel, maximo, fmt, idx in paineis:
        svg.texto(xa, y0 - 8, titulo_painel, 12, TINTA, peso=600)
        marcas = escala(maximo, 4) if idx == 2 else [0, 1, 2, 3, 4]
        topo = marcas[-1]
        for m in marcas:
            x = xa + m / topo * (xb - xa - 40)
            svg.add('<line x1="{:.1f}" x2="{:.1f}" y1="{}" y2="{}" stroke="{}"/>'.format(x, x, y0, y0 + altura_linha * len(dados), GRADE if m else EIXO))
            svg.texto(x, y0 + altura_linha * len(dados) + 16, br(m, 0), 10.5, TINTA_2, "middle")
        for i, d in enumerate(dados):
            y = y0 + i * altura_linha + 12
            v = d[idx]
            w = v / topo * (xb - xa - 40)
            cor = SERIE[0] if idx == 1 else SERIE[1]
            svg.add('<path d="{}" fill="{}"><title>{}: {}</title></path>'.format(barra_h(xa, y, w, 24), cor, esc(d[0]), fmt(v)))
            svg.texto(xa + w + 6, y + 16, fmt(v), 11.5, TINTA, peso=600)
    for i, d in enumerate(dados):
        svg.texto(188, y0 + i * altura_linha + 28, d[0], 12, TINTA, "end", 600)
    return svg.salvar("grafico_3_indisponibilidade.svg")


def grafico_4(linhas, transicoes, restaurado_em):
    """Linha do tempo do Circuit Breaker do Serviço 4."""
    svg = Svg("Experimento 4 — Circuit Breaker do Serviço 4 (Rodoviária Sul) ao longo do tempo",
              "Faixa = estado do circuito; pontos = tempo gasto com o serviço 4 em cada consulta", altura=470)
    x0, x1, y0, y1 = 80, 790, 150, 400
    t_max = max(f(l["t_s"]) for l in linhas) + 0.5
    maximo = max(f(l["tempo_s4_ms"]) for l in linhas)
    topo = svg.eixo_y(x0, y0, y1, maximo * 1.1, x1, "Tempo gasto com o S4 (ms)")

    def px(t):
        return x0 + t / t_max * (x1 - x0)

    # faixa de estados (a partir das transições registradas pelo backend)
    cores_estado = {"CLOSED": STATUS["bom"], "OPEN": STATUS["critico"], "HALF_OPEN": STATUS["atencao"]}
    nomes_estado = {"CLOSED": "CLOSED", "OPEN": "OPEN", "HALF_OPEN": "HALF-OPEN"}
    trechos, estado, inicio = [], "CLOSED", 0.0
    for tr in transicoes:
        t = max(0.0, f(tr["t_s"]))
        trechos.append((inicio, t, estado))
        estado, inicio = tr["para"], t
    trechos.append((inicio, t_max, estado))
    for a, b, est in trechos:
        if b - a <= 0:
            continue
        largura = max(2.0, px(b) - px(a) - 2)
        svg.add('<rect x="{:.1f}" y="104" width="{:.1f}" height="24" rx="4" fill="{}"><title>{} de {} s a {} s</title></rect>'.format(
            px(a) + 1, largura, cores_estado[est], nomes_estado[est], br(a), br(b)))
        if px(b) - px(a) > 60:
            svg.texto((px(a) + px(b)) / 2, 120.5, nomes_estado[est], 11, "#0b0b0b" if est == "HALF_OPEN" else "#ffffff", "middle", 700)
        elif est == "HALF_OPEN":
            svg.texto(px(a) + 1, 98, "HALF-OPEN", 10, TINTA, "middle", 700)
    svg.texto(x0, 96, "Estado do circuito", 11, TINTA_2)
    if restaurado_em is not None:
        xr = px(restaurado_em)
        svg.add('<line x1="{:.1f}" x2="{:.1f}" y1="{}" y2="{}" stroke="{}" stroke-width="1.5" stroke-dasharray="4 4"/>'.format(xr, xr, y0 - 6, y1, TINTA))
        svg.texto(xr + 5, y0 + 6, "serviço restaurado (t = {} s)".format(br(restaurado_em)), 11, TINTA, peso=600)
    # pontos por consulta, forma + cor + legenda
    estilos = {"indisponivel": ("Falhou (503 após retries)", STATUS["critico"], "circulo"),
               "circuito_aberto": ("Bloqueada pelo circuito (sem rede)", STATUS["grave"], "quadrado"),
               "respondeu": ("Respondeu", STATUS["bom"], "losango")}
    for l in linhas:
        nome, cor, forma = estilos.get(l["status_s4"], (l["status_s4"], TINTA_2, "circulo"))
        x, y = px(f(l["t_s"])), y1 - f(l["tempo_s4_ms"]) / topo * (y1 - y0)
        dica = "t={} s · {} · {} tentativa(s) · {} ms{}".format(br(f(l["t_s"])), nome, l["tentativas_s4"], br(f(l["tempo_s4_ms"])),
                                                                 " · chamada de teste HALF-OPEN" if l["teste_half_open"] == "True" else "")
        if forma == "circulo":
            svg.add('<circle cx="{:.1f}" cy="{:.1f}" r="5" fill="{}" stroke="#fff" stroke-width="2"><title>{}</title></circle>'.format(x, y, cor, esc(dica)))
        elif forma == "quadrado":
            svg.add('<rect x="{:.1f}" y="{:.1f}" width="9" height="9" rx="2" fill="{}" stroke="#fff" stroke-width="2"><title>{}</title></rect>'.format(x - 4.5, y - 4.5, cor, esc(dica)))
        else:
            svg.add('<path d="M{:.1f},{:.1f} l6,6 l-6,6 l-6,-6 Z" fill="{}" stroke="#fff" stroke-width="1.5"><title>{}</title></path>'.format(x, y - 6, cor, esc(dica)))
        if l["teste_half_open"] == "True":
            svg.add('<circle cx="{:.1f}" cy="{:.1f}" r="10" fill="none" stroke="{}" stroke-width="1.5"/>'.format(x, y, TINTA))
    for k in range(0, int(t_max) + 1, 5):
        svg.texto(px(k), y1 + 18, "{} s".format(k), 11, TINTA_2, "middle")
    svg.texto((x0 + x1) / 2, y1 + 38, "Tempo desde o início das falhas (s) — anel preto = chamada de teste do HALF-OPEN", 11.5, TINTA_2, "middle")
    svg.legenda([(estilos[k][0], estilos[k][1]) for k in ("indisponivel", "circuito_aberto", "respondeu")], y=78)
    return svg.salvar("grafico_4_circuit_breaker.svg")


def grafico_5(linhas):
    xs = [int(l["clientes_simultaneos"]) for l in linhas]
    series = [("Tempo médio", [(x, f(l["tempo_medio_ms"])) for x, l in zip(xs, linhas)]),
              ("Percentil 95", [(x, f(l["tempo_p95_ms"])) for x, l in zip(xs, linhas)])]
    return grafico_linhas("grafico_5_simultaneas.svg", "Experimento 5 — Tempo de resposta com clientes simultâneos",
                          "Cada cliente faz 3 consultas; atraso de 200 ms em cada serviço (piso teórico ≈ 200 ms)",
                          series, "Clientes simultâneos", "Tempo de resposta no cliente (ms)", xs_categoricos=True)


def grafico_6(linhas):
    dados = [(int(l["clientes_simultaneos"]), f(l["vazao_req_s"]), l) for l in linhas]
    svg = Svg("Experimento 5 — Vazão do backend com clientes simultâneos",
              "Consultas completas por segundo (cada consulta = 4 chamadas HTTP aos serviços)", altura=420)
    x0, x1, y0, y1 = 90, 780, 90, 350
    topo = svg.eixo_y(x0, y0, y1, max(d[1] for d in dados) * 1.12, x1, "Consultas por segundo")
    largura = (x1 - x0) / len(dados)
    for i, (n, v, l) in enumerate(dados):
        x = x0 + i * largura + largura * 0.22
        w = largura * 0.56
        h = v / topo * (y1 - y0)
        svg.add('<path d="{}" fill="{}"><title>{} clientes: {} consultas/s · {}/{} atendidas · {} completas</title></path>'.format(
            barra(x, y1 - h, w, h), SERIE[0], n, br(v), l["atendidas"], l["requisicoes"], l["completas_4de4"]))
        svg.texto(x + w / 2, y1 - h - 7, br(v), 11.5, TINTA, "middle", 600)
        svg.texto(x + w / 2, y1 + 18, str(n), 11.5, TINTA_2, "middle")
    svg.texto((x0 + x1) / 2, y1 + 40, "Clientes simultâneos", 11.5, TINTA_2, "middle")
    return svg.salvar("grafico_6_vazao.svg")


def grafico_7(linhas, resumo):
    """Recuperação do Serviço 1: status de cada consulta ao longo do tempo, duas configurações do CB."""
    variantes = [v for v in ("cb_10s", "cb_3s") if any(l["variante"] == v for l in linhas)]
    svg = Svg("Experimento 6 — Recuperação do Serviço 1 sem reiniciar o backend",
              "Cada célula é uma consulta (a cada ≈ 0,5 s). Faixa cinza = porta do serviço fechada (queda real de 8 s)", altura=330)
    x0, x1 = 170, 790
    t_max = max(f(l["t_s"]) for l in linhas) + 0.6
    estilos = {"respondeu": ("Respondeu", STATUS["bom"]), "fora_do_ar": ("Fora do ar (conexão recusada)", STATUS["critico"]),
               "circuito_aberto": ("Bloqueada pelo circuito", STATUS["grave"]), "timeout": ("Timeout", STATUS["atencao"]),
               "indisponivel": ("Indisponível", STATUS["atencao"])}

    def px(t):
        return x0 + t / t_max * (x1 - x0)

    for i, var in enumerate(variantes):
        y = 120 + i * 80
        res = next((r for r in resumo if r["variante"] == var), None)
        rot = "CB aberto por {} s".format(br(f(res["cb_tempo_aberto_s"]), 0)) if res else var
        svg.texto(x0 - 12, y + 16, rot, 12.5, TINTA, "end", 650)
        if res:
            a, b = f(res["queda_inicio_s"]), f(res["queda_fim_programado_s"])
            svg.add('<rect x="{:.1f}" y="{}" width="{:.1f}" height="36" fill="#e9e9e9"><title>Porta fechada de {} s a {} s</title></rect>'.format(
                px(a), y - 6, px(b) - px(a), br(a), br(b)))
            if res["primeira_resposta_apos_queda_s"]:
                xr = px(f(res["primeira_resposta_apos_queda_s"]))
                svg.texto(xr, y + 46, "voltou em t={} s (+{} s)".format(br(f(res["primeira_resposta_apos_queda_s"])),
                                                                         br(f(res["atraso_recuperacao_s"]))), 10.5, TINTA, "middle", 600)
        pts = [l for l in linhas if l["variante"] == var]
        for k, l in enumerate(pts):
            t = f(l["t_s"])
            t_prox = f(pts[k + 1]["t_s"]) if k + 1 < len(pts) else t + 0.5
            nome, cor = estilos.get(l["status_s1"], (l["status_s1"], TINTA_2))
            svg.add('<rect x="{:.1f}" y="{}" width="{:.1f}" height="24" rx="3" fill="{}"><title>t={} s · {} · {} tentativa(s) · circuito {}</title></rect>'.format(
                px(t) + 1, y, max(2.0, px(t_prox) - px(t) - 2), cor, br(t), nome, l["tentativas_s1"], l["circuito"]))
    for k in range(0, int(t_max) + 1, 2):
        svg.texto(px(k), 290, "{} s".format(k), 10.5, TINTA_2, "middle")
    svg.texto((x0 + x1) / 2, 310, "Tempo desde o início do experimento (s)", 11.5, TINTA_2, "middle")
    presentes = []
    for chave in ("respondeu", "fora_do_ar", "circuito_aberto", "timeout"):
        if any(l["status_s1"] == chave for l in linhas):
            presentes.append(estilos[chave])
    svg.legenda(presentes, y=82)
    return svg.salvar("grafico_7_recuperacao.svg")


# ============================================================================
# RELATÓRIO
# ============================================================================
def tabela(cabecalho, linhas):
    out = ["| " + " | ".join(cabecalho) + " |", "|" + "|".join("---" if i == 0 else "---:" for i in range(len(cabecalho))) + "|"]
    out += ["| " + " | ".join(str(c) for c in l) + " |" for l in linhas]
    return "\n".join(out)


def main():
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    meta = {}
    if os.path.exists(os.path.join(RES, "metadados.json")):
        with open(os.path.join(RES, "metadados.json"), encoding="utf-8") as arquivo:
            meta = json.load(arquivo).get("ultima_execucao", {})
    e1, e2, e3 = ler("exp1_funcionamento_normal.csv"), ler("exp2_latencia.csv"), ler("exp3_indisponibilidade.csv")
    e4, e4t, e5 = ler("exp4_circuit_breaker.csv"), ler("exp4_transicoes.csv"), ler("exp5_simultaneas.csv")
    e6, e6r = ler("exp6_recuperacao.csv"), ler("exp6_resumo.csv")
    print("Gerando gráficos...")
    md = ["# Relatório experimental — Trabalho 2 (gerado automaticamente)", "",
          "> Gerado por `experimentos/gerar_graficos.py` a partir dos CSVs em `experimentos/resultados/`. "
          "Todos os números abaixo foram medidos na execução real do sistema; nenhum valor foi digitado à mão. "
          "A análise e a discussão estão em [`docs/relatorio_experimental.md`](../docs/relatorio_experimental.md).", ""]
    if meta:
        md += ["**Execução:** {} · Python {} · {} · {} CPUs · data consultada {} · duração {} s · {} eventos do backend registrados.".format(
            meta.get("executado_em"), meta.get("python"), meta.get("sistema_operacional"), meta.get("processadores"),
            meta.get("data_consultada"), meta.get("duracao_s"), meta.get("eventos_registrados")), "",
            "**Configuração de resiliência:** timeout {timeout_s} s por tentativa · {max_tentativas} tentativas · backoff inicial {backoff_base_s} s · "
            "orçamento {orcamento_s} s por chamada · Circuit Breaker abre com {cb_limite_falhas} falhas seguidas e fica aberto {cb_tempo_aberto_s} s.".format(
                **meta.get("configuracao_padrao", {})), ""]

    if e1:
        g = grafico_1(e1)
        md += ["## Experimento 1 — Funcionamento normal", "", "![]({})".format("graficos/" + g), ""]
        linhas = []
        for modo in ("concorrente", "sequencial"):
            a = [l for l in e1 if l["modo"] == modo]
            linhas.append([modo, len(a), br(media([f(l["tempo_total_ms"]) for l in a])), br(min(f(l["tempo_total_ms"]) for l in a)),
                           br(max(f(l["tempo_total_ms"]) for l in a))] +
                          [br(media([f(l["tempo_s{}_ms".format(s)]) for l in a])) for s in NOMES] +
                          [br(media([f(l["viagens"]) for l in a]), 0), "{}/{}".format(sum(1 for l in a if l["responderam"] == "4"), len(a))])
        md += [tabela(["Modo", "Consultas", "Total médio (ms)", "Mín.", "Máx."] + ["{} (ms)".format(NOMES[s]) for s in NOMES] +
                      ["Viagens", "4/4 responderam"], linhas), ""]
    if e2:
        g = grafico_2(e2)
        md += ["## Experimento 2 — Latência da rede", "", "![](graficos/{})".format(g), ""]
        linhas = []
        chaves = sorted({(l["cenario"], l["modo"], int(l["atraso_ms"])) for l in e2}, key=lambda k: (k[0] != "um_servico_lento", k[1], k[2]))
        for cen, modo, atraso in chaves:
            a = [l for l in e2 if l["cenario"] == cen and l["modo"] == modo and int(l["atraso_ms"]) == atraso]
            st3 = {}
            for l in a:
                st3[l["status_s3"]] = st3.get(l["status_s3"], 0) + 1
            linhas.append(["1 serviço (S3)" if cen == "um_servico_lento" else "4 serviços", modo, atraso,
                           br(media([f(l["tempo_total_ms"]) for l in a])), br(media([f(l["tempo_s3_ms"]) for l in a])),
                           br(media([f(l["responderam"]) for l in a]), 1), br(media([f(l["viagens"]) for l in a]), 1),
                           ", ".join("{} ×{}".format(k, v) for k, v in st3.items())])
        md += [tabela(["Atraso em", "Modo", "Atraso (ms)", "Total médio (ms)", "S3 médio (ms)", "Responderam", "Viagens", "Situação do S3"], linhas), ""]
    if e3:
        g = grafico_3(e3)
        md += ["## Experimento 3 — Serviço indisponível", "", "![](graficos/{})".format(g), ""]
        linhas = []
        for cen in sorted({l["cenario"] for l in e3}):
            a = [l for l in e3 if l["cenario"] == cen]
            s2 = {}
            for l in a:
                s2[l["status_s2"]] = s2.get(l["status_s2"], 0) + 1
            registradas = sum(1 for l in a if "2" in l["falhas_registradas_no_log"].split(","))
            falhas_s2 = sum(1 for l in a if l["status_s2"] != "respondeu")
            linhas.append([cen, len(a), "{}/{}".format(sum(1 for l in a if l["status"] == "parcial"), len(a)),
                           br(media([f(l["responderam"]) for l in a]), 1), br(media([f(l["viagens"]) for l in a]), 1),
                           br(media([f(l["tempo_total_ms"]) for l in a])), ", ".join("{} ×{}".format(k, v) for k, v in s2.items()),
                           "{}/{}".format(registradas, falhas_s2) if falhas_s2 else "—"])
        md += [tabela(["Cenário", "Consultas", "Parciais", "Responderam (média)", "Viagens", "Total médio (ms)", "Situação do S2",
                       "Falhas do S2 no log"], linhas), ""]
    if e4 and e4t is not None:
        restaurado = None
        for l in e4:
            if l["servico_4"] == "restaurado":
                restaurado = f(l["t_s"])
                break
        g = grafico_4(e4, e4t, restaurado)
        md += ["## Experimento 4 — Falhas recorrentes e Circuit Breaker", "", "![](graficos/{})".format(g), "",
               "**Transições registradas pelo backend (Serviço 4):**", "",
               tabela(["t (s)", "De", "Para", "Motivo"], [[br(f(t["t_s"]), 2), t["de"], t["para"], t["motivo"]] for t in e4t]), "",
               "**Consultas durante o experimento:**", "",
               tabela(["t (s)", "Serviço 4", "Circuito antes", "Circuito depois", "Situação S4", "Tentativas", "Tempo S4 (ms)",
                       "Teste HALF-OPEN", "Consulta", "Total (ms)"],
                      [[br(f(l["t_s"]), 1), l["servico_4"], l["circuito_antes"], l["circuito_depois"], l["status_s4"], l["tentativas_s4"],
                        br(f(l["tempo_s4_ms"])), "sim" if l["teste_half_open"] == "True" else "", l["status_consulta"],
                        br(f(l["tempo_total_ms"]))] for l in e4]), ""]
    if e5:
        g5, g6 = grafico_5(e5), grafico_6(e5)
        md += ["## Experimento 5 — Múltiplas requisições simultâneas", "", "![](graficos/{})".format(g5), "",
               "![](graficos/{})".format(g6), "",
               tabela(["Clientes", "Requisições", "Atendidas", "Completas (4/4)", "Falhas", "Duração (s)", "Vazão (consultas/s)",
                       "Médio (ms)", "Mediana (ms)", "p95 (ms)", "Máx. (ms)"],
                      [[l["clientes_simultaneos"], l["requisicoes"], l["atendidas"], l["completas_4de4"], l["falhas"],
                        br(f(l["duracao_total_s"]), 2), br(f(l["vazao_req_s"])), br(f(l["tempo_medio_ms"])),
                        br(f(l["tempo_mediana_ms"])), br(f(l["tempo_p95_ms"])), br(f(l["tempo_max_ms"]))] for l in e5]), ""]
    if e6 and e6r:
        g = grafico_7(e6, e6r)
        md += ["## Experimento 6 — Recuperação do serviço", "", "![](graficos/{})".format(g), "",
               tabela(["Variante", "CB aberto (s)", "Queda início (s)", "Porta reabre (s)", "1ª resposta após a queda (s)",
                       "Atraso de recuperação (s)", "Backend reiniciado?"],
                      [[r["variante"], br(f(r["cb_tempo_aberto_s"]), 0), br(f(r["queda_inicio_s"]), 2), br(f(r["queda_fim_programado_s"]), 2),
                        br(f(r["primeira_resposta_apos_queda_s"]), 2), br(f(r["atraso_recuperacao_s"]), 2), r["backend_reiniciado"]]
                       for r in e6r]), ""]
        for var in sorted({l["variante"] for l in e6}):
            a = [l for l in e6 if l["variante"] == var]
            md += ["**Linha do tempo ({}):**".format(var), "",
                   tabela(["t (s)", "Fase", "Monitor", "Circuito", "Situação S1", "Tentativas", "Tempo S1 (ms)", "Consulta"],
                          [[br(f(l["t_s"]), 1), l["fase"], l["processo_monitor"], l["circuito"], l["status_s1"], l["tentativas_s1"],
                            br(f(l["tempo_s1_ms"])), l["status_consulta"]] for l in a]), ""]
    with open(os.path.join(PASTA, "RELATORIO.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write("\n".join(md))
    print("Relatório: experimentos/RELATORIO.md")


if __name__ == "__main__":
    main()
