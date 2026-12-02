"""Caminhos, constantes e configurações salvas do usuário."""

import json
import os
import sys
from pathlib import Path

# Tudo que o programa grava fica aqui (não depende da pasta onde o .exe está)
DADOS = Path(os.environ.get("APPDATA") or Path.home()) / "CompartilhadorFB"
DADOS.mkdir(parents=True, exist_ok=True)

PERFIL_NAVEGADOR = DADOS / "perfil_navegador"  # Chrome/Edge usado para entrar no Facebook
PERFIL_JANELA = DADOS / "perfil_janela"        # janela do próprio programa
ESTADO = DADOS / "estado.json"                 # contadores, histórico e rotação (por conta)
GRUPOS_CACHE = DADOS / "grupos.json"           # lista de grupos (por conta)
CONFIG = DADOS / "config.json"                 # últimas opções preenchidas na tela
REGISTRO = DADOS / "registro.log"              # registro de tudo que o programa fez

PORTA = 9222  # porta de depuração do navegador do Facebook

IGNORAR_SLUGS = {"joins", "feed", "discover", "create", "search", "category", "notifications"}
URLS_DE_VERIFICACAO = ("login", "checkpoint", "two_step", "two-factor", "authentication", "recover", "device-based")

CONFIG_PADRAO = {"links": ["", "", ""], "modo": "dividir", "limite": 10, "pausa_min": 20, "pausa_max": 45}


def pasta_front() -> Path:
    """Pasta com a tela (funciona rodando pelo Python e dentro do .exe)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "front"


def carregar_config() -> dict:
    cfg = json.loads(json.dumps(CONFIG_PADRAO))
    if CONFIG.exists():
        try:
            lido = json.loads(CONFIG.read_text(encoding="utf-8"))
            if isinstance(lido, dict):
                if lido.get("link") and not lido.get("links"):  # config da versão anterior
                    lido["links"] = [lido["link"]]
                cfg.update({k: v for k, v in lido.items() if k in cfg})
        except json.JSONDecodeError:
            pass
    links = [str(x) for x in cfg.get("links", [])][:3]
    cfg["links"] = links + [""] * (3 - len(links))
    return cfg


def salvar_config(cfg: dict) -> None:
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
