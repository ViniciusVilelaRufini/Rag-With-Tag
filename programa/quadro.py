"""O quadro de tarefas (Kanban) de uma empresa, em um arquivo SQLite local.

Cada cartão mostra o procedimento da empresa que vale para ele. Quem encontra é o mesmo
recorte por etiqueta das perguntas, sem IA e sem custo.
"""
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import contratos
import recorte

COLUNAS = ("fazer", "ia", "fazendo", "feito")
DIAS_FEITO = 30  # os concluídos há mais tempo saem da tela, mas continuam guardados
CAMPOS = ("id", "titulo", "descricao", "tags", "responsavel", "prazo", "coluna", "versao", "mudou", "situacao", "resposta", "aviso", "origem",
          "contrato", "nivel", "criada", "comecou", "concluida", "conferencia")


class Quadro:
    def __init__(self, caminho):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._abrir()) as db, db:
            db.execute("""create table if not exists tarefas (id integer primary key autoincrement, titulo text, descricao text,
                tags text, responsavel text, prazo text, coluna text, versao integer default 1, mudou real, ordem real)""")
            existentes = {c[1] for c in db.execute("pragma table_info(tarefas)")}
            for coluna in ("situacao", "resposta", "aviso", "origem"):  # quadros criados antes da coluna da IA
                if coluna not in existentes:
                    db.execute(f"alter table tarefas add column {coluna} text not null default ''")
            for coluna, tipo in (("contrato", "text not null default ''"), ("nivel", "text not null default ''"), ("criada", "real"), ("comecou", "real"),
                                 ("concluida", "real"), ("conferencia", "text not null default ''")):  # e antes dos contratos
                if coluna not in existentes:
                    db.execute(f"alter table tarefas add column {coluna} {tipo}")

    def _abrir(self):
        return sqlite3.connect(self.caminho, timeout=10)

    def listar(self):
        limite = time.time() - DIAS_FEITO * 86400
        with closing(self._abrir()) as db:
            linhas = db.execute(f"select {', '.join(CAMPOS)} from tarefas where coluna <> 'feito' or mudou > ? order by ordem, id", (limite,)).fetchall()
            antigas = db.execute("select count(*) from tarefas where coluna = 'feito' and mudou <= ?", (limite,)).fetchone()[0]
        tarefas = [dict(zip(CAMPOS, linha)) for linha in linhas]
        for t in tarefas:
            t["tags"] = json.loads(t["tags"])
        return tarefas, antigas

    def criar(self, dados):
        with closing(self._abrir()) as db, db:
            cursor = db.execute("""insert into tarefas (titulo, descricao, tags, responsavel, prazo, coluna, mudou, contrato, nivel, criada, comecou, concluida, situacao, ordem)
                values (:titulo, :descricao, :tags, :responsavel, :prazo, :coluna, :agora, :contrato, :nivel, :agora,
                        case when :coluna in ('fazendo', 'feito') then :agora end, case :coluna when 'feito' then :agora end, case :coluna when 'ia' then 'pendente' else '' end,
                        (select coalesce(max(ordem), 0) + 1 from tarefas where coluna = :coluna))""",
                {"contrato": "", "nivel": "", **dados, "tags": json.dumps(dados["tags"], ensure_ascii=False), "agora": time.time()})
            return cursor.lastrowid

    def editar(self, identificador, versao, dados):
        """False se outra pessoa mudou ou apagou o cartão desde que ele foi aberto."""
        with closing(self._abrir()) as db, db:
            # Mudou o chamado? A resposta antiga não serve mais, e a IA responde de novo
            return db.execute("""update tarefas set
                situacao = case when coluna = 'ia' and (titulo <> :titulo or descricao <> :descricao or tags <> :tags) then 'pendente' else situacao end,
                resposta = coalesce(:resposta, resposta), titulo = :titulo, descricao = :descricao, tags = :tags, responsavel = :responsavel,
                contrato = coalesce(:contrato, contrato), nivel = coalesce(:nivel, nivel), prazo = :prazo, versao = versao + 1 where id = :id and versao = :versao""",
                {"resposta": None, "contrato": None, "nivel": None, **dados, "tags": json.dumps(dados["tags"], ensure_ascii=False), "id": identificador, "versao": versao}).rowcount > 0

    # --------------------------------------------------- a coluna da IA
    def pendente(self):
        """O próximo chamado que a IA precisa responder."""
        with closing(self._abrir()) as db:
            linha = db.execute("select id, titulo, descricao, tags, versao, contrato from tarefas where coluna = 'ia' and situacao = 'pendente' order by mudou, id limit 1").fetchone()
        return {**dict(zip(("id", "titulo", "descricao", "tags", "versao", "contrato"), linha)), "tags": json.loads(linha[3])} if linha else None

    def responder(self, tarefa, situacao, resposta, aviso, origem=()):
        """Só grava se ninguém mexeu no chamado enquanto a IA escrevia. origem: as etiquetas de cada tema usado."""
        with closing(self._abrir()) as db, db:
            db.execute("""update tarefas set situacao = ?, resposta = ?, aviso = ?, origem = ?, versao = versao + 1
                where id = ? and versao = ? and coluna = 'ia' and situacao = 'pendente'""", (situacao, resposta, aviso, json.dumps([list(t) for t in origem], ensure_ascii=False), tarefa["id"], tarefa["versao"]))

    def guardar_resposta(self, identificador, resposta, origem):
        """A resposta veio do chat. Fica no cartão para alguém conferir e copiar."""
        with closing(self._abrir()) as db, db:
            return db.execute("update tarefas set situacao = 'respondida', resposta = ?, aviso = '', origem = ?, versao = versao + 1 where id = ?",
                              (resposta, json.dumps([list(t) for t in origem], ensure_ascii=False), identificador)).rowcount > 0

    def guardar_conferencia(self, identificador, conferencia):
        """O que a conferência com o contrato achou. Não conta como mudança do cartão."""
        with closing(self._abrir()) as db, db:
            db.execute("update tarefas set conferencia = ? where id = ?", (json.dumps(conferencia, ensure_ascii=False) if conferencia else "", identificador))

    def refazer(self, identificador):
        with closing(self._abrir()) as db, db:
            return db.execute("update tarefas set situacao = 'pendente', versao = versao + 1 where id = ? and coluna = 'ia'", (identificador,)).rowcount > 0

    def ler(self, identificador):
        with closing(self._abrir()) as db:
            linha = db.execute(f"select {', '.join(CAMPOS)} from tarefas where id = ?", (identificador,)).fetchone()
        return {**dict(zip(CAMPOS, linha)), "tags": json.loads(linha[3])} if linha else None

    def mover(self, identificador, coluna, antes=None):
        """Põe o cartão antes de outro ou, sem dizer qual, no fim da coluna. False se ele não existe mais."""
        with closing(self._abrir()) as db, db:
            db.execute("begin immediate")  # duas pessoas arrastando ao mesmo tempo não embaralham a ordem
            atual = db.execute("select coluna from tarefas where id = ?", (identificador,)).fetchone()
            if not atual:
                return False
            ordem = [i for (i,) in db.execute("select id from tarefas where coluna = ? and id <> ? order by ordem, id", (coluna, identificador))]
            ordem.insert(ordem.index(antes) if antes in ordem else len(ordem), identificador)
            db.executemany("update tarefas set ordem = ? where id = ?", [(n, i) for n, i in enumerate(ordem, 1)])
            if atual[0] != coluna:
                db.execute("""update tarefas set versao = versao + (:coluna = 'ia' or situacao = 'pendente'), mudou = :agora, coluna = :coluna,
                    comecou = case when :coluna in ('fazendo', 'feito') then coalesce(comecou, :agora) else comecou end, concluida = case :coluna when 'feito' then :agora end,
                    situacao = case when :coluna = 'ia' then 'pendente' when situacao = 'pendente' then '' else situacao end where id = :id""",
                    {"coluna": coluna, "agora": time.time(), "id": identificador})
            return True

    def apagar(self, identificador):
        with closing(self._abrir()) as db, db:
            db.execute("delete from tarefas where id = ?", (identificador,))


def procedimentos(acervo, tarefa):
    """Os temas que valem para o cartão. A etiqueta escolhida pela pessoa define o escopo;
    o texto do cartão só refina dentro dele."""
    acervo = contratos.sem_contratos(acervo)  # o contrato aparece à parte, não como procedimento
    texto = f"{tarefa['titulo']} {tarefa['descricao']}"
    if tarefa["tags"]:
        acervo = [t for t in recorte.ativos(acervo) if set(tarefa["tags"]) & set(t["tags"])]
    achados = [t for t, _ in recorte.encontrar(acervo, texto)] or [t for t, _ in recorte.encontrar_pelo_titulo(acervo, texto)]
    if tarefa["tags"]:  # a própria etiqueta escrita no texto não ajuda a separar um tema do outro
        return (achados or acervo)[:recorte.LIMITE]
    return achados
