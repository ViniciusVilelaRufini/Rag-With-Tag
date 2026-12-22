"""Gera a pasta ia/ e o índice do README, para usar os temas prontos só com o link do repositório.

  python programa/gerar_ia.py

Rode depois de mudar algo em programa/padroes, ia/roteiro.md ou ia/criar-temas.md. Os testes avisam se esquecer.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recorte  # noqa: E402

PASTA = recorte.RAIZ / "ia"
REPOSITORIO = "ViniciusVilelaRufini/Rag-With-Tag"
LINK = f"https://github.com/{REPOSITORIO}"
PAGINA = f"{LINK}/blob/main"  # no mesmo site do README: há assistentes que não seguem links para outro site
CRU = f"https://raw.githubusercontent.com/{REPOSITORIO}/main"
INICIO, FIM = "<!-- indice:inicio (gerado por programa/gerar_ia.py) -->", "<!-- indice:fim -->"
QUANDO = {
    "LGPD": "dados pessoais, privacidade, consentimento, vazamento, pedido do cliente sobre os próprios dados, ANPD",
    "REFORMA_TRIBUTARIA": "CBS, IBS, Imposto Seletivo, calculadora da Receita Federal, Simples Nacional na reforma",
    "DANFSE": "PDF da nota fiscal de serviço eletrônica (NFS-e)",
}


def gavetas():
    temas = [t for pacote in sorted((recorte.RAIZ / "programa" / "padroes").iterdir()) if pacote.is_dir() for t in recorte.carregar(pacote)]
    temas.sort(key=lambda t: recorte.sem_acento(t["titulo"]).lower())  # a ordem dos arquivos muda de um sistema para outro
    return {tag: [t for t in recorte.ativos(temas) if tag in t["tags"]] for tag in QUANDO} | {t: None for t in recorte.etiquetas(temas) if t not in QUANDO}


def nome(tag):
    return tag.lower().replace("_", "-") + ".md"


def indice(todas):
    linhas = ["| Etiqueta | Abra quando a pergunta falar de | Temas | Arquivo |", "|---|---|---|---|"]
    for tag, temas in todas.items():
        linhas.append(f"| `{tag}` | {QUANDO[tag]} | {'; '.join(t['titulo'] for t in temas)} | [{nome(tag)}]({PAGINA}/ia/{nome(tag)}) |")
    return "\n".join(linhas)


def gerar():
    """{caminho relativo: texto} de tudo o que é gerado."""
    todas = gavetas()
    sem_descricao = [tag for tag, temas in todas.items() if temas is None]
    if sem_descricao:
        sys.exit(f"Descreva em QUANDO as etiquetas novas: {', '.join(sem_descricao)}")
    roteiro, criar = ((PASTA / f).read_text(encoding="utf-8").strip() for f in ("roteiro.md", "criar-temas.md"))
    tabela, saida, corpos = indice(todas), {}, []
    for tag, temas in todas.items():
        corpo = recorte.exportar(temas, f"Gaveta {tag}").strip()
        corpos.append(corpo)
        saida[f"ia/{nome(tag)}"] = f"{corpo}\n\n---\n\nResponda só com o que está escrito aqui e cite o título do tema e a fonte dele. Índice das outras gavetas: {LINK}#para-o-assistente-de-ia\n"
    saida["ia/tudo.md"] = "\n\n---\n\n".join([
        "# RAG with TAG em um arquivo só\n\nAnexe este arquivo a uma conversa ou a um Projeto do Claude ou do ChatGPT e pergunte. Não precisa instalar nada.",
        roteiro.replace("abra só o arquivo dela no índice", "leia só a parte dela, mais abaixo neste arquivo"), criar, *corpos]) + "\n"
    saida["llms.txt"] = (f"# RAG with TAG\n\n> Temas prontos e um método para uma IA responder só com o que está escrito, separado por etiquetas. Uso com ou sem instalação.\n\n"
                         f"## Comece aqui\n\n- [Roteiro para o assistente]({CRU}/ia/roteiro.md): como responder usando as gavetas\n- [Criar os temas de uma empresa na conversa]({CRU}/ia/criar-temas.md)\n"
                         f"- [Tudo em um arquivo]({CRU}/ia/tudo.md)\n\n## Gavetas\n\n"
                         + "\n".join(f"- [{tag}]({CRU}/ia/{nome(tag)}): {QUANDO[tag]}" for tag in todas)
                         + f"\n\n## Opcional\n\n- [Painel instalável]({CRU}/docs/usar-o-painel.md)\n- [Integração com CRM]({CRU}/docs/integrar-crm.md)\n")
    leiame = (recorte.RAIZ / "README.md").read_text(encoding="utf-8")
    antes, resto = leiame.split(INICIO)
    saida["README.md"] = f"{antes}{INICIO}\n{tabela}\n{resto[resto.index(FIM):]}"
    return saida


if __name__ == "__main__":
    for caminho, texto in gerar().items():
        (recorte.RAIZ / caminho).write_text(texto, encoding="utf-8", newline="\n")
        print(caminho)
