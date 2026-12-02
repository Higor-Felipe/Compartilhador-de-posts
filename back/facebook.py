"""Tudo que fala com o site do Facebook além de publicar: login, grupos e logout."""

import re
import time

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PWTimeout

from .config import IGNORAR_SLUGS, URLS_DE_VERIFICACAO
from .estado import ler_cache_grupos, salvar_cache_grupos
from .utils import dormir, log


def esperar_pagina_estavel(page) -> None:
    """Espera a página terminar de carregar/redirecionar antes de mexer nela."""
    for _ in range(3):
        try:
            page.wait_for_load_state("load", timeout=15000)
            page.wait_for_load_state("networkidle", timeout=8000)
        except PWTimeout:
            pass  # o Facebook nunca fica 100% ocioso; segue mesmo assim
        dormir(2)


def garantir_login(page) -> None:
    ctx = page.context
    page.goto("https://www.facebook.com/", wait_until="domcontentloaded")
    dormir(3)

    def logado() -> bool:
        try:
            cookies = {c["name"] for c in ctx.cookies("https://www.facebook.com")}
            url = page.url.lower()
            return "c_user" in cookies and not any(t in url for t in URLS_DE_VERIFICACAO)
        except PlaywrightError:
            return False  # página navegando; tenta de novo no próximo ciclo

    if logado():
        log("✔ Sessão já está logada.")
        return

    log("➡ Faça login na janela do navegador que abriu (inclusive verificação em duas etapas).")
    log("   Sem pressa: aguardo até 15 minutos. Não feche o navegador.")
    limite = time.time() + 900
    while time.time() < limite:
        dormir(3)
        if logado():
            dormir(8)  # confirma que continua logado (evita falso positivo)
            if logado():
                log("✔ Login detectado.")
                esperar_pagina_estavel(page)
                return
    raise RuntimeError("Tempo esgotado esperando o login.")


def obter_uid(ctx) -> str | None:
    """ID da conta conectada (cookie c_user)."""
    for c in ctx.cookies("https://www.facebook.com"):
        if c["name"] == "c_user":
            return c["value"]
    return None


def coletar_hrefs(page, tentativas: int = 5) -> list[str]:
    """Lê os links da página; se ela navegar no meio, espera e tenta de novo."""
    for _ in range(tentativas):
        try:
            return page.eval_on_selector_all("a[href*='/groups/']", "els => els.map(e => e.href)")
        except PlaywrightError as e:
            if "context was destroyed" in str(e) or "navigation" in str(e):
                esperar_pagina_estavel(page)
                continue
            raise
    return []


def listar_grupos(page, uid: str, forcar_atualizar: bool = False) -> list[str]:
    cache = ler_cache_grupos()
    if cache.get(uid) and not forcar_atualizar:
        log(f"✔ {len(cache[uid])} grupos carregados da lista salva desta conta.")
        return list(cache[uid])

    log("Buscando seus grupos (pode levar um minuto)...")
    page.goto("https://www.facebook.com/groups/joins/", wait_until="domcontentloaded")
    esperar_pagina_estavel(page)

    if "/groups/joins" not in page.url:  # redirecionou: tenta de novo
        page.goto("https://www.facebook.com/groups/joins/", wait_until="domcontentloaded")
        esperar_pagina_estavel(page)

    achados: dict[str, None] = {}
    sem_novos = 0
    while sem_novos < 4:
        hrefs = coletar_hrefs(page)
        antes = len(achados)
        for h in hrefs:
            m = re.match(r"https://www\.facebook\.com/groups/([^/?#]+)/?(?:\?.*)?$", h)
            if m and m.group(1) not in IGNORAR_SLUGS:
                achados[f"https://www.facebook.com/groups/{m.group(1)}/"] = None
        sem_novos = sem_novos + 1 if len(achados) == antes else 0
        page.mouse.wheel(0, 3000)
        dormir(2)

    grupos = list(achados)
    cache[uid] = grupos
    salvar_cache_grupos(cache)
    log(f"✔ {len(grupos)} grupos encontrados.")
    return grupos


NOMES_MENU_CONTA = ("Seu perfil", "Your profile", "Perfil da conta", "Conta", "Account", "Menu da conta", "Account controls and settings")


def _primeiro_visivel(loc, limite: int = 6):
    try:
        for i in range(min(loc.count(), limite)):
            item = loc.nth(i)
            if item.is_visible():
                return item
    except PlaywrightError:
        pass
    return None


def fazer_logout(page) -> bool:
    """Sai da conta do Facebook: tenta pelo menu 'Sair'; se não der, remove os dados de login do navegador."""
    ctx = page.context

    def logado() -> bool:
        try:
            return obter_uid(ctx) is not None
        except PlaywrightError:
            return True

    if not logado():
        log("✔ Nenhuma conta conectada no navegador.")
        return True

    log("Saindo da conta atual...")
    try:
        page.goto("https://www.facebook.com/", wait_until="domcontentloaded", timeout=30000)
        esperar_pagina_estavel(page)

        menu = None
        for nome in NOMES_MENU_CONTA:
            menu = _primeiro_visivel(page.locator(f'[aria-label="{nome}"]'))
            if menu is not None:
                break
        if menu is not None:
            menu.click(timeout=5000)
            dormir(1.5)
            sair = _primeiro_visivel(page.get_by_text(re.compile(r"^(Sair|Log out|Logout)$", re.I)))
            if sair is not None:
                sair.click(timeout=5000)
                fim = time.time() + 15
                while time.time() < fim and logado():
                    dormir(0.5)
    except (PWTimeout, PlaywrightError):
        pass

    if logado():
        log("   Não consegui usar o botão 'Sair'; removendo os dados de login deste navegador...")
        try:
            ctx.clear_cookies()
            page.goto("https://www.facebook.com/", wait_until="domcontentloaded", timeout=30000)
        except (PWTimeout, PlaywrightError):
            pass
        if not logado():
            log("   (A sessão foi encerrada neste navegador.)")

    if logado():
        log("✖ Não consegui sair da conta. Faça o logout manualmente na janela do navegador.")
        return False
    log("✔ Você saiu da conta. Entre com a outra conta na janela do navegador e clique em Iniciar.")
    return True
