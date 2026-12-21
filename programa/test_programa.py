"""Rode na raiz: python -m unittest discover programa"""
import contextlib
import http.client
import io
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "programa")]
import instalar  # noqa: E402
import modelos  # noqa: E402
import painel  # noqa: E402
import recorte  # noqa: E402

ACERVO = recorte.carregar(RAIZ / "acervo" / "exemplo.md")


def proibido(_):
    raise AssertionError("o modelo não deveria ter sido chamado")


def titulos(pergunta):
    return [t["titulo"] for t, _ in recorte.encontrar(ACERVO, pergunta)]


class Recorte(unittest.TestCase):
    def test_encontra_pela_pergunta(self):
        for pergunta, esperado in (("Aceitam PLANOS de saude?", "Documentos para convênio"), ("quero desmarcar", "Remarcação"),
                                   ("e se for adolescente?", "Menor de idade"), ("cadê minha nota fiscal", "Prazo de reembolso")):
            self.assertEqual(titulos(pergunta), [esperado], pergunta)

    def test_nao_encontra_por_pedaco_de_palavra(self):
        self.assertEqual(titulos("a guiana é bonita"), [])
        self.assertEqual(titulos("tem vaga para carro?"), [])  # tema inativo

    def test_plural(self):
        for a, b in (("convênios", "convenio"), ("remarcações", "remarcação"), ("valores", "valor"), ("exames", "exame"), ("mês", "mes")):
            self.assertEqual(recorte.radicais(a), recorte.radicais(b))

    def test_recusa_sem_ia_e_com_ia(self):
        self.assertEqual(recorte.responder(ACERVO, "e o jogo?")["resposta"], recorte.RECUSA)
        recebidos = []
        r = recorte.responder(ACERVO, "e o jogo?", lambda p: recebidos.append(p) or "FUTEBOL, NENHUMA")
        self.assertEqual(r["situacao"], "recusada")
        self.assertNotIn("carteirinha", "".join(recebidos))  # o conteúdo do acervo não saiu

    def test_ia_escolhe_etiqueta_quando_as_palavras_nao_batem(self):
        r = recorte.responder(ACERVO, "atendem unimed?", lambda p: "Convênio." if "Escolha quais" in p else "Sim.")
        self.assertEqual((r["situacao"], r["motivos"]), ("respondida", ["CONVENIO"]))

    def test_material_que_nao_cobre_vira_incompleta(self):
        self.assertEqual(recorte.responder(ACERVO, "convênio", lambda p: recorte.SEM_PROCEDIMENTO)["situacao"], "incompleta")

    def test_prompt_so_tem_o_recorte(self):
        prompt = recorte.responder(ACERVO, "convênio", tags=["CONVENIO"])["prompt"]
        self.assertIn("carteirinha", prompt)
        self.assertNotIn("reembolso", prompt)

    def test_escrever_e_ler_devolve_igual(self):
        temas = ACERVO + [{"titulo": "T", "tags": ["X"], "palavras": [], "status": "ATIVO", "conteudo": "Palavras: a\n\n# b\nStatus: c"}]
        self.assertEqual(recorte.interpretar(recorte.escrever(temas)), temas)

    def test_acervo_malfeito_diz_o_que_falta(self):
        for texto, aviso in (("## A\nStatus: ATIVO\n\nx", "Etiquetas"), ("## A\nEtiquetas: X\nStatus: SIM\n\nx", "ATIVO"),
                             ("## A\nEtiquetas: X\nStatus: ATIVO", "sem texto")):
            with self.assertRaisesRegex(recorte.AcervoInvalido, aviso):
                recorte.interpretar(texto)


class PainelHTTP(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.dir = Path(pasta.name)
        (self.dir / "a.md").write_bytes((RAIZ / "acervo" / "exemplo.md").read_bytes())
        self.p = painel.Painel(self.dir / "a.md", self.dir / "dados")
        self.s = painel.Servidor(self.p, 0)
        threading.Thread(target=self.s.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)
        self.cookie = ""

    def pedir(self, caminho, corpo=None, cabecalhos=None):
        c = http.client.HTTPConnection("127.0.0.1", self.s.server_port, timeout=20)
        dados = corpo if corpo is None or isinstance(corpo, bytes) else json.dumps(corpo)
        c.request("GET" if corpo is None else "POST", caminho, dados,
                  {"X-Painel": "1", "Cookie": self.cookie, **(cabecalhos or {})})
        r = c.getresponse()
        texto = r.read()
        if r.getheader("Set-Cookie"):
            self.cookie = r.getheader("Set-Cookie").split(";")[0]
        c.close()
        return r.status, json.loads(texto) if "json" in r.getheader("Content-Type") else texto

    def gestor(self):
        self.assertEqual(self.pedir("/api/iniciar", {"empresa": "X", "senha": "gestor-123"})[0], 200)

    def novo(self, **k):
        return {"versao": self.pedir("/api/temas")[1]["versao"], "indice": None, "titulo": "Wi-Fi", "etiquetas": "internet",
                "palavras": "wifi", "conteudo": "No balcão.", **k}

    def test_portas_fechadas_sem_senha(self):
        for (metodo, rota), (papel, _) in painel.ROTAS.items():
            if papel:
                self.assertEqual(self.pedir(rota, None if metodo == "GET" else {})[0], 401, rota)

    def test_equipe_so_pergunta(self):
        self.gestor()
        self.assertEqual(self.pedir("/api/geral", {"senha_equipe": "equipe-123"})[0], 200)
        self.cookie = ""
        self.assertEqual(self.pedir("/api/entrar", {"senha": "equipe-123"})[0], 200)
        self.assertEqual(self.pedir("/api/perguntar", {"pergunta": "convênio"})[1]["situacao"], "procedimento")
        for (metodo, rota), (papel, _) in painel.ROTAS.items():
            if papel == "gestor":
                self.assertEqual(self.pedir(rota, None if metodo == "GET" else {})[0], 403, rota)

    def test_nao_reconfigura_nem_aceita_outro_site(self):
        self.gestor()
        self.assertEqual(self.pedir("/api/iniciar", {"senha": "invasor-123"})[0], 409)
        self.assertEqual(self.pedir("/api/temas", {}, {"X-Painel": ""})[0], 403)
        self.assertEqual(self.pedir("/", None, {"Host": "site-malicioso.com"})[0], 403)

    def test_limite_de_tentativas(self):
        self.gestor()
        self.assertEqual([self.pedir("/api/entrar", {"senha": "errada"})[0] for _ in range(6)], [401] * 5 + [429])

    def test_senhas_iguais_ou_curtas(self):
        self.gestor()
        for senha in ("curta", "gestor-123"):
            self.assertEqual(self.pedir("/api/geral", {"senha_equipe": senha})[0], 400)

    def test_ciclo_da_pergunta_sem_resposta(self):
        self.gestor()
        for pergunta in ("Tem wifi?", "tem WIFI"):
            self.assertEqual(self.pedir("/api/perguntar", {"pergunta": pergunta})[1]["situacao"], "recusada")
        self.assertEqual([x["vezes"] for x in self.pedir("/api/lacunas")[1]["lacunas"]], [2])
        self.assertEqual(self.pedir("/api/temas", self.novo())[0], 200)
        self.assertEqual(self.pedir("/api/perguntar", {"pergunta": "tem wifi?"})[1]["temas"][0]["conteudo"], "No balcão.")
        self.assertEqual(self.pedir("/api/lacunas")[1]["lacunas"], [])
        self.assertEqual(len(list((self.dir / "dados" / "copias").iterdir())), 1)

    def test_edicao_simultanea_nao_sobrescreve(self):
        self.gestor()
        antigo = self.novo()
        self.assertEqual(self.pedir("/api/temas", antigo)[0], 200)
        self.assertEqual(self.pedir("/api/temas", antigo)[0], 409)

    def test_importar_planilha_do_excel(self):
        self.gestor()
        planilha = "Título;Etiquetas;Texto\r\nFérias;RH;Avisar com 30 dias.\r\n".encode("cp1252")
        self.assertEqual(self.pedir("/api/importar", planilha)[1], {"importados": 1})
        antes = (self.dir / "a.md").read_bytes()
        codigo, r = self.pedir("/api/importar", b"Titulo;Etiquetas;Texto\nA;X;ok\nB;;sem etiqueta\n")
        self.assertEqual(codigo, 400)
        self.assertIn("Linha 3", r["erro"])
        self.assertEqual((self.dir / "a.md").read_bytes(), antes)

    def test_chave_de_api_nao_vaza(self):
        self.gestor()
        with mock.patch.object(modelos, "completar", return_value="ok"):
            self.assertEqual(self.pedir("/api/ia", {"provedor": "openai", "chave": "sk-segredo", "modelo": "m"})[0], 200)
        self.assertNotIn("sk-segredo", json.dumps(self.pedir("/api/config")[1]))
        # trocar o endereço não pode levar a chave antiga junto
        self.assertEqual(self.p.ler_ia({"provedor": "outro", "endereco": "https://outro.com/v1", "modelo": "m"})["chave"], "")

    def test_ia_fora_do_ar_mostra_o_procedimento(self):
        self.gestor()
        self.p.config["ia"] = {"provedor": "openai", "modelo": "m"}
        with mock.patch.object(modelos, "completar", side_effect=modelos.ErroDoModelo("fora do ar")):
            r = self.pedir("/api/perguntar", {"pergunta": "convênio"})[1]
            self.assertEqual((r["situacao"], bool(r["aviso"])), ("procedimento", True))
            self.assertEqual(self.pedir("/api/perguntar", {"pergunta": "jogo"})[0], 502)


class Instalador(unittest.TestCase):
    def test_preserva_outros_conectores_e_desfaz(self):
        with tempfile.TemporaryDirectory() as d:
            arquivo = Path(d) / "claude_desktop_config.json"
            original = {"tema": "escuro", "mcpServers": {"outro": {"command": "x"}}}
            arquivo.write_text(json.dumps(original), encoding="utf-8")
            instalar.alterar_configuracao(Path(d), {"command": "y"})
            servidores = json.loads(arquivo.read_text(encoding="utf-8"))["mcpServers"]
            self.assertEqual(servidores, {"outro": {"command": "x"}, "rag-with-tag": {"command": "y"}})
            instalar.alterar_configuracao(Path(d), None)
            self.assertEqual(json.loads(arquivo.read_text(encoding="utf-8")), original)

    def test_nao_toca_em_json_quebrado(self):
        with tempfile.TemporaryDirectory() as d:
            arquivo = Path(d) / "claude_desktop_config.json"
            arquivo.write_text("{quebrado", encoding="utf-8")
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                instalar.alterar_configuracao(Path(d), {"command": "y"})
            self.assertEqual(arquivo.read_text(encoding="utf-8"), "{quebrado")


if __name__ == "__main__":
    unittest.main()
