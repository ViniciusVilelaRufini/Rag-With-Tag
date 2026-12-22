"""Conector MCP: entrega o recorte por etiqueta ao Claude, ao ChatGPT ou a outro cliente.

  python servidor_mcp.py clinica-aurora          # local
  python servidor_mcp.py clinica-aurora --http   # http://127.0.0.1:8000/mcp

Cada servidor atende UMA empresa, definida aqui. O modelo não consegue trocá-la.
A pasta é relida a cada consulta: as mudanças feitas no painel valem na hora.

ATENÇÃO: o modo --http NÃO tem autenticação. Não publique dados reais com ele.
"""
import atexit
import os
import sys
import threading
import time
from pathlib import Path

from mcp.server import MCPServer

import recorte
from historico import Historico

argumentos = [a for a in sys.argv[1:] if a != "--http"]
if len(argumentos) != 1:
    sys.exit("Uso: python servidor_mcp.py <empresa> [--http]")
EMPRESA = argumentos[0]
TEMAS = recorte.EMPRESAS / EMPRESA
if not EMPRESA or Path(EMPRESA).name != EMPRESA or not TEMAS.is_dir():
    disponiveis = ", ".join(sorted(p.name for p in recorte.EMPRESAS.glob("*") if p.is_dir())) or "nenhuma"
    sys.exit(f"Empresa não encontrada: {EMPRESA}. Disponíveis: {disponiveis}")

historico = Historico(recorte.RAIZ / "dados" / EMPRESA / "historico.db")


class Sinal:
    """Mostra ao painel que o Claude está com este conector aberto: a data do arquivo é o último
    sinal de vida, e o conteúdo é a hora da última consulta."""

    INTERVALO = 20

    def __init__(self, arquivo):
        self.arquivo = arquivo

    def _tentar(self, acao):
        try:  # o sinal nunca pode atrapalhar uma resposta
            acao()
        except OSError:
            pass

    def ligar(self):
        def pulsar():
            while True:
                self._tentar(self.arquivo.touch)
                time.sleep(self.INTERVALO)
        threading.Thread(target=pulsar, daemon=True).start()
        atexit.register(self._tentar, lambda: os.utime(self.arquivo, (0, 0)))

    def consulta(self):
        self._tentar(lambda: self.arquivo.write_text(str(int(time.time())), encoding="utf-8"))


sinal = Sinal(recorte.RAIZ / "dados" / EMPRESA / "conector.txt")
servidor = MCPServer(
    "rag-with-tag",
    instructions=(
        "Para perguntas sobre os procedimentos da empresa, chame listar_etiquetas, escolha as que "
        "correspondem à pergunta e chame buscar_conhecimento. Responda só com o material devolvido. "
        "Se nenhuma etiqueta corresponder, ou se o material não responder à pergunta, chame "
        f"registrar_sem_resposta e responda: {recorte.RECUSA}"
    ),
)


@servidor.tool()
def listar_etiquetas() -> str:
    """Lista as etiquetas da empresa e os temas de cada uma."""
    sinal.consulta()
    acervo = recorte.ativos(recorte.carregar(TEMAS))
    return "\n".join(
        f"{tag}: {'; '.join(t['titulo'] for t in acervo if tag in t['tags'])}" for tag in recorte.etiquetas(acervo)
    )


@servidor.tool()
def buscar_conhecimento(tags: list[str]) -> str:
    """Devolve os procedimentos da empresa que têm ao menos uma das etiquetas informadas."""
    sinal.consulta()
    temas = recorte.buscar(recorte.carregar(TEMAS), tags)
    if not temas:
        return recorte.RECUSA
    vizinhos = recorte.relacionados(recorte.carregar(TEMAS), temas)
    return recorte.material(temas) + ("\n\nSe isto não bastar, há temas relacionados: " + "; ".join(
        f"{t['titulo']} [{', '.join(t['tags'])}]" for t, _ in vizinhos) + ". Busque pela etiqueta." if vizinhos else "")


@servidor.tool()
def registrar_sem_resposta(pergunta: str) -> str:
    """Anota uma pergunta que os procedimentos não cobrem, para o gestor cadastrar o tema.
    Não inclua nomes, documentos nem outros dados pessoais."""
    historico.lacuna(pergunta, "sem tema")
    return "Anotado."


if __name__ == "__main__":
    sinal.ligar()
    servidor.run("streamable-http" if "--http" in sys.argv else "stdio")
