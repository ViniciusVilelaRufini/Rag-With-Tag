"""Mostra o recorte por etiqueta funcionando. Rode: python3 demo.py"""
from recorte import ACERVO, montar_prompt, recuperar, responder


def tokens(texto):
    return len(texto) // 4  # aproximação grosseira; a contagem real depende do modelo


def modelo_de_mentira(prompt):
    return f"(aqui entraria a resposta do modelo, que recebeu ~{tokens(prompt)} tokens)"


CASOS = [
    ("clinica-alfa", "Quais documentos levar para o exame pelo convênio?", ["CONVENIO"]),
    ("clinica-beta", "Quais documentos levar para o exame pelo convênio?", ["CONVENIO"]),
    ("clinica-alfa", "Qual foi o resultado do jogo ontem?", ["FUTEBOL"]),
    ("clinica-alfa", "O estacionamento é gratuito?", ["ESTACIONAMENTO"]),
]

for empresa, pergunta, tags in CASOS:
    ativos = [i for i in ACERVO[empresa] if i["ativo"]]
    trechos = recuperar(empresa, tags)
    print(f"\n{empresa} | {pergunta}  {tags}")
    print(f"  acervo inteiro : {len(ativos)} trechos, ~{tokens(montar_prompt(pergunta, ativos))} tokens")
    if trechos:
        print(f"  com etiqueta   : {len(trechos)} trecho(s), ~{tokens(montar_prompt(pergunta, trechos))} tokens")
        print(f"  entrou no prompt: {trechos[0]['conteudo']}")
    print(f"  resposta       : {responder(empresa, pergunta, tags, modelo_de_mentira)}")

print("\nO acervo é minúsculo, então a economia aqui também é. Ela cresce com o tamanho do acervo.")
