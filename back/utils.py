"""Utilidades compartilhadas: registro de mensagens, botão Parar e esperas."""

import threading
import time
from collections import deque
from datetime import datetime

from .config import REGISTRO


class Interrompido(Exception):
    """Disparada quando o usuário clica em Parar."""


PARAR = threading.Event()
_LINHAS: "deque[str]" = deque(maxlen=400)
_TRAVA = threading.Lock()


def limitar_registro(maximo_bytes: int = 1_000_000) -> None:
    """Evita que o arquivo de registro cresça sem parar."""
    try:
        if REGISTRO.exists() and REGISTRO.stat().st_size > maximo_bytes:
            REGISTRO.write_bytes(REGISTRO.read_bytes()[-200_000:])
    except OSError:
        pass


def log(msg: str) -> None:
    """Guarda a mensagem na memória (para a tela) e no arquivo registro.log."""
    texto = str(msg).rstrip()
    with _TRAVA:
        for linha in texto.splitlines() or [""]:
            _LINHAS.append(linha)
        try:
            with REGISTRO.open("a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {texto}\n")
        except OSError:
            pass


def ultima_mensagem() -> str:
    with _TRAVA:
        for linha in reversed(_LINHAS):
            if linha.strip():
                return linha.strip()
    return ""


def ultimas_linhas(n: int = 80) -> list[str]:
    with _TRAVA:
        return list(_LINHAS)[-n:]


def manter_acordado(ativo: bool) -> None:
    """Impede (ou volta a permitir) que o Windows entre em suspensão enquanto a tarefa roda.

    A tela pode apagar normalmente; só o computador não "dorme". Em outros sistemas não faz nada.
    """
    try:
        import ctypes

        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if ativo else 0))
    except Exception:  # noqa: BLE001  (não é Windows ou não foi possível)
        pass


def dormir(seg: float) -> None:
    """Dorme em pedacinhos para o botão Parar responder rápido."""
    fim = time.time() + seg
    while True:
        if PARAR.is_set():
            raise Interrompido()
        restante = fim - time.time()
        if restante <= 0:
            return
        time.sleep(min(0.3, restante))
