"""Abre o Chrome (ou Edge) do computador para automação ou como janela do programa."""

import os
import shutil
import subprocess
import urllib.request
import webbrowser
from pathlib import Path

from .config import PERFIL_JANELA, PERFIL_NAVEGADOR
from .utils import dormir, log


def achar_navegador() -> str | None:
    candidatos: list[Path] = []
    for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            candidatos.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
    for var in ("PROGRAMFILES(X86)", "PROGRAMFILES"):
        base = os.environ.get(var)
        if base:
            candidatos.append(Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe")
    for c in candidatos:
        if c.exists():
            return str(c)
    for nome in ("google-chrome", "chromium", "msedge"):  # fallback fora do Windows
        achado = shutil.which(nome)
        if achado:
            return achado
    return None


def porta_aberta(porta: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/version", timeout=1):
            return True
    except Exception:
        return False


def abrir_navegador(porta: int) -> None:
    if porta_aberta(porta):
        log("✔ Navegador já está aberto.")
        return
    exe = achar_navegador()
    if not exe:
        raise RuntimeError("Não encontrei o Google Chrome nem o Microsoft Edge neste computador.")
    PERFIL_NAVEGADOR.mkdir(parents=True, exist_ok=True)
    log("Abrindo o navegador...")
    subprocess.Popen(
        [
            exe,
            f"--remote-debugging-port={porta}",
            f"--user-data-dir={PERFIL_NAVEGADOR}",
            "--no-first-run",
            "--no-default-browser-check",
            # permite usar o computador: a janela pode ficar atrás de outras sem o navegador "adormecer" a página
            "--disable-backgrounding-occluded-windows",
            "--disable-renderer-backgrounding",
            "--disable-background-timer-throttling",
            "https://www.facebook.com/",
        ]
    )
    for _ in range(60):
        if porta_aberta(porta):
            return
        dormir(0.5)
    raise RuntimeError("O navegador não abriu a tempo. Feche-o e tente de novo.")


def abrir_janela(url: str) -> bool:
    """Abre a tela do programa numa janela própria (modo 'app' do Chrome/Edge, sem barra de endereço)."""
    exe = achar_navegador()
    if exe:
        PERFIL_JANELA.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(
            [
                exe,
                f"--app={url}",
                f"--user-data-dir={PERFIL_JANELA}",  # perfil separado do navegador usado no Facebook
                "--window-size=1060,820",
                "--no-first-run",
                "--no-default-browser-check",
            ]
        )
        return True
    return webbrowser.open(url)

