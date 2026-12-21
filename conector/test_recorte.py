"""Rode na raiz: python3 -m unittest discover conector"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "conector")]
import instalar  # noqa: E402
import recorte  # noqa: E402

ACERVO = recorte.carregar(RAIZ / "acervo" / "minha-empresa.md")


def proibido(_):
    raise AssertionError("o modelo não deveria ter sido chamado")


def ler(texto):
    with tempfile.TemporaryDirectory() as d:
        arquivo = Path(d) / "a.md"
        arquivo.write_text(texto, encoding="utf-8")
        return recorte.carregar(arquivo)


class Recorte(unittest.TestCase):
    def test_acento_e_maiuscula_nao_importam(self):
        for tag in ("CONVENIO", "convênio", " Convênio "):
            self.assertEqual([t["titulo"] for t in recorte.buscar(ACERVO, [tag])], ["Documentos para convênio"])

    def test_vazio_recusa_sem_chamar_o_modelo(self):
        for tags in (["FUTEBOL"], ["ESTACIONAMENTO"], [], [""]):
            self.assertEqual(recorte.responder(ACERVO, "?", tags, proibido), recorte.RECUSA)

    def test_prompt_contem_so_o_recorte(self):
        prompt = recorte.responder(ACERVO, "?", ["CONVENIO"], lambda p: p)
        self.assertIn("carteirinha", prompt)
        self.assertNotIn("reembolso", prompt)

    def test_acervo_malfeito_diz_o_que_falta(self):
        for texto, aviso in (("## A\nStatus: ATIVO\n\nx", "Etiquetas"), ("## A\nEtiquetas: X\nStatus: SIM\n\nx", "ATIVO"),
                             ("## A\nEtiquetas: X\nStatus: ATIVO", "sem texto"), ("nada", "nenhum tema")):
            with self.assertRaisesRegex(recorte.AcervoInvalido, aviso):
                ler(texto)


class Instalador(unittest.TestCase):
    def test_preserva_outros_conectores_e_desfaz(self):
        with tempfile.TemporaryDirectory() as d:
            arquivo = Path(d) / "claude_desktop_config.json"
            original = {"tema": "escuro", "mcpServers": {"outro": {"command": "x"}}}
            arquivo.write_text(json.dumps(original), encoding="utf-8")
            instalar.alterar_configuracao(Path(d), {"command": "y"})
            novo = json.loads(arquivo.read_text(encoding="utf-8"))
            self.assertEqual(novo["mcpServers"]["outro"], {"command": "x"})
            self.assertEqual(novo["mcpServers"]["rag-with-tag"], {"command": "y"})
            instalar.alterar_configuracao(Path(d), None)
            self.assertEqual(json.loads(arquivo.read_text(encoding="utf-8")), original)

    def test_nao_toca_em_json_quebrado(self):
        with tempfile.TemporaryDirectory() as d:
            arquivo = Path(d) / "claude_desktop_config.json"
            arquivo.write_text("{quebrado", encoding="utf-8")
            with self.assertRaises(SystemExit):
                instalar.alterar_configuracao(Path(d), {"command": "y"})
            self.assertEqual(arquivo.read_text(encoding="utf-8"), "{quebrado")


if __name__ == "__main__":
    unittest.main()
