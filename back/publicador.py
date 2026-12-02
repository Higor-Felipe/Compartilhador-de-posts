"""Publica o link dentro de um grupo (abre a caixa, digita, clica em Postar e confirma)."""

import random
import re
import time

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PWTimeout

from .config import DADOS
from .utils import dormir, log


SELETORES_CAIXA = [
    'div[role="dialog"] div[role="textbox"][contenteditable="true"]',
    'div[role="dialog"] [contenteditable="true"]',
    'div[role="dialog"] [data-lexical-editor="true"]',
]


REGEX_ABRIR = re.compile(
    r"Escreva algo|Write something|Crie uma publicação|Create a (public )?post|No que você está pensando|What's on your mind",
    re.I,
)


def salvar_debug(page, nome: str) -> None:
    try:
        caminho = DADOS / f"debug_{nome}.png"
        page.screenshot(path=str(caminho))
        log(f"   📷 Captura salva em: {caminho}")
    except Exception:
        pass


def diagnosticar(page) -> None:
    """Mostra o que está escrito nas janelas abertas (ajuda a entender uma falha)."""
    try:
        info = page.evaluate(
            r"""() => {
            const vis = e => e.getClientRects().length > 0;
            return [...document.querySelectorAll('div[role="dialog"]')].filter(vis).map(d => ({
                texto: (d.innerText || '').replace(/\n+/g, ' | ').slice(0, 300),
                botoes: [...d.querySelectorAll('[role="button"], button')]
                    .map(b => (b.getAttribute('aria-label') || b.innerText || '').trim())
                    .filter(Boolean).slice(0, 15),
            }));
        }"""
        )
        for i, d in enumerate(info, 1):
            log(f"   ℹ Janela {i}: {d['texto']}")
            log(f"   ℹ Botões: {d['botoes']}")
    except Exception:
        pass


def achar_botao_por_nome(page, regex: str, espera_s: float = 8):
    """Procura um botão visível e habilitado dentro de uma janela (dialog) pelo nome."""
    padrao = re.compile(regex, re.I)
    fim = time.time() + espera_s
    while time.time() < fim:
        candidatos = [
            page.locator('div[role="dialog"]').get_by_role("button", name=padrao),
            page.locator('div[role="dialog"] [aria-label]').filter(has_text=padrao),
        ]
        for loc in candidatos:
            try:
                for i in range(min(loc.count(), 8)):
                    item = loc.nth(i)
                    if item.is_visible() and item.get_attribute("aria-disabled") != "true":
                        return item
            except PlaywrightError:
                pass
        dormir(0.4)
    return None


def achar_botao_publicar(page, espera_s: float = 8):
    return achar_botao_por_nome(page, r"^(Publicar|Postar|Post)$", espera_s)


def achar_caixa_texto(page, espera_s: int = 10):
    fim = time.time() + espera_s
    while time.time() < fim:
        for sel in SELETORES_CAIXA:
            try:
                loc = page.locator(sel)
                for i in range(loc.count()):
                    item = loc.nth(i)
                    if item.is_visible():
                        return item
            except PlaywrightError:
                pass
        dormir(0.5)
    return None


def achar_abrir_composer(page, espera_s: int = 8):
    """Procura rápido o botão 'Escreva algo...'. Se não aparecer, o grupo é pulado."""
    fim = time.time() + espera_s
    while time.time() < fim:
        candidatos = [
            page.get_by_role("button", name=REGEX_ABRIR),
            page.get_by_text(re.compile(r"^(Escreva algo|Write something)", re.I)),
        ]
        for loc in candidatos:
            try:
                for i in range(min(loc.count(), 5)):
                    item = loc.nth(i)
                    if item.is_visible():
                        return item
            except PlaywrightError:
                pass
        dormir(0.4)
    return None


def fechar_janela(page) -> None:
    """Fecha a janela de publicação e confirma 'Descartar' se o Facebook perguntar."""
    try:
        page.keyboard.press("Escape")
        dormir(1)
        descartar = achar_botao_por_nome(page, r"^(Descartar|Discard)", 2)
        if descartar is not None:
            descartar.click(timeout=3000)
            dormir(1)
    except PlaywrightError:
        pass


def clicar_publicar(page, caixa) -> bool:
    """Clica em Publicar/Postar e CONFIRMA que a janela fechou, tentando formas diferentes de clique."""

    def janela_fechou(espera_s: float) -> bool:
        fim = time.time() + espera_s
        while time.time() < fim:
            try:
                if not caixa.is_visible():
                    return True
            except PlaywrightError:
                return True  # elemento sumiu = janela fechou
            dormir(0.4)
        return False

    for tentativa in range(1, 4):
        botao = achar_botao_publicar(page, espera_s=8)
        if botao is None:
            avancar = achar_botao_por_nome(page, r"^(Avançar|Next|Continuar|Continue)$", 1)
            if avancar is None:
                return janela_fechou(1)
            try:
                avancar.click(timeout=3000)
            except (PWTimeout, PlaywrightError):
                pass
            dormir(1.5)
            continue
        try:
            botao.scroll_into_view_if_needed(timeout=3000)
            if tentativa == 1:
                botao.click(timeout=5000)
            elif tentativa == 2:
                pos = botao.bounding_box()
                if pos:
                    page.mouse.click(pos["x"] + pos["width"] / 2, pos["y"] + pos["height"] / 2)
            else:
                botao.evaluate("el => el.click()")
        except (PWTimeout, PlaywrightError):
            pass
        if janela_fechou(8):
            return True
    return False


def publicar_no_grupo(page, grupo_url: str, link: str) -> bool:
    try:
        page.goto(grupo_url, wait_until="domcontentloaded", timeout=30000)
    except (PWTimeout, PlaywrightError):
        log("   ✖ A página do grupo não carregou. Pulando.")
        return False

    abrir = achar_abrir_composer(page, espera_s=8)
    if abrir is None:
        log("   ⏭ Grupo sem campo para escrever (restrito, pendente ou sem permissão). Pulando.")
        return False
    try:
        abrir.click(timeout=5000)
    except (PWTimeout, PlaywrightError):
        log("   ⏭ Não consegui abrir a caixa de publicação. Pulando.")
        return False

    caixa = achar_caixa_texto(page, espera_s=10)
    if caixa is None:
        log("   ✖ Não encontrei o campo de texto da publicação.")
        salvar_debug(page, "sem_campo_texto")
        fechar_janela(page)
        return False

    try:
        caixa.click(timeout=5000)
        page.keyboard.type(link, delay=random.randint(15, 40))
    except (PWTimeout, PlaywrightError):
        log("   ✖ Não consegui digitar no campo de texto.")
        salvar_debug(page, "falha_digitar")
        fechar_janela(page)
        return False

    dormir(random.uniform(4, 6))  # tempo para o Facebook gerar a prévia do link

    if not clicar_publicar(page, caixa):
        log("   ✖ Não consegui publicar (a janela não fechou).")
        diagnosticar(page)
        salvar_debug(page, "falha_publicar")
        fechar_janela(page)
        return False

    dormir(random.uniform(2, 4))
    return True
