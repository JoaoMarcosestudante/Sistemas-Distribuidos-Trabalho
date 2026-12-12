/* Comunicação Frontend -> Backend (HTTP/JSON). Nenhum dado é inventado aqui:
   tudo o que a interface mostra vem das respostas do backend. */
"use strict";

class ErroApi extends Error {
  constructor(mensagem, status, dados) {
    super(mensagem);
    this.status = status;
    this.dados = dados;
  }
}

const API = (() => {
  const base = ((window.CONFIG && window.CONFIG.BACKEND_URL) || "http://127.0.0.1:8000").replace(/\/$/, "");

  async function requisitar(metodo, caminho, corpo, opcoes = {}) {
    const limite = opcoes.timeoutMs || 20000;
    const controle = new AbortController();
    const relogio = setTimeout(() => controle.abort(), limite);
    const cabecalhos = {};
    if (corpo !== undefined) cabecalhos["Content-Type"] = "application/json";
    const token = sessionStorage.getItem("rotaCerta.tokenAdmin");
    if (token && caminho.startsWith("/api/admin")) cabecalhos["X-Admin-Token"] = token;

    let resposta;
    try {
      resposta = await fetch(base + caminho, {
        method: metodo,
        headers: cabecalhos,
        body: corpo !== undefined ? JSON.stringify(corpo) : undefined,
        signal: controle.signal,
      });
    } catch (e) {
      const msg = e.name === "AbortError"
        ? "O backend não respondeu em " + Math.round(limite / 1000) + " s."
        : "Não foi possível conectar ao backend em " + base + ". Verifique se ele está em execução.";
      throw new ErroApi(msg, 0, null);
    } finally {
      clearTimeout(relogio);
    }
    let dados = null;
    try { dados = await resposta.json(); } catch (_) { /* corpo vazio ou não JSON */ }
    if (!resposta.ok) {
      throw new ErroApi((dados && dados.mensagem) || "Erro HTTP " + resposta.status, resposta.status, dados);
    }
    return dados;
  }

  return {
    base,
    pesquisar: (p) => requisitar("GET", "/api/viagens?" + new URLSearchParams(p).toString()),
    reservar: (pedido) => requisitar("POST", "/api/reservas", pedido),
    obterReserva: (empresa, loc) => requisitar("GET", `/api/reservas/${empresa}/${encodeURIComponent(loc)}`),
    cancelarReserva: (empresa, loc) => requisitar("DELETE", `/api/reservas/${empresa}/${encodeURIComponent(loc)}`),
    monitoramento: () => requisitar("GET", "/api/monitoramento", undefined, { timeoutMs: 5000 }),
    eventos: (aposId, limite = 300) => requisitar("GET", `/api/monitoramento/eventos?apos_id=${aposId}&limite=${limite}`, undefined, { timeoutMs: 5000 }),
    simular: (id, cfg) => requisitar("PUT", `/api/admin/servicos/${id}/simulacao`, cfg),
    derrubar: (id, duracao) => requisitar("POST", `/api/admin/servicos/${id}/queda`, { duracao_s: duracao }),
    resetarCircuito: (id) => requisitar("POST", `/api/admin/servicos/${id}/circuito/resetar`, {}),
    resetarTudo: () => requisitar("POST", "/api/admin/resetar", {}),
    configuracao: () => requisitar("GET", "/api/admin/configuracao"),
    alterarConfiguracao: (cfg) => requisitar("PUT", "/api/admin/configuracao", cfg),
  };
})();
