"""Conector MCP: entrega o recorte por etiqueta ao Claude, ao ChatGPT ou a outro cliente MCP.

  EMPRESA=clinica-alfa python3 servidor_mcp.py          # local (Claude Desktop, Claude Code)
  EMPRESA=clinica-alfa python3 servidor_mcp.py --http   # http://127.0.0.1:8000/mcp

A empresa vem do ambiente do servidor. O modelo não a escolhe e não consegue trocá-la.

ATENÇÃO: o modo --http NÃO tem autenticação. Use só com os dados de exemplo.
"""
import os
import sys

from mcp.server import MCPServer

import recorte

EMPRESA = os.environ.get("EMPRESA", "")
if EMPRESA not in recorte.ACERVO:
    sys.exit(f"Defina EMPRESA com um destes valores: {', '.join(recorte.ACERVO)}")

servidor = MCPServer(
    "rag-with-tag",
    instructions=(
        "Para perguntas sobre os procedimentos da empresa, chame listar_temas, escolha os temas que "
        "correspondem à pergunta e chame buscar_conhecimento. Responda só com o material devolvido. "
        f"Se nenhum tema corresponder ou a busca voltar vazia, responda: {recorte.RECUSA}"
    ),
)


@servidor.tool()
def listar_temas() -> list[str]:
    """Lista as etiquetas (temas) ativas da empresa."""
    return recorte.temas_ativos(EMPRESA)


@servidor.tool()
def buscar_conhecimento(tags: list[str]) -> str:
    """Devolve os procedimentos da empresa que têm ao menos uma das etiquetas informadas."""
    trechos = recorte.recuperar(EMPRESA, tags)
    if not trechos:
        return recorte.RECUSA
    return "\n\n".join(f"[{', '.join(t['tags'])}] {t['titulo']}\n{t['conteudo']}" for t in trechos)


if __name__ == "__main__":
    servidor.run("streamable-http" if "--http" in sys.argv else "stdio")
