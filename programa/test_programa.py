"""Rode na raiz: python -m unittest discover programa"""
import base64
import contextlib
import http.client
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "programa")]
import imagens  # noqa: E402
import instalar  # noqa: E402
import avaliar  # noqa: E402
import contratos  # noqa: E402
import conversas  # noqa: E402
import empresas  # noqa: E402
import fontes  # noqa: E402
import gerar_ia  # noqa: E402
import modelos  # noqa: E402
import painel  # noqa: E402
import planilha  # noqa: E402
import quadro  # noqa: E402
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

    def test_titulo_so_quando_nada_mais_bate(self):
        titulos = lambda p: [t["titulo"] for t in recorte.responder(ACERVO, p)["temas"]]  # noqa: E731
        temas = [{"titulo": t, "tags": ["X"], "palavras": [], "status": s, "conteudo": "c"} for t, s in (
            ("Troca de produto", "ATIVO"), ("Prazo de troca de peças", "ATIVO"), ("Garantia", "INATIVO"))]
        achar = lambda p: [t["titulo"] for t, _ in recorte.encontrar_pelo_titulo(temas, p)]  # noqa: E731
        self.assertEqual(achar("como funciona a troca?"), ["Troca de produto", "Prazo de troca de peças"])
        self.assertEqual(achar("troca de peça com defeito"), ["Prazo de troca de peças"])
        self.assertEqual((achar("qual o prazo?"), achar("garantia"), achar("")), ([], [], []))
        self.assertEqual(titulos("Qual o resultado do jogo?"), [])
        self.assertEqual(recorte.GENERICAS, {recorte.radicais(g) for g in recorte.GENERICAS})

    def test_expressao_vale_mais_que_palavra_solta(self):
        temas = [{"titulo": t, "tags": ["X"], "palavras": p, "status": "ATIVO", "conteudo": "c"} for t, p in (
            ("Pagamento", ["dinheiro"]), ("Reembolso", ["dinheiro de volta"]))]
        self.assertEqual([t["titulo"] for t, _ in recorte.encontrar(temas, "quero meu dinheiro de volta")], ["Reembolso", "Pagamento"])

    def test_lista_de_genericas_igual_no_sql(self):
        sql = (RAIZ / "sql/instalar.sql").read_text(encoding="utf-8")
        self.assertEqual(set(sql.split("regexp_split_to_array('")[1].split("'")[0].split()), recorte.GENERICAS)

    def test_nota_vai_e_volta_igual(self):
        for titulo, palavras, conteudo in (("Simples", [], "a"), ("Taxa: 10% / mês?", ["d'água", 'o "x"', "a\\b"], "---\ntags: z\n---\n# fim")):
            tema = {"titulo": titulo, "tags": ["X_Y"], "palavras": palavras, "status": "INATIVO", "conteudo": conteudo, "extras": ["created: 2026-01-01"]}
            nome = recorte.nome_de_arquivo(titulo)
            self.assertEqual(recorte.ler_nota(recorte.escrever_nota(tema, nome), nome), tema)

    def test_le_formas_comuns_de_escrever_as_propriedades(self):
        nota = recorte.ler_nota('---\ntags: [Convênio, "a b"]\naliases:\n  - x\npalavras: plano, guia\n---\nTexto', "T")
        self.assertEqual((nota["tags"], nota["palavras"], nota["status"], nota["extras"]),
                         (["CONVENIO", "A_B"], ["plano", "guia"], "ATIVO", ["aliases:", "  - x"]))

    def test_nome_de_arquivo_seguro(self):
        for titulo in ("../../fora", "CON", "a/b\\c", "...", "x" * 300):
            nome = recorte.nome_de_arquivo(titulo)
            self.assertTrue(nome and Path(nome).name == nome and len(nome) <= 90 and nome.upper() != "CON", titulo)

    def test_mudanca_no_arquivo_vale_na_hora(self):
        with tempfile.TemporaryDirectory() as d:
            nota = Path(d, "a.md")
            for texto in ("um", "dois", "tres"):
                nota.write_text(f"---\ntags: [A]\n---\n{texto}", encoding="utf-8")
                temas = recorte.carregar(d)
                self.assertEqual(temas[0]["conteudo"], texto)
                temas[0]["tags"].append("INVASORA")  # mexer no que recebeu não afeta a próxima leitura
                self.assertEqual(recorte.carregar(d)[0]["tags"], ["A"])
            os.utime(nota, (1, 1))  # arquivo antigo: lido uma vez só
            recorte.carregar(d)
            with mock.patch.object(recorte, "ler_nota", side_effect=AssertionError):
                self.assertEqual(recorte.carregar(d)[0]["conteudo"], "tres")
            nota.unlink()
            self.assertEqual(recorte.carregar(d), [])

    def test_nota_com_defeito_nao_derruba_as_outras(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "boa.md").write_text("---\ntags: [A]\n---\nok", encoding="utf-8")
            Path(d, "rascunho.md").write_text("sem propriedades", encoding="utf-8")
            Path(d, ".oculta").mkdir()
            Path(d, ".oculta", "x.md").write_text("ignorar", encoding="utf-8")
            temas, problemas = recorte.ler_pasta(d)
            self.assertEqual(([t["titulo"] for t in temas], [p["arquivo"] for p in problemas]), (["boa"], ["rascunho.md"]))


class ComPainel(unittest.TestCase):
    PACOTES = {}  # a maior parte dos testes conta os temas da empresa, sem os que vêm prontos

    def setUp(self):
        ajuste = mock.patch.object(empresas, "PACOTES", self.PACOTES)
        ajuste.start()
        self.addCleanup(ajuste.stop)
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
        """Uma empresa com os temas de demonstração."""
        self.assertEqual(self.pedir("/api/criar", {"empresa": nome, "senha": senha, "ramo": "clínica"})[0], 200)
        empresa = self.central.achar(nome)
        for exemplo in (RAIZ / "exemplo").glob("*.md"):
            shutil.copyfile(exemplo, empresa.pasta / exemplo.name)
        return empresa

    def salvar(self, **k):
        return self.pedir("/api/temas", {"titulo": "Wi-Fi", "etiquetas": "internet", "palavras": "wifi", "conteudo": "No balcão.", **k})

    def api(self, rota, corpo, chave, **k):
        return self.pedir("/v1/" + rota, corpo, {"Authorization": f"Bearer {chave}"}, **k)


class PainelHTTP(ComPainel):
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

    def test_versao_nova_toma_o_lugar_da_antiga(self):
        self.criar()
        endereco = f"http://127.0.0.1:{self.s.server_port}"
        self.assertEqual(painel.ja_aberto(endereco), painel.VERSAO)
        self.assertEqual(self.pedir("/api/encerrar", {}, {"X-Painel": ""})[0], 403)  # outro site não derruba o painel
        with mock.patch.object(painel.Pedido, "neste_computador", False):
            self.assertEqual(self.pedir("/api/encerrar", {})[0], 403)  # nem outro computador
        threading.Thread(target=lambda: (time.sleep(0.3), self.s.server_close()), daemon=True).start()
        self.assertTrue(painel.substituir(endereco))
        self.assertEqual(painel.ja_aberto(endereco), "")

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

    def test_ligacoes_acompanham_o_novo_titulo(self):
        self.criar()
        self.salvar()
        self.salvar(titulo="Visitas", etiquetas="portaria", palavras="visitante", conteudo="Passe o [[wi-fi]] ou o [[Wi-Fi|acesso]]. Veja [[Outro]].")
        achar = lambda titulo: next(t for t in self.pedir("/api/temas")[1]["temas"] if t["titulo"] == titulo)  # noqa: E731
        wifi = achar("Wi-Fi")
        r = self.salvar(titulo="Rede sem fio", arquivo=wifi["arquivo"], versao=wifi["versao"])[1]
        self.assertEqual(r["salvo"], "Rede sem fio.md")
        self.assertEqual(achar("Visitas")["conteudo"], "Passe o [[Rede sem fio]] ou o [[Rede sem fio|acesso]]. Veja [[Outro]].")
        # fora do caderno, a ligação é texto comum
        resposta = self.pedir("/api/perguntar", {"pergunta": "visitante"})[1]
        self.assertEqual(resposta["temas"][0]["conteudo"], "Passe o Rede sem fio ou o acesso. Veja Outro.")
        self.assertNotIn("[[", resposta["prompt"] + str(self.pedir("/api/acervo.md")[1]))

    def test_versoes_anteriores(self):
        self.criar()
        for conteudo in ("um", "dois", "tres"):
            atual = next((t for t in self.pedir("/api/temas")[1]["temas"] if t["titulo"] == "Wi-Fi"), {})
            self.salvar(conteudo=conteudo, arquivo=atual.get("arquivo"), versao=atual.get("versao"))
        versoes = self.pedir("/api/versoes", {"arquivo": "Wi-Fi.md"})[1]["versoes"]
        self.assertEqual(sorted(v["conteudo"] for v in versoes), ["dois", "um"])
        for arquivo in ("", None, "../config.json", "Outro.md"):
            self.assertEqual(self.pedir("/api/versoes", {"arquivo": arquivo})[1]["versoes"], [])

    def test_arquivo_com_defeito_se_conserta_no_painel(self):
        empresa = self.criar()
        (empresa.pasta / "Solto.md").write_text("texto sem etiqueta", encoding="utf-8")
        defeito = self.pedir("/api/temas")[1]["problemas"][0]
        self.assertEqual((defeito["titulo"], defeito["conteudo"]), ("Solto", "texto sem etiqueta"))
        r = self.salvar(titulo="Solto", etiquetas="x", conteudo=defeito["conteudo"], arquivo=defeito["arquivo"], versao=defeito["versao"])
        self.assertEqual((r[0], r[1]["problemas"]), (200, []))

    def test_titulos_iguais_nao_se_sobrescrevem(self):
        empresa = self.criar()
        self.salvar()
        self.salvar(conteudo="Outro.")
        self.assertEqual(sorted(p.name for p in empresa.pasta.glob("Wi-Fi*")), ["Wi-Fi 2.md", "Wi-Fi.md"])

    def test_importar_csv_do_excel(self):
        empresa = self.criar()
        self.assertEqual(self.pedir("/api/importar", "Título;Etiquetas;Texto\r\nFérias;RH;Avisar com 30 dias.\r\n".encode("cp1252"))[1]["novos"], ["Férias"])
        antes = sorted(empresa.pasta.iterdir())
        codigo, r = self.pedir("/api/importar", b"Titulo;Etiquetas;Texto\nA;X;ok\nB;;sem etiqueta\n")
        self.assertEqual((codigo, "Linha 3" in r["erro"], sorted(empresa.pasta.iterdir())), (400, True, antes))

    def abas(self):
        return planilha.ler(self.pedir("/api/temas.xlsx")[1])

    def test_exportar_e_importar_sem_mudar_nada(self):
        self.criar()
        self.salvar(titulo='=SOMA(A1) & "x" <b>', conteudo="linha 1\n\n- item\ncom _x000A_ e 🔧", palavras="a b, 123")
        r = self.pedir("/api/conferir", self.pedir("/api/temas.xlsx")[1])[1]
        self.assertEqual((r["novos"], r["mudam"], r["iguais"]), ([], [], 6))

    def test_importar_atualiza_cria_e_nao_apaga(self):
        empresa = self.criar()
        self.salvar()
        temas = self.abas()["Temas"]
        colunas, wifi = temas[0], next(x for x in temas if x[0] == "Wi-Fi")
        wifi[0], wifi[2] = "Rede sem fio", "wifi, internet lenta"  # renomeia pelo código
        novo = planilha.escrever([("Temas", (9,) * 6, [colunas, wifi, ["Crachá", "portaria", "", "Pedir no RH.", "Ativo", ""]])])
        r = self.pedir("/api/conferir", novo)[1]
        self.assertEqual((r["novos"], r["mudam"]), (["Crachá"], [{"titulo": "Wi-Fi", "campos": ["título", "palavras"]}]))
        self.assertTrue((empresa.pasta / "Wi-Fi.md").exists())  # conferir não grava
        self.pedir("/api/importar", novo)
        titulos = [t["titulo"] for t in self.pedir("/api/temas")[1]["temas"]]
        self.assertEqual(("Rede sem fio" in titulos, "Crachá" in titulos, "Wi-Fi" in titulos, len(titulos)), (True, True, False, 7))
        repetida = planilha.escrever([("Temas", (9,) * 6, [colunas, wifi, wifi])])
        self.assertEqual(self.pedir("/api/importar", repetida)[0], 400)

    def test_renomear_etiqueta_em_todos_os_temas(self):
        self.criar()
        self.salvar(etiquetas="agenda, internet")
        abas = self.abas()
        next(x for x in abas["Etiquetas"] if x[0] == "AGENDA")[2:] = ["Marcação de consulta"]
        r = self.pedir("/api/importar", planilha.escrever([("Temas", (9,) * 6, abas["Temas"]), ("Etiquetas", (9,) * 3, abas["Etiquetas"])]))[1]
        self.assertEqual(sorted(x["titulo"] for x in r["mudam"]), ["Remarcação", "Wi-Fi"])
        self.assertEqual(self.pedir("/api/etiquetas")[1]["etiquetas"].count("AGENDA"), 0)
        self.assertEqual(next(t for t in self.pedir("/api/temas")[1]["temas"] if t["titulo"] == "Wi-Fi")["tags"], ["MARCACAO_DE_CONSULTA", "INTERNET"])

    def test_texto_longo_nao_se_perde(self):
        self.criar()
        self.salvar(conteudo="a" * 40_000)
        self.pedir("/api/importar", self.pedir("/api/temas.xlsx")[1])
        self.assertEqual(len(next(t for t in self.pedir("/api/temas")[1]["temas"] if t["titulo"] == "Wi-Fi")["conteudo"]), 40_000)

    def test_planilha_estragada_ou_maliciosa(self):
        self.criar()
        bomba = io.BytesIO()
        with zipfile.ZipFile(bomba, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("xl/workbook.xml", b"0" * (planilha.MAXIMO + 1))
        entidade = io.BytesIO()
        with zipfile.ZipFile(entidade, "w") as z:
            z.writestr("xl/_rels/workbook.xml.rels", '<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>')
        for conteudo in (b"PK\x03\x04lixo", bomba.getvalue(), entidade.getvalue(), b"", b"qualquer coisa"):
            self.assertEqual(self.pedir("/api/conferir", conteudo)[0], 400)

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


class SistemaDoCliente:
    """Uma API de central de ajuda falsa: exige chave, tem páginas e devolve HTML."""

    def __init__(self, teste):
        self.artigos = [{"id": n, "title": {"rendered": t}, "body": b, "labels": [{"name": e}], "draft": False} for n, t, b, e in (
            (1, "Troca de produto", "<p>Troca em at&eacute; <b>7 dias</b>.</p><ul><li>Com nota</li></ul><script>x()</script>", "Pós-venda"),
            (2, "Frete", "Grátis acima de R$ 200.", "Entrega"),
            (3, "Sem texto", "", "Entrega"))]
        self.pedidos, self.quebrada, dono = [], False, self

        class Resposta(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                dono.pedidos.append((self.path, self.headers.get("X-Chave")))
                pagina = int(self.path.partition("p=")[2] or 1)
                codigo = 500 if dono.quebrada else 401 if self.headers.get("X-Chave") != "chave-secreta-do-cliente" else 302 if "/muda" in self.path else 200
                corpo = {"meta": {"versao": 1}, "data": dono.artigos[(pagina - 1) * 2:pagina * 2]}
                if pagina * 2 < len(dono.artigos):
                    corpo["links"] = {"next": "http://exemplo.com/p=2" if "/foge" in self.path else f"/artigos?p={pagina + 1}"}
                corpo = json.dumps(corpo).encode()
                self.send_response(codigo)
                self.send_header("Location", "/artigos")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

        s = ThreadingHTTPServer(("127.0.0.1", 0), Resposta)
        threading.Thread(target=s.serve_forever, args=(0.02,), daemon=True).start()
        teste.addCleanup(s.server_close)
        teste.addCleanup(s.shutdown)
        self.base = f"http://127.0.0.1:{s.server_port}"
        self.ligacao = {"nome": "Central de ajuda", "endereco": self.base + "/artigos", "auth": "cabecalho", "cabecalho": "X-Chave", "chave": "chave-secreta-do-cliente",
                        "campos": {"titulo": "title.rendered", "conteudo": "body", "tags": "labels", "id": "id"}, "intervalo": 1}


class ApiDoCliente(ComPainel):
    def setUp(self):
        super().setUp()
        self.empresa, self.cliente = self.criar(), SistemaDoCliente(self)

    def ligar(self, **k):
        return self.pedir("/api/fonte", {**self.cliente.ligacao, **k})

    def tema(self, titulo):
        return next((t for t in self.pedir("/api/temas")[1]["temas"] if t["titulo"] == titulo), None)

    def test_descobre_os_campos_sozinho(self):
        r = self.pedir("/api/fonte-testar", self.cliente.ligacao)[1]
        self.assertEqual((r["total"], r["sugestao"]), (2, {"titulo": "title.rendered", "conteudo": "body", "tags": "labels", "palavras": "", "id": "id"}))
        self.assertEqual(self.pedir("/api/config")[1]["fontes"], [])

    def test_traz_todas_as_paginas_e_responde(self):
        codigo, r = self.ligar()
        self.assertEqual((codigo, r["fontes"][0]["total"], r["fontes"][0]["ignorados"]), (200, 2, 1))
        self.assertNotIn("chave-secreta-do-cliente", json.dumps(r["fontes"]))
        tema = self.pedir("/api/perguntar", {"pergunta": "como faço a troca?"})[1]["temas"][0]
        self.assertEqual((tema["conteudo"], tema["tags"]), ("Troca em até 7 dias.\n\n- Com nota", ["POS-VENDA"]))
        self.assertTrue((self.empresa.pasta / "Central de ajuda" / "Frete.md").exists())
        self.assertIsNotNone(self.tema("Prazo de reembolso"))  # os temas que já existiam ficam

    def test_atualizar_muda_apaga_e_preserva_as_palavras(self):
        r = self.ligar()[1]
        troca = self.tema("Troca de produto")
        r = self.pedir("/api/temas", {**troca, "etiquetas": "outra", "conteudo": "adulterado", "palavras": "devolver, defeito"})
        self.assertEqual(r[0], 200)
        self.assertEqual((self.tema("Troca de produto")["tags"], "adulterado" in str(r[1])), (["POS-VENDA"], False))
        (self.empresa.pasta / "Central de ajuda" / "Minha nota.md").write_text("---\ntags: [x]\n---\nminha", encoding="utf-8")
        self.cliente.artigos[0]["title"]["rendered"] = "Trocas e devoluções"
        del self.cliente.artigos[1]
        identificador = self.pedir("/api/config")[1]["fontes"][0]["id"]
        self.assertEqual(self.pedir("/api/fonte-atualizar", {"id": identificador})[0], 200)
        self.assertEqual(self.tema("Trocas e devoluções")["palavras"], ["devolver", "defeito"])
        self.assertEqual((self.tema("Frete"), self.tema("Troca de produto")), (None, None))
        self.assertIsNotNone(self.tema("Minha nota"))

    def test_api_fora_do_ar_mantem_os_temas(self):
        identificador = self.ligar()[1]["fontes"][0]["id"]
        for estrago in ("quebrada", "vazia"):
            if estrago == "quebrada":
                self.cliente.quebrada = True
            else:
                self.cliente.quebrada, self.cliente.artigos = False, [{"outro": 1}]
            self.assertIn(self.pedir("/api/fonte-atualizar", {"id": identificador})[0], (400, 502))
            self.assertIsNotNone(self.tema("Frete"), estrago)
            self.assertTrue(self.pedir("/api/config")[1]["fontes"][0]["erro"])

    def test_atualiza_sozinho_quando_vence(self):
        self.ligar()
        antes = len(self.cliente.pedidos)
        self.empresa.atualizar_vencidas()
        self.assertEqual(len(self.cliente.pedidos), antes)
        self.empresa.config["fontes"][0]["ultima"] -= 3601
        self.empresa.atualizar_vencidas()
        self.assertGreater(len(self.cliente.pedidos), antes)

    def test_apagar_e_desligar(self):
        identificador = self.ligar()[1]["fontes"][0]["id"]
        frete = self.tema("Frete")
        self.assertEqual(self.pedir("/api/apagar", frete)[0], 409)
        self.pedir("/api/fonte-desligar", {"id": identificador})
        self.assertEqual(self.pedir("/api/apagar", frete)[0], 200)

    def test_chave_do_cliente_nao_vai_para_outro_servidor(self):
        r = self.ligar(endereco=self.cliente.base + "/foge")[1]["fontes"][0]
        self.assertIn("outro endereço", r["aviso"])
        r["endereco"] = "http://localhost:1/x"
        with self.assertRaises(fontes.ErroDaFonte):  # sem a chave guardada, para antes de chamar
            fontes._cabecalhos(self.empresa.ler_fonte(r, True))
        self.assertEqual(self.ligar(endereco=self.cliente.base + "/muda")[0], 502)

    def test_erros_claros_e_nada_pela_metade(self):
        antes = sorted(self.empresa.pasta.rglob("*"))
        for k, texto in (({"chave": "errada"}, "não aceitou a chave"), ({"campos": {}}, "título"), ({"nome": ""}, "nome"), ({"endereco": "ftp://x"}, "https://"),
                         ({"campos": {"titulo": "nada", "conteudo": "body", "tags": "labels"}}, "nenhum item"), ({"chave": "a\r\nX: 1"}, "Confira a chave")):
            codigo, r = self.ligar(**k)
            self.assertTrue(codigo >= 400 and texto in r["erro"], (k, codigo, r))
        self.assertEqual((sorted(self.empresa.pasta.rglob("*")), self.empresa.config["fontes"]), (antes, []))

    def test_rede_interna_so_pelo_computador_do_programa(self):
        for endereco in ("http://127.0.0.1/x", "http://169.254.169.254/latest", "https://[::1]/"):
            with self.assertRaises(fontes.ErroDaFonte):
                fontes.conferir_endereco(endereco, False)
        with self.assertRaises(fontes.ErroDaFonte):
            fontes.conferir_endereco("http://8.8.8.8/x", True)  # internet sem criptografia
        fontes.conferir_endereco("https://8.8.8.8/x", False)

    def test_formatos_comuns(self):
        airtable = {"records": [{"id": "r1", "fields": {"Nome": "A", "Descrição": "x"}}], "offset": "it"}
        itens = fontes.achar_lista(airtable)
        s = fontes.sugerir(fontes.campos(itens))
        self.assertEqual((s["titulo"], s["conteudo"], s["id"], fontes._tem_mais(airtable, 1)), ("fields.Nome", "fields.Descrição", "id", True))
        self.assertEqual(fontes._proxima([], '<https://a.com/?page=2>; rel="next", <https://a.com/?page=9>; rel="last"'), "https://a.com/?page=2")
        self.assertEqual(fontes.sugerir({"categories": "3, 5", "name": "x"})["tags"], "")
        self.assertEqual(fontes.sem_html("se a < b e c > d"), "se a < b e c > d")


class QuadroDeTarefas(ComPainel):
    def setUp(self):
        super().setUp()
        self.empresa = self.criar()

    def nova(self, titulo, **k):
        antes = {t["id"] for t in self.pedir("/api/quadro")[1]["tarefas"]}
        codigo, r = self.pedir("/api/tarefa", {"titulo": titulo, **k})
        self.assertEqual(codigo, 200, r)
        return next(t for t in r["tarefas"] if t["id"] not in antes)

    def coluna(self, nome):
        return [t["titulo"] for t in self.pedir("/api/quadro")[1]["tarefas"] if t["coluna"] == nome]

    def test_cartao_traz_o_procedimento(self):
        temas = lambda t: [x["titulo"] for x in t["temas"]]  # noqa: E731
        t = self.nova("Conferir carteirinha da Ana")
        self.assertEqual((temas(t), t["etiquetas"], t["tags"]), (["Documentos para convênio"], ["PROCEDIMENTO", "CONVENIO"], []))
        # a etiqueta escolhida manda no escopo, mesmo que o texto fale de outro assunto
        self.assertEqual(temas(self.nova("Conferir carteirinha", etiquetas="financeiro")), ["Prazo de reembolso"])
        self.assertEqual(temas(self.nova("Comprar café")), [])
        self.assertEqual(temas(self.nova("Arrumar vaga", etiquetas="estacionamento")), [])  # tema inativo
        self.assertEqual(self.pedir("/api/lacunas")[1]["lacunas"], [])

    def test_mover_e_ordenar(self):
        a, b, c = (self.nova(x)["id"] for x in "ABC")
        self.pedir("/api/mover", {"id": c, "coluna": "fazer", "antes": a})
        self.assertEqual(self.coluna("fazer"), ["C", "A", "B"])
        self.pedir("/api/mover", {"id": a, "coluna": "fazendo"})
        self.pedir("/api/mover", {"id": b, "coluna": "fazendo", "antes": a})
        self.assertEqual((self.coluna("fazer"), self.coluna("fazendo")), (["C"], ["B", "A"]))
        self.assertEqual([self.pedir("/api/mover", x)[0] for x in ({"id": a, "coluna": "lixo"}, {"id": 999, "coluna": "feito"})], [400, 404])

    def test_edicao_ao_mesmo_tempo(self):
        t = self.nova("Ligar", prazo="2026-12-30", responsavel="Ana")
        self.pedir("/api/mover", {"id": t["id"], "coluna": "fazendo"})  # mover não atrapalha quem está escrevendo
        self.assertEqual(self.pedir("/api/tarefa", {**t, "titulo": "Ligar hoje"})[0], 200)
        self.assertEqual(self.pedir("/api/tarefa", {**t, "titulo": "Outro texto"})[0], 409)
        self.assertEqual(self.coluna("fazendo"), ["Ligar hoje"])

    def test_dados_invalidos(self):
        for d in ({"titulo": " "}, {"titulo": "x", "prazo": "31/12/2026"}, {"titulo": "x", "prazo": "2026-02-30"}):
            self.assertEqual(self.pedir("/api/tarefa", d)[0], 400)

    def test_equipe_cria_e_move_mas_nao_apaga(self):
        self.pedir("/api/geral", {"senha_equipe": "equipe-123"})
        self.cookie = ""
        self.pedir("/api/entrar", {"senha": "equipe-123"})
        t = self.nova("Da equipe")
        self.assertEqual(self.pedir("/api/mover", {"id": t["id"], "coluna": "feito"})[0], 200)
        self.assertEqual(self.pedir("/api/apagar-tarefa", {"id": t["id"]})[0], 403)

    def test_quadro_de_uma_empresa_nao_aparece_na_outra(self):
        t = self.nova("Segredo da Alfa")
        self.criar("Clínica Beta", "gestor-beta")
        self.assertEqual(self.pedir("/api/quadro")[1]["tarefas"], [])
        self.pedir("/api/apagar-tarefa", {"id": t["id"]})
        self.assertEqual(self.pedir("/api/mover", {"id": t["id"], "coluna": "feito"})[0], 404)
        self.assertEqual(len(self.empresa.ver_quadro()["tarefas"]), 1)

    def test_concluidas_antigas_saem_da_tela_e_ficam_guardadas(self):
        t = self.nova("Velha")
        self.pedir("/api/mover", {"id": t["id"], "coluna": "feito"})
        with mock.patch("quadro.time.time", return_value=t["mudou"] + 40 * 86400):
            r = self.empresa.ver_quadro()
        self.assertEqual((r["tarefas"], r["antigas"]), ([], 1))


class IaRespondeChamado(ComPainel):
    def setUp(self):
        super().setUp()
        self.empresa = self.criar()
        self.empresa.config["ia"] = {"provedor": "openai", "modelo": "m"}

    def chamado(self, titulo, **k):
        """Cria direto na coluna da IA e espera a resposta."""
        self.assertEqual(self.pedir("/api/tarefa", {"titulo": titulo, "coluna": "ia", **k})[0], 200)
        return self.esperar(titulo)

    def esperar(self, titulo):
        for _ in range(200):
            t = next(t for t in self.pedir("/api/quadro")[1]["tarefas"] if t["titulo"] == titulo)
            if t["situacao"] != "pendente":
                return t
            time.sleep(0.02)
        self.fail("a IA não respondeu")

    def test_responde_so_com_o_procedimento_do_chamado(self):
        enviados = []
        with mock.patch.object(modelos, "completar", side_effect=lambda c, p, a=(): enviados.append(p) or "Leve a carteirinha."):
            t = self.chamado("Aceitam plano de saúde?", descricao="Cliente Ana")
        self.assertEqual((t["coluna"], t["situacao"], t["resposta"]), ("ia", "respondida", "Leve a carteirinha."))
        self.assertEqual((len(enviados), "carteirinha" in enviados[0], "Cliente Ana" in enviados[0], "reembolso" in enviados[0]), (1, True, True, False))
        self.assertEqual(self.pedir("/api/aprovar-resposta", {"id": t["id"], "versao": 0})[0], 409)
        self.assertEqual(self.pedir("/api/aprovar-resposta", {"id": t["id"], "versao": t["versao"]})[1]["tarefas"][0]["coluna"], "feito")

    def test_sem_tema_nao_inventa_e_avisa_o_gestor(self):
        with mock.patch.object(modelos, "completar", return_value="NENHUMA") as ia:
            t = self.chamado("Trocar a lâmpada")
        self.assertEqual((t["situacao"], t["resposta"], ia.call_count), ("recusada", "", 1))
        self.assertEqual(self.pedir("/api/aprovar-resposta", {"id": t["id"], "versao": t["versao"]})[0], 409)
        self.assertEqual([x["pergunta"] for x in self.pedir("/api/lacunas")[1]["lacunas"]], ["Trocar a lâmpada"])

    def test_sem_ia_mostra_o_procedimento(self):
        self.empresa.config["ia"] = {}
        t = self.chamado("Pagar reembolso")
        self.assertEqual((t["situacao"], "30 dias" in t["resposta"]), ("procedimento", True))

    def test_erro_da_ia_pode_tentar_de_novo(self):
        with mock.patch.object(modelos, "completar", side_effect=modelos.ErroDoModelo("fora do ar")):
            t = self.chamado("Pagar reembolso")
        self.assertEqual((t["situacao"], "fora do ar" in t["aviso"]), ("erro", True))
        with mock.patch.object(modelos, "completar", return_value="Em 30 dias."):
            self.pedir("/api/refazer-resposta", {"id": t["id"]})
            self.assertEqual(self.esperar("Pagar reembolso")["resposta"], "Em 30 dias.")

    def test_resposta_atrasada_nao_vale_para_chamado_que_mudou(self):
        comecou, liberar, respostas = threading.Event(), threading.Event(), iter(["velha", "nova"])

        def lenta(c, p, a=()):
            comecou.set()
            liberar.wait(5)
            return next(respostas)
        with mock.patch.object(modelos, "completar", side_effect=lenta):
            t = next(x for x in self.pedir("/api/tarefa", {"titulo": "Pagar reembolso", "coluna": "ia"})[1]["tarefas"])
            comecou.wait(5)
            self.assertEqual(self.pedir("/api/tarefa", {**t, "etiquetas": "", "titulo": "Pagar reembolso da nota 7"})[0], 200)
            liberar.set()
            self.assertEqual(self.esperar("Pagar reembolso da nota 7")["resposta"], "nova")

    def test_pessoa_ajusta_a_resposta_e_a_equipe_assume(self):
        with mock.patch.object(modelos, "completar", return_value="rascunho") as ia:
            t = self.chamado("Pagar reembolso")
            r = self.pedir("/api/tarefa", {**t, "etiquetas": "", "resposta": "ajustada"})[1]["tarefas"][0]
            self.assertEqual((r["resposta"], r["situacao"]), ("ajustada", "respondida"))
            r = self.pedir("/api/mover", {"id": t["id"], "coluna": "fazendo"})[1]["tarefas"][0]
            self.assertEqual((r["coluna"], r["resposta"], ia.call_count), ("fazendo", "ajustada", 1))

    def test_quadro_antigo_ganha_a_coluna(self):
        caminho = self.dir / "antigo.db"
        with contextlib.closing(sqlite3.connect(caminho)) as db, db:
            db.execute("""create table tarefas (id integer primary key autoincrement, titulo text, descricao text, tags text, responsavel text,
                prazo text, coluna text, versao integer default 1, mudou real, ordem real)""")
            db.execute("insert into tarefas (titulo, descricao, tags, responsavel, prazo, coluna, mudou, ordem) values ('a', '', '[]', '', '', 'fazer', 1, 1)")
        self.assertEqual(quadro.Quadro(caminho).listar()[0][0]["situacao"], "")


class Aprende(ComPainel):
    """Usa a pergunta "meu cachorro pode entrar?", que nenhum tema de exemplo encontra."""
    PERGUNTA = "meu cachorro pode entrar?"

    def setUp(self):
        super().setUp()
        self.empresa = self.criar()
        self.salvar(titulo="Animais de estimação", etiquetas="regras", palavras="pet", conteudo="Só cachorro-guia.")
        self.arquivo = "Animais de estimação.md"
        self.empresa.definir_senhas(equipe="equipe-alfa")
        self.sessao()

    def sessao(self):
        """Outra pessoa da equipe entra no painel. O gestor continua dentro."""
        gestor, self.cookie = self.cookie, ""
        self.pedir("/api/entrar", {"senha": "equipe-alfa"})
        self.cracha, self.cookie = self.cookie, gestor

    def equipe(self, caminho, corpo):
        return self.pedir(caminho, corpo, {"Cookie": self.cracha})

    def perguntar(self, pergunta=None):
        return self.pedir("/api/perguntar", {"pergunta": pergunta or self.PERGUNTA})[1]

    def apontar(self, pergunta=None):
        return self.equipe("/api/apontar", {"pergunta": pergunta or self.PERGUNTA, "arquivo": self.arquivo})[1]

    def palavras(self):
        return next(t for t in self.pedir("/api/temas")[1]["temas"] if t["arquivo"] == self.arquivo)["palavras"]

    def aprender(self):
        for _ in range(3):
            self.sessao()
            r = self.apontar()
        return r

    def test_recusa_oferece_temas_parecidos_e_aprende_com_a_escolha(self):
        r = self.perguntar()
        self.assertEqual((r["situacao"], r["proximos"]), ("recusada", [{"titulo": "Animais de estimação", "arquivo": self.arquivo}]))
        r = self.apontar()
        self.assertEqual((r["temas"][0]["conteudo"], r["aprendidas"]), ("Só cachorro-guia.", []))
        self.assertEqual(self.pedir("/api/lacunas")[1]["aprendizado"]["sugestoes"][0]["votos"], 1)
        self.aprender()
        self.assertEqual(self.palavras(), ["pet", "cachorro", "entrar"])
        self.assertEqual(self.perguntar()["situacao"], "procedimento")
        self.assertEqual(self.pedir("/api/lacunas")[1]["lacunas"], [])  # saiu sozinha da lista

    def test_a_mesma_pessoa_nao_conta_duas_vezes(self):
        for _ in range(5):
            self.assertEqual(self.apontar()["aprendidas"], [])
        self.assertEqual(self.palavras(), ["pet"])

    def test_palavra_errada_e_esquecida_sozinha_e_nao_volta(self):
        self.aprender()
        for _ in range(2):
            self.sessao()
            self.equipe("/api/nao-ajudou", {"pergunta": "a porta de entrar está quebrada"})
        self.assertEqual(self.palavras(), ["pet", "cachorro"])
        self.assertEqual([x["termo"] for x in self.pedir("/api/lacunas")[1]["aprendizado"]["desfeitas"]], ["entrar"])
        self.equipe("/api/nao-ajudou", {"pergunta": "pet"})  # palavra escrita pela pessoa nunca é retirada
        self.sessao()
        self.equipe("/api/nao-ajudou", {"pergunta": "pet"})
        self.assertIn("pet", self.palavras())

    def test_palavra_de_outro_tema_ou_disputada_nao_e_aprendida(self):
        self.salvar(titulo="Outro", etiquetas="outro", palavras="xis", conteudo="cachorro")
        self.equipe("/api/apontar", {"pergunta": self.PERGUNTA, "arquivo": "Outro.md"})
        self.aprender()
        self.assertEqual(self.palavras(), ["pet"])  # duas respostas diferentes para a mesma palavra: decide o gestor

    def test_desligado_so_sugere_e_o_gestor_decide(self):
        self.pedir("/api/aprender", {"ligado": False})
        self.aprender()
        self.assertEqual(self.palavras(), ["pet"])
        self.pedir("/api/ensinar", {"arquivo": self.arquivo, "palavras": "cachorro"})
        r = self.pedir("/api/esquecer", {"tema": self.arquivo, "termo": "entrar"})[1]["aprendizado"]
        self.assertEqual((self.palavras(), r["sugestoes"], [x["palavra"] for x in r["aprendidas"]]), (["pet", "cachorro"], [], ["cachorro"]))
        self.pedir("/api/esquecer", {"tema": self.arquivo, "termo": "cachorro"})
        self.assertEqual(self.palavras(), ["pet"])

    def test_gestor_ensina_a_partir_da_pergunta(self):
        self.perguntar()
        lacuna = self.pedir("/api/lacunas")[1]["lacunas"][0]
        self.assertEqual(lacuna["palavras"], ["cachorro", "entrar"])
        d = {"chave": lacuna["chave"], "pergunta": lacuna["pergunta"], "arquivo": self.arquivo}
        self.assertEqual(self.pedir("/api/ensinar", {**d, "palavras": "gato"})[0], 400)
        self.assertEqual(self.pedir("/api/ensinar", {**d, "palavras": "cachorro"})[1]["lacunas"], [])

    def test_aprende_com_a_ia_e_com_o_crm(self):
        self.empresa.config["ia"] = {"provedor": "openai", "modelo": "m"}
        with mock.patch.object(modelos, "completar", side_effect=lambda c, p, a=(): "REGRAS" if "<etiquetas>" in p else "Só cão-guia."):
            self.assertEqual(self.perguntar()["situacao"], "respondida")
        chave = self.empresa.criar_chave("crm")
        corpo = {"pergunta": self.PERGUNTA, "tema": "animais de estimacao", "ajudou": True}
        self.assertEqual(self.api("retorno", {**corpo, "usuario": "1"}, chave)[1]["aprendidas"], [])
        self.assertEqual(self.api("retorno", {**corpo, "usuario": "2"}, chave)[1]["aprendidas"], ["cachorro", "entrar"])
        self.assertEqual([self.api("retorno", x, chave)[0] for x in ({"pergunta": "x"}, {**corpo, "tema": "nada"})], [400, 404])

    def test_renomear_o_tema_nao_perde_o_que_aprendeu(self):
        self.aprender()
        tema = next(t for t in self.pedir("/api/temas")[1]["temas"] if t["arquivo"] == self.arquivo)
        self.salvar(titulo="Pets", etiquetas="regras", palavras=", ".join(tema["palavras"]), conteudo="x", arquivo=tema["arquivo"], versao=tema["versao"])
        self.assertEqual({x["titulo"] for x in self.pedir("/api/lacunas")[1]["aprendizado"]["aprendidas"]}, {"Pets"})

    def test_uma_empresa_nao_aprende_com_a_outra(self):
        self.aprender()
        self.criar("Clínica Beta", "gestor-beta")
        self.assertEqual(self.pedir("/api/lacunas")[1]["aprendizado"]["aprendidas"], [])
        self.assertEqual(self.pedir("/api/apontar", {"pergunta": self.PERGUNTA, "arquivo": self.arquivo})[0], 404)

    def test_o_gestor_ensina_e_desfaz_na_hora(self):
        r = self.pedir("/api/apontar", {"pergunta": self.PERGUNTA, "arquivo": self.arquivo})[1]
        self.assertEqual((r["aprendidas"], self.palavras()), (["cachorro", "entrar"], ["pet", "cachorro", "entrar"]))
        self.pedir("/api/nao-ajudou", {"pergunta": "a porta de entrar quebrou"})
        self.assertEqual(self.palavras(), ["pet", "cachorro"])

    def test_aprende_com_a_resposta_errada(self):
        pergunta = "cachorro atrapalha a remarcação?"  # cai em Remarcação, mas o assunto é outro
        self.assertEqual([t["titulo"] for t in self.perguntar(pergunta)["temas"]], ["Remarcação"])
        r = self.pedir("/api/nao-ajudou", {"pergunta": pergunta})[1]
        self.assertIn(self.arquivo, [t["arquivo"] for t in r["proximos"]])
        self.assertNotIn("Remarcação", [t["titulo"] for t in r["proximos"]])
        self.assertIn("cachorro", self.pedir("/api/apontar", {"pergunta": pergunta, "arquivo": self.arquivo})[1]["aprendidas"])
        self.assertEqual([t["titulo"] for t in self.perguntar("posso levar o cachorro?")["temas"]], ["Animais de estimação"])

    def test_nao_aprende_palavra_comum_nem_espalhada(self):
        r = self.pedir("/api/apontar", {"pergunta": "que hora abre no sábado?", "arquivo": self.arquivo})[1]
        self.assertEqual((r["aprendidas"], r["sem_palavras"]), ([], True))
        for n in range(4):
            self.salvar(titulo=f"Aviso {n}", etiquetas=f"assunto{n}", palavras="", conteudo="Fale com o morador.")
        r = self.pedir("/api/apontar", {"pergunta": "o morador e a coleira", "arquivo": self.arquivo})[1]
        self.assertEqual(r["aprendidas"], ["coleira"])

    def test_abrir_pela_lista_nao_ensina_nem_conta(self):
        r = self.equipe("/api/abrir", {"arquivo": self.arquivo})[1]
        self.assertEqual((r["temas"][0]["conteudo"], r["situacao"]), ("Só cachorro-guia.", "procedimento"))
        self.assertEqual(self.equipe("/api/abrir", {"arquivo": "Estacionamento (regra antiga).md"})[0], 404)
        self.assertEqual(self.pedir("/api/lacunas")[1]["resumo"]["perguntas"], 0)

    def test_qualquer_tema_ativo_pode_ser_escolhido(self):
        titulos = [t["titulo"] for t in self.equipe("/api/titulos", None)[1]["temas"]]
        self.assertIn("Animais de estimação", titulos)
        self.assertNotIn("Estacionamento (regra antiga)", titulos)


class Conversa(unittest.TestCase):
    """Os temas conversam pelas etiquetas."""
    @staticmethod
    def tema(titulo, *tags, conteudo="x", status="ATIVO"):
        return {"titulo": titulo, "tags": list(tags), "palavras": [], "conteudo": conteudo, "status": status, "arquivo": titulo + ".md", "extras": []}

    def setUp(self):
        self.a = self.tema("Convite", "ACESSO", "VISITANTE", conteudo="Veja [[Senha]].")
        self.a["palavras"] = ["convite"]
        self.acervo = [self.a, self.tema("Placa", "ACESSO"), self.tema("Tag", "ACESSO"), self.tema("Código", "ACESSO", "VISITANTE"),
                       self.tema("Senha", "LOGIN"), self.tema("Velho", "VISITANTE", status="INATIVO"), self.tema("Piscina", "LAZER")]

    def test_etiqueta_rara_aproxima_mais_e_a_ligacao_escrita_vem_primeiro(self):
        r = recorte.relacionados(self.acervo, [self.a], 9)
        self.assertEqual([(t["titulo"], tags) for t, tags in r[:2]], [("Senha", []), ("Código", ["ACESSO", "VISITANTE"])])
        self.assertEqual(sorted(t["titulo"] for t, _ in r), ["Código", "Placa", "Senha", "Tag"])
        self.assertEqual([t["titulo"] for t, _ in recorte.relacionados(self.acervo, [self.acervo[4]])], ["Convite"])  # vale nos dois sentidos
        self.assertEqual(recorte.relacionados(self.acervo, []), [])

    def test_ia_tenta_uma_vez_com_os_temas_que_conversam(self):
        pedidos = []

        def ia(prompt, resposta="São 6 números."):
            pedidos.append(prompt)
            return resposta if "] Código" in prompt else recorte.SEM_PROCEDIMENTO
        r = recorte.responder(self.acervo, "o convite tem quantos números?", ia)
        self.assertEqual((r["situacao"], r["temas"][0]["titulo"], len(pedidos)), ("respondida", "Convite", 2))
        self.assertIn("Código", [t["titulo"] for t in r["temas"]])
        self.assertNotIn("Piscina", pedidos[1])
        pedidos.clear()
        r = recorte.responder(self.acervo, "o convite é azul?", lambda p: ia(p, recorte.SEM_PROCEDIMENTO))
        self.assertEqual((r["situacao"], [t["titulo"] for t in r["temas"]], len(pedidos)), ("incompleta", ["Convite"], 2))


class PrimeirosTemas(ComPainel):
    def setUp(self):
        super().setUp()
        self.pedir("/api/criar", {"empresa": "Sorriso", "senha": "gestor-123", "ramo": "clínica odontológica"})

    def temas(self):
        return self.pedir("/api/temas")[1]

    IDEIAS = '[{"titulo": "Convênios aceitos", "etiquetas": "convênio", "palavras": ["plano"], "perguntas": ["Quais aceita?"]}, {"titulo": "sem perguntas"}, 7]'

    def ideias(self, resposta=IDEIAS, **d):
        self.central.achar("Sorriso").config["ia"] = {"provedor": "openai", "modelo": "m"}
        with mock.patch.object(modelos, "completar", return_value=resposta):
            r = self.pedir("/api/sugestoes", d)
        self.central.achar("Sorriso").config["ia"] = {}
        return r

    def test_ideias_so_com_ia_e_nada_e_gravado(self):
        self.assertEqual(self.pedir("/api/sugestoes", {})[0], 400)
        r = self.ideias(f"Claro!\n```json\n{self.IDEIAS}\n```", ramo="ortodontia")[1]
        self.assertEqual((r["ramo"], [(t["titulo"], t["palavras"]) for t in r["temas"]]), ("ortodontia", [("Convênios aceitos", "plano")]))
        self.assertEqual((self.temas()["temas"], self.temas()["ramo"]), ([], "ortodontia"))
        self.assertEqual(self.ideias("não sei")[0], 502)

    def test_so_o_escolhido_vira_rascunho_e_so_vale_depois_de_escrito(self):
        r = self.pedir("/api/rascunhos", {"temas": self.ideias()[1]["temas"]})[1]["temas"]
        self.assertEqual([(t["titulo"], t["status"], t["rascunho"]) for t in r], [("Convênios aceitos", "INATIVO", True)])
        self.assertEqual(self.pedir("/api/perguntar", {"pergunta": "aceitam convênio?"})[1]["situacao"], "recusada")
        self.assertEqual(self.ideias()[1]["temas"], [])
        salvar = {**r[0], "etiquetas": "convenio", "palavras": "plano", "status": "ATIVO"}
        self.assertEqual(self.pedir("/api/temas", salvar)[0], 400)  # ainda com as perguntas
        r = self.pedir("/api/temas", {**salvar, "conteudo": "Aceitamos Sorria Mais."})[1]["temas"][0]
        self.assertEqual((r["status"], r["rascunho"]), ("ATIVO", False))
        self.assertEqual(self.pedir("/api/perguntar", {"pergunta": "aceitam plano?"})[1]["temas"][0]["conteudo"], "Aceitamos Sorria Mais.")

    def test_testar_uma_pergunta_antes_de_salvar(self):
        self.salvar()
        novo = {"titulo": "Troca de produto", "etiquetas": "troca", "palavras": "", "conteudo": ""}
        testar = lambda pergunta, **k: self.pedir("/api/testar", {**novo, "pergunta": pergunta, **k})[1]  # noqa: E731
        self.assertEqual((testar("posso fazer a troca?")["achou"], testar("posso fazer a troca?")["motivos"]), (True, ["troca"]))
        r = testar("consigo devolver?")
        self.assertEqual((r["achou"], "devolver" in r["sugestao"]), (False, True))
        self.assertTrue(testar("consigo devolver?", palavras="devolver")["achou"])
        r = testar("qual o wifi?")
        self.assertEqual((r["achou"], r["outros"], "wifi" in r["sugestao"]), (False, ["Wi-Fi"], False))
        self.assertEqual([t["titulo"] for t in self.temas()["temas"]], ["Wi-Fi"])
        self.assertEqual(testar(" "), {"erro": "Escreva uma pergunta para testar."})


class TemasPadrao(ComPainel):
    PACOTES = dict(empresas.PACOTES)

    def setUp(self):
        super().setUp()
        self.pedir("/api/criar", {"empresa": "Sorriso", "senha": "gestor-123", "ramo": "clínica odontológica"})
        self.empresa = self.central.achar("Sorriso")

    def titulos(self, r=None):
        return [t["titulo"] for t in (r or self.pedir("/api/temas"))[1]["temas"]]

    def perguntar(self, pergunta):
        return [t["titulo"] for t in self.pedir("/api/perguntar", {"pergunta": pergunta})[1]["temas"]]

    def test_arquivos_dos_pacotes_sao_validos_e_citam_a_fonte(self):
        for nome in self.PACOTES.values():
            temas, problemas = recorte.ler_pasta(empresas.PADROES / nome)
            self.assertEqual(problemas, [])
            self.assertTrue(temas)
            for t in temas:
                self.assertIn("*Fonte: ", t["conteudo"], t["titulo"])
                self.assertTrue(t["palavras"], t["titulo"])

    def test_empresa_nova_ja_responde_e_mostra_de_onde_veio(self):
        temas = self.pedir("/api/temas")[1]
        self.assertEqual([(p["nome"], p["ligado"], p["total"]) for p in temas["pacotes"]], [("LGPD", True, 11), ("Receita Federal", True, 3)])
        self.assertEqual({(t["pacote"], t["original"]) for t in temas["temas"]}, {("LGPD", True), ("Receita Federal", True)})
        self.assertEqual(self.perguntar("O cliente quer apagar meus dados, o que faço?"), ["Cliente pediu para ver, corrigir ou apagar os dados"])
        self.assertEqual(self.perguntar("Houve vazamento de dados, o que a LGPD manda?"), ["Vazamento ou perda de dados"])
        self.assertEqual(self.perguntar("o que é CBS e IBS?"), ["Calculadora da Reforma Tributária - regime regular"])

    def test_perguntas_comuns_da_empresa_nao_caem_nos_temas_prontos(self):
        for pergunta in ("Tem vazamento no teto do banheiro", "Qual a multa por atraso?", "Quero nota fiscal", "O cliente pediu para remarcar",
                         "Quem é o encarregado da limpeza?", "Preciso assinar o termo de consentimento da cirurgia?", "Vocês são do simples nacional?",
                         "Quanto tempo dura a consulta?", "Atendem crianças?", "Como corrigir o endereço?"):
            self.assertEqual(self.perguntar(pergunta), [], pergunta)

    def test_desligar_poupa_o_que_a_empresa_mudou_e_ligar_repoe(self):
        dpo = next(t for t in self.pedir("/api/temas")[1]["temas"] if "Encarregado" in t["titulo"])
        self.pedir("/api/temas", {**dpo, "etiquetas": "LGPD", "palavras": "dpo", "conteudo": "É a Ana."})
        r = self.pedir("/api/pacote", {"pacote": "lgpd", "ligado": False})
        self.assertEqual(sorted(t["titulo"] for t in r[1]["temas"] if t["pacote"] == "LGPD"), [dpo["titulo"]])
        self.assertEqual([p["ligado"] for p in r[1]["pacotes"]], [False, True])
        self.empresa.preparar_padroes()  # abrir de novo não religa
        self.assertEqual(len(self.titulos()), 4)
        r = self.pedir("/api/pacote", {"pacote": "lgpd", "ligado": True})
        self.assertEqual(len(self.titulos(r)), 14)
        self.assertEqual(next(t["conteudo"] for t in r[1]["temas"] if t["titulo"] == dpo["titulo"]), "É a Ana.")
        self.assertEqual(self.pedir("/api/pacote", {"pacote": "../x", "ligado": True})[0], 404)

    def test_apagado_nao_volta_e_intocado_recebe_atualizacao(self):
        multas, lei = (next(t for t in self.pedir("/api/temas")[1]["temas"] if t["titulo"].startswith(i)) for i in ("Multas", "O que é a LGPD"))
        self.pedir("/api/apagar", multas)
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(empresas.PADROES, d, dirs_exist_ok=True)
            arquivo = Path(d, "LGPD", "O que é a LGPD.md")
            arquivo.write_text(arquivo.read_text(encoding="utf-8") + "\nTrecho novo.\n", encoding="utf-8")
            with mock.patch.object(empresas, "PADROES", Path(d)):
                self.empresa.preparar_padroes()
        self.assertNotIn(multas["titulo"], self.titulos())
        atual = next(t for t in self.pedir("/api/temas")[1]["temas"] if t["titulo"] == lei["titulo"])
        self.assertTrue(atual["conteudo"].endswith("Trecho novo.") and atual["original"])

    def test_palavras_novas_do_pacote_chegam_e_a_retirada_nao_volta(self):
        dpo = lambda: next(t for t in self.pedir("/api/temas")[1]["temas"] if "Encarregado" in t["titulo"])  # noqa: E731
        t = dpo()
        self.pedir("/api/temas", {**t, "etiquetas": "LGPD", "palavras": ", ".join(p for p in t["palavras"] if p != "dpo") + ", minha palavra"})
        self.empresa.preparar_padroes()
        self.assertNotIn("dpo", dpo()["palavras"])
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(empresas.PADROES, d, dirs_exist_ok=True)
            arquivo = Path(d, "LGPD", "Encarregado de dados (DPO).md")
            arquivo.write_text(arquivo.read_text(encoding="utf-8").replace("palavras: [", "palavras: [guardião dos dados, "), encoding="utf-8")
            with mock.patch.object(empresas, "PADROES", Path(d)):
                self.empresa.preparar_padroes()
        self.assertTrue({"guardião dos dados", "minha palavra"} <= set(dpo()["palavras"]))

    def test_empresa_antiga_perde_so_os_exemplos_intocados(self):
        for exemplo in (RAIZ / "exemplo").glob("*.md"):
            shutil.copyfile(exemplo, self.empresa.pasta / exemplo.name)
        editado = next(t for t in self.pedir("/api/temas")[1]["temas"] if t["titulo"] == "Remarcação")
        self.pedir("/api/temas", {**editado, "etiquetas": "agenda", "palavras": "x", "conteudo": "A regra da Sorriso."})
        for chave in ("padroes", "padroes_vistos"):
            del self.empresa.config[chave]
        self.empresa.salvar_config()
        reaberta = Central(self.dir).achar("Sorriso")
        self.assertEqual([t["titulo"] for t in reaberta.temas()["temas"] if not t["pacote"]], ["Remarcação"])
        self.assertEqual(len(reaberta.temas()["temas"]), 15)


class BuscaSemIA(unittest.TestCase):
    def test_nao_piora(self):
        """Os números do README. Se a busca melhorar, aumente aqui e lá."""
        placar, erros, economia = avaliar.medir()
        self.assertGreaterEqual(placar["ajuste"][0], 15, erros)
        self.assertGreaterEqual(placar["prova"][0], 14, erros)
        self.assertGreaterEqual(placar["fora"][0], 26, erros)
        self.assertGreater(economia, .9)

    def test_raiz_e_sinonimos(self):
        for grupo in (("vazaram", "vazar", "vazamento"), ("deletar", "delete", "apagar", "excluir"), ("propaganda", "promoção")):
            self.assertEqual(len({tuple(recorte.conceitos(p)) for p in grupo}), 1, grupo)

    def test_um_indicio_so_nao_basta(self):
        self.assertEqual(recorte.aproximar(avaliar.ACERVO, "vazamento no teto"), [])


class SoComOLink(unittest.TestCase):
    def test_a_pasta_ia_esta_em_dia(self):
        for caminho, texto in gerar_ia.gerar().items():
            self.assertEqual((RAIZ / caminho).read_text(encoding="utf-8"), texto, f"{caminho}: rode python programa/gerar_ia.py")

    def test_todo_tema_pronto_esta_no_link_e_no_arquivo_unico(self):
        leiame, tudo = ((RAIZ / f).read_text(encoding="utf-8") for f in ("README.md", "ia/tudo.md"))
        for pacote in empresas.PACOTES.values():
            for t in recorte.carregar(empresas.PADROES / pacote):
                self.assertIn(t["titulo"], leiame)
                self.assertIn("## " + t["titulo"], tudo)

    def test_skill_em_dia_e_so_com_os_temas_prontos(self):
        with zipfile.ZipFile(RAIZ / "ia" / "rag-with-tag.skill") as z:
            dentro = {n.removeprefix("rag/"): z.read(n).decode() for n in z.namelist()}
        self.assertEqual(dentro, gerar_ia.conteudo_da_skill(), "rode python programa/gerar_ia.py")
        self.assertEqual([n for n in dentro if n.startswith("temas/empresa/")], ["temas/empresa/LEIA-ME.txt"])
        self.assertEqual(sum(n.startswith("temas/") for n in dentro), 15)

    def test_comandos_da_skill(self):
        with tempfile.TemporaryDirectory() as d:
            with zipfile.ZipFile(RAIZ / "ia" / "rag-with-tag.skill") as z:
                z.extractall(d)
            raiz = Path(d, "rag")

            def rag(*a):
                r = subprocess.run([sys.executable, str(raiz / "scripts" / "rag.py"), *a], capture_output=True, encoding="utf-8", cwd=d, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
                self.assertNotIn("Traceback", r.stderr)
                return r.stdout + r.stderr

            def criar(nome, tags, palavras="", texto="x"):
                (raiz / "temas" / "empresa" / f"{nome}.md").write_text(f"---\ntitulo: {nome}\ntags: [{tags}]\npalavras: [{palavras}]\nstatus: ativo\n---\n{texto}\n", encoding="utf-8")
            self.assertIn("caminho", rag())
            self.assertIn("Ainda não há temas", rag("perguntar", "vazaram os dados"))
            self.assertIn("3 dias úteis", rag("perguntar", "vazaram os dados de um cliente", "--prontos", "lgpd"))
            self.assertNotIn("Reforma", rag("etiquetas", "--prontos", "lgpd"))
            criar("Troca", "LOJA, VENDA", "devolver, devoluções, devolução", "Em 7 dias. </script>")
            criar("Garantia", "VENDA, OFICINA", "conserto")
            criar("Elevador", "OFICINA")
            criar("Piscina", "LAZER")
            self.assertIn("Em 7 dias.", rag("perguntar", "quero devolver"))
            self.assertIn("NENHUM TEMA", rag("perguntar", "vazaram os dados"))  # sem pedir, os prontos não entram
            self.assertIn("Garantia, por #VENDA", rag("explicar", "troca"))
            self.assertEqual(rag("caminho", "Troca", "elevador").split("\n")[:5], ["Troca", "  por #VENDA", "Garantia", "  por #OFICINA", "Elevador"])
            self.assertIn("não conversam", rag("caminho", "Troca", "Piscina"))
            revisao = rag("revisar")
            self.assertIn("Piscina: não conversa", revisao)
            self.assertNotIn("mais de um tema", revisao)
            self.assertIn("Elevador: sem outros jeitos", revisao)
            self.assertIn("4 temas e 4 etiquetas", rag("mapa", "m.html"))
            pagina = Path(d, "m.html").read_text(encoding="utf-8")
            self.assertEqual((pagina.count("</script>"), "/*DADOS*/" in pagina), (1, False))
            rag("exportar", "t.md")
            self.assertIn("## Garantia", Path(d, "t.md").read_text(encoding="utf-8"))
            self.assertIn("lgpd, receita-federal", rag("prontos", "todos"))
            self.assertIn("LGPD", rag("etiquetas"))
            self.assertIn("Não conheço", rag("voar"))

    def test_planilha_sugerida_entra_no_painel(self):
        roteiro = (RAIZ / "ia" / "criar-temas.md").read_text(encoding="utf-8")
        for coluna in empresas.Empresa.COLUNAS_DA_PLANILHA[:5]:
            self.assertIn(f"`{coluna}`", roteiro)


class LigacaoComClaude(ComPainel):
    def test_situacao_e_sinal(self):
        self.criar()
        slug, claude, falso = self.central.achar("Clínica Alfa").slug, self.dir / "Claude", self.dir / "python"
        ver = lambda: self.pedir("/api/claude")[1]  # noqa: E731
        with mock.patch.object(instalar, "pastas_do_claude", lambda: [claude] if claude.is_dir() else []), mock.patch.object(instalar, "PYTHON", falso):
            self.assertEqual(ver(), {"situacao": "sem-claude", "conectado": False, "consulta": 0})
            claude.mkdir()
            self.assertEqual(ver()["situacao"], "desligado")
            falso.touch()
            instalar.alterar_configuracao(claude, f"rag-{slug}", {"command": "x", "args": ["/outro/lugar/servidor_mcp.py", slug]})
            self.assertEqual(ver()["situacao"], "mudou")
            instalar.alterar_configuracao(claude, f"rag-{slug}", {"command": "x", "args": [str(RAIZ / "programa" / "servidor_mcp.py"), slug]})
            self.assertEqual((ver()["situacao"], ver()["conectado"]), ("ligado", False))
            sinal = self.central.achar("Clínica Alfa").dados / "conector.txt"
            sinal.touch()
            self.assertEqual((ver()["conectado"], ver()["consulta"]), (True, 0))
            sinal.write_text("1700000000", encoding="utf-8")
            self.assertEqual(ver()["consulta"], 1700000000)
            os.utime(sinal, (0, 0))  # o Claude foi fechado
            self.assertFalse(ver()["conectado"])
            self.assertEqual(self.pedir("/api/desligar-claude", {})[1]["situacao"], "desligado")


class Instalador(unittest.TestCase):
    def test_encontra_o_claude_em_todas_as_pastas_do_windows(self):
        with tempfile.TemporaryDirectory() as d:
            roaming, local = Path(d, "Roaming"), Path(d, "Local")
            self.assertEqual([p for p in instalar.pastas_no_windows(roaming, local) if p.is_dir()], [])
            esperadas = [local / "Claude-Data/claude_abc", local / "Packages/Claude_abc/LocalCache/Roaming/Claude", roaming / "Claude"]
            for pasta in [*esperadas, local / "Claude-Data/outra", local / "Packages/Outro_abc"]:
                pasta.mkdir(parents=True)
            self.assertEqual([p for p in instalar.pastas_no_windows(roaming, local) if p.is_dir()], esperadas)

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


class PessoasESetores(ComPainel):
    def setUp(self):
        super().setUp()
        self.empresa = e = self.criar()
        for t in e.temas()["temas"]:
            e.apagar_tema(t)
        for titulo, tag, texto in (("Horário", "atendimento", "Aberto às 8h."), ("Salários", "folha", "SEGREDO do pagamento."), ("Portão", "portaria", "Código na recepção.")):
            self.assertEqual(self.salvar(titulo=titulo, etiquetas=tag, palavras="", conteudo=texto)[0], 200)
        self.rh = self.pedir("/api/setor", {"nome": "RH", "etiquetas": "folha"})[1]["setores"][0]["id"]
        self.gestor = self.cookie

    def pessoa(self, usuario, setores=(), **k):
        codigo, r = self.pedir("/api/pessoa", {"nome": usuario, "usuario": usuario, "senha": "senha-boa-1", "setores": list(setores), **k})
        self.assertEqual(codigo, 200, r)
        return next(p for p in r["pessoas"] if p["usuario"] == usuario)

    def entrar(self, usuario, senha="senha-boa-1"):
        self.cookie = ""
        return self.pedir("/api/entrar", {"usuario": usuario, "senha": senha})[0]

    def test_nenhuma_rota_da_equipe_mostra_o_outro_setor(self):
        arquivo = next(t["arquivo"] for t in self.empresa.temas()["temas"] if t["titulo"] == "Salários")
        self.pedir("/api/tarefa", {"titulo": "Conferir SEGREDO", "etiquetas": "folha"})
        self.pedir("/api/tarefa", {"titulo": "Dúvida sobre salários", "coluna": "ia"})
        for _ in range(50):
            r = self.empresa.ver_quadro()["tarefas"]
            if all(t["situacao"] != "pendente" for t in r):
                break
            time.sleep(.05)
        self.assertIn("SEGREDO", str(r))
        preso, aberto = (next(t for t in r if x in t["titulo"]) for x in ("Conferir", "Dúvida"))
        self.pessoa("bia")
        self.assertEqual(self.entrar("bia"), 200)
        conversa = self.pedir("/api/conversar", {"pergunta": "salários"})[1]["conversa"]
        corpos = {"/api/perguntar": {"pergunta": "salários"}, "/api/conversar": {"pergunta": "folha salários", "conversa": conversa}, "/api/abrir-conversa": {"id": conversa},
                  "/api/apontar": {"pergunta": "pagamento", "arquivo": arquivo}, "/api/ajudou": {"pergunta": "pagamento", "arquivo": arquivo}, "/api/abrir": {"arquivo": arquivo},
                  "/api/nao-ajudou": {"pergunta": "salários"}, "/api/mover": {"id": preso["id"], "coluna": "feito"}, "/api/tarefa": {"titulo": "x", "etiquetas": "folha"},
                  "/api/refazer-resposta": {"id": preso["id"]}, "/api/aprovar-resposta": {"id": aberto["id"], "versao": aberto["versao"]},
                  "/api/guardar-no-cartao": {"id": preso["id"], "conversa": conversa, "mensagem": 1}}
        for (metodo, rota), (papel, _) in painel.ROTAS.items():
            if papel == "equipe":  # rota nova da equipe entra aqui sozinha
                codigo, r = self.pedir(rota, None if metodo == "GET" else corpos.get(rota, {}))
                for proibido in ("SEGREDO", "FOLHA", "Salários"):
                    self.assertNotIn(proibido, json.dumps(r, ensure_ascii=False).replace("folha salários", ""), rota)
        self.assertEqual(self.pedir("/api/conversar", {"cartao": preso["id"], "pergunta": ""})[0], 404)
        self.assertNotIn("SEGREDO", str(self.pedir("/api/conversar", {"cartao": aberto["id"], "pergunta": ""})))
        self.assertEqual(self.empresa.quadro.ler(preso["id"])["coluna"], "fazer")
        self.assertEqual(self.empresa.quadro.ler(aberto["id"])["coluna"], "ia")
        self.assertIn("tema de outro setor", str(self.empresa.lacunas()))

    def test_quem_e_do_setor_ve(self):
        self.pessoa("ana", [self.rh])
        self.entrar("ana")
        self.assertIn("SEGREDO", str(self.pedir("/api/perguntar", {"pergunta": "salários"})[1]))
        self.assertEqual(self.pedir("/api/temas")[0], 403)

    def test_senha_geral_da_equipe_so_ve_o_de_todos(self):
        self.pedir("/api/geral", {"senha_equipe": "equipe-123"})
        self.assertEqual(self.entrar("", "equipe-123"), 200)
        self.assertNotIn("SEGREDO", str(self.pedir("/api/perguntar", {"pergunta": "salários"})[1]))
        self.assertIn("8h", str(self.pedir("/api/perguntar", {"pergunta": "horário"})[1]))

    def test_mudancas_valem_na_hora(self):
        p = self.pessoa("ana", [self.rh])
        self.entrar("ana")
        self.empresa.salvar_pessoa({**p, "setores": []})
        self.assertNotIn("SEGREDO", str(self.pedir("/api/perguntar", {"pergunta": "salários"})[1]))
        self.empresa.salvar_pessoa({**p, "ativo": False})
        self.assertEqual(self.pedir("/api/etiquetas")[0], 401)
        self.assertEqual(self.entrar("ana"), 401)

    def test_trocar_a_propria_senha(self):
        self.pessoa("ana")
        self.entrar("ana")
        self.assertEqual(self.pedir("/api/minha-senha", {"atual": "errada", "nova": "senha-nova-2"})[0], 401)
        self.assertEqual(self.pedir("/api/minha-senha", {"atual": "senha-boa-1", "nova": ""})[0], 400)
        self.assertEqual(self.pedir("/api/minha-senha", {"atual": "senha-boa-1", "nova": "senha-nova-2"})[0], 200)
        self.assertEqual(self.pedir("/api/etiquetas")[0], 200)
        self.assertEqual(self.entrar("ana"), 401)
        self.assertEqual(self.entrar("ana", "senha-nova-2"), 200)

    def test_chave_presa_a_um_setor(self):
        livre, presa = (self.pedir("/api/chave", {"nome": "crm", "setores": s})[1]["chave"] for s in (None, []))
        self.assertIn("SEGREDO", str(self.api("perguntar", {"pergunta": "salários"}, livre)))
        for rota in ("perguntar", "recortar"):
            for corpo in ({"pergunta": "salários"}, {"pergunta": "x", "tags": ["folha"]}):
                self.assertNotIn("SEGREDO", str(self.api(rota, corpo, presa)))
        self.assertEqual(self.api("retorno", {"pergunta": "x", "ajudou": True, "tema": "Salários"}, presa)[0], 404)

    def test_etiqueta_renomeada_continua_presa(self):
        conteudo = planilha.escrever([("Temas", [20, 20, 40], [["Título", "Etiquetas", "Texto"], ["Horário", "atendimento", "Aberto às 8h."]]), ("Etiquetas", [20, 10, 20], [["Etiqueta", "Temas", "Novo nome"], ["FOLHA", "1", "pagamentos"]])])
        self.empresa.importar(conteudo)
        self.assertNotIn("Salários", str(self.empresa.titulos(())))
        self.assertIn("Salários", str(self.empresa.titulos((self.rh,))))

    def test_setor_e_pessoa_conferidos(self):
        self.pessoa("ana")
        for corpo in ({"nome": "", "usuario": "x1", "senha": "senha-boa-1"}, {"nome": "X", "usuario": "com espaço", "senha": "senha-boa-1"},
                      {"nome": "X", "usuario": "ANA", "senha": "senha-boa-1"}, {"nome": "X", "usuario": "novo", "senha": "curta"}):
            self.assertEqual(self.pedir("/api/pessoa", corpo)[0], 400, corpo)
        self.assertEqual(self.pedir("/api/setor", {"nome": "rh", "etiquetas": "x"})[0], 400)
        self.assertNotIn("senha", str(self.pedir("/api/pessoas")[1]["pessoas"]))

    # ------------------------------------------------------- conversas
    def test_conversa_continua_e_e_so_de_quem_escreveu(self):
        self.salvar(titulo="Tag do carro", etiquetas="portaria", palavras="tag", conteudo="Peça na portaria.\n\n## Prazo\n\nO prazo de entrega é de 3 dias.\n\n## Valor\n\nCusta 20 reais.")
        self.pessoa("ana")
        self.pessoa("bia")
        self.entrar("ana")
        r = self.pedir("/api/conversar", {"pergunta": "bom dia"})[1]
        self.assertEqual(r["mensagem"]["situacao"], "conversa")
        c = r["conversa"]
        self.assertIn("portaria", str(self.pedir("/api/conversar", {"conversa": c, "pergunta": "perdi a tag"})[1]["mensagem"]["temas"]))
        r = self.pedir("/api/conversar", {"conversa": c, "pergunta": "qual o prazo?"})[1]
        self.assertTrue(r["mensagem"]["seguindo"])
        self.assertIn("3 dias", r["mensagem"]["trecho"])
        self.assertNotIn("20 reais", r["mensagem"]["trecho"])
        self.assertEqual(r["conversas"][0]["titulo"], "perdi a tag")
        self.assertEqual(self.pedir("/api/conversar", {"conversa": c, "pergunta": "quem descobriu o Brasil?"})[1]["mensagem"]["situacao"], "recusada")
        lida = self.pedir("/api/abrir-conversa", {"id": c})[1]["mensagens"]
        self.assertEqual(len(lida), 4)
        self.assertIn("3 dias", lida[2]["trecho"])
        ana = self.cookie
        self.entrar("bia")
        self.assertEqual(self.pedir("/api/conversas")[1]["conversas"], [])
        for rota, corpo in (("abrir-conversa", {"id": c}), ("conversar", {"conversa": c, "pergunta": "oi"})):
            self.assertEqual(self.pedir("/api/" + rota, corpo)[0], 404)
        self.pedir("/api/apagar-conversa", {"id": c})
        self.cookie = ana
        self.assertEqual(len(self.pedir("/api/conversas")[1]["conversas"]), 1)
        self.assertEqual(self.pedir("/api/apagar-conversa", {"id": c})[1]["conversas"], [])

    def test_continuacao_nao_pula_para_tema_parecido(self):
        with mock.patch.object(empresas, "PACOTES", {"lgpd": "LGPD"}):
            self.empresa.mudar_pacote({"pacote": "lgpd", "ligado": True})
        self.salvar(titulo="Documentos para convênio", etiquetas="convenio", palavras="plano de saúde", conteudo="Para exames, levar carteirinha, documento com foto e pedido médico.")
        c = self.pedir("/api/conversar", {"pergunta": "Aceitam plano de saúde?"})[1]["conversa"]
        r = self.pedir("/api/conversar", {"conversa": c, "pergunta": "e quais documentos eu levo?"})[1]["mensagem"]
        self.assertEqual([t["titulo"] for t in r["temas"]], ["Documentos para convênio"])
        r = self.pedir("/api/conversar", {"conversa": c, "pergunta": "vazaram os dados dos clientes, e agora?"})[1]["mensagem"]
        self.assertIn("Vazamento ou perda de dados", [t["titulo"] for t in r["temas"]])

    def banco(self):
        for titulo, palavras, texto in (("Banco: backups", "backup, restauração", "Restaura qualquer instante dos últimos 7 dias."), ("Banco: ficha técnica", "MySQL, banco", "MySQL no Amazon RDS, 111 tabelas.")):
            self.salvar(titulo=titulo, etiquetas="banco de dados", palavras=palavras, conteudo=texto)
        for i in range(12):
            self.salvar(titulo=f"Tabela {'abcdefghijkl'[i] * 4}", etiquetas="banco de dados", palavras="", conteudo="Registro.")

    def test_palavra_solta_nao_esconde_o_tema_certo(self):
        self.banco()
        titulos = lambda q: [t["titulo"] for t in self.pedir("/api/perguntar", {"pergunta": q})[1]["temas"]]  # noqa: E731
        self.assertEqual(titulos("Até quantos dias atrás dá para restaurar o banco?"), ["Banco: backups"])
        self.assertEqual(titulos("qual banco vocês usam?"), ["Banco: ficha técnica"])

    def test_palavras_relacionadas_que_nao_dizem_nada(self):
        """Temas importados com "como", "onde" e "atrás" não podem aparecer em qualquer pergunta."""
        self.banco()
        self.salvar(titulo="Radar", etiquetas="pesquisa", palavras="radar, como, onde, atrás, precisa, facial", conteudo="Estudo do sensor.")
        self.salvar(titulo="Facial não reconhece", etiquetas="acesso", palavras="facial", conteudo="Limpe a câmera.")
        self.salvar(titulo="Publicação do sistema", etiquetas="infra", palavras="deploy", conteudo="Vai pelo GitHub.")
        for pergunta, certo in (("Até quantos dias atrás dá para restaurar o banco?", ["Banco: backups"]), ("onde fica a capital da França?", []), ("facial não funciona", ["Facial não reconhece"]),
                                ("como publico uma versão?", ["Publicação do sistema"]), ("o que é o radar?", ["Radar"])):
            self.assertEqual([t["titulo"] for t in self.pedir("/api/perguntar", {"pergunta": pergunta})[1]["temas"]], certo, pergunta)

    def test_etiqueta_cheia_traz_os_mais_proximos(self):
        self.banco()
        acervo = recorte.carregar(self.empresa.pasta)
        self.assertEqual(recorte.buscar(acervo, ["banco de dados"], "o que tem na Tabela llll")[0]["titulo"], "Tabela llll")
        pedidos = []

        def ia(prompt):
            pedidos.append(prompt)
            if "<etiquetas>" in prompt:
                return "BANCO_DE_DADOS"
            return prompt.split("Tabela kkkk")[0].rsplit("\n", 1)[1].strip(". ") if "<titulos>" in prompt else "Resposta."
        r = recorte.responder(acervo, "algo que só a IA entende", ia)
        self.assertEqual(([t["titulo"] for t in r["temas"]], len(pedidos)), (["Tabela kkkk"], 3))

    def test_falar_da_conversa_nao_e_recusa(self):
        self.banco()
        c = self.pedir("/api/conversar", {"pergunta": "restaurar o banco"})[1]["conversa"]
        r = self.pedir("/api/conversar", {"conversa": c, "pergunta": "oque voce consegue falar mais"})[1]["mensagem"]
        self.assertEqual((r["situacao"], r["intencao"]), ("conversa", "mais"))
        self.assertTrue(r["opcoes"])
        self.assertEqual(self.pedir("/api/abrir-conversa", {"id": c})[1]["mensagens"][1]["opcoes"], r["opcoes"])
        self.assertEqual(self.pedir("/api/conversar", {"pergunta": "o que você sabe?"})[1]["mensagem"]["intencao"], "assuntos")
        self.assertEqual(self.pedir("/api/conversar", {"conversa": c, "pergunta": "resuma em 2 linhas"})[1]["mensagem"]["intencao"], "resumo")
        self.assertNotIn("falar mais", str(self.empresa.lacunas()["lacunas"]))
        for pergunta in ("fale mais sobre backup", "tem wifi?", "quanto custa?"):
            self.assertEqual(empresas.conversas.intencao(pergunta), "", pergunta)

    def test_cartao_do_quadro_na_conversa(self):
        self.pessoa("ana", [self.rh])
        self.pessoa("bia")
        self.entrar("ana")
        t = self.pedir("/api/tarefa", {"titulo": "Pagamento do João", "descricao": "Perguntou a data", "etiquetas": "folha"})[1]["tarefas"][0]
        r = self.pedir("/api/conversar", {"cartao": t["id"], "pergunta": ""})[1]
        self.assertIn("SEGREDO", str(r["mensagem"]["temas"]))
        self.assertEqual(r["mensagem"]["cartao"]["titulo"], "Pagamento do João")
        lida = self.pedir("/api/abrir-conversa", {"id": r["conversa"]})[1]["mensagens"][0]
        self.assertEqual(lida["cartao"]["id"], t["id"])
        pedido = {"id": t["id"], "conversa": r["conversa"], "mensagem": r["mensagem"]["id"]}
        self.assertEqual(self.pedir("/api/guardar-no-cartao", pedido)[0], 200)
        self.assertIn("SEGREDO", self.empresa.quadro.ler(t["id"])["resposta"])
        # cartão sem etiqueta é de todos, mas a resposta guardada nele continua presa ao setor
        solto = next(x for x in self.pedir("/api/tarefa", {"titulo": "Solto"})[1]["tarefas"] if x["titulo"] == "Solto")
        self.assertEqual(self.pedir("/api/guardar-no-cartao", {**pedido, "id": solto["id"]})[0], 200)
        self.entrar("bia")
        self.assertNotIn("SEGREDO", str(self.pedir("/api/quadro")[1]))
        self.assertEqual(self.pedir("/api/guardar-no-cartao", pedido)[0], 404)
        self.assertEqual(self.pedir("/api/conversar", {"pergunta": ""})[0], 400)

    def test_cartao_com_ia_leva_o_chamado(self):
        self.empresa.config["ia"], pedidos = {"provedor": "openai", "modelo": "m"}, []
        t = self.pedir("/api/tarefa", {"titulo": "Que horas abre", "descricao": "Cliente Zé", "etiquetas": "atendimento"})[1]["tarefas"][0]
        with mock.patch.object(painel.modelos, "completar", lambda c, p, a=(): pedidos.append((p, a)) or "Às 8h."):
            c = self.pedir("/api/conversar", {"cartao": t["id"], "pergunta": "escreva a resposta"})[1]["conversa"]
            self.pedir("/api/conversar", {"conversa": c, "pergunta": "resuma"})
        self.assertIn("Cliente Zé", pedidos[0][0])
        self.assertIn("escreva a resposta", pedidos[0][0])
        self.assertIn("Cliente Zé", str(pedidos[1][1]))

    def test_conversa_com_ia_leva_o_que_foi_dito(self):
        self.empresa.config["ia"], pedidos = {"provedor": "openai", "modelo": "m"}, []

        def ia(config, prompt, anteriores=()):
            pedidos.append((prompt, anteriores))
            return "Abre às 8h." if len(pedidos) == 1 else "Às oito da manhã."
        with mock.patch.object(painel.modelos, "completar", ia):
            c = self.pedir("/api/conversar", {"pergunta": "horário de atendimento"})[1]["conversa"]
            r = self.pedir("/api/conversar", {"conversa": c, "pergunta": "resuma em uma frase"})[1]["mensagem"]
        self.assertEqual((r["resposta"], r["seguindo"], len(pedidos)), ("Às oito da manhã.", True, 2))
        self.assertIn("Aberto às 8h.", pedidos[1][0])
        self.assertIn({"role": "assistant", "content": "Abre às 8h."}, pedidos[1][1])

    def test_conversa_antiga_some_com_o_acesso(self):
        p = self.pessoa("ana", [self.rh])
        self.entrar("ana")
        self.empresa.config["ia"] = {"provedor": "openai", "modelo": "m"}
        with mock.patch.object(painel.modelos, "completar", lambda *a, **k: "O SEGREDO é dia 5."):
            c = self.pedir("/api/conversar", {"pergunta": "folha de salários"})[1]["conversa"]
        self.assertIn("SEGREDO", str(self.pedir("/api/abrir-conversa", {"id": c})[1]))
        self.empresa.salvar_pessoa({**p, "setores": []})
        self.assertNotIn("SEGREDO", str(self.pedir("/api/abrir-conversa", {"id": c})[1]))


PONTO = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"


class AlemDosTemas(ComPainel):
    """Imagens coladas no chat, links da internet e respostas que vão além dos temas."""

    def setUp(self):
        super().setUp()
        self.empresa = e = self.criar()
        for t in e.temas()["temas"]:
            e.apagar_tema(t)
        self.salvar(titulo="Horário", etiquetas="atendimento", palavras="", conteudo="Aberto às 8h.")
        self.empresa.config["ia"] = {"provedor": "anthropic", "modelo": "m", "chave": "k"}

    def conversar(self, **d):
        return self.pedir("/api/conversar", d)

    def test_sem_tema_a_ia_ajuda_e_avisa(self):
        pedidos = []
        with mock.patch.object(modelos, "completar", return_value="NENHUMA"), \
             mock.patch.object(modelos, "pesquisar", side_effect=lambda c, p, a, i: pedidos.append((p, a)) or ("ORIGEM: FORA\nVeja [1](https://loja.com.br/x)", [{"titulo": "Loja", "url": "https://loja.com.br/x"}])):
            r = self.conversar(pergunta="onde fica a galáxia mais próxima")[1]["mensagem"]
        self.assertEqual((r["situacao"], r["origem"], r["temas"], len(r["fontes"])), ("livre", "fora", [], 1))
        self.assertNotIn("ORIGEM", r["resposta"])
        self.assertIn("Nenhum tema da empresa", pedidos[0][0])
        self.assertEqual(len(self.empresa.lacunas()["lacunas"]), 1)  # o gestor continua sabendo que falta o tema

    def test_pedir_links_leva_o_tema_da_conversa(self):
        pedidos = []
        with mock.patch.object(modelos, "completar", return_value="Abre às 8h."):
            c = self.conversar(pergunta="horário de atendimento")[1]["conversa"]
        with mock.patch.object(modelos, "completar", side_effect=AssertionError), \
             mock.patch.object(modelos, "pesquisar", side_effect=lambda c, p, a, i: pedidos.append((p, a)) or ("ORIGEM: AMBOS\nAqui.", [])):
            r = self.conversar(conversa=c, pergunta="me mande  os links")[1]["mensagem"]
        self.assertEqual((r["situacao"], r["origem"], len(r["temas"])), ("livre", "ambos", 1))
        self.assertIn("8h", pedidos[0][0])
        self.assertIn({"role": "assistant", "content": "Abre às 8h."}, pedidos[0][1])
        self.assertEqual(self.empresa.lacunas()["lacunas"], [])

    def test_desligado_volta_a_recusar(self):
        self.assertEqual(self.pedir("/api/alem", {"temas": False, "internet": True})[1]["alem"]["temas"], False)
        with mock.patch.object(modelos, "completar", return_value="NENHUMA"), mock.patch.object(modelos, "pesquisar", side_effect=AssertionError):
            self.assertEqual(self.conversar(pergunta="me mande os links da galáxia")[1]["mensagem"]["situacao"], "recusada")

    def test_api_e_conectores_nao_vao_alem(self):
        with mock.patch.object(modelos, "completar", return_value="NENHUMA"), mock.patch.object(modelos, "pesquisar", side_effect=AssertionError):
            self.assertEqual(self.empresa.perguntar("me mande os links da galáxia")["situacao"], "recusada")

    def test_imagem_vai_para_a_ia_e_fica_so_com_a_pessoa(self):
        vistas = []
        with mock.patch.object(modelos, "completar", side_effect=lambda c, p, a=(), imagens=(): vistas.append(imagens) or "Placa com o horário de atendimento"), \
             mock.patch.object(modelos, "pesquisar", side_effect=lambda c, p, a, i: vistas.append((p, a, i)) or ("ORIGEM: TEMAS\nAbre às 8h.", [])):
            r = self.conversar(imagens=[PONTO])[1]
            nome = r["mensagem"]["imagens"][0]
            self.conversar(conversa=r["conversa"], pergunta="procure na internet outra")
        self.assertEqual(vistas[0][0][0], "image/png")
        self.assertIn("8h", vistas[1][0])  # o que foi lido na imagem achou o tema
        self.assertEqual(r["mensagem"]["origem"], "temas")
        self.assertTrue(any(m.get("imagens") for m in vistas[-1][1]))  # a imagem segue na conversa
        self.assertIsNotNone(self.empresa.imagem(nome, "gestor"))
        with self.assertRaises(empresas.Recusado):
            self.empresa.imagem(nome, "pessoa:outra")
        self.pedir("/api/apagar-conversa", {"id": r["conversa"]})
        self.assertEqual(list((self.empresa.dados / "imagens").glob("*")), [])

    def test_imagem_recusada(self):
        svg = "data:image/svg+xml;base64,PHN2Zz48c2NyaXB0Lz48L3N2Zz4="
        for ruim in ([svg], ["nada"], [PONTO] * 5, "x", [3]):
            self.assertEqual(self.conversar(pergunta="oi", imagens=ruim)[0], 400)
        self.empresa.config["ia"] = {}
        self.assertEqual(self.conversar(imagens=[PONTO])[0], 400)

    def test_busca_desligada_na_conta(self):
        with mock.patch.object(modelos, "completar", return_value="ORIGEM: FORA\nSem busca."), \
             mock.patch.object(modelos, "pesquisar", side_effect=modelos.ErroDoModelo("x", 400, "web search is not enabled")):
            r = self.conversar(pergunta="me mande os links da galáxia")[1]["mensagem"]
        self.assertIn("desligada", r["aviso"])
        self.assertEqual(r["resposta"], "Sem busca.")

    def test_fontes_da_resposta(self):
        blocos = [{"type": "text", "text": "Vou procurar."}, {"type": "web_search_tool_result", "content": [{"type": "web_search_result", "url": "https://a.com/x(1)", "title": "A"}, {"url": "https://b.com", "title": "B"}]},
                  {"type": "text", "text": "Custa 10.", "citations": [{"url": "https://a.com/x(1)", "title": "A"}]}]
        texto, fontes = modelos._com_fontes(blocos)
        self.assertEqual((texto, fontes), ("Custa 10. [1](https://a.com/x%281%29)", [{"titulo": "A", "url": "https://a.com/x(1)"}]))
        self.assertEqual(modelos._com_fontes([{"type": "web_search_tool_result", "content": {"error_code": "unavailable"}}, {"type": "text", "text": "Oi"}]), ("Oi", []))

    def test_previa_nao_olha_a_rede_interna(self):
        for ruim in ("127.0.0.1", "10.0.0.5", "192.168.0.1", "169.254.169.254", "::1", "::ffff:10.0.0.1"):
            self.assertFalse(imagens.publico(ruim))
        self.assertIsNone(imagens.previa("http://127.0.0.1:80/"))
        self.assertIsNone(imagens.previa("http://localhost/"))
        self.assertIsNone(imagens.previa("file:///etc/passwd"))
        self.assertEqual(imagens.foto_da_pagina('<meta content="/f.jpg?a=1&amp;b=2" property="og:image">'), "/f.jpg?a=1&b=2")

    def test_previa_baixa_a_foto_da_pagina(self):
        ponto = imagens.ler_envio([PONTO])[0][1]

        class Site(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == "/velho":
                    self.send_response(302)
                    self.send_header("Location", "/novo?a=1")
                    self.end_headers()
                    return
                corpo = ponto if self.path == "/f.png" else b'<html><meta property="og:image" content="/f.png"></html>'
                self.send_response(200)
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)
        site = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        aqui = [(2, 1, 6, "", ("127.0.0.1", site.server_port))]
        with mock.patch.object(imagens.socket, "getaddrinfo", return_value=aqui):
            self.assertIsNone(imagens.previa("http://loja.com.br/velho"))  # o nome aponta para dentro da rede
            with mock.patch.object(imagens, "publico", return_value=True):
                self.assertEqual(imagens.previa("http://loja.com.br/velho"), ("png", ponto))

    def test_o_que_pede_internet(self):
        for sim in ("me mande  os links", "me envie fotos do sensor", "onde comprar o radar?", "links", "pesquise na internet", "quero o link do produto", "me mostra uma imagem"):
            self.assertTrue(conversas.pede_internet(sim), sim)
        for nao in ("qual o prazo de reembolso", "posso publicar foto de paciente?", "a internet caiu", "horário de atendimento", "o cliente enviou o documento"):
            self.assertFalse(conversas.pede_internet(nao), nao)


class ContratosESLA(ComPainel):
    """Vigência, prazo dos chamados e a conferência do que se vai fazer contra as cláusulas."""
    BASE = {"cliente": "Residencial Boa Vista", "inicio": "2020-01-01", "fim": "2099-12-31", "atende": "comercial", "de": "08:00", "ate": "18:00", "niveis": [{"nome": "Normal", "resposta": 4, "solucao": 24}, {"nome": "Crítico", "resposta": 1, "solucao": "4"}],
            "clausulas": "- 5.1 É proibido reiniciar o servidor em horário comercial.\n- 7.2 Visita técnica exige aviso de 24 horas."}

    def setUp(self):
        super().setUp()
        self.empresa = self.criar()

    def contrato(self, **k):
        codigo, r = self.pedir("/api/contrato", {**self.BASE, **k})
        self.assertEqual(codigo, 200, r)
        return next(c for c in r["contratos"] if c["id"] == r["salvo"])

    def cartao(self, titulo="Reiniciar o servidor do Residencial Boa Vista", **k):
        return next(t for t in self.pedir("/api/tarefa", {"titulo": titulo, **k})[1]["tarefas"] if t["titulo"] == titulo)

    def test_guarda_como_tema_e_volta_igual(self):
        c = self.contrato()
        self.assertEqual((c["cliente"], len(c["clausulas"]), c["niveis"][1]["solucao"], c["vigencia"]["estado"], c["tags"]), ("Residencial Boa Vista", 2, 4, "ok", ["CONTRATO"]))
        tema = next(t for t in self.empresa.temas()["temas"] if t["contrato"])
        self.assertIn("resolver em até 24 horas", tema["conteudo"])
        mudado = self.contrato(id=c["id"], versao=c["versao"], cliente="Residencial Boa Vista", clausulas="Só uma")
        self.assertEqual((mudado["id"], mudado["clausulas"]), (c["id"], ["Só uma"]))
        self.assertEqual(self.pedir("/api/contrato", {**self.BASE, "id": c["id"], "versao": "velha"})[0], 409)
        self.assertEqual(self.pedir("/api/apagar-contrato", {"id": c["id"], "versao": mudado["versao"]})[1]["contratos"], [])

    def test_recusa_o_que_nao_faz_sentido(self):
        for ruim in ({"cliente": ""}, {"fim": "2019-01-01"}, {"fim": "31/12/2026"}, {"de": "19:00"}, {"niveis": [{"nome": "A", "resposta": "x"}]}, {"niveis": [{"nome": "A", "solucao": 1}, {"nome": "a", "solucao": 2}]},
                     {"fim": "", "niveis": [], "clausulas": ""}):
            self.assertEqual(self.pedir("/api/contrato", {**self.BASE, **ruim})[0], 400, ruim)

    def test_vigencia(self):
        hoje, ver = date(2026, 12, 22), lambda **k: contratos.vigencia({**contratos.montar(self.BASE), **k}, date(2026, 12, 22))
        self.assertEqual(hoje.day, 22)
        self.assertEqual(ver(fim="2027-01-03"), {"estado": "perto", "texto": "Vence em 12 dias"})
        self.assertEqual(ver(fim="2026-12-22")["texto"], "Vence hoje")
        self.assertEqual(ver(fim="2026-12-21")["estado"], "vencido")
        self.assertEqual(ver(fim="2026-12-21", renova=True)["estado"], "perto")
        self.assertEqual(ver(fim="2027-06-01")["estado"], "ok")
        self.assertEqual(ver(inicio="2027-01-01")["estado"], "futuro")

    def test_horas_comerciais_pulam_noite_e_fim_de_semana(self):
        c, quando = contratos.montar(self.BASE), lambda *a: datetime(*a).timestamp()
        self.assertEqual(contratos.somar(c, quando(2026, 12, 18, 17), 4), quando(2026, 12, 21, 11))  # sexta 17h + 4h = segunda 11h
        self.assertEqual(contratos.somar(c, quando(2026, 12, 19, 12), 1), quando(2026, 12, 21, 9))   # sábado
        self.assertEqual(contratos.somar(c, quando(2026, 12, 21, 6), 10), quando(2026, 12, 21, 18))  # fecha a conta no fim do dia
        self.assertEqual(contratos.somar({**c, "atende": "corrido"}, 1000, 2), 8200)

    def test_sla_do_cartao(self):
        c, h = {**contratos.montar(self.BASE), "atende": "corrido"}, 3600
        ver = lambda agora, **k: contratos.sla(c, {"nivel": "", "criada": 1e9, "coluna": "fazer", **k}, 1e9 + agora * h)  # noqa: E731
        self.assertEqual([ver(1)["estado"], ver(3.5)["estado"], ver(5)["estado"]], ["ok", "perto", "estourado"])
        self.assertIn("Resolver", ver(5, comecou=1e9 + h, coluna="fazendo")["texto"])
        self.assertIn("começou fora", ver(6, comecou=1e9 + 5 * h, coluna="fazendo")["texto"])
        self.assertEqual(ver(9, comecou=1e9 + h, concluida=1e9 + 9 * h, coluna="feito")["estado"], "cumprido")
        self.assertEqual(ver(99, comecou=1e9 + h, concluida=1e9 + 30 * h, coluna="feito")["estado"], "descumprido")
        self.assertEqual(ver(2, nivel="critico")["estado"], "estourado")

    def test_cartao_acha_o_cliente_e_avisa_sem_ia(self):
        c = self.contrato()
        a = self.cartao()["acordo"]
        self.assertEqual((a["id"], a["sozinho"], a["conferencia"]["risco"]), (c["id"], True, "leia"))
        self.assertIn("5.1", a["conferencia"]["itens"][0]["clausula"])
        self.assertIsNone(self.cartao("Trocar a lâmpada")["acordo"])
        self.assertIsNone(self.cartao("Outra do Residencial Boa Vista", contrato="-")["acordo"])
        self.assertEqual(self.cartao("Limpar cache", contrato=c["id"], nivel="Crítico")["acordo"]["sla"]["nivel"], "Crítico")
        self.assertEqual(self.pedir("/api/tarefa", {"titulo": "x", "contrato": "nada"})[0], 404)
        self.assertFalse(any("Contrato" in x["titulo"] for x in self.cartao()["temas"]))

    def test_ia_confere_uma_vez_e_refaz_quando_muda(self):
        self.empresa.config["ia"], pedidos = {"provedor": "openai", "modelo": "m"}, []
        c = self.contrato()
        resposta = '```json\n{"risco": "quebra", "itens": [{"clausula": 1, "porque": "É horário comercial.", "como_evitar": "Fazer após as 18h."}, {"clausula": 99, "porque": "x"}]}\n```'
        with mock.patch.object(modelos, "completar", side_effect=lambda *a, **k: pedidos.append(a[1]) or resposta):
            t = self.cartao()
            limite = time.time() + 5
            while t["acordo"]["conferencia"]["risco"] == "conferindo" and time.time() < limite:
                time.sleep(.02)
                t = next(x for x in self.pedir("/api/quadro")[1]["tarefas"] if x["id"] == t["id"])
            conferencia = t["acordo"]["conferencia"]
            self.assertEqual((conferencia["risco"], len(conferencia["itens"]), conferencia["itens"][0]["clausula"]), ("quebra", 1, "5.1 É proibido reiniciar o servidor em horário comercial."))
            self.pedir("/api/mover", {"id": t["id"], "coluna": "fazendo"})
            self.pedir("/api/quadro")
            self.assertEqual(len(pedidos), 1)  # mudar de coluna não gasta outra consulta
            r = self.pedir("/api/conferir-contrato", {"cartao": t["id"], "texto": "Vou reiniciar às 20h"})[1]
            self.assertIn("Vou reiniciar às 20h", pedidos[-1])
            self.assertEqual((r["risco"], r["por"]), ("quebra", "ia"))
            self.assertEqual(self.pedir("/api/conferir-contrato", {"contrato": c["id"], "texto": ""})[0], 400)
        self.assertIsNone(contratos.ler_conferencia({"clausulas": ["a"]}, '{"risco": "quebra", "itens": []}'))
        self.assertIsNone(contratos.ler_conferencia({"clausulas": ["a"]}, "não sei"))

    def test_setor_nao_ve_contrato_do_outro(self):
        self.contrato(etiquetas="juridico")
        self.pedir("/api/setor", {"nome": "Jurídico", "etiquetas": "juridico"})
        t, eq = self.cartao(), ()
        for escopo in (eq,):
            visto = next(x for x in self.empresa.ver_quadro(escopo)["tarefas"] if x["id"] == t["id"])
            self.assertIsNone(visto["acordo"])
            self.assertNotIn("proibido", str(self.empresa.ver_quadro(escopo)))
            self.assertEqual(self.empresa.ver_quadro(escopo)["alertas"], [])
            with self.assertRaises(empresas.Recusado):
                self.empresa.conferir_contrato({"cartao": t["id"], "texto": "x"}, escopo)

    def test_um_cliente_nao_se_mistura_com_o_outro(self):
        a, b = self.contrato(), self.contrato(cliente="Residencial Boa Vista Sul", clausulas="SEGREDO do outro")
        lista = [a, b]
        self.assertEqual(contratos.do_texto(lista, "câmera do boa vista parou")["id"], a["id"])
        self.assertEqual(contratos.do_texto(lista, "Boa Vista Sul sem luz")["id"], b["id"])
        self.assertIsNone(contratos.do_texto(lista, "residencial sem luz"))
        self.assertIsNone(contratos.do_texto([a, {**b, "cliente": "Mercado Lima"}], "Boa Vista e Lima"))
        self.empresa.config["ia"], pedidos = {"provedor": "openai", "modelo": "m"}, []
        with mock.patch.object(modelos, "completar", side_effect=lambda *x, **k: pedidos.append(x[1]) or "Este assunto não está autorizado."):
            for pergunta in ("o que diz o contrato do Boa Vista?", "posso reiniciar o servidor do Residencial Boa Vista"):
                r = self.pedir("/api/conversar", {"pergunta": pergunta})[1]["mensagem"]
                self.assertNotIn("SEGREDO", str(r) + str(pedidos))
        self.assertIn("proibido", str(pedidos))

    def test_le_word_e_texto(self):
        saida = io.BytesIO()
        with zipfile.ZipFile(saida, "w") as z:
            z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Cláusula 5.</w:t></w:r><w:r><w:t> Não reiniciar</w:t></w:r></w:p></w:body></w:document>')
        arquivo = "data:x;base64," + base64.b64encode(saida.getvalue()).decode()
        self.assertEqual(self.pedir("/api/ler-contrato", {"arquivo": arquivo})[0], 400)  # sem IA
        self.empresa.config["ia"], pedidos = {"provedor": "openai", "modelo": "m"}, []
        lido = '{"cliente": "ACME", "fim": "2027-01-01", "inicio": "ontem", "avisar": null, "niveis": [{"nome": "Alta", "resposta": 2, "solucao": null}], "clausulas": ["5. Não reiniciar", 3]}'
        with mock.patch.object(modelos, "completar", side_effect=lambda *a, **k: pedidos.append((a[1], k)) or lido):
            r = self.pedir("/api/ler-contrato", {"arquivo": arquivo})[1]
            self.assertEqual((r["cliente"], r["inicio"], r["niveis"][0]["solucao"], r["clausulas"]), ("ACME", "", "", ["5. Não reiniciar"]))
            self.assertIn("Cláusula 5. Não reiniciar", pedidos[0][0])
            pdf = "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.4 x").decode()
            self.assertEqual(self.pedir("/api/ler-contrato", {"arquivo": pdf})[0], 400)  # só a Claude lê PDF
            self.empresa.config["ia"]["provedor"] = "anthropic"
            self.assertEqual(self.pedir("/api/ler-contrato", {"arquivo": pdf})[0], 200)
            self.assertEqual(pedidos[-1][1]["imagens"][0][0], "application/pdf")
        self.assertEqual(modelos._montar("anthropic", {"role": "user", "content": "t", "imagens": [("application/pdf", b"x")]})["content"][0]["type"], "document")

    def test_quadro_antigo_ganha_as_colunas(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "q.db"
            with contextlib.closing(sqlite3.connect(caminho)) as db, db:
                db.execute("create table tarefas (id integer primary key autoincrement, titulo text, descricao text, tags text, responsavel text, prazo text, coluna text, versao integer default 1, mudou real, ordem real)")
                db.execute("insert into tarefas (titulo, descricao, tags, responsavel, prazo, coluna, mudou, ordem) values ('Velha', '', '[]', '', '', 'fazer', 1, 1)")
            t = quadro.Quadro(caminho).listar()[0][0]
            self.assertEqual((t["contrato"], t["criada"]), ("", None))
            self.assertIsNone(contratos.sla(contratos.montar(self.BASE), t, 1))


if __name__ == "__main__":
    unittest.main()
