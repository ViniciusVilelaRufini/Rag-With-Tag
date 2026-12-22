"""Os comandos /rag, sem painel, sem servidor e sem internet.

  rag.py perguntar "Perdi a tag do carro"   os temas que respondem
  rag.py etiqueta FACIAL                    abre uma gaveta
  rag.py etiquetas                          lista as gavetas
  rag.py explicar "Tag e placa"             um tema, suas etiquetas e com quem conversa
  rag.py caminho "Senha" "Terminal"         como um tema chega ao outro
  rag.py mapa [arquivo.html]                desenho interativo dos temas e das etiquetas
  rag.py revisar                            o que falta arrumar nos temas
  rag.py exportar [arquivo.md]              tudo em um arquivo, para um Projeto
  rag.py prontos lgpd|receita-federal|todos|nenhum
"""
import heapq
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recorte  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
TEMAS = Path(__file__).resolve().parent.parent / "temas"
LIGADOS = TEMAS / "prontos-ligados.txt"
PRONTOS = ("lgpd", "receita-federal")


def ligados():
    return [p for p in PRONTOS if LIGADOS.exists() and p in LIGADOS.read_text(encoding="utf-8").split()]


def carregar(prontos):
    acervo, defeitos = [], []
    for conjunto in ["empresa", *prontos]:
        if (TEMAS / conjunto).is_dir():
            temas, erros = recorte.ler_pasta(TEMAS / conjunto)
            # a pasta no nome distingue dois arquivos iguais em conjuntos diferentes
            acervo += [{**t, "arquivo": f"{conjunto}/{t['arquivo']}", "extras": t["extras"] + ([] if conjunto == "empresa" else ["padrao: skill"])} for t in temas]
            defeitos += erros
    return acervo, defeitos


def com_cerquilha(tags):
    return " ".join("#" + t for t in tags)


def gavetas(acervo):
    vivos = recorte.ativos(acervo)
    return "\n".join(f"#{tag}: {'; '.join(t['titulo'] for t in vivos if tag in t['tags'])}" for tag in recorte.etiquetas(acervo))


def vizinhos(acervo, temas, limite=3):
    return "\n".join(f"- {t['titulo']}, por {com_cerquilha(comuns) or 'uma ligação no texto'}" for t, comuns in recorte.relacionados(acervo, temas, limite))


def achar(acervo, nome):
    """O tema pelo título, por parte dele ou pelas palavras. Na dúvida, mostra as opções e para."""
    vivos, alvo = recorte.ativos(acervo), recorte.sem_acento(nome).lower().strip()
    for grupo in ([t for t in vivos if recorte.mesmo_titulo(t["titulo"], nome)], [t for t in vivos if alvo and alvo in recorte.sem_acento(t["titulo"]).lower()],
                  [t for t, _ in recorte.encontrar(acervo, nome)], [t for t, _ in recorte.encontrar_pelo_titulo(acervo, nome)]):
        if len(grupo) == 1:
            return grupo[0]
        if grupo:
            sys.exit(f"Qual destes é “{nome}”?\n" + "\n".join("- " + t["titulo"] for t in grupo))
    sys.exit(f"Nenhum tema se parece com “{nome}”. Gavetas:\n{gavetas(acervo)}")


def perguntar(acervo, texto):
    achados = recorte.achar(acervo, texto)
    if not achados:
        return "NENHUM TEMA ENCONTRADO PELAS PALAVRAS. Gavetas que existem:\n" + gavetas(acervo)
    temas = [t for t, _ in achados]
    perto = vizinhos(acervo, temas)
    return (f"Encontrado por: {', '.join(dict.fromkeys(m for _, ms in achados for m in ms))}\n\n{recorte.material(temas)}" + (f"\n\nConversa com:\n{perto}" if perto else ""))


def etiqueta(acervo, tags):
    temas = recorte.buscar(acervo, [x.strip().lstrip("#") for x in tags.replace(",", " ").split()])
    return recorte.material(temas) if temas else "Esta gaveta não existe. Gavetas:\n" + gavetas(acervo)


def explicar(acervo, nome):
    t = achar(acervo, nome)
    return (f"{t['titulo']}\nEtiquetas: {com_cerquilha(t['tags'])}\nTambém encontrado por: {', '.join(t['palavras']) or 'nenhuma palavra cadastrada'}\n\n"
            f"{recorte.sem_ligacoes(t['conteudo'])}\n\nConversa com:\n{vizinhos(acervo, [t], 8) or '- nenhum tema ainda'}")


def caminho(acervo, de, para):
    """O caminho mais curto. Entre dois de mesmo tamanho, o que passa pelas etiquetas mais específicas."""
    a, b, vivos = achar(acervo, de), achar(acervo, para), recorte.ativos(acervo)
    if a is b:
        return "É o mesmo tema: " + a["titulo"]
    por_arquivo, fila, visto = {t["arquivo"]: t for t in vivos}, [(0, a["arquivo"], [])], set()
    while fila:
        custo, atual, passos = heapq.heappop(fila)
        if atual in visto:
            continue
        visto.add(atual)
        if atual == b["arquivo"]:
            return "\n".join([a["titulo"], *(f"  por {com_cerquilha(tags) or 'uma ligação no texto'}\n{titulo}" for titulo, tags in passos)]) + f"\n\n{len(passos)} passo" + "s" * (len(passos) > 1)
        for t, tags in recorte.relacionados(vivos, [por_arquivo[atual]], len(vivos)):
            if t["arquivo"] not in visto:
                comum = min((sum(x in v["tags"] for v in vivos) for x in tags), default=1)
                heapq.heappush(fila, (custo + 1 + comum / (10 * len(vivos)), t["arquivo"], [*passos, (t["titulo"], tags)]))
    return f"“{a['titulo']}” e “{b['titulo']}” não conversam. Dê a eles uma etiqueta em comum."


def resumo(acervo):
    vivos = recorte.ativos(acervo)
    contagem = sorted(((sum(tag in t["tags"] for t in vivos), tag) for tag in recorte.etiquetas(acervo)), key=lambda x: (-x[0], x[1]))
    sos = [t["titulo"] for t in vivos if not recorte.relacionados(vivos, [t], 1)]
    pontes = sorted(vivos, key=lambda t: -len(t["tags"]))[:3]
    return (f"{len(vivos)} temas e {len(contagem)} etiquetas\nEtiquetas que mais ligam: {', '.join(f'#{tag} ({n})' for n, tag in contagem[:5])}\n"
            f"Temas com mais etiquetas: {'; '.join(t['titulo'] for t in pontes)}\nTemas que não conversam com ninguém: {'; '.join(sos) or 'nenhum'}")


def mapa(acervo, destino):
    vivos = recorte.ativos(acervo)
    dados = {"temas": [{"titulo": t["titulo"], "tags": t["tags"], "texto": recorte.sem_ligacoes(t["conteudo"])} for t in vivos]}
    modelo = Path(__file__).with_name("mapa.html").read_text(encoding="utf-8")
    Path(destino).write_text(modelo.replace("/*DADOS*/null", json.dumps(dados, ensure_ascii=False).replace("<", "\\u003c")), encoding="utf-8")
    return f"{resumo(acervo)}\n\nMapa gravado em {Path(destino).resolve()}"


def revisar(acervo, defeitos):
    vivos, avisos = recorte.ativos(acervo), []
    for d in defeitos:
        avisos.append(f"{d['arquivo']} não está sendo usado: {'; '.join(d['erros'])}")
    donos = {}
    for t in vivos:
        if not t["palavras"]:
            avisos.append(f"{t['titulo']}: sem outros jeitos de perguntar. A pergunta pode não chegar nele.")
        if not recorte.relacionados(vivos, [t], 1):
            avisos.append(f"{t['titulo']}: não conversa com nenhum tema. Falta uma etiqueta em comum.")
        for p in t["palavras"]:
            donos.setdefault(recorte.radicais(p), {})[t["titulo"]] = p
    for usos in donos.values():
        if len(usos) > 1:
            avisos.append(f"“{next(iter(usos.values()))}” leva a mais de um tema: {'; '.join(usos)}.")
    avisos += [f"{t['titulo']}: inativo, não é usado." for t in acervo if t not in vivos]
    return "\n".join("- " + a for a in avisos) or "Tudo certo com os temas."


def escolher_prontos(nomes):
    escolha = PRONTOS if "todos" in nomes else [] if "nenhum" in nomes else [n for n in nomes if n in PRONTOS]
    if not escolha and "nenhum" not in nomes:
        return f"Ligados agora: {', '.join(ligados()) or 'nenhum'}. Opções: {', '.join(PRONTOS)}, todos ou nenhum."
    LIGADOS.write_text("\n".join(escolha), encoding="utf-8")
    return "Temas prontos ligados: " + (", ".join(escolha) or "nenhum")


def principal(argumentos):
    prontos = ligados()
    if "--prontos" in argumentos:  # só para esta consulta
        i = argumentos.index("--prontos")
        prontos = [p for p in PRONTOS if p in ",".join(argumentos[i + 1:i + 2]).split(",")]
        argumentos = argumentos[:i] + argumentos[i + 2:]
    comando, resto = (argumentos[0].lstrip("/").lower() if argumentos else "ajuda"), argumentos[1:]
    if comando == "prontos":
        return escolher_prontos([x.lower() for x in resto])
    if comando in ("ajuda", "help"):
        return __doc__.strip()
    acervo, defeitos = carregar(prontos)
    if comando == "revisar" and (acervo or defeitos):
        return revisar(acervo, defeitos)
    if not acervo:
        return "Ainda não há temas da empresa. Crie o primeiro com /rag novo, ou ligue os prontos com /rag prontos lgpd."
    texto = " ".join(resto)
    if comando == "etiquetas":
        return gavetas(acervo)
    if comando == "caminho":
        return caminho(acervo, *resto) if len(resto) == 2 else 'Use: caminho "um tema" "outro tema"'
    if comando == "mapa":
        return mapa(acervo, resto[0] if resto else "mapa.html")
    if comando == "exportar":
        destino = Path(resto[0] if resto else "temas.md")
        destino.write_text(recorte.exportar(acervo, "Temas"), encoding="utf-8")
        return f"{len(acervo)} temas gravados em {destino.resolve()}"
    acoes = {"perguntar": perguntar, "etiqueta": etiqueta, "explicar": explicar}
    if comando in acoes:
        return acoes[comando](acervo, texto) if texto else f"Escreva algo depois de {comando}."
    return f"Não conheço o comando “{comando}”.\n\n{__doc__.strip()}"


if __name__ == "__main__":
    print(principal(sys.argv[1:]))
