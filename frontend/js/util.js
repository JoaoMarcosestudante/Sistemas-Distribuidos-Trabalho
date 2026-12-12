/* Utilitários de formatação e interface */
"use strict";

const U = (() => {
  const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
  const numero = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });

  const EMPRESAS = {
    1: { cor: "#0e7a62", sigla: "VM" },
    2: { cor: "#1f5fae", sigla: "TB" },
    3: { cor: "#c2410c", sigla: "EP" },
    4: { cor: "#7c3aed", sigla: "RS" },
  };

  // Situação de cada empresa numa consulta (campo "status" de servicos[] no backend)
  const STATUS_CONSULTA = {
    respondeu:       { texto: "Respondeu",          classe: "ok",    icone: "i-check" },
    timeout:         { texto: "Tempo esgotado",     classe: "aviso", icone: "i-clock" },
    indisponivel:    { texto: "Indisponível",       classe: "aviso", icone: "i-alert" },
    fora_do_ar:      { texto: "Fora do ar",         classe: "erro",  icone: "i-x" },
    erro:            { texto: "Erro no serviço",    classe: "erro",  icone: "i-alert" },
    circuito_aberto: { texto: "Bloqueada (circuito aberto)", classe: "erro", icone: "i-alert" },
  };

  // Disponibilidade observada pelo backend (painel técnico)
  const DISPONIBILIDADE = {
    disponivel:      { texto: "Disponível",       classe: "ok" },
    lento:           { texto: "Com latência",     classe: "aviso" },
    instavel:        { texto: "Instável",         classe: "aviso" },
    indisponivel:    { texto: "Indisponível",     classe: "erro" },
    fora_do_ar:      { texto: "Fora do ar",       classe: "erro" },
    circuito_aberto: { texto: "Circuito aberto",  classe: "erro" },
    recuperando:     { texto: "Em recuperação",   classe: "aviso" },
  };

  function esc(texto) {
    return String(texto ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  const preco = (v) => moeda.format(v);
  const num = (v) => (v === null || v === undefined ? "—" : numero.format(v));
  const ms = (v) => (v === null || v === undefined ? "—" : v >= 1000 ? numero.format(v / 1000) + " s" : Math.round(v) + " ms");
  function duracao(min) {
    const h = Math.floor(min / 60), m = min % 60;
    return h + "h" + String(m).padStart(2, "0");
  }
  function dataBR(iso) {
    if (!iso) return "";
    const [a, m, d] = iso.split("-").map(Number);
    return new Date(a, m - 1, d).toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "short" });
  }
  function dataLonga(iso) {
    const [a, m, d] = iso.split("-").map(Number);
    return new Date(a, m - 1, d).toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  }
  function hojeISO(deslocamentoDias = 0) {
    const d = new Date();
    d.setDate(d.getDate() + deslocamentoDias);
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }
  const icone = (id) => `<svg aria-hidden="true"><use href="#${id}"/></svg>`;
  function selo(texto, classe, iconeId) {
    return `<span class="selo ${classe}">${iconeId ? icone(iconeId) : ""}${esc(texto)}</span>`;
  }
  function toast(mensagem, tipo = "info", duracaoMs = 4500) {
    const el = document.createElement("div");
    el.className = "toast " + tipo;
    el.textContent = mensagem;
    document.getElementById("toasts").appendChild(el);
    setTimeout(() => el.remove(), duracaoMs);
  }

  return { EMPRESAS, STATUS_CONSULTA, DISPONIBILIDADE, esc, preco, num, ms, duracao, dataBR, dataLonga, hojeISO, icone, selo, toast };
})();
