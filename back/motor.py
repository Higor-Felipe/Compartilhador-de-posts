"""Orquestra a automação: conecta ao navegador, faz login, monta o plano e publica nos grupos."""

import random
from datetime import date

from playwright.sync_api import sync_playwright

from .config import PORTA
from .estado import carregar_estado, dados_da_conta, salvar_estado
from .facebook import fazer_logout, garantir_login, listar_grupos, obter_uid
from .navegador import abrir_navegador
from .publicador import publicar_no_grupo
from .utils import dormir, log


def montar_plano(links: list[str], modo: str, limite: int, conta: dict, grupos: list[str]) -> dict[str, int]:
    """Devolve quantos compartilhamentos TOTAIS cada link deve ter hoje."""
    k = len(links)
    if k == 1:
        return {links[0]: limite}

    if modo == "alternar":
        hoje = str(date.today())
        rot = conta.get("rot")
        if not rot:
            indice = 0
        elif rot.get("data") == hoje:
            indice = int(rot["indice"])  # mesmo dia: continua no mesmo link
        else:
            indice = int(rot["indice"]) + 1  # dia novo: próximo link
        indice %= k
        for passo in range(k):  # pula links que já foram em todos os grupos
            i = (indice + passo) % k
            if any(g not in conta["historico"].get(links[i], []) for g in grupos):
                conta["rot"] = {"data": hoje, "indice": i}
                return {links[i]: limite}
        conta["rot"] = {"data": hoje, "indice": indice}
        return {}

    # dividir: reparte o limite do dia; as sobras mudam de link a cada dia
    base, extra = divmod(limite, k)
    desloc = date.today().toordinal() % k
    cotas = {link: base for link in links}
    for j in range(extra):
        cotas[links[(desloc + j) % k]] += 1
    return cotas


def conectar(p):
    browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORTA}")
    ctx = browser.contexts[0] if browser.contexts else browser.new_context()
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.set_default_timeout(15000)
    page.set_default_navigation_timeout(30000)
    return ctx, page


def executar(
    links: list[str],
    rotulos: dict[str, str],
    modo: str,
    limite: int,
    pausa_min: int,
    pausa_max: int,
    atualizar_grupos: bool,
    on_progresso,
    perguntar_trocar,
    on_fase=lambda fase: None,
) -> None:
    on_fase("login")
    abrir_navegador(PORTA)
    estado = carregar_estado()

    with sync_playwright() as p:
        ctx, page = conectar(p)
        try:
            garantir_login(page)
            uid = obter_uid(ctx)
            if not uid:
                raise RuntimeError("Não consegui identificar a conta conectada.")
            log(f"Conta conectada (ID {uid}).")
            on_fase("executando")

            conta = dados_da_conta(estado, uid)
            on_progresso(conta["enviados_hoje"], limite)
            if conta["enviados_hoje"] >= limite:
                log(f"⛔ O limite de hoje ({limite}) já foi atingido nesta conta. Volte amanhã ou aumente o limite.")
                return

            grupos = listar_grupos(page, uid, atualizar_grupos)
            if not grupos:
                log("Nenhum grupo encontrado nesta conta.")
                return

            totais = montar_plano(links, modo, limite, conta, grupos)
            salvar_estado(estado)  # grava a rotação do dia
            if not totais:
                log("Todos os seus grupos já receberam esses links. Nada a fazer hoje.")
                return

            if len(links) > 1:
                titulo = "Dividindo entre os links" if modo == "dividir" else "Alternando um link por dia"
                detalhe = ", ".join(f"{rotulos[l]}: {c}" for l, c in totais.items() if c > 0)
                log(f"{titulo} → {detalhe}")

            # quanto ainda falta hoje para cada link (considera o que já foi enviado hoje)
            cotas = {l: max(0, c - conta["por_link"].get(l, 0)) for l, c in totais.items()}
            random.shuffle(grupos)
            log(f"Grupos disponíveis: {len(grupos)} | Faltam hoje: {limite - conta['enviados_hoje']}\n")

            def ainda_ha_cota() -> bool:
                return conta["enviados_hoje"] < limite and any(c > 0 for c in cotas.values())

            for grupo in grupos:
                if not ainda_ha_cota():
                    break
                # um grupo recebe no máximo UM link por execução (não repete spam no mesmo grupo)
                elegiveis = [l for l in links if cotas.get(l, 0) > 0 and grupo not in conta["historico"].get(l, [])]
                if not elegiveis:
                    continue
                link = max(elegiveis, key=lambda l: cotas[l])

                log(f"[{conta['enviados_hoje'] + 1}/{limite}] {rotulos[link]} → {grupo}")
                if publicar_no_grupo(page, grupo, link):
                    conta["enviados_hoje"] += 1
                    conta["por_link"][link] = conta["por_link"].get(link, 0) + 1
                    conta["historico"].setdefault(link, []).append(grupo)
                    cotas[link] -= 1
                    salvar_estado(estado)
                    on_progresso(conta["enviados_hoje"], limite)
                    log("   ✔ Publicado.")
                    if ainda_ha_cota():
                        espera = random.randint(pausa_min, pausa_max)
                        log(f"   ⏳ Aguardando {espera}s até o próximo grupo...")
                        dormir(espera)
                else:
                    dormir(random.uniform(1, 2))

            resumo = ", ".join(f"{rotulos[l]}: {conta['por_link'].get(l, 0)}" for l in links)
            log(f"\n✔ Concluído. Hoje → {resumo} (total {conta['enviados_hoje']}/{limite})")
            if conta["enviados_hoje"] < limite and any(c > 0 for c in cotas.values()):
                log("Acabaram os grupos disponíveis para os links escolhidos.")

            if perguntar_trocar(conta["enviados_hoje"], limite):
                fazer_logout(page)
        finally:
            salvar_estado(estado)


def sair_da_conta() -> None:
    """Logout manual (botão 'Trocar de conta')."""
    abrir_navegador(PORTA)
    with sync_playwright() as p:
        _, page = conectar(p)
        fazer_logout(page)
