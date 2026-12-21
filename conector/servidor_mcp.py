"""Conector MCP: entrega o recorte por etiqueta ao Claude, ao ChatGPT ou a outro cliente.

  python servidor_mcp.py ../acervo/minha-empresa.md          # local
  python servidor_mcp.py ../acervo/minha-empresa.md --http   # http://127.0.0.1:8000/mcp

Cada servidor atende UM acervo, definido aqui. O modelo não consegue trocá-lo.
O arquivo é relido a cada consulta: basta salvar para a mudança valer.

ATENÇÃO: o modo --http NÃO tem autenticação. Não publique dados reais com ele.
"""
import sys

from mcp.server import MCPServer

import recorte

argumentos = [a for a in sys.argv[1:] if a != "--http"]
if len(argumentos) != 1:
    sys.exit("Uso: python servidor_mcp.py <acervo.md> [--http]")
ACERVO = argumentos[0]
try:
    recorte.carregar(ACERVO)
except (OSError, recorte.AcervoInvalido) as erro:
    sys.exit(f"Não consegui ler o acervo {ACERVO}:\n{erro}")

servidor = MCPServer(
    "rag-with-tag",
    instructions=(
        "Para perguntas sobre os procedimentos da empresa, chame listar_etiquetas, escolha as que "
        "correspondem à pergunta e chame buscar_conhecimento. Responda só com o material devolvido. "
        f"Se nenhuma corresponder ou a busca voltar vazia, responda: {recorte.RECUSA}"
    ),
)


@servidor.tool()
def listar_etiquetas() -> list[str]:
    """Lista as etiquetas dos temas ativos da empresa."""
    return recorte.etiquetas(recorte.carregar(ACERVO))


@servidor.tool()
def buscar_conhecimento(tags: list[str]) -> str:
    """Devolve os procedimentos da empresa que têm ao menos uma das etiquetas informadas."""
    temas = recorte.buscar(recorte.carregar(ACERVO), tags)
    return recorte.material(temas) if temas else recorte.RECUSA


if __name__ == "__main__":
    servidor.run("streamable-http" if "--http" in sys.argv else "stdio")
