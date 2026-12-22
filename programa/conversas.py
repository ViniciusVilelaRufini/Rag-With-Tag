"""As conversas de cada pessoa com o sistema. Ficam no computador da empresa, e só o dono delas as vê.

Guardam a pergunta, o texto da IA e quais temas foram usados, nunca uma cópia do tema: ao reabrir a conversa,
o tema aparece como está hoje, e some se a pessoa perdeu o acesso ao setor.
"""
import json
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import recorte

MAXIMO = 200          # conversas guardadas por pessoa; as mais antigas saem
DIAS_SEM_DONO = 2     # quem entra com a senha geral da equipe só tem a conversa enquanto a sessão dura

CORTESIAS = {
    "Oi! Sobre qual assunto da empresa você quer saber?": r"(oi+|ola|opa|e ai|bom dia|boa tarde|boa noite|hello|hi)( (tudo bem|tudo bom|td bem|pessoal|gente|tudo certo))?|tudo (bem|bom)",
    "De nada! Se precisar de outra coisa, é só perguntar.": r"(muito )?(obrigad[oa]|brigad[oa]|valeu|vlw|obg)( (muito|demais|pela ajuda))?",
    "Certo. Se precisar de outra coisa, é só perguntar.": r"ok|okay|certo|entendi|beleza|blz|perfeito|show|otimo|tchau|ate mais|ate logo|ok obrigad[oa]",
}


def cortesia(texto):
    """A resposta para um cumprimento ou agradecimento, que não é pergunta nem vira lacuna."""
    limpo = re.sub(r"[^a-z ]+", " ", recorte.sem_acento(texto).lower())
    limpo = " ".join(limpo.split())
    return next((resposta for resposta, padrao in CORTESIAS.items() if re.fullmatch(padrao, limpo)), "")


# Palavras de quem conversa sobre a conversa, sem citar assunto nenhum
SEM_ASSUNTO = frozenset(recorte.radicais(
    "o a e os as um uma de do da em no na com so uma duas tres poucas palavras me mim pra para por que oque qual quais quanto quantos como sobre isso isto disso nisso aqui ai la eu voce vc vcs voces tu ele ela tem ter ha "
    "fala fale fales falar falando conta conte contar diz diga dizer mais continua continue continuar prossiga detalhe detalhes detalha detalhar detalhado informacao informacoes info "
    "sabe saber saberia consegue conseguiria pode poderia faz fazer ajuda ajudar ajudaria responde responder pergunto perguntar assunto assuntos tema temas topico topicos lista liste listar "
    "mostra mostre mostrar quero queria gostaria preciso alguma algum coisa coisas algo outra outras outro outros tudo todos todas melhor simples facil jeito forma resume resuma resumo resumir resumido "
    "explica explique explicar explicacao entendi nao ainda so ok entao agora menu opcoes opcao funciona exemplo exemplos entender curto curta frase linhas").split())


def intencao(texto):
    """"mais", "resumo" ou "assuntos" quando a pessoa fala da própria conversa; "" quando é uma pergunta de verdade."""
    palavras = {p for p in recorte.radicais(texto).split() if not p.isdigit()}
    if not palavras or palavras - SEM_ASSUNTO:
        return ""
    tem = lambda lista: bool(palavras & set(recorte.radicais(lista).split()))  # noqa: E731
    if tem("resume resuma resumo resumir resumido explica explique explicar explicacao simples entendi entender curto curta"):
        return "resumo"
    if tem("mais continua continue continuar prossiga detalhe detalhes detalha detalhar detalhado"):
        return "mais"
    return "assuntos" if tem("fala fale falar sabe saber consegue pode faz fazer ajuda ajudar responde responder perguntar assunto assuntos tema temas lista liste listar mostra mostrar menu opcoes tudo funciona") else ""


PEDE_INTERNET = re.compile(
    r"\b(mand|envi|pass|mostr|quer|ach|busc|procur|encontr|traz|coloc|forne|me d[ae]|cade)\w*\b.{0,50}\b(links?|urls?|sites?|imagens?|imagem|fotos?|internet|google)\b"
    r"|^(e )?(os? |as? )?(links?|imagens?|fotos?)\b|\bpesquis\w+ .{0,30}\b(internet|google|web)\b|\bonde (eu )?(posso )?compr\w+|\b(na|da) internet\b")


def pede_internet(texto):
    """A pessoa quer algo que os temas quase nunca têm: links, fotos, onde comprar."""
    return bool(PEDE_INTERNET.search(" ".join(recorte.sem_acento(texto).lower().split())))


class Conversas:
    def __init__(self, caminho):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._abrir()) as db, db:
            db.execute("create table if not exists conversas (id integer primary key autoincrement, dono text, titulo text, mudou real)")
            db.execute("""create table if not exists mensagens (id integer primary key autoincrement, conversa integer, pergunta text, situacao text,
                resposta text, temas text, dados text, quando real)""")
            db.execute("create index if not exists da_conversa on mensagens (conversa)")

    def _abrir(self):
        return sqlite3.connect(self.caminho, timeout=10)

    @staticmethod
    def _apagar(db, condicao, valores):
        db.execute(f"delete from mensagens where conversa in (select id from conversas where {condicao})", valores)
        db.execute(f"delete from conversas where {condicao}", valores)

    def listar(self, dono):
        with closing(self._abrir()) as db:
            return [dict(zip(("id", "titulo", "mudou"), x)) for x in db.execute("select id, titulo, mudou from conversas where dono = ? order by mudou desc", (dono,))]

    def existe(self, dono, conversa):
        with closing(self._abrir()) as db:
            return db.execute("select 1 from conversas where id = ? and dono = ?", (conversa, dono)).fetchone() is not None

    def ler_dados(self, dono, mensagem):
        """O que acompanha uma mensagem desta pessoa, ou None."""
        with closing(self._abrir()) as db:
            achou = db.execute("select m.dados from mensagens m join conversas c on c.id = m.conversa where m.id = ? and c.dono = ?", (mensagem, dono)).fetchone()
        return json.loads(achou[0]) if achou else None

    def imagens(self, dono=None, conversa=None):
        """Os nomes das imagens guardadas: de todos, de uma pessoa ou de uma conversa dela."""
        with closing(self._abrir()) as db:
            linhas = db.execute("""select m.dados from mensagens m join conversas c on c.id = m.conversa
                where m.dados like '%"imagens"%' and (? is null or c.dono = ?) and (? is null or c.id = ?)""", (dono, dono, conversa, conversa)).fetchall()
        return {nome for x in linhas for nome in json.loads(x[0]).get("imagens", ())}

    def ler(self, dono, conversa, ultimas=100):
        with closing(self._abrir()) as db:
            linhas = db.execute("""select m.id, m.pergunta, m.situacao, m.resposta, m.temas, m.dados, m.quando from mensagens m join conversas c on c.id = m.conversa
                where c.id = ? and c.dono = ? order by m.id desc limit ?""", (conversa, dono, ultimas)).fetchall()
        return [{**json.loads(x[5]), "id": x[0], "pergunta": x[1], "situacao": x[2], "resposta": x[3], "guardados": json.loads(x[4]), "quando": x[6]} for x in reversed(linhas)]

    def anotar(self, dono, conversa, pergunta, r):
        """Guarda a mensagem, criando a conversa se for a primeira. Devolve (conversa, mensagem)."""
        agora = time.time()
        titulo = " ".join((r["cartao"]["titulo"] if r.get("cartao") else pergunta).split())[:80]
        with closing(self._abrir()) as db, db:
            if conversa is None:
                conversa = db.execute("insert into conversas (dono, titulo, mudou) values (?, ?, ?)", (dono, titulo, agora)).lastrowid
                self._apagar(db, "dono = ? and id not in (select id from conversas where dono = ? order by mudou desc limit ?)", (dono, dono, MAXIMO))
                self._apagar(db, "dono like 'sessao:%' and mudou < ?", (agora - DIAS_SEM_DONO * 86400,))
            elif r["situacao"] != "conversa":  # começou com "bom dia": o nome passa a ser a primeira pergunta
                db.execute("""update conversas set titulo = ? where id = ? and not exists (select 1 from mensagens where conversa = conversas.id and situacao <> 'conversa')""",
                           (titulo, conversa))
            db.execute("update conversas set mudou = ? where id = ?", (agora, conversa))
            mensagem = db.execute("insert into mensagens (conversa, pergunta, situacao, resposta, temas, dados, quando) values (?, ?, ?, ?, ?, ?, ?)",
                                  (conversa, pergunta, *self._valores(r), agora)).lastrowid
        return conversa, mensagem

    def trocar(self, dono, mensagem, r):
        """A pessoa mostrou qual era o tema certo: a mensagem passa a mostrar essa resposta."""
        with closing(self._abrir()) as db, db:
            db.execute("update mensagens set situacao = ?, resposta = ?, temas = ?, dados = ? where id = ? and conversa in (select id from conversas where dono = ?)",
                       (*self._valores(r), mensagem, dono))

    @staticmethod
    def _valores(r):
        dados = {k: r[k] for k in ("motivos", "enviados", "completo", "seguindo", "apontado", "opcoes", "intencao", "cartao", "imagens", "leitura", "fontes", "origem", "herdou", "buscou") if r.get(k)}
        temas = [{"arquivo": t["arquivo"], "tags": t["tags"]} for t in r["temas"]]
        return r["situacao"], r["resposta"], json.dumps(temas, ensure_ascii=False), json.dumps(dados, ensure_ascii=False)

    def apagar(self, dono, conversa):
        with closing(self._abrir()) as db, db:
            self._apagar(db, "id = ? and dono = ?", (conversa, dono))

    def apagar_de(self, dono):
        with closing(self._abrir()) as db, db:
            self._apagar(db, "dono = ?", (dono,))
