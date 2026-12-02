"""Ponto de entrada: inicia o servidor local e abre a janela do programa.

Uso:
    python main.py              # abre a janela
    python main.py --sem-janela # só inicia o servidor e mostra o endereço (para abrir manualmente)
"""

import os
import sys
import threading

# No .exe sem console, stdout/stderr vêm vazios; isso evita erro ao usar print()
for _nome in ("stdout", "stderr"):
    if getattr(sys, _nome) is None:
        setattr(sys, _nome, open(os.devnull, "w"))

from back.controlador import Controlador
from back.navegador import abrir_janela
from back.servidor import criar_servidor
from back.utils import limitar_registro


def main() -> None:
    limitar_registro()
    controlador = Controlador()
    httpd, url, vigia = criar_servidor(controlador)
    threading.Thread(target=vigia.rodar, daemon=True).start()

    print(f"Compartilhador de Facebook em {url}")
    if "--sem-janela" not in sys.argv and not abrir_janela(url):
        print("Não consegui abrir a janela sozinho. Abra este endereço no navegador:", url)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        controlador.encerrar()
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
