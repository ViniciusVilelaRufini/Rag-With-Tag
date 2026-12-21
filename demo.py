"""Mostra o recorte funcionando, sem instalar nada. Rode: python3 demo.py"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "programa"))
import recorte  # noqa: E402

acervo = recorte.carregar(RAIZ / "acervo" / "exemplo.md")


def tokens(texto):
    return len(texto) // 4  # aproximação grosseira; a contagem real depende do modelo


print("Etiquetas ativas:", ", ".join(recorte.etiquetas(acervo)))
for pergunta in [
    "Quais documentos preciso levar? É pelo plano de saúde.",
    "Quero remarcar minha consulta",
    "Qual foi o resultado do jogo ontem?",
    "Tem vaga para carro?",
]:
    r = recorte.responder(acervo, pergunta)
    print(f"\n> {pergunta}")
    if r["temas"]:
        print(f"  encontrado por: {', '.join(r['motivos'])}")
        print(f"  {r['temas'][0]['titulo']}: {r['temas'][0]['conteudo']}")
        print(f"  iriam para a IA: ~{tokens(r['prompt'])} tokens, em vez de "
              f"~{tokens(recorte.montar_prompt(pergunta, recorte.ativos(acervo)))}")
    else:
        print(f"  {r['resposta']}")
print("\nA última é recusada porque o tema de estacionamento está inativo.")
print("Este acervo é minúsculo. A economia cresce com o tamanho dele.")
