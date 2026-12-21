"""Rode: python3 -m unittest"""
import unittest

from recorte import ACERVO, RECUSA, recuperar, responder


def proibido(_):
    raise AssertionError("o modelo não deveria ter sido chamado")


class Recorte(unittest.TestCase):
    def test_traz_so_o_tema(self):
        self.assertEqual([t["titulo"] for t in recuperar("clinica-alfa", ["convenio "])], ["Documentos para convênio"])

    def test_empresas_nao_se_misturam(self):
        todas = {t for i in ACERVO["clinica-alfa"] for t in i["tags"]}
        for item in recuperar("clinica-beta", todas):
            self.assertIn(item, ACERVO["clinica-beta"])

    def test_vazio_recusa_sem_chamar_o_modelo(self):
        for tags in (["FUTEBOL"], ["ESTACIONAMENTO"], []):
            self.assertEqual(responder("clinica-alfa", "?", tags, proibido), RECUSA)

    def test_prompt_contem_so_o_recorte(self):
        prompt = responder("clinica-alfa", "?", ["CONVENIO"], lambda p: p)
        self.assertIn("carteirinha", prompt)
        self.assertNotIn("reembolso", prompt)


if __name__ == "__main__":
    unittest.main()
