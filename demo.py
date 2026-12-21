"""Mostra o recorte funcionando, sem instalar nada. Rode: python3 demo.py"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "conector"))
import recorte  # noqa: E402

acervo = recorte.carregar(RAIZ / "acervo" / "minha-empresa.md")


def tokens(texto):
    return len(texto) // 4  # aproximação grosseira; a contagem real depende do modelo


def modelo_de_mentira(prompt):
    return f"(aqui entraria a resposta do modelo, que recebeu ~{tokens(prompt)} tokens)"


print("Etiquetas ativas:", ", ".join(recorte.etiquetas(acervo)))
for pergunta, tags in [
    ("Quais documentos levar para o exame pelo convênio?", ["Convênio"]),
    ("Qual foi o resultado do jogo ontem?", ["Futebol"]),
    ("O estacionamento é gratuito?", ["Estacionamento"]),
]:
    temas = recorte.buscar(acervo, tags)
    print(f"\n{pergunta}  {tags}")
    print(f"  acervo inteiro: ~{tokens(recorte.montar_prompt(pergunta, recorte.ativos(acervo)))} tokens")
    for t in temas:
        print(f"  recorte: {t['titulo']}")
    print(f"  resposta: {recorte.responder(acervo, pergunta, tags, modelo_de_mentira)}")
print("\nEste acervo é minúsculo. A economia cresce com o tamanho do acervo.")
