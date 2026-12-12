/* Inicialização: navegação por abas, status do sistema no topo e aba de experimentos */
"use strict";

(() => {
  const $ = (id) => document.getElementById(id);
  const ABAS = ["buscar", "reservas", "painel", "experimentos"];

  function mostrarAba() {
    const nome = (location.hash || "#buscar").slice(1);
    const aba = ABAS.includes(nome) ? nome : "buscar";
    document.querySelectorAll(".aba-conteudo").forEach((s) => s.classList.toggle("ativa", s.id === "aba-" + aba));
    document.querySelectorAll(".aba").forEach((a) => a.classList.toggle("ativa", a.dataset.aba === aba));
    aba === "painel" ? Painel.ativar() : Painel.desativar();
    if (aba === "reservas") Reservas.renderizarLista();
    if (aba === "experimentos") carregarExperimentos();
    window.scrollTo({ top: 0 });
  }

  async function statusTopo() {
    const el = $("status-sistema");
    try {
      const m = await API.monitoramento();
      const ok = m.servicos_saudaveis;
      el.className = "status-sistema " + m.status_geral;
      el.querySelector(".rotulo").textContent = ok === 4 ? "4/4 empresas no ar" : `${ok}/4 empresas saudáveis`;
      el.title = m.servicos.map((s) => `${s.nome}: ${(U.DISPONIBILIDADE[s.disponibilidade] || {}).texto} · circuito ${s.circuito.estado}`).join("\n");
    } catch (_) {
      el.className = "status-sistema offline";
      el.querySelector(".rotulo").textContent = "backend fora do ar";
      el.title = "O frontend não conseguiu falar com o backend em " + API.base;
    }
  }

  const LEGENDAS = {
    "grafico_1": "Experimento 1 — funcionamento normal: tempo de resposta de cada serviço",
    "grafico_2": "Experimento 2 — efeito da latência no tempo total da consulta",
    "grafico_3": "Experimento 3 — serviço indisponível e resultado parcial",
    "grafico_4": "Experimento 4 — linha do tempo do Circuit Breaker",
    "grafico_5": "Experimento 5 — tempo de resposta com requisições simultâneas",
    "grafico_6": "Experimento 5 — vazão do backend",
    "grafico_7": "Experimento 6 — recuperação do serviço",
  };
  async function carregarExperimentos() {
    const alvo = $("galeria-graficos");
    try {
      const r = await fetch("/api/experimentos/indice", { cache: "no-store" }).then((x) => x.json());
      $("link-relatorio").hidden = !r.relatorio;
      if (!r.graficos.length) {
        alvo.innerHTML = `<div class="vazio" style="grid-column:1/-1">${U.icone("i-chart")}<div><b>Ainda não há gráficos.</b></div><div>Execute os experimentos para gerá-los.</div></div>`;
        return;
      }
      alvo.innerHTML = r.graficos.map((g) => {
        const chave = Object.keys(LEGENDAS).find((k) => g.startsWith(k));
        return `<figure><img src="/experimentos/graficos/${encodeURIComponent(g)}?v=${Date.now()}" alt="${U.esc(LEGENDAS[chave] || g)}" loading="lazy">
          <figcaption>${U.esc(LEGENDAS[chave] || g)}</figcaption></figure>`;
      }).join("");
    } catch (_) {
      alvo.innerHTML = `<div class="vazio" style="grid-column:1/-1">Não foi possível listar os gráficos.</div>`;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    Busca.iniciar();
    Reservas.iniciar();
    Painel.iniciar();
    window.addEventListener("hashchange", mostrarAba);
    $("status-sistema").addEventListener("click", () => { location.hash = "#painel"; });
    mostrarAba();
    statusTopo();
    setInterval(statusTopo, 4000);
  });
})();
