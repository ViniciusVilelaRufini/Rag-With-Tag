"""Guarda as perguntas sem resposta e os números de uso, em um arquivo SQLite local.

Privacidade: o texto da pergunta só é gravado quando ela ficou SEM boa resposta, e é
apagado depois de 90 dias. Das respondidas guardamos apenas data e contagem.
"""
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from recorte import RAIZ, radicais

PADRAO = RAIZ / "dados" / "historico.db"
DIAS = 90


class Historico:
    def __init__(self, caminho=PADRAO):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._abrir()) as db, db:
            db.execute("create table if not exists uso (quando real, respondida int, enviados int, completo int)")
            db.execute("""create table if not exists lacunas
                (chave text primary key, pergunta text, motivo text, vezes int, ultima real)""")

    def _abrir(self):
        return sqlite3.connect(self.caminho, timeout=10)

    def registrar(self, respondida, enviados=0, completo=0):
        with closing(self._abrir()) as db, db:
            db.execute("insert into uso values (?,?,?,?)", (time.time(), int(respondida), enviados, completo))

    def lacuna(self, pergunta, motivo):
        """Perguntas iguais, a menos de acento, plural e pontuação, contam juntas."""
        pergunta = pergunta.strip()[:500]
        if not radicais(pergunta):
            return
        with closing(self._abrir()) as db, db:
            db.execute("""insert into lacunas values (?,?,?,1,?) on conflict(chave) do update
                set vezes = vezes + 1, ultima = excluded.ultima, motivo = excluded.motivo""",
                (radicais(pergunta), pergunta, motivo, time.time()))

    def lacunas(self):
        with closing(self._abrir()) as db, db:
            db.execute("delete from lacunas where ultima < ?", (time.time() - DIAS * 86400,))
            linhas = db.execute("select chave, pergunta, motivo, vezes, ultima from lacunas order by vezes desc, ultima desc")
            return [dict(zip(("chave", "pergunta", "motivo", "vezes", "ultima"), linha)) for linha in linhas]

    def resolver(self, chave):
        with closing(self._abrir()) as db, db:
            db.execute("delete from lacunas where chave = ?", (chave,))

    def resumo(self, dias=30):
        with closing(self._abrir()) as db:
            total, boas, enviados, completo = db.execute(
                """select count(*), coalesce(sum(respondida),0), coalesce(sum(enviados),0), coalesce(sum(completo),0)
                   from uso where quando > ?""", (time.time() - dias * 86400,)).fetchone()
        return {"dias": dias, "perguntas": total, "respondidas": boas, "enviados": enviados, "completo": completo}
