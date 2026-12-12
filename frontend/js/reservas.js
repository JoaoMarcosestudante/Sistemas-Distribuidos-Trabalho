/* Reservas: modal de reserva, confirmação, "Minhas reservas" e cancelamento.
   O navegador guarda só os localizadores; a reserva vive no serviço da empresa. */
"use strict";

const Reservas = (() => {
  const CHAVE = "rotaCerta.reservas";
  const $ = (id) => document.getElementById(id);
  const erros = {};          // localizador -> mensagem do último erro

  const carregar = () => { try { return JSON.parse(localStorage.getItem(CHAVE)) || []; } catch (_) { return []; } };
  const salvar = (lista) => { localStorage.setItem(CHAVE, JSON.stringify(lista)); atualizarContador(); };

  function atualizarContador() {
    const ativas = carregar().filter((r) => r.reserva.situacao === "confirmada").length;
    const c = $("contador-reservas");
    c.textContent = ativas;
    c.hidden = ativas === 0;
  }

  // ------------------------------------------------------------ modal
  function abrirModal(viagem, consulta) {
    const conteudo = $("modal-conteudo");
    conteudo.innerHTML = `
      <h2 id="modal-titulo">Reservar passagem</h2>
      <p class="sutil">A reserva é feita diretamente no sistema da ${U.esc(viagem.empresa)}, por meio do backend.</p>
      <div class="resumo-viagem-modal">
        <div class="linha"><span>Empresa</span><b>${U.esc(viagem.empresa)} · ${U.esc(viagem.classe || "")}</b></div>
        <div class="linha"><span>Trecho</span><b>${U.esc(viagem.origem)} → ${U.esc(viagem.destino)}</b></div>
        <div class="linha"><span>Saída</span><b>${U.dataBR(viagem.data_saida)} às ${viagem.saida}</b></div>
        <div class="linha"><span>Chegada</span><b>${U.dataBR(viagem.data_chegada)} às ${viagem.chegada}</b></div>
        <div class="linha"><span>Assentos livres</span><b>${viagem.assentos_disponiveis}</b></div>
      </div>
      <form class="form-reserva" id="form-reserva" novalidate>
        <div class="campo"><label for="r-nome">Nome completo do passageiro</label><input id="r-nome" required minlength="3" maxlength="80" autocomplete="name"></div>
        <div class="campo"><label for="r-doc">Documento (CPF ou RG)</label><input id="r-doc" required minlength="5" maxlength="20" inputmode="numeric"></div>
        <div class="campo"><label for="r-qtd">Quantidade de assentos</label>
          <select id="r-qtd">${[1, 2, 3, 4, 5].filter((n) => n <= viagem.assentos_disponiveis).map((n) => `<option value="${n}">${n}</option>`).join("")}</select></div>
        <div class="total-reserva"><span>Total</span><b id="r-total">${U.preco(viagem.preco)}</b></div>
        <div id="r-erro" class="alerta alerta-erro" hidden></div>
        <button type="submit" class="botao-primario" id="r-enviar">Confirmar reserva</button>
      </form>`;
    $("modal").hidden = false;
    $("r-nome").focus();
    $("r-qtd").addEventListener("change", () => { $("r-total").textContent = U.preco(viagem.preco * Number($("r-qtd").value)); });
    $("form-reserva").addEventListener("submit", (e) => { e.preventDefault(); enviar(viagem, consulta); });
  }

  function fecharModal() { $("modal").hidden = true; }

  async function enviar(viagem, consulta) {
    const nome = $("r-nome"), doc = $("r-doc");
    [nome, doc].forEach((c) => c.classList.remove("invalido"));
    if (nome.value.trim().length < 3) { nome.classList.add("invalido"); nome.focus(); return; }
    if (doc.value.trim().length < 5) { doc.classList.add("invalido"); doc.focus(); return; }
    const botao = $("r-enviar");
    botao.disabled = true;
    botao.textContent = "Enviando para a " + viagem.empresa + "…";
    $("r-erro").hidden = true;
    try {
      const r = await API.reservar({
        empresa_id: viagem.empresa_id, viagem_id: viagem.id,
        origem: viagem.origem, destino: viagem.destino, data: viagem.data_saida,
        passageiro: { nome: nome.value.trim(), documento: doc.value.trim() },
        quantidade: Number($("r-qtd").value),
      });
      const lista = carregar();
      lista.unshift({ empresa_id: viagem.empresa_id, localizador: r.reserva.localizador, reserva: r.reserva });
      salvar(lista);
      Busca.atualizarAssentos(viagem.id, r.reserva.viagem.assentos_disponiveis);
      mostrarConfirmacao(r);
      renderizarLista();
    } catch (e) {
      $("r-erro").innerHTML = `${U.icone("i-alert")}<div><strong>Reserva não concluída</strong>${U.esc(e.message)}</div>`;
      $("r-erro").hidden = false;
      botao.disabled = false;
      botao.textContent = "Tentar novamente";
    }
  }

  function mostrarConfirmacao(r) {
    const res = r.reserva;
    $("modal-conteudo").innerHTML = `
      <div class="confirmacao">
        <div class="icone-ok">${U.icone("i-check")}</div>
        <h2 id="modal-titulo" style="padding:0">Reserva confirmada!</h2>
        <p class="sutil">Guarde o localizador da sua reserva na ${U.esc(res.empresa)}:</p>
        <div class="loc">${U.esc(res.localizador)}</div>
      </div>
      <div class="resumo-viagem-modal">
        <div class="linha"><span>Passageiro</span><b>${U.esc(res.passageiro.nome)}</b></div>
        <div class="linha"><span>Trecho</span><b>${U.esc(res.viagem.origem)} → ${U.esc(res.viagem.destino)}</b></div>
        <div class="linha"><span>Saída</span><b>${U.dataBR(res.viagem.data_saida)} às ${res.viagem.saida}</b></div>
        <div class="linha"><span>Assentos</span><b>${res.quantidade}</b></div>
        <div class="linha"><span>Total</span><b>${U.preco(res.valor_total)}</b></div>
        <div class="linha"><span>Processamento</span><b>${U.ms(r.tempo_ms)} · ${r.tentativas} tentativa${r.tentativas > 1 ? "s" : ""}</b></div>
      </div>
      <button type="button" class="botao-secundario" style="width:100%" id="ver-reservas">Ver minhas reservas</button>`;
    $("ver-reservas").addEventListener("click", () => { fecharModal(); location.hash = "#reservas"; });
  }

  // ------------------------------------------------------------ lista
  function renderizarLista() {
    const lista = carregar();
    const alvo = $("lista-reservas");
    if (!lista.length) {
      alvo.innerHTML = `<div class="vazio" style="grid-column:1/-1">${U.icone("i-ticket")}<div><b>Você ainda não tem reservas.</b></div><div>Pesquise uma viagem e clique em “Reservar”.</div></div>`;
      return;
    }
    alvo.innerHTML = lista.map((item) => {
      const r = item.reserva, v = r.viagem;
      const cancelada = r.situacao === "cancelada";
      return `<article class="reserva ${cancelada ? "cancelada" : ""}">
        <div class="reserva-topo"><span class="loc">${U.esc(r.localizador)}</span>${U.selo(cancelada ? "Cancelada" : "Confirmada", cancelada ? "neutro" : "ok")}</div>
        <div class="reserva-corpo">
          <div class="rota">${U.esc(v.origem)} → ${U.esc(v.destino)}</div>
          <div class="linha"><span>Empresa</span><b>${U.esc(r.empresa)}</b></div>
          <div class="linha"><span>Saída</span><b>${U.dataBR(v.data_saida)} · ${v.saida}</b></div>
          <div class="linha"><span>Passageiro</span><b>${U.esc(r.passageiro.nome)}</b></div>
          <div class="linha"><span>${r.quantidade} assento${r.quantidade > 1 ? "s" : ""}</span><b>${U.preco(r.valor_total)}</b></div>
        </div>
        <div class="reserva-rodape">
          <button type="button" class="botao-secundario pequeno" data-consultar="${U.esc(r.localizador)}">Consultar na empresa</button>
          ${cancelada ? `<button type="button" class="botao-secundario pequeno" data-remover="${U.esc(r.localizador)}">Remover da lista</button>`
                      : `<button type="button" class="botao-perigo pequeno" data-cancelar="${U.esc(r.localizador)}">Cancelar reserva</button>`}
          ${erros[r.localizador] ? `<div class="erro-reserva">${U.esc(erros[r.localizador])}</div>` : ""}
        </div>
      </article>`;
    }).join("");

    alvo.querySelectorAll("[data-consultar]").forEach((b) => b.addEventListener("click", () => consultar(b.dataset.consultar, b)));
    alvo.querySelectorAll("[data-remover]").forEach((b) => b.addEventListener("click", () => {
      salvar(carregar().filter((i) => i.localizador !== b.dataset.remover));
      renderizarLista();
    }));
    // Cancelamento em dois cliques (sem janelas de confirmação do navegador)
    alvo.querySelectorAll("[data-cancelar]").forEach((b) => b.addEventListener("click", () => {
      if (b.dataset.armado) { cancelar(b.dataset.cancelar, b); return; }
      b.dataset.armado = "1";
      b.textContent = "Clique para confirmar";
      setTimeout(() => { if (b.isConnected && b.dataset.armado) { delete b.dataset.armado; b.textContent = "Cancelar reserva"; } }, 4000);
    }));
  }

  function substituir(localizador, reserva) {
    const lista = carregar();
    const item = lista.find((i) => i.localizador === localizador);
    if (item) { item.reserva = reserva; salvar(lista); }
  }

  async function consultar(localizador, botao) {
    const item = carregar().find((i) => i.localizador === localizador);
    botao.disabled = true;
    try {
      const r = await API.obterReserva(item.empresa_id, localizador);
      delete erros[localizador];
      substituir(localizador, r.reserva);
      U.toast(`Reserva ${localizador}: ${r.reserva.situacao} na ${r.reserva.empresa}.`, "ok");
    } catch (e) {
      erros[localizador] = e.message;
    }
    renderizarLista();
  }

  async function cancelar(localizador, botao) {
    const item = carregar().find((i) => i.localizador === localizador);
    botao.disabled = true;
    botao.textContent = "Cancelando…";
    try {
      const r = await API.cancelarReserva(item.empresa_id, localizador);
      delete erros[localizador];
      substituir(localizador, r.reserva);
      U.toast(`Reserva ${localizador} cancelada.`, "ok");
    } catch (e) {
      erros[localizador] = "Não foi possível cancelar agora: " + e.message;
    }
    renderizarLista();
  }

  async function atualizarTodas() {
    const lista = carregar();
    await Promise.all(lista.map(async (item) => {
      try {
        const r = await API.obterReserva(item.empresa_id, item.localizador);
        item.reserva = r.reserva;
        delete erros[item.localizador];
      } catch (e) {
        erros[item.localizador] = e.message;
      }
    }));
    salvar(lista);
    renderizarLista();
  }

  function iniciar() {
    document.querySelectorAll("[data-fechar]").forEach((el) => el.addEventListener("click", fecharModal));
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("modal").hidden) fecharModal(); });
    $("atualizar-reservas").addEventListener("click", atualizarTodas);
    atualizarContador();
    renderizarLista();
  }

  return { iniciar, abrirModal, renderizarLista };
})();
