"""Controla a tarefa em andamento e expõe o estado para a tela (via servidor)."""

import queue
import threading

from . import motor, utils
from .config import carregar_config, salvar_config
from .utils import PARAR, Interrompido, log

MODOS = ("dividir", "alternar")


def _numero(valor, nome: str, minimo: int, maximo: int) -> int:
    try:
        n = int(valor)
    except (TypeError, ValueError):
        raise ValueError(f"{nome} precisa ser um número inteiro.") from None
    if not minimo <= n <= maximo:
        raise ValueError(f"{nome} deve estar entre {minimo} e {maximo}.")
    return n


def validar(dados: dict) -> dict:
    """Confere o que veio da tela e devolve os parâmetros prontos para o motor."""
    brutos = [str(x).strip() for x in (dados.get("links") or [])][:3]
    if not any(brutos):
        raise ValueError("Cole pelo menos um link de postagem.")

    links: list[str] = []
    rotulos: dict[str, str] = {}
    for i, link in enumerate(brutos):
        if not link:
            continue
        if not link.lower().startswith(("http://", "https://")):
            raise ValueError(f"O link {i + 1} precisa começar com https://")
        if link not in rotulos:  # link repetido é ignorado
            links.append(link)
            rotulos[link] = f"Link {i + 1}"

    modo = dados.get("modo", "dividir")
    if modo not in MODOS:
        raise ValueError("Escolha como distribuir os compartilhamentos.")

    limite = _numero(dados.get("limite"), "O limite diário", 1, 1000)
    pausa_min = _numero(dados.get("pausa_min"), "O intervalo mínimo", 1, 3600)
    pausa_max = max(_numero(dados.get("pausa_max"), "O intervalo máximo", 1, 3600), pausa_min)

    return {
        "links": links,
        "rotulos": rotulos,
        "modo": modo,
        "limite": limite,
        "pausa_min": pausa_min,
        "pausa_max": pausa_max,
        "atualizar": bool(dados.get("atualizar_grupos")),
        "config": {"links": brutos, "modo": modo, "limite": limite, "pausa_min": pausa_min, "pausa_max": pausa_max},
    }


class Controlador:
    def __init__(self) -> None:
        self.fase = "ocioso"  # ocioso | login | executando | saindo | concluido | parado | erro
        self.feitos = 0
        self.limite = 0
        self.pergunta: dict | None = None  # preenchido enquanto espera "trocar de conta?"
        self._resposta: "queue.Queue[bool]" = queue.Queue()
        self._thread: threading.Thread | None = None
        self._trava = threading.Lock()

    # ---------------- leitura ----------------
    @property
    def rodando(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def estado(self, com_logs: bool = False) -> dict:
        dados = {
            "fase": self.fase,
            "rodando": self.rodando,
            "feitos": self.feitos,
            "limite": self.limite,
            "mensagem": utils.ultima_mensagem(),
            "pergunta": self.pergunta,
        }
        if com_logs:
            dados["logs"] = utils.ultimas_linhas(80)
        return dados

    def config(self) -> dict:
        return carregar_config()

    def salvar_config_parcial(self, dados: dict) -> None:
        """Guarda as opções da tela mesmo sem iniciar (ignora valores inválidos)."""
        cfg = carregar_config()
        links = dados.get("links")
        if isinstance(links, list):
            lista = [str(x) for x in links][:3]
            cfg["links"] = lista + [""] * (3 - len(lista))
        if dados.get("modo") in MODOS:
            cfg["modo"] = dados["modo"]
        for chave, nome, minimo, maximo in (("limite", "", 1, 1000), ("pausa_min", "", 1, 3600), ("pausa_max", "", 1, 3600)):
            try:
                cfg[chave] = _numero(dados.get(chave), nome, minimo, maximo)
            except ValueError:
                pass
        salvar_config(cfg)

    # ---------------- ações ----------------
    def iniciar(self, dados: dict) -> tuple[bool, str]:
        with self._trava:
            if self.rodando:
                return False, "Já existe uma tarefa em andamento."
            try:
                p = validar(dados)
            except ValueError as e:
                return False, str(e)

            salvar_config(p["config"])
            self.feitos, self.limite = 0, p["limite"]

            def tarefa() -> None:
                motor.executar(
                    p["links"], p["rotulos"], p["modo"], p["limite"], p["pausa_min"], p["pausa_max"],
                    p["atualizar"], self._progresso, self._perguntar_trocar, self._mudar_fase,
                )

            self._rodar(tarefa, fase_inicial="login", fase_final="concluido")
            return True, ""

    def trocar_conta(self) -> tuple[bool, str]:
        with self._trava:
            if self.rodando:
                return False, "Aguarde a tarefa atual terminar ou clique em Parar."
            self._rodar(motor.sair_da_conta, fase_inicial="saindo", fase_final="ocioso")
            return True, ""

    def parar(self) -> None:
        if self.rodando:
            PARAR.set()
            log("Parando... aguarde alguns segundos.")

    def responder_conta(self, trocar: bool) -> None:
        if self.pergunta is not None:
            self._resposta.put(bool(trocar))

    def encerrar(self) -> None:
        """Chamado quando a janela é fechada."""
        PARAR.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    # ---------------- internos ----------------
    def _rodar(self, funcao, fase_inicial: str, fase_final: str) -> None:
        PARAR.clear()
        self.fase = fase_inicial

        def tarefa() -> None:
            utils.manter_acordado(True)  # o computador não suspende durante a tarefa
            try:
                funcao()
                self.fase = fase_final
            except Interrompido:
                log("⏹ Parado pelo usuário.")
                self.fase = "parado"
            except Exception as e:  # noqa: BLE001
                log(f"✖ Erro: {e}")
                self.fase = "erro"
            finally:
                utils.manter_acordado(False)
                self.pergunta = None

        self._thread = threading.Thread(target=tarefa, daemon=True)
        self._thread.start()

    def _mudar_fase(self, fase: str) -> None:
        self.fase = fase

    def _progresso(self, feitos: int, limite: int) -> None:
        self.feitos, self.limite = feitos, limite

    def _perguntar_trocar(self, feitos: int, limite: int) -> bool:
        """Roda na thread de trabalho: mostra a pergunta na tela e espera a resposta."""
        while not self._resposta.empty():
            self._resposta.get_nowait()
        self.pergunta = {"feitos": feitos, "limite": limite}
        try:
            while True:
                if PARAR.is_set():
                    raise Interrompido()
                try:
                    return self._resposta.get(timeout=0.3)
                except queue.Empty:
                    pass
        finally:
            self.pergunta = None
