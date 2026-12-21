"""Conector MCP: entrega o recorte por etiqueta ao Claude, ao ChatGPT ou a outro cliente.

  python servidor_mcp.py ../acervo/minha-empresa.md          # local
  python servidor_mcp.py ../acervo/minha-empresa.md --http   # http://127.0.0.1:8000/mcp

Cada servidor atende UM acervo, definido aqui. O modelo não consegue trocá-lo.
O arquivo é relido a cada consulta: mudanças feitas no painel valem na hora.

ATENÇÃO: o modo --http NÃO tem autenticação. Não publique dados reais com ele.
"""
import sys

from mcp.server import MCPServer

import recorte
from historico import Historico

argumentos = [a for a in sys.argv[1:] if a != "--http"]
if len(argumentos) != 1:
    sys.exit("Uso: python servidor_mcp.py <acervo.md> [--http]")
ACERVO = argumentos[0]
try:
    recorte.carregar(ACERVO)
except (OSError, recorte.AcervoInvalido) as erro:
    sys.exit(f"Não consegui ler o acervo {ACERVO}:\n{erro}")

historico = Historico()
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
    acervo = recorte.ativos(recorte.carregar(ACERVO))
    return "\n".join(
        f"{tag}: {'; '.join(t['titulo'] for t in acervo if tag in t['tags'])}" for tag in recorte.etiquetas(acervo)
    )


@servidor.tool()
def buscar_conhecimento(tags: list[str]) -> str:
    """Devolve os procedimentos da empresa que têm ao menos uma das etiquetas informadas."""
    temas = recorte.buscar(recorte.carregar(ACERVO), tags)
    return recorte.material(temas) if temas else recorte.RECUSA


@servidor.tool()
def registrar_sem_resposta(pergunta: str) -> str:
    """Anota uma pergunta que os procedimentos não cobrem, para o gestor cadastrar o tema.
    Não inclua nomes, documentos nem outros dados pessoais."""
    historico.lacuna(pergunta, "sem tema")
    return "Anotado."


if __name__ == "__main__":
    servidor.run("streamable-http" if "--http" in sys.argv else "stdio")
