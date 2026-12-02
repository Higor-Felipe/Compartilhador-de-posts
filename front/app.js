/* Comportamento da tela: preenche os campos, mostra o andamento e conversa com o back (API local). */
(() => {
  "use strict";

  const TOKEN = document.querySelector('meta[name="token"]').content;
  const MAX_LINKS = 3;
  const TEXTO_PADRAO =
    "Nenhum envio iniciado. Acompanhe o progresso por aqui, sem precisar abrir os registros.";
  const $ = (seletor) => document.querySelector(seletor);

  // ------------------------------------------------------------------ estado da tela
  const tela = {
    links: [""],
    modo: "dividir",
    limite: 10,
    pmin: 20,
    pmax: 45,
    servidor: { fase: "ocioso", rodando: false, feitos: 0, limite: 0, mensagem: "", pergunta: null, logs: [] },
    detalhes: false,
    respondendo: false,
    offline: false,
  };

  // ------------------------------------------------------------------ API
  async function api(caminho, corpo) {
    const opcoes = { headers: { "X-Token": TOKEN } };
    if (corpo !== undefined) {
      opcoes.method = "POST";
      opcoes.headers["Content-Type"] = "application/json";
      opcoes.body = JSON.stringify(corpo);
    }
    const resposta = await fetch(caminho, opcoes);
    return resposta.json();
  }

  // ------------------------------------------------------------------ links
  function linksPreenchidos() {
    return tela.links.map((l) => l.trim()).filter(Boolean);
  }

  function desenharLinks() {
    const lista = $("#lista-links");
    lista.innerHTML = "";
    tela.links.forEach((valor, i) => {
      const linha = document.createElement("div");
      linha.className = "link";
      linha.innerHTML = '<svg class="ic"><use href="#i-link"/></svg>';

      const campo = document.createElement("input");
      campo.type = "text";
      campo.value = valor;
      campo.placeholder = "Cole o link de uma postagem do Facebook";
      campo.spellcheck = false;
      campo.autocomplete = "off";
      campo.setAttribute("aria-label", `Link ${i + 1}`);
      campo.addEventListener("input", () => {
        tela.links[i] = campo.value;
        aoMudar();
      });
      linha.appendChild(campo);

      if (tela.links.length > 1) {
        const remover = document.createElement("button");
        remover.type = "button";
        remover.className = "icone";
        remover.title = "Remover link";
        remover.innerHTML = '<svg class="ic"><use href="#i-x"/></svg>';
        remover.addEventListener("click", () => {
          tela.links.splice(i, 1);
          desenharLinks();
          aoMudar();
        });
        linha.appendChild(remover);
      }
      lista.appendChild(linha);
    });
    $("#btn-add").hidden = tela.links.length >= MAX_LINKS;
  }

  // ------------------------------------------------------------------ configurações
  function alternarConfig() {
    const botao = $("#btn-config");
    const abrir = botao.getAttribute("aria-expanded") !== "true";
    botao.setAttribute("aria-expanded", String(abrir));
    $("#config-corpo").hidden = !abrir;
    $("#txt-config").textContent = abrir ? "Ocultar" : "Mostrar";
  }

  function numero(valor, padrao) {
    const n = parseInt(valor, 10);
    return Number.isFinite(n) && n > 0 ? n : padrao;
  }

  function lerCampos() {
    tela.limite = numero($("#limite").value, tela.limite);
    tela.pmin = numero($("#pmin").value, tela.pmin);
    tela.pmax = numero($("#pmax").value, tela.pmax);
    const marcado = document.querySelector('input[name="modo"]:checked');
    tela.modo = marcado ? marcado.value : "dividir";
  }

  let temporizadorSalvar = null;
  function salvarDepois() {
    clearTimeout(temporizadorSalvar);
    temporizadorSalvar = setTimeout(() => {
      api("/api/config", {
        links: tela.links,
        modo: tela.modo,
        limite: tela.limite,
        pausa_min: tela.pmin,
        pausa_max: tela.pmax,
      }).catch(() => {});
    }, 600);
  }

  function aoMudar() {
    lerCampos();
    desenharResumo();
    desenharBotoes();
    desenharAndamento();
    salvarDepois();
  }

  // ------------------------------------------------------------------ desenho
  function desenharResumo() {
    const n = linksPreenchidos().length;
    $("#dica-links").textContent = n === 0 ? "Comece com um link" : `${n} ${n === 1 ? "link adicionado" : "links adicionados"}`;
    $("#resumo-config").textContent = `${tela.limite} por dia · intervalo de ${tela.pmin} a ${Math.max(tela.pmin, tela.pmax)} s`;
  }

  function desenharBotoes() {
    const s = tela.servidor;
    const ocupado = s.rodando || tela.offline;
    $("#btn-iniciar").disabled = ocupado || linksPreenchidos().length === 0;
    $("#btn-parar").disabled = !s.rodando;
    $("#btn-trocar").disabled = ocupado;
  }

  function rotuloDaFase() {
    const s = tela.servidor;
    if (tela.offline) return ["Sem conexão com o programa", "erro"];
    switch (s.fase) {
      case "login": return ["Conectando ao Facebook", "amb"];
      case "executando": return ["Compartilhando", "ok"];
      case "saindo": return ["Saindo da conta", "amb"];
      case "concluido": return ["Concluído", "fim"];
      case "parado": return ["Parado", ""];
      case "erro": return ["Algo deu errado", "erro"];
      default: return linksPreenchidos().length ? ["Pronto para iniciar", ""] : ["Aguardando links", ""];
    }
  }

  function desenharAndamento() {
    const s = tela.servidor;
    const [rotulo, estilo] = rotuloDaFase();
    $("#status-txt").textContent = rotulo;
    $("#ponto").className = "ponto" + (estilo ? " " + estilo : "");

    const total = s.limite || tela.limite;
    const porcento = total ? Math.min(100, Math.round((s.feitos / total) * 100)) : 0;
    $("#numero").textContent = s.feitos;
    $("#barra").style.width = porcento + "%";
    $(".barra").setAttribute("aria-valuenow", String(porcento));

    $("#mensagem").textContent = tela.offline
      ? "O programa foi encerrado. Feche esta janela e abra o programa novamente."
      : s.mensagem || TEXTO_PADRAO;

    if (tela.detalhes) {
      const caixa = $("#detalhes");
      const noFim = caixa.scrollTop + caixa.clientHeight >= caixa.scrollHeight - 8;
      caixa.textContent = (s.logs || []).join("\n") || "Ainda não há registros.";
      if (noFim) caixa.scrollTop = caixa.scrollHeight;
    }
  }

  function desenharPergunta() {
    const p = tela.servidor.pergunta;
    const aberta = !$("#modal").hidden;
    if (p && !aberta && !tela.respondendo) {
      $("#modal-texto").textContent = `${p.feitos} de ${p.limite} compartilhamentos feitos hoje nesta conta.`;
      $("#modal").hidden = false;
      $("#modal-manter").focus();
    } else if (!p) {
      tela.respondendo = false;
      $("#modal").hidden = true;
    }
  }

  // ------------------------------------------------------------------ ações
  function mostrarErro(texto) {
    const caixa = $("#erro");
    caixa.textContent = texto;
    caixa.hidden = !texto;
  }

  async function iniciar() {
    mostrarErro("");
    lerCampos();
    const links = linksPreenchidos();
    if (!links.length) return mostrarErro("Cole pelo menos um link de postagem.");
    const invalido = tela.links.findIndex((l) => l.trim() && !/^https?:\/\//i.test(l.trim()));
    if (invalido >= 0) return mostrarErro(`O link ${invalido + 1} precisa começar com https://`);
    if (tela.pmax < tela.pmin) {
      tela.pmax = tela.pmin;
      $("#pmax").value = tela.pmax;
    }
    if (
      tela.pmin < 15 &&
      !confirm("Intervalos menores que 15 segundos aumentam bastante o risco de bloqueio da conta.\n\nContinuar mesmo assim?")
    ) {
      return;
    }

    $("#btn-iniciar").disabled = true;
    try {
      const r = await api("/api/iniciar", {
        links: tela.links.map((l) => l.trim()),
        modo: tela.modo,
        limite: tela.limite,
        pausa_min: tela.pmin,
        pausa_max: tela.pmax,
        atualizar_grupos: $("#atualizar").checked,
      });
      if (!r.ok) mostrarErro(r.erro || "Não foi possível iniciar.");
      else $("#atualizar").checked = false;
    } catch (e) {
      mostrarErro("Não consegui falar com o programa.");
    }
    await atualizar();
  }

  async function parar() {
    $("#btn-parar").disabled = true;
    await api("/api/parar", {}).catch(() => {});
    await atualizar();
  }

  async function trocarConta() {
    if (!confirm("Sair da conta conectada no navegador?\n\nDepois é só entrar com a outra conta e clicar em Iniciar.")) return;
    mostrarErro("");
    const r = await api("/api/trocar-conta", {}).catch(() => ({ ok: false, erro: "Não consegui falar com o programa." }));
    if (!r.ok) mostrarErro(r.erro);
    await atualizar();
  }

  async function responderPergunta(trocar) {
    tela.respondendo = true;
    $("#modal").hidden = true;
    await api("/api/resposta-conta", { trocar }).catch(() => {});
    await atualizar();
  }

  // ------------------------------------------------------------------ atualização periódica
  let falhas = 0;
  async function atualizar() {
    try {
      tela.servidor = await api("/api/estado" + (tela.detalhes ? "?logs=1" : ""));
      falhas = 0;
      tela.offline = false;
    } catch (e) {
      if (++falhas >= 3) tela.offline = true;
    }
    desenharBotoes();
    desenharAndamento();
    desenharPergunta();
  }

  async function ciclo() {
    await atualizar();
    setTimeout(ciclo, 1000);
  }

  // ------------------------------------------------------------------ início
  async function iniciarTela() {
    $("#btn-add").addEventListener("click", () => {
      if (tela.links.length < MAX_LINKS) {
        tela.links.push("");
        desenharLinks();
        aoMudar();
        const campos = document.querySelectorAll(".link input");
        campos[campos.length - 1].focus();
      }
    });
    $("#btn-config").addEventListener("click", alternarConfig);
    ["#limite", "#pmin", "#pmax"].forEach((id) => $(id).addEventListener("input", aoMudar));
    document.querySelectorAll('input[name="modo"]').forEach((r) => r.addEventListener("change", aoMudar));
    $("#btn-iniciar").addEventListener("click", iniciar);
    $("#btn-parar").addEventListener("click", parar);
    $("#btn-trocar").addEventListener("click", trocarConta);
    $("#modal-manter").addEventListener("click", () => responderPergunta(false));
    $("#modal-trocar").addEventListener("click", () => responderPergunta(true));
    $("#btn-detalhes").addEventListener("click", () => {
      tela.detalhes = !tela.detalhes;
      $("#detalhes").hidden = !tela.detalhes;
      $("#btn-detalhes").textContent = tela.detalhes ? "Ocultar detalhes" : "Ver detalhes";
      atualizar();
    });

    // Carrega o que foi preenchido da última vez
    try {
      const cfg = await api("/api/config");
      const salvos = (cfg.links || []).map((l) => String(l)).filter((l) => l.trim());
      tela.links = salvos.length ? salvos : [""];
      tela.modo = cfg.modo === "alternar" ? "alternar" : "dividir";
      tela.limite = numero(cfg.limite, tela.limite);
      tela.pmin = numero(cfg.pausa_min, tela.pmin);
      tela.pmax = numero(cfg.pausa_max, tela.pmax);
    } catch (e) {
      /* usa os valores padrão */
    }
    $("#limite").value = tela.limite;
    $("#pmin").value = tela.pmin;
    $("#pmax").value = tela.pmax;
    document.querySelector(`input[name="modo"][value="${tela.modo}"]`).checked = true;

    desenharLinks();
    desenharResumo();
    ciclo();
  }

  // Avisa antes de fechar durante um compartilhamento e avisa o programa que a janela fechou
  window.addEventListener("beforeunload", (e) => {
    if (tela.servidor.rodando) {
      e.preventDefault();
      e.returnValue = "";
    }
  });
  window.addEventListener("pagehide", () => navigator.sendBeacon("/api/fechar?t=" + encodeURIComponent(TOKEN)));

  iniciarTela();
})();
