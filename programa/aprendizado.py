"""O sistema aprende com o uso: quando a equipe confirma qual tema responde a uma pergunta,
as palavras daquela pergunta viram palavras relacionadas do tema.

Só aprende palavras. O texto dos procedimentos nunca é alterado sozinho. As perguntas não são
guardadas aqui, só as palavras soltas, e os votos somem depois de 90 dias.
"""
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import recorte

VOTOS = 3   # confirmações de momentos diferentes antes de aprender sozinho
CONTRAS = 2  # "não ajudou" antes de esquecer
DIAS = 90
# Palavras comuns em perguntas que não dizem o assunto, além das genéricas dos títulos
COMUNS = recorte.GENERICAS | frozenset(recorte.radicais(
    "aceita aceitam acontece agora ainda alguem alguma aqui assim ate bom boa cade chegou colocar conseguir consigo consegue coisa comigo corre "
    "deve devo deixar dizer disso dessa desse deste desta dele dela deu disse ela ele eles elas entao enviar era essa esse esta estava este estou estao "
    "existe falar falta faz faco ficar fica ficou foi funciona gente gostaria hoje amanha ontem houve havia ir la levar leva levo mandar mandou manda minha meu "
    "meus minhas nada nao nem ninguem nossa numa num obrigado oi ola olha opcao passar pegar pegou perto pois porem podemos podem precisamos precisam "
    "queria queremos receber saber seja sempre ser seria sim somente sou sao tal tambem tarde dia noite bem tem temos ter teria tinha tipo toda "
    "hora horas semana mes ano segunda terca quarta quinta sexta sabado domingo minuto cara pede pedir pediu pedindo peco chega chegam chegar chegando avisou avisar avisa liga ligar ligou ligado "
    "desliga precisa preciso volta voltou voltar lado fora dentro presa preso passa passam passou coloca coloque coloquei usem usa uso usam numero numeros novo nova mesmo mesma mesmos "
    "atende atendem trabalha trabalham abre abrir abriu abrem fecha fechar acha acho achar outro outra outros outras depois antes muito muita pouco pessoa pessoas problema ajuda ajudar "
    "aparece apareceu quebrou parou para pararam certo errado errada mudou mudar mostra tentei tento tentar nunca quase todo toda todos todas sozinho aqui rapido veio vieram "
    "trazer tudo uma vai vao vem ver vez vezes vocês voces fala faria faz fazem funcionam serve servem senhor senhora ").split())


class Aprendizado:
    def __init__(self, caminho):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._abrir()) as db, db:
            db.execute("create table if not exists votos (quem text, tema text, termo text, palavra text, quando real, primary key (quem, tema, termo))")
            db.execute("create table if not exists contras (quem text, tema text, termo text, quando real, primary key (quem, tema, termo))")
            # estado: ativa (em uso), desfeita (não ajudou) ou ignorada (o gestor recusou)
            db.execute("create table if not exists palavras (tema text, termo text, palavra text, origem text, estado text, quando real, primary key (tema, termo))")

    def _abrir(self):
        return sqlite3.connect(self.caminho, timeout=10)

    def votar(self, quem, tema, termo, palavra):
        with closing(self._abrir()) as db, db:
            db.execute("delete from votos where quando < ?", (time.time() - DIAS * 86400,))
            db.execute("insert or ignore into votos values (?,?,?,?,?)", (quem, tema, termo, palavra, time.time()))
            return db.execute("select count(*) from votos where tema = ? and termo = ?", (tema, termo)).fetchone()[0]

    def contrariar(self, quem, tema, termo):
        with closing(self._abrir()) as db, db:
            db.execute("insert or ignore into contras values (?,?,?,?)", (quem, tema, termo, time.time()))
            return db.execute("select count(*) from contras where tema = ? and termo = ?", (tema, termo)).fetchone()[0]

    def disputada(self, termo, tema):
        """A mesma palavra já foi confirmada para outro tema: sozinha, ela não decide nada."""
        with closing(self._abrir()) as db:
            return bool(db.execute("select 1 from votos where termo = ? and tema <> ? limit 1", (termo, tema)).fetchone())

    def estado(self, tema, termo):
        with closing(self._abrir()) as db:
            linha = db.execute("select estado, origem from palavras where tema = ? and termo = ?", (tema, termo)).fetchone()
        return linha or ("", "")

    def marcar(self, tema, termo, palavra, origem, estado):
        with closing(self._abrir()) as db, db:
            db.execute("insert or replace into palavras values (?,?,?,?,?,?)", (tema, termo, palavra, origem, estado, time.time()))
            db.execute("delete from votos where tema = ? and termo = ?", (tema, termo))
            db.execute("delete from contras where tema = ? and termo = ?", (tema, termo))

    def renomear(self, antigo, novo):
        with closing(self._abrir()) as db, db:
            for tabela in ("votos", "contras", "palavras"):
                db.execute(f"update or replace {tabela} set tema = ? where tema = ?", (novo, antigo))

    def listar(self):
        with closing(self._abrir()) as db:
            palavras = [dict(zip(("tema", "termo", "palavra", "origem", "estado", "quando"), x)) for x in
                        db.execute("select tema, termo, palavra, origem, estado, quando from palavras where estado <> 'ignorada' order by quando desc limit 100")]
            votos = [dict(zip(("tema", "termo", "palavra", "votos"), x)) for x in db.execute(
                "select tema, termo, min(palavra), count(*) from votos where quando >= ? group by tema, termo order by count(*) desc, max(quando) desc limit 50", (time.time() - DIAS * 86400,))]
        return palavras, votos


def palavras_da(pergunta):
    """{termo: como a pessoa escreveu}, só com o que pode indicar o assunto."""
    achadas = {}
    for palavra in "".join(c if c.isalnum() else " " for c in pergunta.lower()).split():
        termo = recorte.radicais(palavra)
        if len(termo) >= 4 and not termo.isdigit() and termo not in COMUNS:
            achadas.setdefault(termo, palavra)
    return achadas


def ja_indicam(acervo, tema):
    """Os termos que já pertencem a outros temas, em etiqueta, palavra relacionada ou título."""
    return {p for t in recorte.ativos(acervo) if t["arquivo"] != tema["arquivo"]
            for frase in [x.replace("_", " ") for x in t["tags"]] + t["palavras"] + [t["titulo"]] for p in recorte.radicais(frase).split()}


def espalhados(acervo):
    """Termos que aparecem no texto de muitos temas: "morador", em um condomínio, não diz qual é o assunto."""
    vivos, vezes = recorte.ativos(acervo), {}
    for t in vivos:
        for termo in set(recorte.radicais(f"{t['titulo']} {t['conteudo']}").split()):
            vezes[termo] = vezes.get(termo, 0) + 1
    return {termo for termo, n in vezes.items() if n > max(3, len(vivos) / 5)}


def proximos(acervo, pergunta, limite=4):
    """Temas que falam das mesmas palavras em qualquer lugar do texto, para a pessoa apontar o certo."""
    alvo = set(palavras_da(pergunta))
    notas = []
    for t in recorte.ativos(acervo):
        titulo = set(recorte.radicais(t["titulo"]).split())
        texto = set(recorte.radicais(f"{' '.join(t['palavras'])} {t['conteudo']}").split())
        nota = 2 * len(alvo & titulo) + len(alvo & texto)
        if nota:
            notas.append((nota, t))
    notas.sort(key=lambda x: (-x[0], any(e.startswith("padrao:") for e in x[1].get("extras", ()))))  # no empate, os da empresa antes
    return [t for _, t in notas[:limite]]
