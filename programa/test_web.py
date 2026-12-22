"""O conector da internet, do registro à consulta, como o Claude e o ChatGPT fazem.
Precisa das dependências do conector; sem elas, estes testes são pulados."""
import base64
import hashlib
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from empresas import Central  # noqa: E402

try:
    import mcp.server.auth.provider  # noqa: F401
    TEM_MCP = True
except ImportError:
    TEM_MCP = False

VOLTA = "https://claude.ai/api/mcp/auth_callback"


class SemSeguir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


ABRIR = urllib.request.build_opener(SemSeguir, urllib.request.ProxyHandler({})).open


@unittest.skipUnless(TEM_MCP, "sem as dependências do conector")
class ConectorWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.central = Central(cls.tmp.name)
        cls.empresa = e = cls.central.criar("Clínica Alfa", "gestor-alfa")
        for pacote in ("lgpd", "receita-federal"):
            e.mudar_pacote({"pacote": pacote, "ligado": False})
        for titulo, tag, texto in (("Horário", "atendimento", "Aberto às 8h."), ("Salários", "folha", "Segredo da folha."), ("Portão", "portaria", "Segredo do portão.")):
            e.salvar_tema({"titulo": titulo, "etiquetas": tag, "conteudo": texto})
        cls.setor = {s["nome"]: s["id"] for nome, tag in (("RH", "folha"), ("Portaria", "portaria"))
                     for s in e.salvar_setor({"nome": nome, "etiquetas": tag})["setores"]}
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            cls.porta = s.getsockname()[1]
        cls.base = f"http://127.0.0.1:{cls.porta}"
        cls.processo = subprocess.Popen([sys.executable, str(Path(__file__).with_name("servidor_web.py")), "--endereco", cls.base, "--porta", str(cls.porta),
                                         "--raiz", cls.tmp.name, "--filho"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        assert cls.processo.stdout.readline().strip() == f"PRONTO {cls.base}/mcp"

    @classmethod
    def tearDownClass(cls):
        cls.processo.stdin.close()  # é assim que o painel o encerra
        cls.processo.wait(15)
        cls.processo.stdout.close()
        cls.tmp.cleanup()

    def pessoa(self, nome, setores=(), **k):
        """O usuário é novo a cada teste, para o limite de tentativas de um não atrapalhar o outro."""
        usuario = f"{nome}-{secrets.token_hex(3)}"
        lista = self.empresa.salvar_pessoa({"nome": nome, "usuario": usuario, "senha": "senha-boa-1", "setores": [self.setor[s] for s in setores], **k})["pessoas"]
        return next(p for p in lista if p["usuario"] == usuario)

    def pedir(self, caminho, dados=None, **cabecalhos):
        """(código, corpo, cabeçalhos). dict vira formulário; bytes vai como está."""
        corpo = urllib.parse.urlencode(dados).encode() if isinstance(dados, dict) else dados
        try:
            r = ABRIR(urllib.request.Request(caminho if caminho.startswith("http") else self.base + caminho, corpo, {k.replace("_", "-"): v for k, v in cabecalhos.items()}), timeout=20)
        except urllib.error.HTTPError as erro:
            r = erro
        with r:
            return r.status, r.read().decode(), r.headers

    def registrar(self, volta=VOLTA):
        return self.pedir("/register", json.dumps({"client_name": "Claude", "redirect_uris": [volta], "token_endpoint_auth_method": "none",
                          "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"]}).encode(), Content_Type="application/json")

    def comecar(self, **k):
        cliente = json.loads(self.registrar()[1])["client_id"]
        prova = secrets.token_urlsafe(48)
        desafio = base64.urlsafe_b64encode(hashlib.sha256(prova.encode()).digest()).decode().rstrip("=")
        codigo, _, cab = self.pedir("/authorize?" + urllib.parse.urlencode({"response_type": "code", "client_id": cliente, "redirect_uri": VOLTA, "state": "abc",
                                    "code_challenge": desafio, "code_challenge_method": "S256", "resource": self.base + "/mcp", **k}))
        self.assertEqual(codigo, 302)
        return cliente, prova, cab["Location"]

    def entrar(self, usuario, senha="senha-boa-1"):
        """Do registro aos acessos: (cliente, resposta do /token)."""
        cliente, prova, pagina = self.comecar()
        self.assertEqual(self.pedir(pagina)[0], 200)
        codigo, _, cab = self.pedir(pagina, {"usuario": usuario, "senha": senha})
        if codigo != 302:
            return cliente, codigo
        volta = urllib.parse.urlsplit(cab["Location"])
        dados = dict(urllib.parse.parse_qsl(volta.query))
        self.assertEqual((f"{volta.scheme}://{volta.netloc}{volta.path}", dados["state"]), (VOLTA, "abc"))
        pedido = {"grant_type": "authorization_code", "code": dados["code"], "client_id": cliente, "redirect_uri": VOLTA, "code_verifier": prova}
        self.assertEqual(self.pedir("/token", {**pedido, "code_verifier": "x" * 50})[0], 400)  # sem a prova certa, o código não serve
        codigo, corpo, _ = self.pedir("/token", pedido)
        self.assertEqual(codigo, 200, corpo)
        self.assertEqual(self.pedir("/token", pedido)[0], 400)  # o código vale uma vez
        return cliente, json.loads(corpo)

    def chamar(self, acesso, ferramenta, **argumentos):
        codigo, corpo, _ = self.pedir("/mcp", json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": ferramenta, "arguments": argumentos}}).encode(),
                                      Content_Type="application/json", Accept="application/json, text/event-stream", Authorization=f"Bearer {acesso}", MCP_Protocol_Version="2025-06-18")
        return json.loads(corpo)["result"]["content"][0]["text"] if codigo == 200 else codigo

    def test_descoberta(self):
        codigo, _, cab = self.pedir("/mcp", b"{}", Content_Type="application/json")
        self.assertEqual(codigo, 401)
        recurso = json.loads(self.pedir(re.search(r'resource_metadata="([^"]+)"', cab["WWW-Authenticate"])[1])[1])
        self.assertEqual(recurso["resource"], self.base + "/mcp")
        dados = json.loads(self.pedir("/.well-known/oauth-authorization-server")[1])
        self.assertEqual(dados["code_challenge_methods_supported"], ["S256"])
        self.assertTrue(dados["registration_endpoint"])

    def test_cada_pessoa_ve_o_seu_setor(self):
        _, ana = self.entrar(self.pessoa("ana", ["RH"])["usuario"])
        _, bia = self.entrar(self.pessoa("bia", ["Portaria"])["usuario"])
        _, chefe = self.entrar(self.pessoa("chefe", papel="gestor")["usuario"])
        self.assertIn("Segredo da folha", self.chamar(ana["access_token"], "buscar_conhecimento", tags=["folha"]))
        self.assertIn("8h", self.chamar(bia["access_token"], "buscar_conhecimento", tags=["atendimento"]))
        self.assertNotIn("Segredo", self.chamar(bia["access_token"], "buscar_conhecimento", tags=["folha"]))
        lista = self.chamar(bia["access_token"], "listar_etiquetas")
        self.assertNotIn("FOLHA", lista)
        self.assertNotIn("Salários", lista)
        self.assertIn("Salários", self.chamar(chefe["access_token"], "listar_etiquetas"))
        self.chamar(bia["access_token"], "registrar_sem_resposta", pergunta="Tem estacionamento?")
        self.assertIn("Tem estacionamento?", str(self.empresa.lacunas()))

    def test_tirar_o_acesso_vale_na_hora(self):
        for mudar in (lambda p: self.empresa.salvar_pessoa({**p, "ativo": False}), lambda p: self.empresa.salvar_pessoa({**p, "senha": "outra-senha-1"}), self.empresa.apagar_pessoa):
            p = self.pessoa("caio")
            cliente, dados = self.entrar(p["usuario"])
            self.assertIn("8h", self.chamar(dados["access_token"], "buscar_conhecimento", tags=["atendimento"]))
            mudar(p)
            self.assertEqual(self.chamar(dados["access_token"], "listar_etiquetas"), 401)
            self.assertEqual(self.pedir("/token", {"grant_type": "refresh_token", "refresh_token": dados["refresh_token"], "client_id": cliente})[0], 400)

    def test_mudar_de_setor_vale_na_hora(self):
        p = self.pessoa("duda", ["RH"])
        _, dados = self.entrar(p["usuario"])
        self.assertIn("FOLHA", self.chamar(dados["access_token"], "listar_etiquetas"))
        self.empresa.salvar_pessoa({**p, "setores": []})
        self.assertNotIn("FOLHA", self.chamar(dados["access_token"], "listar_etiquetas"))

    def test_renovacao_troca_o_acesso(self):
        cliente, dados = self.entrar(self.pessoa("eva")["usuario"])
        pedido = {"grant_type": "refresh_token", "refresh_token": dados["refresh_token"], "client_id": cliente}
        codigo, corpo, _ = self.pedir("/token", pedido)
        self.assertEqual(codigo, 200)
        self.assertIn("8h", self.chamar(json.loads(corpo)["access_token"], "buscar_conhecimento", tags=["atendimento"]))
        self.assertEqual(self.pedir("/token", pedido)[0], 400)  # a renovação antiga morreu
        self.assertEqual(self.chamar(dados["refresh_token"], "listar_etiquetas"), 401)  # e não serve de acesso

    def test_so_devolve_ao_claude_e_ao_chatgpt(self):
        for ruim in ("https://golpe.com/api/mcp/auth_callback", "https://claude.ai.golpe.com/api/mcp/auth_callback", "http://claude.ai/api/mcp/auth_callback", "https://claude.ai/outra",
                     "https://claude.ai@golpe.com/api/mcp/auth_callback", "https://chatgpt.com/share/x", "javascript:alert(1)"):
            self.assertEqual(self.registrar(ruim)[0], 400, ruim)
        for boa in ("https://chatgpt.com/connector/oauth/abc", "https://chatgpt.com/connector_platform_oauth_redirect", "http://localhost:3118/callback"):
            self.assertEqual(self.registrar(boa)[0], 201, boa)

    def test_senhas_gerais_e_erradas_nao_entram(self):
        self.assertEqual(self.entrar("", "gestor-alfa")[1], 401)
        self.assertEqual(self.entrar("gestor", "gestor-alfa")[1], 401)
        p = self.pessoa("fabio")
        _, _, pagina = self.comecar()
        codigos = [self.pedir(pagina, {"usuario": p["usuario"], "senha": "errada"})[0] for _ in range(6)]
        self.assertEqual(codigos, [401] * 5 + [429])

    def test_pagina_segura(self):
        _, _, pagina = self.comecar()
        _, corpo, cab = self.pedir(pagina, {"usuario": '"><script>x</script>', "senha": "x"})
        self.assertNotIn("<script>", corpo)
        self.assertIn("frame-ancestors 'none'", cab["Content-Security-Policy"])
        self.assertEqual(self.pedir("/entrar?pedido=inventado")[0], 400)
        self.assertEqual(self.pedir("/mcp", b"{}", Host="outro.com", Content_Type="application/json")[0] in (401, 403, 421), True)

    def test_nada_do_painel_fica_exposto(self):
        for caminho in ("/", "/api/estado", "/api/config", "/v1/models"):
            self.assertEqual(self.pedir(caminho)[0], 404, caminho)

    def test_acessos_guardados_so_como_resumo(self):
        _, dados = self.entrar(self.pessoa("gil")["usuario"])
        for arquivo in (Path(self.tmp.name) / "dados").glob("conector-web.db*"):
            conteudo = arquivo.read_bytes()
            self.assertNotIn(dados["access_token"].encode(), conteudo)
            self.assertNotIn(dados["refresh_token"].encode(), conteudo)


@unittest.skipUnless(TEM_MCP and os.name != "nt", "usa um cloudflared de mentira em shell")
class EnderecoProvisorio(unittest.TestCase):
    def test_pega_o_endereco_e_fecha_o_tunel(self):
        import servidor_web
        with tempfile.TemporaryDirectory() as d:
            falso = Path(d) / "cloudflared"
            falso.write_text('#!/bin/sh\necho "INF Requesting new quick Tunnel on trycloudflare.com..." >&2\necho "INF |  https://nome-de-teste.trycloudflare.com  |" >&2\nexec sleep 60\n')
            falso.chmod(0o755)
            antes, os.environ["PATH"] = os.environ["PATH"], f"{d}:{os.environ['PATH']}"
            try:
                processo, endereco = servidor_web.abrir_tunel(1)
            finally:
                os.environ["PATH"] = antes
            self.assertEqual(endereco, "https://nome-de-teste.trycloudflare.com")
            processo.kill()
            processo.wait()
            processo.stderr.close()
            time.sleep(0.1)


if __name__ == "__main__":
    unittest.main()
