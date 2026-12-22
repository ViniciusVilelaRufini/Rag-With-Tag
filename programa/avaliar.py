"""Mede a busca sem IA com perguntas reais, usando só os temas prontos.

  python programa/avaliar.py            resumo
  python programa/avaliar.py --erros    mostra o que errou
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recorte  # noqa: E402

PERGUNTAS = json.loads((Path(__file__).with_name("avaliacao") / "perguntas.json").read_text(encoding="utf-8"))
ACERVO = [{**t, "extras": ["padrao: avaliacao"]} for p in sorted(Path(__file__).with_name("padroes").iterdir()) if p.is_dir() for t in recorte.carregar(p)]


def medir():
    """{grupo: (certas, total)}, o que errou e quanto do acervo foi enviado nas certas."""
    placar, erros, envio = {}, [], []
    tudo = len(recorte.material(ACERVO))
    for grupo in ("ajuste", "prova"):
        certas = 0
        for pergunta, titulo in PERGUNTAS[grupo]:
            temas = recorte.responder(ACERVO, pergunta)["temas"]
            if titulo in [t["titulo"] for t in temas]:
                certas += 1
                envio.append(len(recorte.material(temas)) / tudo)
            else:
                erros.append((grupo, pergunta, titulo, [t["titulo"] for t in temas]))
        placar[grupo] = (certas, len(PERGUNTAS[grupo]))
    certas = 0
    for pergunta in PERGUNTAS["fora"]:
        temas = recorte.responder(ACERVO, pergunta)["temas"]
        certas += not temas
        if temas:
            erros.append(("fora", pergunta, "nenhum", [t["titulo"] for t in temas]))
    placar["fora"] = (certas, len(PERGUNTAS["fora"]))
    return placar, erros, 1 - sum(envio) / max(1, len(envio))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    placar, erros, economia = medir()
    for grupo, rotulo in (("ajuste", "Perguntas usadas no ajuste"), ("prova", "Perguntas de prova"), ("fora", "Fora do assunto, recusadas")):
        print(f"{rotulo}: {placar[grupo][0]} de {placar[grupo][1]}")
    print(f"Texto a menos enviado à IA, em relação aos {len(ACERVO)} temas prontos juntos: {economia:.0%}")
    if "--erros" in sys.argv:
        for e in erros:
            if e[0] != "prova" or "--prova" in sys.argv:
                print(*e, sep=" | ")
