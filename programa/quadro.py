"""O quadro de tarefas (Kanban) de uma empresa, em um arquivo SQLite local.

Cada cartão mostra o procedimento da empresa que vale para ele. Quem encontra é o mesmo
recorte por etiqueta das perguntas, sem IA e sem custo.
"""
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import recorte

COLUNAS = ("fazer", "fazendo", "feito")
DIAS_FEITO = 30  # os concluídos há mais tempo saem da tela, mas continuam guardados
CAMPOS = ("id", "titulo", "descricao", "tags", "responsavel", "prazo", "coluna", "versao", "mudou")


class Quadro:
    def __init__(self, caminho):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._abrir()) as db, db:
            db.execute("""create table if not exists tarefas (id integer primary key autoincrement, titulo text, descricao text,
                tags text, responsavel text, prazo text, coluna text, versao integer default 1, mudou real, ordem real)""")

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
            cursor = db.execute("""insert into tarefas (titulo, descricao, tags, responsavel, prazo, coluna, mudou, ordem)
                values (:titulo, :descricao, :tags, :responsavel, :prazo, :coluna, :agora,
                        (select coalesce(max(ordem), 0) + 1 from tarefas where coluna = :coluna))""",
                {**dados, "tags": json.dumps(dados["tags"], ensure_ascii=False), "agora": time.time()})
            return cursor.lastrowid

    def editar(self, identificador, versao, dados):
        """False se outra pessoa mudou ou apagou o cartão desde que ele foi aberto."""
        with closing(self._abrir()) as db, db:
            return db.execute("""update tarefas set titulo = :titulo, descricao = :descricao, tags = :tags, responsavel = :responsavel,
                prazo = :prazo, versao = versao + 1 where id = :id and versao = :versao""",
                {**dados, "tags": json.dumps(dados["tags"], ensure_ascii=False), "id": identificador, "versao": versao}).rowcount > 0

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
                db.execute("update tarefas set coluna = ?, mudou = ? where id = ?", (coluna, time.time(), identificador))
            return True

    def apagar(self, identificador):
        with closing(self._abrir()) as db, db:
            db.execute("delete from tarefas where id = ?", (identificador,))


def procedimentos(acervo, tarefa):
    """Os temas que valem para o cartão. A etiqueta escolhida pela pessoa define o escopo;
    o texto do cartão só refina dentro dele."""
    texto = f"{tarefa['titulo']} {tarefa['descricao']}"
    if tarefa["tags"]:
        acervo = [t for t in recorte.ativos(acervo) if set(tarefa["tags"]) & set(t["tags"])]
    achados = [t for t, _ in recorte.encontrar(acervo, texto)] or [t for t, _ in recorte.encontrar_pelo_titulo(acervo, texto)]
    if tarefa["tags"]:  # a própria etiqueta escrita no texto não ajuda a separar um tema do outro
        return (achados or acervo)[:recorte.LIMITE]
    return achados
