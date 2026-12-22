"""Busca nos temas pelas etiquetas, sem painel, sem servidor e sem internet.

  python buscar.py "Perdi a tag do carro"      procura pelas palavras da pergunta
  python buscar.py --tags FACIAL,EQUIPAMENTOS  abre as gavetas indicadas
  python buscar.py --etiquetas                 lista as gavetas e os títulos

Usa os temas de temas/empresa. Os prontos são opcionais: acrescente --prontos lgpd,receita-federal
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recorte  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
opcoes = argparse.ArgumentParser()
opcoes.add_argument("pergunta", nargs="?", default="")
opcoes.add_argument("--tags", default="")
opcoes.add_argument("--etiquetas", action="store_true")
opcoes.add_argument("--prontos", default="", help="lgpd, receita-federal ou os dois, separados por vírgula")
opcoes.add_argument("--temas", default=str(Path(__file__).resolve().parent.parent / "temas"))
args = opcoes.parse_args()
acervo, problemas = [], []
for conjunto in ["empresa", *(x.strip() for x in args.prontos.split(",") if x.strip())]:
    pasta = Path(args.temas) / conjunto
    if not pasta.is_dir():
        if conjunto != "empresa":
            sys.exit(f"Conjunto desconhecido: {conjunto}. Use lgpd ou receita-federal.")
        continue
    temas, defeitos = recorte.ler_pasta(pasta)
    # o caminho completo distingue dois arquivos de mesmo nome em pastas diferentes
    acervo += [{**t, "arquivo": f"{conjunto}/{t['arquivo']}"} for t in temas]
    problemas += defeitos
if not acervo:
    sys.exit("Ainda não há temas da empresa. Crie o primeiro em temas/empresa ou use --prontos lgpd,receita-federal")
for p in problemas:
    print(f"(não usado: {p['arquivo']}: {'; '.join(p['erros'])})", file=sys.stderr)


def gavetas():
    return "\n".join(f"#{tag}: {'; '.join(t['titulo'] for t in recorte.ativos(acervo) if tag in t['tags'])}" for tag in recorte.etiquetas(acervo))


if args.etiquetas or not (args.pergunta or args.tags):
    print(gavetas())
    sys.exit()
if args.tags:
    achados = [(t, []) for t in recorte.buscar(acervo, [x.strip().lstrip("#") for x in args.tags.split(",")])]
else:
    achados = recorte.encontrar(acervo, args.pergunta) or recorte.encontrar_pelo_titulo(acervo, args.pergunta)
if not achados:
    print("NENHUM TEMA ENCONTRADO PELAS PALAVRAS. Gavetas que existem:\n" + gavetas())
    sys.exit()
temas = [t for t, _ in achados]
motivos = list(dict.fromkeys(m for _, ms in achados for m in ms))
if motivos:
    print("Encontrado por: " + ", ".join(motivos) + "\n")
print(recorte.material(temas))
vizinhos = recorte.relacionados(acervo, temas)
if vizinhos:
    print("\nConversa com: " + "; ".join(f"{t['titulo']} [{', '.join('#' + x for x in t['tags'])}]" for t, _ in vizinhos))
