/* Painel técnico: monitoramento real dos serviços, Circuit Breakers, eventos e
   controles de simulação de falhas (que alteram de verdade os processos). */
"use strict";

const Painel = (() => {
  const $ = (id) => document.getElementById(id);
  let ativo = false;
  let ultimoEvento = 0;
  let timerMonitor = null;
  let timerEventos = null;
  let cartoesCriados = false;
  let configCarregada = false;
  const MAX_EVENTOS_TELA = 400;

  const MODOS = [
    { id: "normal", texto: "Normal" },
    { id: "latencia", texto: "Latência" },
    { id: "instavel", texto: "Instável" },
    { id: "indisponivel", texto: "Indisponível (503)" },
    { id: "sem_resposta", texto: "Sem resposta" },
  ];

  // ------------------------------------------------------------ ciclo
  function ativar() {
    ativo = true;
    if (!configCarregada) carregarConfiguracao();
    atualizar();
    buscarEventos();
    timerMonitor = setInterval(atualizar, 1000);
    timerEventos = setInterval(buscarEventos, 1000);
  }
  function desativar() {
    ativo = false;
    clearInterval(timerMonitor);
    clearInterval(timerEventos);
  }

  async function atualizar() {
    try {
      const m = await API.monitoramento();
      renderizarGeral(m);
      if (!cartoesCriados) criarCartoes(m.servicos);
      m.servicos.forEach(atualizarCartao);
      if (!configCarregada) preencherConfiguracao(m.configuracao);
    } catch (e) {
      $("painel-geral").innerHTML = `<div class="alerta alerta-erro" style="grid-column:1/-1">${U.icone("i-alert")}<div><strong>Backend inacessível</strong>${U.esc(e.message)}</div></div>`;
    }
  }

  function renderizarGeral(m) {
    const g = m.geral;
    const rotulos = { operacional: "Operacional", degradado: "Degradado", critico: "Crítico" };
    $("painel-geral").innerHTML = `
      <div class="metrica estado-geral ${m.status_geral}"><b>${rotulos[m.status_geral]}</b><span>situação da aplicação</span></div>
      <div class="metrica"><b>${m.servicos_saudaveis}/4</b><span>serviços saudáveis</span></div>
      <div class="metrica"><b>${g.consultas}</b><span>consultas</span></div>
      <div class="metrica"><b>${g.consultas_completas}</b><span>completas</span></div>
      <div class="metrica"><b>${g.consultas_parciais}</b><span>parciais</span></div>
      <div class="metrica"><b>${g.reservas}</b><span>reservas · ${g.cancelamentos} canc.</span></div>`;
  }

  // ------------------------------------------------------------ cartões
  function criarCartoes(servicos) {
    $("painel-servicos").innerHTML = servicos.map((s) => `
      <article class="servico" id="srv-${s.id}">
        <div class="servico-topo">
          <div>
            <h3><span class="bolinha" style="display:inline-block;width:10px;height:10px;border-radius:3px;background:${U.EMPRESAS[s.id].cor}"></span>
              Serviço ${s.id} · ${U.esc(s.nome)}</h3>
            <div class="url">${U.esc(s.url)} · processo independente</div>
          </div>
          <div class="servico-selos"><span data-campo="disp"></span><span data-campo="processo"></span></div>
        </div>
        <div class="circuito">
          <div class="circuito-estados">
            <div class="estado-cb closed" data-cb="CLOSED">CLOSED<small>chamadas liberadas</small></div><span class="seta-cb">→</span>
            <div class="estado-cb open" data-cb="OPEN">OPEN<small>chamadas bloqueadas</small></div><span class="seta-cb">→</span>
            <div class="estado-cb half" data-cb="HALF_OPEN">HALF-OPEN<small>1 chamada de teste</small></div>
          </div>
          <div class="circuito-info"><span data-campo="falhas"></span><span data-campo="cbinfo"></span></div>
        </div>
        <div class="servico-metricas">
          <div><b data-m="chamadas">0</b><span>chamadas</span></div>
          <div><b data-m="taxa">—</b><span>sucesso</span></div>
          <div><b data-m="medio">—</b><span>tempo médio</span></div>
          <div><b data-m="ultimo">—</b><span>última</span></div>
          <div><b data-m="falhas">0</b><span>falhas</span></div>
          <div><b data-m="timeouts">0</b><span>timeouts</span></div>
          <div><b data-m="retries">0</b><span>retries</span></div>
          <div><b data-m="bloqueadas">0</b><span>bloqueadas</span></div>
        </div>
        <div class="sparkline" data-campo="spark"></div>
        <div class="sparkline-legenda"><span>últimas chamadas (tempo de resposta)</span><span data-campo="pico"></span></div>
        <div class="simulacao">
          <h4>Simulação de falhas no processo <span data-campo="simatual"></span></h4>
          <div class="modos">${MODOS.map((m) => `<button type="button" class="m-${m.id}" data-modo="${m.id}">${m.texto}</button>`).join("")}</div>
          <div class="parametros">
            <span class="grupo">Atraso <input type="number" min="0" max="60000" step="100" value="1500" data-p="latencia"> ms</span>
            <span class="grupo">Falha <input type="number" min="0" max="100" step="5" value="50" data-p="taxa"> %</span>
            <button type="button" class="botao-secundario" data-acao="aplicar">Aplicar valores</button>
          </div>
          <div class="parametros">
            <span class="grupo"><button type="button" class="botao-perigo" data-acao="queda">Derrubar processo</button> por <input type="number" min="1" max="600" value="20" data-p="queda"> s</span>
            <span class="grupo"><button type="button" class="botao-secundario" data-acao="falhas">Falhar próximas</button><input type="number" min="1" max="100" value="2" data-p="nfalhas"> req.</span>
            <button type="button" class="botao-secundario" data-acao="resetcb">Fechar circuito</button>
          </div>
        </div>
      </article>`).join("");

    servicos.forEach((s) => {
      const el = $("srv-" + s.id);
      const valor = (p) => Number(el.querySelector(`[data-p="${p}"]`).value);
      el.querySelectorAll("[data-modo]").forEach((b) => b.addEventListener("click", () =>
        simular(s, { modo: b.dataset.modo, latencia_ms: valor("latencia"), taxa_falha: valor("taxa") / 100 })));
      el.querySelector('[data-acao="aplicar"]').addEventListener("click", () => {
        const atual = el.dataset.modoAtual || "latencia";
        simular(s, { modo: atual === "normal" ? "latencia" : atual, latencia_ms: valor("latencia"), taxa_falha: valor("taxa") / 100 });
      });
      el.querySelector('[data-acao="queda"]').addEventListener("click", () => executarAdmin(
        () => API.derrubar(s.id, valor("queda")), `${s.nome}: porta fechada por ${valor("queda")} s (queda real do processo).`));
      el.querySelector('[data-acao="falhas"]').addEventListener("click", () => {
        const atual = JSON.parse(el.dataset.simulacao || "{}");
        simular(s, Object.assign({ modo: "normal", latencia_ms: 0, taxa_falha: 0 }, atual, { falhas_programadas: valor("nfalhas") }));
      });
      el.querySelector('[data-acao="resetcb"]').addEventListener("click", () => executarAdmin(
        () => API.resetarCircuito(s.id), `${s.nome}: circuito fechado manualmente.`));
    });
    cartoesCriados = true;
  }

  function atualizarCartao(s) {
    const el = $("srv-" + s.id);
    if (!el) return;
    const disp = U.DISPONIBILIDADE[s.disponibilidade] || { texto: s.disponibilidade, classe: "neutro" };
    el.className = "servico d-" + s.disponibilidade;
    el.querySelector('[data-campo="disp"]').innerHTML = U.selo(disp.texto, disp.classe);
    const proc = s.processo.processo;
    el.querySelector('[data-campo="processo"]').innerHTML = U.selo(
      proc === "online" ? "processo no ar" : proc === "offline" ? "processo fora do ar" : proc, proc === "online" ? "marca" : "erro");

    // Circuit Breaker
    const cb = s.circuito;
    el.querySelectorAll("[data-cb]").forEach((x) => x.classList.toggle("atual", x.dataset.cb === cb.estado));
    const barras = Array.from({ length: cb.limite_falhas }, (_, i) => `<i class="${i < Math.min(cb.falhas_consecutivas, cb.limite_falhas) ? "cheia" : ""}"></i>`).join("");
    el.querySelector('[data-campo="falhas"]').innerHTML = `Falhas seguidas: <b>${cb.falhas_consecutivas}</b>/${cb.limite_falhas}<span class="barra-falhas">${barras}</span>`;
    let info = `aberturas: ${cb.aberturas} · bloqueadas: ${cb.chamadas_bloqueadas}`;
    if (cb.estado === "OPEN") info = `<b class="t-open">nova verificação em ${U.num(cb.reabre_em_s)} s</b> · ` + info;
    if (cb.estado === "HALF_OPEN") info = `<b class="t-half">aguardando chamada de teste</b> · ` + info;
    el.querySelector('[data-campo="cbinfo"]').innerHTML = info;

    // Métricas
    const m = s.metricas;
    const set = (k, v) => { el.querySelector(`[data-m="${k}"]`).textContent = v; };
    set("chamadas", m.chamadas);
    set("taxa", m.taxa_sucesso === null ? "—" : Math.round(m.taxa_sucesso * 100) + "%");
    set("medio", U.ms(m.tempo_medio_ms));
    set("ultimo", U.ms(m.ultimo_tempo_ms));
    set("falhas", m.falhas);
    set("timeouts", m.timeouts);
    set("retries", m.retries);
    set("bloqueadas", m.bloqueadas);
    el.querySelector('[data-campo="spark"]').innerHTML = sparkline(m.historico_tempos_ms);
    el.querySelector('[data-campo="pico"]').textContent = m.historico_tempos_ms.length ? "máx. " + U.ms(Math.max(...m.historico_tempos_ms)) : "";

    // Simulação atual (lida do próprio processo pelo monitor do backend)
    const sim = s.processo.simulacao;
    const alvoSim = el.querySelector('[data-campo="simatual"]');
    if (proc === "offline") {
      alvoSim.innerHTML = `<span class="queda-ativa">processo inacessível (porta fechada)</span>`;
    } else if (sim) {
      el.dataset.modoAtual = sim.modo;
      el.dataset.simulacao = JSON.stringify(sim);
      let txt = "atual: " + sim.modo;
      if (sim.modo === "latencia") txt += ` (${sim.latencia_ms} ms)`;
      if (sim.modo === "instavel") txt += ` (${Math.round(sim.taxa_falha * 100)}% de falhas${sim.latencia_ms ? ", " + sim.latencia_ms + " ms" : ""})`;
      if (sim.falhas_programadas) txt += ` · ${sim.falhas_programadas} falha(s) programada(s)`;
      alvoSim.textContent = txt;
    }
    el.querySelectorAll("[data-modo]").forEach((b) => b.classList.toggle("ativo", !!sim && proc !== "offline" && b.dataset.modo === sim.modo));
  }

  function sparkline(valores) {
    if (!valores.length) return `<svg viewBox="0 0 300 46"><text x="150" y="27" text-anchor="middle" font-size="11" fill="#7b8a85">sem chamadas ainda</text></svg>`;
    const max = Math.max(...valores, 50);
    const passo = 300 / Math.max(valores.length, 30);
    const barras = valores.map((v, i) => {
      const h = Math.max(2, (v / max) * 40);
      const cor = v >= 1800 ? "#b8322a" : v >= 800 ? "#d58a00" : "#0e7a62";
      return `<rect x="${(i * passo).toFixed(1)}" y="${(44 - h).toFixed(1)}" width="${Math.max(2, passo - 2).toFixed(1)}" height="${h.toFixed(1)}" rx="1.5" fill="${cor}"><title>${Math.round(v)} ms</title></rect>`;
    }).join("");
    return `<svg viewBox="0 0 300 46" preserveAspectRatio="none">${barras}</svg>`;
  }

  // ------------------------------------------------------------ ações administrativas
  async function executarAdmin(acao, sucesso) {
    try {
      await acao();
      U.toast(sucesso, "ok");
      atualizar();
    } catch (e) {
      if (e.status === 401) {
        // Painel protegido por token (BACKEND_ADMIN_TOKEN definido no backend)
        U.toast("O backend exige o token administrativo. Informe-o no campo que apareceu acima dos serviços.", "aviso", 7000);
        pedirToken();
      } else {
        U.toast(e.message, "erro", 6000);
      }
    }
  }
  function simular(servico, cfg) {
    const descricao = { normal: "funcionamento normal", latencia: `latência de ${cfg.latencia_ms} ms`, instavel: `instável (${Math.round(cfg.taxa_falha * 100)}% de falhas)`, indisponivel: "indisponível (HTTP 503)", sem_resposta: "sem resposta (travado)" }[cfg.modo];
    const extra = cfg.falhas_programadas ? ` + ${cfg.falhas_programadas} falha(s) programada(s)` : "";
    return executarAdmin(() => API.simular(servico.id, cfg), `${servico.nome}: ${descricao}${extra}.`);
  }

  function pedirToken() {
    if ($("caixa-token")) return;
    const caixa = document.createElement("form");
    caixa.id = "caixa-token";
    caixa.className = "alerta alerta-aviso";
    caixa.innerHTML = `${U.icone("i-alert")}<div style="flex:1"><strong>Token administrativo</strong>
      <input type="password" id="token-admin" style="height:34px;border:1px solid #d8c08a;border-radius:8px;padding:0 8px;margin-right:6px">
      <button class="botao-secundario pequeno">Salvar</button></div>`;
    caixa.addEventListener("submit", (e) => {
      e.preventDefault();
      sessionStorage.setItem("rotaCerta.tokenAdmin", $("token-admin").value);
      caixa.remove();
      U.toast("Token salvo para esta sessão.", "ok");
    });
    $("painel-servicos").before(caixa);
  }

  // ------------------------------------------------------------ eventos
  async function buscarEventos() {
    if ($("pausar-eventos").checked) return;
    try {
      const r = await API.eventos(ultimoEvento);
      if (!r.eventos.length) return;
      ultimoEvento = r.ultimo_evento_id;
      const lista = $("lista-eventos");
      const filtroServico = $("filtro-evento-servico").value;
      const filtroTipo = $("filtro-evento-tipo").value;
      const frag = document.createDocumentFragment();
      r.eventos.forEach((ev) => {
        const linha = document.createElement("div");
        linha.className = `evento ${ev.nivel} tipo-${ev.tipo} novo`;
        linha.dataset.servico = ev.servico_id ?? "";
        linha.dataset.tipo = ev.tipo;
        linha.innerHTML = `<span class="hora">${ev.momento.slice(11, 23)}</span><span class="tipo">${U.esc(ev.tipo)}</span>` +
          `<span class="srv">${U.esc(ev.servico || "backend")}</span><span class="msg">${U.esc(ev.mensagem)}</span>`;
        linha.hidden = (filtroServico && String(ev.servico_id) !== filtroServico) || (filtroTipo && ev.tipo !== filtroTipo);
        frag.prepend(linha);
      });
      lista.prepend(frag);
      while (lista.children.length > MAX_EVENTOS_TELA) lista.lastChild.remove();
    } catch (_) { /* o alerta de backend inacessível já aparece no topo */ }
  }
  function aplicarFiltrosEventos() {
    const fs = $("filtro-evento-servico").value, ft = $("filtro-evento-tipo").value;
    $("lista-eventos").querySelectorAll(".evento").forEach((l) => {
      l.hidden = (fs && l.dataset.servico !== fs) || (ft && l.dataset.tipo !== ft);
    });
  }

  // ------------------------------------------------------------ configuração
  async function carregarConfiguracao() {
    try { preencherConfiguracao(await API.configuracao()); } catch (_) { /* tenta de novo no próximo ciclo */ }
  }
  function preencherConfiguracao(cfg) {
    const form = $("form-config");
    Object.entries(cfg).forEach(([k, v]) => { if (form.elements[k]) form.elements[k].value = v; });
    configCarregada = true;
  }

  // ------------------------------------------------------------ ações do topo
  async function consultaTeste(quantidade) {
    const caixa = $("resultado-teste");
    const resumo = [];
    for (let i = 0; i < quantidade; i++) {
      try {
        const r = await API.pesquisar({ origem: "Marabá", destino: "Belém", data: U.hojeISO(7), modo: "concorrente" });
        const falhas = r.servicos.filter((s) => s.status !== "respondeu").map((s) => `${s.empresa}: ${U.STATUS_CONSULTA[s.status].texto}`);
        resumo.push(`#${i + 1} ${r.status.toUpperCase()} · ${r.resumo.responderam}/4 empresas · ${r.total_viagens} viagens · ${U.ms(r.tempo_total_ms)}${falhas.length ? " — " + falhas.join("; ") : ""}`);
      } catch (e) {
        resumo.push(`#${i + 1} ERRO: ${e.message}`);
      }
      caixa.className = "alerta " + (resumo.some((t) => /PARCIAL|FALHA|ERRO/.test(t)) ? "alerta-aviso" : "alerta-ok");
      caixa.innerHTML = `${U.icone("i-search")}<div><strong>Consulta de teste (Marabá → Belém)</strong>${resumo.map(U.esc).join("<br>")}</div>`;
      caixa.hidden = false;
      atualizar();
      if (i < quantidade - 1) await new Promise((ok) => setTimeout(ok, 400));
    }
  }

  async function restaurarTudo() {
    try {
      await Promise.all([1, 2, 3, 4].map((id) => API.simular(id, { modo: "normal", latencia_ms: 0, taxa_falha: 0, falhas_programadas: 0 }).catch(() => null)));
      await API.resetarTudo();
      U.toast("Serviços em modo normal, circuitos fechados e métricas zeradas.", "ok");
      $("resultado-teste").hidden = true;
      atualizar();
    } catch (e) {
      if (e.status === 401) pedirToken();
      U.toast(e.message, "erro");
    }
  }

  function iniciar() {
    $("consulta-teste").addEventListener("click", () => consultaTeste(1));
    $("rajada-teste").addEventListener("click", () => consultaTeste(5));
    $("restaurar-tudo").addEventListener("click", restaurarTudo);
    $("filtro-evento-servico").innerHTML = '<option value="">Todos os serviços</option>' +
      ["Viação Marabá", "TransBrasil", "Expresso Pará", "Rodoviária Sul"].map((n, i) => `<option value="${i + 1}">${n}</option>`).join("");
    $("filtro-evento-servico").addEventListener("change", aplicarFiltrosEventos);
    $("filtro-evento-tipo").addEventListener("change", aplicarFiltrosEventos);
    $("form-config").addEventListener("submit", async (e) => {
      e.preventDefault();
      const dados = {};
      Array.from(e.target.elements).forEach((c) => { if (c.name) dados[c.name] = Number(c.value); });
      await executarAdmin(() => API.alterarConfiguracao(dados), "Parâmetros de tolerância a falhas atualizados no backend.");
    });
  }

  return { iniciar, ativar, desativar };
})();
