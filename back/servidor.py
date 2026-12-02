"""Servidor HTTP local: entrega a tela (pasta front/) e responde à API usada por ela."""

import json
import secrets
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .config import pasta_front
from .controlador import Controlador

ARQUIVOS = {
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}


class Vigia:
    """Encerra o programa quando a janela é fechada (ou, sem tarefa em andamento, fica muito tempo sem contato)."""

    def __init__(self, httpd: ThreadingHTTPServer, controlador: Controlador, limite_inativo: int = 300) -> None:
        self.httpd = httpd
        self.controlador = controlador
        self.limite_inativo = limite_inativo
        self.ultimo_contato = time.time()
        self.fechar_em: float | None = None

    def contato(self) -> None:
        self.ultimo_contato = time.time()
        self.fechar_em = None  # a página recarregou: cancela o fechamento

    def agendar_fechamento(self, segundos: float = 3) -> None:
        self.fechar_em = time.time() + segundos

    def rodar(self) -> None:
        while True:
            time.sleep(0.5)
            agora = time.time()
            fechou = self.fechar_em is not None and agora >= self.fechar_em
            # Janela minimizada pode parar de enviar sinais; por isso, sem tarefa em andamento é que vale o limite de inatividade
            abandonado = not self.controlador.rodando and agora - self.ultimo_contato > self.limite_inativo
            if fechou or abandonado:
                self.controlador.encerrar()
                self.httpd.shutdown()
                return


def criar_servidor(controlador: Controlador) -> tuple[ThreadingHTTPServer, str, Vigia]:
    token = secrets.token_urlsafe(16)
    pasta = pasta_front()
    caixa: dict = {}

    class Handler(BaseHTTPRequestHandler):
        server_version = "CompartilhadorFB"

        def log_message(self, *args) -> None:  # silencia o log do http.server
            pass

        # ---------- respostas ----------
        def _enviar(self, status: int, corpo: bytes, tipo: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corpo)

        def _json(self, obj: dict, status: int = 200) -> None:
            self._enviar(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _host_ok(self) -> bool:
            porta = self.server.server_address[1]
            return self.headers.get("Host", "") in (f"127.0.0.1:{porta}", f"localhost:{porta}")

        def _corpo_json(self) -> dict:
            tamanho = int(self.headers.get("Content-Length") or 0)
            if not tamanho:
                return {}
            try:
                dados = json.loads(self.rfile.read(min(tamanho, 100_000)).decode("utf-8"))
                return dados if isinstance(dados, dict) else {}
            except (ValueError, UnicodeDecodeError):
                return {}

        # ---------- rotas ----------
        def do_GET(self) -> None:
            self._tratar("GET")

        def do_POST(self) -> None:
            self._tratar("POST")

        def _tratar(self, metodo: str) -> None:
            if not self._host_ok():
                return self._enviar(403, b"proibido", "text/plain")
            url = urlparse(self.path)
            consulta = parse_qs(url.query)

            if metodo == "GET" and url.path == "/":
                html = (pasta / "index.html").read_text(encoding="utf-8").replace("{{TOKEN}}", token)
                return self._enviar(200, html.encode("utf-8"), "text/html; charset=utf-8")
            if metodo == "GET" and url.path in ARQUIVOS:
                nome, tipo = ARQUIVOS[url.path]
                return self._enviar(200, (pasta / nome).read_bytes(), tipo)
            if url.path.startswith("/api/"):
                token_recebido = self.headers.get("X-Token") or (consulta.get("t") or [""])[0]
                if not secrets.compare_digest(token_recebido, token):
                    return self._json({"ok": False, "erro": "não autorizado"}, 401)
                return self._api(metodo, url.path, consulta)
            self._enviar(404, b"nao encontrado", "text/plain")

        def _api(self, metodo: str, caminho: str, consulta: dict) -> None:
            vigia: Vigia = caixa["vigia"]
            if caminho == "/api/fechar" and metodo == "POST":  # enviado pela tela ao fechar a janela
                vigia.agendar_fechamento()
                return self._json({"ok": True})

            vigia.contato()
            if metodo == "GET" and caminho == "/api/estado":
                return self._json(controlador.estado(com_logs="logs" in consulta))
            if metodo == "GET" and caminho == "/api/config":
                return self._json(controlador.config())
            if metodo != "POST":
                return self._json({"ok": False, "erro": "método inválido"}, 405)

            dados = self._corpo_json()
            if caminho == "/api/config":
                controlador.salvar_config_parcial(dados)
                return self._json({"ok": True})
            if caminho == "/api/iniciar":
                ok, erro = controlador.iniciar(dados)
                return self._json({"ok": ok, "erro": erro})
            if caminho == "/api/parar":
                controlador.parar()
                return self._json({"ok": True})
            if caminho == "/api/trocar-conta":
                ok, erro = controlador.trocar_conta()
                return self._json({"ok": ok, "erro": erro})
            if caminho == "/api/resposta-conta":
                controlador.responder_conta(bool(dados.get("trocar")))
                return self._json({"ok": True})
            self._json({"ok": False, "erro": "rota inexistente"}, 404)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    httpd.daemon_threads = True
    vigia = Vigia(httpd, controlador)
    caixa["vigia"] = vigia
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    return httpd, url, vigia
