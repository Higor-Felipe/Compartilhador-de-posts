"""Estado salvo em disco: contadores do dia, histórico e lista de grupos (tudo por conta)."""

import json
from datetime import date

from .config import ESTADO, GRUPOS_CACHE


def carregar_estado() -> dict:
    estado: dict = {"contas": {}}
    if ESTADO.exists():
        try:
            dados = json.loads(ESTADO.read_text(encoding="utf-8"))
            if isinstance(dados, dict) and isinstance(dados.get("contas"), dict):
                estado = dados
        except json.JSONDecodeError:
            pass
    return estado


def salvar_estado(estado: dict) -> None:
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")


def dados_da_conta(estado: dict, uid: str) -> dict:
    """Contadores de cada conta do Facebook (o limite diário vale por conta)."""
    conta = estado["contas"].setdefault(uid, {})
    hoje = str(date.today())
    if conta.get("data") != hoje:  # novo dia -> zera os contadores do dia
        conta["data"] = hoje
        conta["enviados_hoje"] = 0
        conta["por_link"] = {}
    conta.setdefault("enviados_hoje", 0)
    conta.setdefault("por_link", {})
    conta.setdefault("historico", {})
    return conta


def ler_cache_grupos() -> dict:
    if GRUPOS_CACHE.exists():
        try:
            dados = json.loads(GRUPOS_CACHE.read_text(encoding="utf-8"))
            if isinstance(dados, dict):
                return dados
        except json.JSONDecodeError:
            pass
    return {}


def salvar_cache_grupos(cache: dict) -> None:
    GRUPOS_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
