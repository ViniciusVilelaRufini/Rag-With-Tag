"""Conector MCP deste computador: entrega o recorte por etiqueta ao aplicativo do Claude ou a outro cliente.

  python servidor_mcp.py clinica-aurora

Cada servidor atende UMA empresa, definida aqui. O modelo não consegue trocá-la.
A pasta é relida a cada consulta: as mudanças feitas no painel valem na hora.

Ele só conversa com programas deste computador e vê todos os temas, porque quem o liga é o gestor.
Para o Claude e o ChatGPT na web, com login por pessoa, use servidor_web.py.
"""
import atexit
import os
import sys
import threading
import time
from pathlib import Path

from mcp.server import MCPServer

import ferramentas
import recorte
from historico import Historico

if len(sys.argv) != 2:
    sys.exit("Uso: python servidor_mcp.py <empresa>")
EMPRESA = sys.argv[1]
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
servidor = MCPServer("rag-with-tag", instructions=ferramentas.INSTRUCOES)


def contexto():
    sinal.consulta()
    return recorte.carregar(TEMAS), historico


ferramentas.registrar(servidor, contexto)

if __name__ == "__main__":
    sinal.ligar()
    servidor.run("stdio")
