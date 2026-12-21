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
from empresas import Central  # noqa: E402

ACERVO = recorte.carregar(RAIZ / "exemplo")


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

    def test_nota_vai_e_volta_igual(self):
        for titulo, palavras, conteudo in (("Simples", [], "a"), ("Taxa: 10% / mês?", ["d'água", 'o "x"', "a\\b"], "---\ntags: z\n---\n# fim")):
            tema = {"titulo": titulo, "tags": ["X_Y"], "palavras": palavras, "status": "INATIVO", "conteudo": conteudo, "extras": ["created: 2026-01-01"]}
            nome = recorte.nome_de_arquivo(titulo)
            self.assertEqual(recorte.ler_nota(recorte.escrever_nota(tema, nome), nome), tema)

    def test_le_o_que_o_obsidian_escreve(self):
        nota = recorte.ler_nota('---\ntags: [Convênio, "a b"]\naliases:\n  - x\npalavras: plano, guia\n---\nTexto', "T")
        self.assertEqual((nota["tags"], nota["palavras"], nota["status"], nota["extras"]),
                         (["CONVENIO", "A_B"], ["plano", "guia"], "ATIVO", ["aliases:", "  - x"]))

    def test_nome_de_arquivo_seguro(self):
        for titulo in ("../../fora", "CON", "a/b\\c", "...", "x" * 300):
            nome = recorte.nome_de_arquivo(titulo)
            self.assertTrue(nome and Path(nome).name == nome and len(nome) <= 90 and nome.upper() != "CON", titulo)

    def test_nota_com_defeito_nao_derruba_as_outras(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "boa.md").write_text("---\ntags: [A]\n---\nok", encoding="utf-8")
            Path(d, "rascunho.md").write_text("sem propriedades", encoding="utf-8")
            Path(d, ".obsidian").mkdir()
            Path(d, ".obsidian", "x.md").write_text("ignorar", encoding="utf-8")
            temas, problemas = recorte.ler_pasta(d)
            self.assertEqual(([t["titulo"] for t in temas], [p["arquivo"] for p in problemas]), (["boa"], ["rascunho.md"]))


class PainelHTTP(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.dir = Path(pasta.name)
        self.central = Central(self.dir)
        self.s = self.abrir()
        self.cookie = ""

    def abrir(self, **k):
        s = painel.Servidor(self.central, 0, **k)
        threading.Thread(target=s.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return s

    def pedir(self, caminho, corpo=None, cabecalhos=None, servidor=None):
        c = http.client.HTTPConnection("127.0.0.1", (servidor or self.s).server_port, timeout=20)
        dados = corpo if corpo is None or isinstance(corpo, bytes) else json.dumps(corpo)
        c.request("GET" if corpo is None else "POST", caminho, dados, {"X-Painel": "1", "Cookie": self.cookie, **(cabecalhos or {})})
        r = c.getresponse()
        texto = r.read()
        if r.getheader("Set-Cookie"):
            self.cookie = r.getheader("Set-Cookie").split(";")[0]
        c.close()
        return r.status, json.loads(texto) if "json" in r.getheader("Content-Type") else texto

    def criar(self, nome="Clínica Alfa", senha="gestor-alfa"):
        self.assertEqual(self.pedir("/api/criar", {"empresa": nome, "senha": senha})[0], 200)
        return self.central.achar(nome)

    def salvar(self, **k):
        return self.pedir("/api/temas", {"titulo": "Wi-Fi", "etiquetas": "internet", "palavras": "wifi", "conteudo": "No balcão.", **k})

    def api(self, rota, corpo, chave, **k):
        return self.pedir("/v1/" + rota, corpo, {"Authorization": f"Bearer {chave}"}, **k)

    # -------------------------------------------------------- acesso
    def test_portas_fechadas_sem_senha(self):
        self.criar()
        self.cookie = ""
        for (metodo, rota), (papel, _) in painel.ROTAS.items():
            if papel:
                self.assertEqual(self.pedir(rota, None if metodo == "GET" else {})[0], 401, rota)

    def test_equipe_so_pergunta(self):
        self.criar()
        self.assertEqual(self.pedir("/api/geral", {"senha_equipe": "equipe-123"})[0], 200)
        self.cookie = ""
        self.assertEqual(self.pedir("/api/entrar", {"senha": "equipe-123"})[0], 200)
        self.assertEqual(self.pedir("/api/perguntar", {"pergunta": "convênio"})[1]["situacao"], "procedimento")
        self.assertEqual(self.pedir("/api/criar", {"empresa": "Outra", "senha": "gestor-123"})[0], 403)
        for (metodo, rota), (papel, _) in painel.ROTAS.items():
            if papel == "gestor":
                self.assertEqual(self.pedir(rota, None if metodo == "GET" else {})[0], 403, rota)

    def test_nao_aceita_outro_site_nem_empresa_sem_gestor(self):
        self.criar()
        self.assertEqual(self.pedir("/api/temas", {}, {"X-Painel": ""})[0], 403)
        self.assertEqual(self.pedir("/", None, {"Host": "site-malicioso.com"})[0], 403)
        self.cookie = ""
        self.assertEqual(self.pedir("/api/criar", {"empresa": "Invasora", "senha": "invasor-123"})[0], 403)

    def test_limite_de_tentativas(self):
        self.criar()
        self.assertEqual([self.pedir("/api/entrar", {"senha": "errada"})[0] for _ in range(6)], [401] * 5 + [429])

    def test_senhas_iguais_ou_curtas(self):
        self.criar()
        for senha in ("curta", "gestor-alfa"):
            self.assertEqual(self.pedir("/api/geral", {"senha_equipe": senha})[0], 400)

    # ------------------------------------------------- várias empresas
    def test_empresas_isoladas(self):
        alfa = self.criar()
        self.salvar(conteudo="segredo da Alfa")
        cookie_alfa, chave_alfa = self.cookie, alfa.criar_chave("crm")
        self.pedir("/api/perguntar", {"pergunta": "pergunta secreta da alfa"})
        beta = self.criar("Clínica Beta", "gestor-beta")
        self.salvar(conteudo="material da Beta")
        chave_beta = beta.criar_chave("crm")
        for rota in ("/api/temas", "/api/lacunas", "/api/config", "/api/acervo.md"):
            self.assertNotIn("alfa", str(self.pedir(rota)[1]).lower().replace(str(self.dir).lower(), ""), rota)
        self.assertEqual(self.pedir("/api/perguntar", {"pergunta": "wifi"})[1]["temas"][0]["conteudo"], "material da Beta")
        self.assertIn("segredo da Alfa", self.api("perguntar", {"pergunta": "wifi"}, chave_alfa)[1]["resposta"])
        self.assertIn("material da Beta", self.api("perguntar", {"pergunta": "wifi"}, chave_beta)[1]["resposta"])
        # um tema da Alfa não pode ser editado de dentro da Beta, nem por caminho
        for arquivo in ("../clinica-alfa/Wi-Fi.md", str(alfa.pasta / "Wi-Fi.md")):
            self.assertEqual(self.salvar(arquivo=arquivo, versao="x")[0], 409)
        self.cookie = cookie_alfa
        self.assertEqual(self.pedir("/api/perguntar", {"pergunta": "wifi"})[1]["temas"][0]["conteudo"], "segredo da Alfa")

    def test_entrar_com_varias_empresas(self):
        self.criar()
        self.criar("Clínica Beta", "gestor-beta")
        self.assertEqual(self.pedir("/api/criar", {"empresa": "clinica  BETA", "senha": "gestor-123"})[0], 409)
        self.cookie = ""
        self.assertEqual(self.pedir("/api/entrar", {"empresa": "clinica beta", "senha": "gestor-beta"})[0], 200)
        self.assertEqual(self.pedir("/api/estado")[1]["empresa"], "Clínica Beta")
        self.cookie = ""
        erros = [self.pedir("/api/entrar", {"empresa": e, "senha": "gestor-beta"}) for e in ("Clínica Alfa", "Inexistente")]
        self.assertEqual(erros[0], erros[1])  # não revela quais empresas existem
        self.assertNotIn("Alfa", str(self.pedir("/api/estado")[1]))

    def test_dados_continuam_depois_de_reabrir(self):
        self.criar()
        self.salvar()
        reaberta = Central(self.dir)
        self.assertEqual(reaberta.achar("Clínica Alfa").perguntar("wifi")["temas"][0]["titulo"], "Wi-Fi")

    # ---------------------------------------------------------- temas
    def test_ciclo_da_pergunta_sem_resposta(self):
        self.criar()
        for pergunta in ("Tem wifi?", "tem WIFI"):
            self.assertEqual(self.pedir("/api/perguntar", {"pergunta": pergunta})[1]["situacao"], "recusada")
        self.assertEqual([x["vezes"] for x in self.pedir("/api/lacunas")[1]["lacunas"]], [2])
        self.assertEqual(self.salvar()[0], 200)
        self.assertEqual(self.pedir("/api/perguntar", {"pergunta": "tem wifi?"})[1]["temas"][0]["conteudo"], "No balcão.")
        self.assertEqual(self.pedir("/api/lacunas")[1]["lacunas"], [])

    def test_editar_renomear_e_apagar(self):
        empresa = self.criar()
        (empresa.pasta / "Wi-Fi.md").write_text("---\ncreated: 2026\ntags: [internet]\n---\nA", encoding="utf-8")
        tema = next(t for t in self.pedir("/api/temas")[1]["temas"] if t["titulo"] == "Wi-Fi")
        quem = {"arquivo": tema["arquivo"], "versao": tema["versao"]}
        self.assertEqual(self.salvar(titulo="Rede/Internet", **quem)[0], 200)
        nota = (empresa.pasta / "Rede Internet.md").read_text(encoding="utf-8")
        self.assertIn('titulo: "Rede/Internet"', nota)
        self.assertIn("created: 2026", nota)  # propriedade de fora preservada
        self.assertFalse((empresa.pasta / "Wi-Fi.md").exists())
        self.assertEqual(self.salvar(**quem)[0], 409)  # edição sobre versão antiga
        novo = next(t for t in self.pedir("/api/temas")[1]["temas"] if t["titulo"] == "Rede/Internet")
        self.assertEqual(self.pedir("/api/apagar", {"arquivo": novo["arquivo"], "versao": novo["versao"]})[0], 200)
        self.assertEqual(len(list((empresa.dados / "copias").iterdir())), 2)

    def test_titulos_iguais_nao_se_sobrescrevem(self):
        empresa = self.criar()
        self.salvar()
        self.salvar(conteudo="Outro.")
        self.assertEqual(sorted(p.name for p in empresa.pasta.glob("Wi-Fi*")), ["Wi-Fi 2.md", "Wi-Fi.md"])

    def test_importar_planilha_do_excel(self):
        empresa = self.criar()
        self.assertEqual(self.pedir("/api/importar", "Título;Etiquetas;Texto\r\nFérias;RH;Avisar com 30 dias.\r\n".encode("cp1252"))[1], {"importados": 1})
        antes = sorted(empresa.pasta.iterdir())
        codigo, r = self.pedir("/api/importar", b"Titulo;Etiquetas;Texto\nA;X;ok\nB;;sem etiqueta\n")
        self.assertEqual((codigo, "Linha 3" in r["erro"], sorted(empresa.pasta.iterdir())), (400, True, antes))

    # ------------------------------------------------------------- IA
    def test_chave_de_api_nao_vaza(self):
        empresa = self.criar()
        with mock.patch.object(modelos, "completar", return_value="ok"):
            self.assertEqual(self.pedir("/api/ia", {"provedor": "openai", "chave": "sk-segredo", "modelo": "m"})[0], 200)
        self.assertNotIn("sk-segredo", json.dumps(self.pedir("/api/config")[1]))
        # trocar o endereço não pode levar a chave antiga junto
        self.assertEqual(empresa.ler_ia({"provedor": "outro", "endereco": "https://outro.com/v1", "modelo": "m"})["chave"], "")

    def test_ia_fora_do_ar_mostra_o_procedimento(self):
        self.criar().config["ia"] = {"provedor": "openai", "modelo": "m"}
        with mock.patch.object(modelos, "completar", side_effect=modelos.ErroDoModelo("fora do ar")):
            r = self.pedir("/api/perguntar", {"pergunta": "convênio"})[1]
            self.assertEqual((r["situacao"], bool(r["aviso"])), ("procedimento", True))
            self.assertEqual(self.pedir("/api/perguntar", {"pergunta": "jogo"})[0], 502)

    # -------------------------------------------- CRM e outros sistemas
    def test_api_exige_chave_e_ela_pode_ser_revogada(self):
        self.criar()
        r = self.pedir("/api/chave", {"nome": "CRM"})[1]
        self.assertNotIn(r["chave"], json.dumps(self.pedir("/api/config")[1]))
        self.assertNotIn(r["chave"], (self.dir / "dados/clinica-alfa/config.json").read_text(encoding="utf-8"))
        self.assertEqual(self.api("perguntar", {"pergunta": "convênio"}, r["chave"])[0], 200)
        for errada in ("", "rag_errada"):
            self.assertEqual(self.api("perguntar", {"pergunta": "convênio"}, errada)[0], 401)
        self.assertEqual(self.pedir("/v1/perguntar", {"pergunta": "convênio"})[0], 401)  # estar no painel não vale
        self.pedir("/api/apagar-chave", {"id": r["chaves"][0]["id"]})
        self.assertEqual(self.api("perguntar", {"pergunta": "convênio"}, r["chave"])[0], 401)

    def test_api_so_api_nao_mostra_o_painel(self):
        chave, so_api = self.criar().criar_chave("x"), self.abrir(so_api=True)
        for rota in ("/", "/api/estado", "/api/config"):
            self.assertEqual(self.pedir(rota, servidor=so_api)[0], 404)
        fora = {"Authorization": f"Bearer {chave}", "Host": "tunel.exemplo.com"}
        self.assertEqual(self.pedir("/v1/recortar", {"pergunta": "convênio"}, fora, so_api)[0], 200)

    def test_recortar_nao_chama_ia_e_devolve_so_o_trecho(self):
        empresa = self.criar()
        empresa.config["ia"], chave = {"provedor": "openai", "modelo": "m"}, empresa.criar_chave("x")
        with mock.patch.object(modelos, "completar", side_effect=AssertionError):
            r = self.api("recortar", {"pergunta": "convênio"}, chave)[1]
            self.assertEqual((r["situacao"], "carteirinha" in r["prompt"], "reembolso" in r["prompt"]), ("encontrada", True, False))
            self.assertEqual(self.api("recortar", {"pergunta": "jogo"}, chave)[1]["prompt"], "")
            self.assertEqual(self.api("recortar", {"pergunta": "x", "tags": ["financeiro"]}, chave)[1]["temas"][0]["titulo"], "Prazo de reembolso")
            self.assertEqual(self.api("recortar", {"pergunta": "x", "tags": "financeiro"}, chave)[0], 400)

    def test_compativel_com_a_openai(self):
        empresa = self.criar()
        empresa.config["ia"], chave, recebido = {"provedor": "openai", "modelo": "m"}, empresa.criar_chave("x"), []
        conversa = [{"role": "system", "content": "Seja cordial."}, {"role": "user", "content": "oi"}, {"role": "assistant", "content": "Olá!"},
                    {"role": "user", "content": [{"type": "text", "text": "Aceitam convênio?"}]}]
        with mock.patch.object(modelos, "completar", side_effect=lambda c, p, a=(): recebido.append((p, list(a))) or "Sim."):
            r = self.api("chat/completions", {"model": "gpt-x", "messages": conversa}, chave)[1]
            self.assertEqual(r["choices"][0]["message"], {"role": "assistant", "content": "Sim."})
            self.assertEqual([m["content"] for m in recebido[0][1]], ["Seja cordial.", "oi", "Olá!"])
            self.assertIn("carteirinha", recebido[0][0])
            fluxo = self.api("chat/completions", {"stream": True, "messages": conversa}, chave)[1].decode()
            self.assertTrue('"content": "Sim."' in fluxo and fluxo.endswith("data: [DONE]\n\n"))
        self.assertEqual(self.api("chat/completions", {"messages": []}, chave)[0], 400)


class Instalador(unittest.TestCase):
    def test_preserva_outros_conectores_e_desfaz(self):
        with tempfile.TemporaryDirectory() as d:
            arquivo = Path(d) / "claude_desktop_config.json"
            original = {"tema": "escuro", "mcpServers": {"outro": {"command": "x"}}}
            arquivo.write_text(json.dumps(original), encoding="utf-8")
            instalar.alterar_configuracao(Path(d), "rag-alfa", {"command": "y"})
            servidores = json.loads(arquivo.read_text(encoding="utf-8"))["mcpServers"]
            self.assertEqual(servidores, {"outro": {"command": "x"}, "rag-alfa": {"command": "y"}})
            instalar.alterar_configuracao(Path(d), "rag-alfa", None)
            self.assertEqual(json.loads(arquivo.read_text(encoding="utf-8")), original)

    def test_nao_toca_em_json_quebrado(self):
        with tempfile.TemporaryDirectory() as d:
            arquivo = Path(d) / "claude_desktop_config.json"
            arquivo.write_text("{quebrado", encoding="utf-8")
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                instalar.alterar_configuracao(Path(d), "rag-alfa", {"command": "y"})
            self.assertEqual(arquivo.read_text(encoding="utf-8"), "{quebrado")


if __name__ == "__main__":
    unittest.main()
