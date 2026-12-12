/* Aba "Buscar passagens": formulário, carregamento, resultados completos/parciais */
"use strict";

const Busca = (() => {
  let ultimo = null;               // última resposta do backend
  let ordem = "preco";
  const empresasOcultas = new Set();
  const $ = (id) => document.getElementById(id);

  function iniciar() {
    const data = $("data");
    data.min = U.hojeISO(0);
    data.value = U.hojeISO(7);

    $("inverter").addEventListener("click", () => {
      const o = $("origem").value;
      $("origem").value = $("destino").value;
      $("destino").value = o;
    });
    $("form-busca").addEventListener("submit", (e) => { e.preventDefault(); pesquisar(); });
    document.querySelectorAll(".ordenacao button").forEach((b) =>
      b.addEventListener("click", () => {
        ordem = b.dataset.ordem;
        document.querySelectorAll(".ordenacao button").forEach((x) => x.classList.toggle("ativo", x === b));
        renderizarViagens();
      }));
  }

  function validar() {
    const campos = ["origem", "destino", "data"].map($);
    campos.forEach((c) => c.classList.remove("invalido"));
    const [o, d, dt] = campos;
    if (!o.value.trim()) { o.classList.add("invalido"); o.focus(); return "Informe a cidade de origem."; }
    if (!d.value.trim()) { d.classList.add("invalido"); d.focus(); return "Informe a cidade de destino."; }
    if (o.value.trim().toLowerCase() === d.value.trim().toLowerCase()) { d.classList.add("invalido"); d.focus(); return "Origem e destino devem ser diferentes."; }
    if (!dt.value) { dt.classList.add("invalido"); dt.focus(); return "Escolha a data da viagem."; }
    return null;
  }

  async function pesquisar() {
    const problema = validar();
    if (problema) { U.toast(problema, "aviso"); return; }
    const params = {
      origem: $("origem").value.trim(),
      destino: $("destino").value.trim(),
      data: $("data").value,
      modo: document.querySelector('input[name="modo"]:checked').value,
    };
    const botao = document.querySelector(".botao-buscar");
    botao.disabled = true;
    $("area-resultados").hidden = false;
    $("conteudo-resultados").hidden = true;
    $("erro-busca").hidden = true;
    mostrarCarregando(params.modo);
    const inicio = performance.now();
    try {
      ultimo = await API.pesquisar(params);
      ultimo.tempoNavegadorMs = performance.now() - inicio;
      empresasOcultas.clear();
      renderizar();
    } catch (e) {
      $("erro-busca").innerHTML = `${U.icone("i-alert")}<div><strong>Não foi possível concluir a pesquisa</strong>${U.esc(e.message)}</div>`;
      $("erro-busca").hidden = false;
    } finally {
      pararCarregando();
      botao.disabled = false;
    }
  }

  let relogio = null;
  function mostrarCarregando(modo) {
    $("carregando").hidden = false;
    $("carregando-empresas").innerHTML = ["Viação Marabá", "TransBrasil", "Expresso Pará", "Rodoviária Sul"]
      .map((n) => `<div class="carregando-empresa"><span class="mini-spinner"></span>${n}</div>`).join("");
    const t0 = performance.now();
    relogio = setInterval(() => {
      $("cronometro").textContent = ((performance.now() - t0) / 1000).toFixed(1).replace(".", ",") + " s · modo " + modo;
    }, 100);
    $("area-resultados").scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function pararCarregando() {
    clearInterval(relogio);
    $("carregando").hidden = true;
  }

  function renderizar() {
    const r = ultimo;
    $("conteudo-resultados").hidden = false;
    $("titulo-rota").textContent = `${r.consulta.origem} → ${r.consulta.destino}`;
    $("subtitulo-rota").textContent = U.dataLonga(r.consulta.data) + " · consulta " + r.consulta.modo + " · id " + r.consulta_id;

    const econ = r.mais_economica;
    $("metricas-busca").innerHTML = [
      `<div class="metrica"><b>${r.total_viagens}</b><span>viagens encontradas</span></div>`,
      `<div class="metrica ${r.resumo.falharam ? "" : "destaque"}"><b>${r.resumo.responderam} de ${r.resumo.consultados}</b><span>empresas responderam</span></div>`,
      `<div class="metrica"><b>${U.ms(r.tempo_total_ms)}</b><span>tempo no backend</span></div>`,
      econ ? `<div class="metrica destaque"><b>${U.preco(econ.preco)}</b><span>menor preço</span></div>` : "",
    ].join("");

    // Resultado parcial ou falha total
    const alerta = $("alerta-parcial");
    const falhas = r.servicos.filter((s) => s.status !== "respondeu");
    if (falhas.length) {
      const titulo = r.status === "falha"
        ? "Nenhuma empresa respondeu a esta consulta"
        : `Resultado parcial: ${falhas.length} de ${r.resumo.consultados} empresa${falhas.length > 1 ? "s" : ""} não respondeu${falhas.length > 1 ? "ram" : ""}`;
      const itens = falhas.map((s) => `<li><b>${U.esc(s.empresa)}</b>: ${U.esc(descricaoFalha(s))}</li>`).join("");
      alerta.className = "alerta " + (r.status === "falha" ? "alerta-erro" : "alerta-aviso");
      alerta.innerHTML = `${U.icone("i-alert")}<div><strong>${titulo}</strong>` +
        (r.status === "falha" ? "Tente novamente em alguns instantes." : "Mostrando as viagens das empresas que responderam.") +
        `<ul>${itens}</ul></div>`;
      alerta.hidden = false;
    } else {
      alerta.hidden = true;
    }

    // Cartões de situação por empresa
    $("empresas-consulta").innerHTML = r.servicos.map((s) => {
      const st = U.STATUS_CONSULTA[s.status] || U.STATUS_CONSULTA.erro;
      const tentativas = s.tentativas === 0 ? "sem chamada (bloqueada)" : `${s.tentativas} tentativa${s.tentativas > 1 ? "s" : ""}`;
      return `<div class="empresa-status ${s.status}">
        <div class="linha1"><span class="nome">${U.esc(s.empresa)}</span>${U.selo(st.texto, st.classe, st.icone)}</div>
        <div class="detalhes"><span>${U.icone("i-clock")} ${U.ms(s.tempo_ms)}</span><span>${tentativas}</span>
        <span>${s.status === "respondeu" ? s.quantidade_viagens + " viage" + (s.quantidade_viagens === 1 ? "m" : "ns") : ""}</span></div>
        ${s.status !== "respondeu" ? `<div class="msg">${U.esc(descricaoFalha(s))}</div>` : ""}
      </div>`;
    }).join("");

    // Filtro por empresa (somente as que retornaram viagens)
    const comViagens = r.servicos.filter((s) => s.quantidade_viagens > 0);
    $("filtro-empresas").innerHTML = comViagens.map((s) =>
      `<button type="button" data-empresa="${s.empresa_id}" style="border-color:${U.EMPRESAS[s.empresa_id].cor}">${U.esc(s.empresa)}</button>`).join("");
    $("filtro-empresas").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      const id = Number(b.dataset.empresa);
      empresasOcultas.has(id) ? empresasOcultas.delete(id) : empresasOcultas.add(id);
      b.classList.toggle("desligado", empresasOcultas.has(id));
      renderizarViagens();
    }));
    renderizarViagens();
  }

  function descricaoFalha(s) {
    switch (s.status) {
      case "timeout": return `não respondeu em tempo (${s.mensagem}).`;
      case "fora_do_ar": return `serviço fora do ar — ${s.mensagem}${s.tentativas > 1 ? ` após ${s.tentativas} tentativas` : ""}.`;
      case "indisponivel": return `informou indisponibilidade (${s.mensagem})${s.tentativas > 1 ? ` após ${s.tentativas} tentativas` : ""}.`;
      case "circuito_aberto": return "chamadas suspensas temporariamente pelo Circuit Breaker após falhas recorrentes; o backend testará o serviço de novo em breve.";
      default: return s.mensagem || "erro inesperado.";
    }
  }

  function renderizarViagens() {
    const r = ultimo;
    if (!r) return;
    let lista = r.viagens.filter((v) => !empresasOcultas.has(v.empresa_id));
    const chaves = {
      preco: (a, b) => a.preco - b.preco || a.saida.localeCompare(b.saida),
      saida: (a, b) => a.saida.localeCompare(b.saida) || a.preco - b.preco,
      duracao: (a, b) => a.duracao_min - b.duracao_min || a.preco - b.preco,
    };
    lista = lista.slice().sort(chaves[ordem]);
    const alvo = $("lista-viagens");
    if (!lista.length) {
      alvo.innerHTML = `<div class="vazio">${U.icone("i-bus")}<div><b>Nenhuma viagem para mostrar.</b></div>
        <div>${r.status === "falha" ? "Nenhuma empresa respondeu. Veja os avisos acima." : "Ajuste os filtros ou tente outra data."}</div></div>`;
      return;
    }
    const idEcon = r.mais_economica && r.mais_economica.id;
    const idRapida = r.mais_rapida && r.mais_rapida.id;
    alvo.innerHTML = lista.map((v, i) => {
      const empresa = U.EMPRESAS[v.empresa_id] || { cor: "#666" };
      const diaSeguinte = v.data_chegada !== v.data_saida;
      const selos = [
        v.id === idEcon ? U.selo("Mais econômica", "destaque") : "",
        v.id === idRapida ? U.selo("Mais rápida", "info") : "",
        v.assentos_disponiveis <= 5 && v.assentos_disponiveis > 0 ? U.selo(`Últimos ${v.assentos_disponiveis} lugares`, "aviso") : "",
        v.assentos_disponiveis === 0 ? U.selo("Esgotado", "erro") : "",
      ].join("");
      return `<article class="viagem ${v.id === idEcon ? "economica" : ""}" style="animation-delay:${Math.min(i, 12) * 25}ms">
        <div class="horarios">
          <div class="horario"><b>${v.saida}</b><span>${U.esc(v.origem)}</span></div>
          <div class="trajeto"><span>${U.duracao(v.duracao_min)}</span><div class="linha-trajeto"></div><span>${U.dataBR(v.data_saida)}</span></div>
          <div class="horario"><b>${v.chegada}${diaSeguinte ? '<sup title="chega no dia seguinte" style="font-size:12px;color:var(--aviso)"> +1</sup>' : ""}</b><span>${U.esc(v.destino)}</span></div>
        </div>
        <div class="empresa-viagem">
          <div class="nome"><span class="bolinha" style="background:${empresa.cor}"></span>${U.esc(v.empresa)}</div>
          <div class="extras"><span>${U.esc(v.classe || "")}</span><span>${U.icone("i-seat")} ${v.assentos_disponiveis} assento${v.assentos_disponiveis === 1 ? "" : "s"}</span></div>
          <div class="selos-viagem">${selos}</div>
        </div>
        <div class="preco-viagem">
          <div class="valor"><small>R$</small>${U.preco(v.preco).replace(/^R\$\s?/, "")}</div>
          <button type="button" class="botao-primario pequeno" data-reservar="${U.esc(v.id)}" ${v.assentos_disponiveis === 0 ? "disabled" : ""}>Reservar</button>
        </div>
      </article>`;
    }).join("");
    alvo.querySelectorAll("[data-reservar]").forEach((b) => b.addEventListener("click", () => {
      const viagem = r.viagens.find((v) => v.id === b.dataset.reservar);
      Reservas.abrirModal(viagem, r.consulta);
    }));
  }

  /* Após uma reserva, o número de assentos mudou: atualiza a busca silenciosamente */
  function atualizarAssentos(viagemId, livres) {
    if (!ultimo) return;
    const v = ultimo.viagens.find((x) => x.id === viagemId);
    if (v) { v.assentos_disponiveis = livres; renderizarViagens(); }
  }

  return { iniciar, atualizarAssentos };
})();
