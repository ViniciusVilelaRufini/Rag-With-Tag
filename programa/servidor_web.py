"""Conector para o Claude e o ChatGPT na web, com login por pessoa.

  python servidor_web.py --tunel                             # endereço provisório da Cloudflare, para testar
  python servidor_web.py --endereco https://rag.empresa.com  # endereço próprio, que aponta para a porta 8767

O painel faz isso pelo botão "Ligar na internet". Cada pessoa entra com o usuário e a senha dela e só recebe
os temas do setor dela. A senha geral do gestor e a da equipe não valem aqui. Sair do cadastro, ser
desativada ou trocar a senha corta o acesso na consulta seguinte.

O painel não passa por este endereço: aqui só existem o login e as três ferramentas de consulta.
"""
import argparse
import hashlib
import html
import json
import re
import secrets
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

import anyio
import uvicorn
from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import (AccessToken, AuthorizationCode, AuthorizeError, RefreshToken, RegistrationError, TokenError,
                                      construct_redirect_uri)
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.transport_security import TransportSecuritySettings
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from starlette.responses import HTMLResponse, RedirectResponse

import ferramentas
import pessoas
import recorte
from empresas import SENHA_FALSA, confere_senha
from historico import Historico

PORTA = 8767
HORA = 3600
VALE_ACESSO, VALE_RENOVACAO, VALE_PEDIDO = HORA, 30 * 24 * HORA, 600
ESCOPO = "consultar"


def volta_permitida(endereco):
    """Para onde o login pode devolver a pessoa: Claude, ChatGPT ou um programa do próprio computador dela.
    Sem esta lista, um site qualquer poderia pedir o login e ficar com o acesso."""
    p = urlsplit(str(endereco))
    if p.username or p.password or p.fragment:
        return False
    if p.scheme == "https" and p.port in (None, 443):
        return p.hostname in ("claude.ai", "claude.com") and p.path == "/api/mcp/auth_callback" or p.hostname == "chatgpt.com" and (
            p.path == "/connector_platform_oauth_redirect" or p.path.startswith("/connector/oauth/"))
    return p.scheme == "http" and p.hostname in ("localhost", "127.0.0.1", "::1")


def resumo(segredo):
    return hashlib.sha256(segredo.encode()).hexdigest()


class Cadastro:
    """Lê o que o painel gravou. Este programa nunca escreve na configuração das empresas."""

    def __init__(self, raiz):
        self.raiz, self.lidos, self.historicos = Path(raiz), {}, {}

    def config(self, slug):
        arquivo = self.raiz / "dados" / slug / "config.json"
        try:
            info = arquivo.stat()
            marca = (info.st_mtime_ns, info.st_size, info.st_ino)
            if self.lidos.get(slug, (None,))[0] != marca:
                self.lidos[slug] = (marca, json.loads(arquivo.read_text(encoding="utf-8")))
            return self.lidos[slug][1]
        except (OSError, ValueError):
            return None  # sem cadastro legível, ninguém entra

    def empresas(self):
        achadas = {p.parent.name: self.config(p.parent.name) for p in sorted((self.raiz / "dados").glob("*/config.json"))}
        return {slug: c for slug, c in achadas.items() if c}

    def pessoa(self, slug, identificador, marca):
        """A pessoa, se o acesso dado a ela ainda vale."""
        config = self.config(slug)
        p = pessoas.por_id(config, identificador) if config else None
        return p if p and p["ativo"] and p["marca"] == marca else None

    def entrar(self, empresa, usuario, senha):
        todas = self.empresas()
        alvo = recorte.radicais(empresa)
        slug = next(iter(todas), None) if len(todas) == 1 else next((s for s, c in todas.items() if alvo and recorte.radicais(c["empresa"]) == alvo), None)
        p = pessoas.achar(todas[slug], usuario) if slug else None
        certa = confere_senha(senha, p["senha"] if p else SENHA_FALSA)  # mesmo tempo de resposta, exista ou não
        return (slug, p) if p and certa and p["ativo"] else (None, None)

    def contexto(self, slug, pessoa):
        config = self.config(slug)
        temas = recorte.carregar(self.raiz / "empresas" / slug)
        if slug not in self.historicos:
            self.historicos[slug] = Historico(self.raiz / "dados" / slug / "historico.db")
        return pessoas.filtrar(config, pessoas.escopo_de(pessoa), temas), self.historicos[slug]


class Limite:
    def __init__(self):
        self.vistos, self.trava = {}, threading.Lock()

    def passou(self, alvo, maximo, janela=60):
        agora = time.time()
        with self.trava:
            if len(self.vistos) > 5000:
                self.vistos = {k: v for k, v in self.vistos.items() if v and agora - v[-1] < janela}
            recentes = [t for t in self.vistos.get(alvo, []) if agora - t < janela]
            if len(recentes) >= maximo:
                return True
            self.vistos[alvo] = recentes + [agora]
            return False


class Portaria:
    """O login (OAuth). A biblioteca oficial cuida do protocolo; aqui ficam a senha e os acessos dados.
    Só o resumo de cada acesso é guardado: quem copiar o arquivo não consegue usá-los."""

    def __init__(self, cadastro, endereco):
        self.cadastro, self.recurso, self.base = cadastro, f"{endereco}/mcp", endereco
        self.pedidos, self.codigos, self.limite = {}, {}, Limite()
        self.arquivo = cadastro.raiz / "dados" / "conector-web.db"
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.abrir()) as db, db:
            db.execute("create table if not exists clientes (id text primary key, dados text, criado real)")
            db.execute("""create table if not exists acessos (resumo text primary key, tipo text, familia text, cliente text,
                slug text, pessoa text, marca text, recurso text, expira real)""")
            db.execute("delete from acessos where expira < ?", (time.time(),))

    def abrir(self):
        return sqlite3.connect(self.arquivo, timeout=10)

    # ------------------------------------------------ quem pede o login
    async def get_client(self, client_id):
        with closing(self.abrir()) as db:
            linha = db.execute("select dados from clientes where id = ?", (client_id,)).fetchone()
        return OAuthClientInformationFull.model_validate_json(linha[0]) if linha else None

    async def register_client(self, client_info):
        if not client_info.redirect_uris or not all(volta_permitida(u) for u in client_info.redirect_uris):
            raise RegistrationError("invalid_redirect_uri", "Este conector só aceita o Claude e o ChatGPT.")
        if self.limite.passou("registro", 30):
            raise RegistrationError("invalid_client_metadata", "Muitos pedidos. Espere um minuto.")
        with closing(self.abrir()) as db, db:
            # registro que nunca virou acesso some depois de um dia
            db.execute("delete from clientes where criado < ? and id not in (select cliente from acessos)", (time.time() - 24 * HORA,))
            if db.execute("select count(*) from clientes").fetchone()[0] >= 2000:
                raise RegistrationError("invalid_client_metadata", "Muitos registros. Tente mais tarde.")
            db.execute("insert into clientes values (?, ?, ?)", (client_info.client_id, client_info.model_dump_json(), time.time()))

    async def authorize(self, client, params):
        pedido = (params.resource or self.recurso).rstrip("/")
        if pedido not in (self.recurso, self.base):
            raise AuthorizeError("invalid_target", "Este login não vale para outro endereço.")
        agora = time.time()
        self.pedidos = {k: v for k, v in self.pedidos.items() if v[2] > agora}
        if len(self.pedidos) >= 1000:
            raise AuthorizeError("temporarily_unavailable", "Muitos pedidos. Espere alguns minutos.")
        chave = secrets.token_urlsafe(32)
        self.pedidos[chave] = (client, params, agora + VALE_PEDIDO)
        return f"{self.base}/entrar?pedido={chave}"

    # -------------------------------------------------- a página de login
    async def pagina(self, request):
        chave = request.query_params.get("pedido", "")
        pedido = self.pedidos.get(chave)
        if not pedido or pedido[2] < time.time():
            return self.tela(None, "Este pedido de login venceu. Volte ao Claude ou ao ChatGPT e conecte de novo.", codigo=400)
        if request.method == "GET":
            return self.tela(pedido, "", chave)
        dados = await request.form(max_files=0, max_fields=10)
        campo = lambda nome, limite: str(dados.get(nome) or "")[:limite]  # noqa: E731
        empresa, usuario, senha = campo("empresa", 120), pessoas.limpar_usuario(campo("usuario", 120)), campo("senha", 300)
        if self.limite.passou(("usuario", recorte.radicais(empresa), usuario), 5) or self.limite.passou("todos", 60):
            return self.tela(pedido, "Muitas tentativas. Espere um minuto e tente de novo.", chave, 429, empresa, usuario)
        slug, pessoa = await anyio.to_thread.run_sync(self.cadastro.entrar, empresa, usuario, senha)
        if not pessoa:
            return self.tela(pedido, "Usuário ou senha incorretos.", chave, 401, empresa, usuario)
        if self.pedidos.pop(chave, None) is None:  # dois cliques: só o primeiro vale
            return self.tela(None, "Este pedido já foi usado. Volte ao Claude ou ao ChatGPT.", codigo=400)
        cliente, params, _ = pedido
        codigo, agora = secrets.token_urlsafe(32), time.time()
        self.codigos = {k: v for k, v in self.codigos.items() if v[0].expires_at > agora}
        self.codigos[codigo] = (AuthorizationCode(
            code=codigo, scopes=params.scopes or [ESCOPO], expires_at=agora + 60, client_id=cliente.client_id, code_challenge=params.code_challenge,
            redirect_uri=params.redirect_uri, redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            resource=self.recurso, subject=pessoa["id"]), slug, pessoa["marca"])
        return RedirectResponse(construct_redirect_uri(str(params.redirect_uri), code=codigo, state=params.state), 302, {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

    def tela(self, pedido, recado, chave="", codigo=200, empresa="", usuario=""):
        varias, destino, volta = len(self.cadastro.empresas()) != 1, "", ""
        if pedido:
            p = urlsplit(str(pedido[1].redirect_uri))
            destino = {"claude.ai": "O Claude", "claude.com": "O Claude", "chatgpt.com": "O ChatGPT"}.get(p.hostname, "Um programa deste computador")
            volta = f"{p.scheme}://{p.netloc}"
        e = html.escape
        corpo = f"<h1>{'Entrar' if pedido else 'Não deu para entrar'}</h1>"
        if pedido:
            corpo += f"<p>{destino} quer consultar os temas da sua empresa. Ele recebe só os que você pode ver.</p>"
        if recado:
            corpo += f'<p class="aviso" role="alert">{e(recado)}</p>'
        if pedido:
            corpo += f'<form method="post" action="/entrar?pedido={e(chave)}">'
            if varias:
                corpo += f'<label for="empresa">Empresa</label><input id="empresa" name="empresa" required value="{e(empresa)}">'
            corpo += (f'<label for="usuario">Usuário</label><input id="usuario" name="usuario" autocomplete="username" autocapitalize="none" required value="{e(usuario)}">'
                      '<label for="senha">Senha</label><input id="senha" name="senha" type="password" autocomplete="current-password" required>'
                      '<button>Entrar e permitir</button></form><p class="suave">Se não foi você que começou isto agora, feche esta página. Quem cria o usuário é o gestor, no painel.</p>')
        pagina = f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Entrar</title>
<style>:root{{--papel:#F5F3EE;--ponto:rgba(30,34,39,.1);--painel:#FCFBF8;--tinta:#1E2227;--tinta2:#555A61;--movel:#EAE5DB;--regua:#CFC9BC;--azul:#2F5FD0;--azul-claro:#E2E9FB;--laranja:#B0450C;color-scheme:light}}
@media(prefers-color-scheme:dark){{:root{{--papel:#15181D;--ponto:rgba(236,232,222,.11);--painel:#1E2228;--tinta:#ECE8DE;--tinta2:#B4B6B8;--movel:#262B32;--regua:#454B54;--azul:#93B3FF;--azul-claro:#24314F;--laranja:#FFA36B;color-scheme:dark}}}}
*{{box-sizing:border-box}}body{{font:17px/1.5 "IBM Plex Sans","Segoe UI",system-ui,sans-serif;color:var(--tinta);background:var(--papel) radial-gradient(circle at 1px 1px,var(--ponto) 1px,transparent 0) 0 0/22px 22px;margin:0;padding:6vh 16px}}
main{{max-width:440px;margin:auto;background:var(--painel);border:1.5px solid var(--tinta);padding:26px 28px;border-radius:10px;animation:chegar .3s cubic-bezier(.2,.75,.25,1)}}h1{{font:400 38px/1.05 "Instrument Serif","Iowan Old Style",Georgia,serif;margin:0 0 8px}}
.armario{{display:grid;grid-template-columns:repeat(4,1fr);gap:7px;max-width:290px;margin:0 0 24px;padding:8px;border:1.5px solid var(--tinta);border-radius:10px;background:var(--movel)}}.armario i{{display:grid;place-content:center;height:50px;border:1.5px solid var(--tinta);border-radius:6px;background:var(--painel);box-shadow:0 4px 0 var(--tinta);font:600 13px ui-monospace,Consolas,monospace}}
.armario i:nth-child(2){{transform:translateY(10px);border-color:var(--azul);background:var(--azul-claro);color:var(--azul);box-shadow:0 4px 0 var(--azul);animation:puxar .5s .3s cubic-bezier(.3,1.4,.5,1) backwards}}
label{{display:block;font-weight:600;margin:16px 0 4px}}input{{width:100%;min-height:48px;font:inherit;color:inherit;background:var(--painel);padding:10px 12px;border:1.5px solid var(--tinta);border-radius:6px}}
button{{font:600 16px ui-monospace,Consolas,monospace;margin-top:22px;width:100%;min-height:50px;border:1.5px solid var(--tinta);border-radius:6px;background:var(--tinta);color:var(--papel);cursor:pointer;transition:transform .14s,box-shadow .14s}}button:hover{{transform:translateY(-2px);box-shadow:0 3px 0 var(--azul)}}button:active{{transform:translateY(1px);box-shadow:none}}
:focus-visible{{outline:3px solid var(--azul);outline-offset:3px}}.aviso{{border:1.5px dashed var(--laranja);color:var(--laranja);padding:10px 14px;border-radius:8px;animation:negar .32s}}.suave{{color:var(--tinta2);font-size:15px}}
@keyframes chegar{{from{{opacity:0;transform:translateY(14px)}}}}@keyframes puxar{{from{{transform:none}}}}@keyframes negar{{20%{{transform:translateX(-5px)}}45%{{transform:translateX(4px)}}70%{{transform:translateX(-2px)}}}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important;transition:none!important}}}}</style><main><div class="armario" aria-hidden="true"><i></i><i>TAG</i><i></i><i></i></div>{corpo}</main></html>"""
        return HTMLResponse(pagina, codigo, {
            "Cache-Control": "no-store", "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
            # o navegador também confere aqui o endereço para onde o formulário redireciona
            "Content-Security-Policy": f"default-src 'none'; style-src 'unsafe-inline'; form-action 'self' {volta}; base-uri 'none'; frame-ancestors 'none'"})

    # ------------------------------------------------------- os acessos
    def _dar(self, cliente, slug, pessoa, marca, escopos, familia=None, db=None):
        acesso, renovacao, agora = secrets.token_urlsafe(32), secrets.token_urlsafe(32), time.time()
        familia = familia or secrets.token_hex(16)
        db.executemany("insert into acessos values (?, ?, ?, ?, ?, ?, ?, ?, ?)", [
            (resumo(segredo), tipo, familia, cliente, slug, pessoa, marca, self.recurso, agora + vale)
            for segredo, tipo, vale in ((acesso, "acesso", VALE_ACESSO), (renovacao, "renovacao", VALE_RENOVACAO))])
        return OAuthToken(access_token=acesso, token_type="Bearer", expires_in=VALE_ACESSO, scope=" ".join(escopos), refresh_token=renovacao)

    def _ler(self, segredo, tipo):
        with closing(self.abrir()) as db:
            linha = db.execute("select cliente, slug, pessoa, marca, recurso, expira from acessos where resumo = ? and tipo = ? and expira > ?",
                               (resumo(segredo), tipo, time.time())).fetchone()
        if not linha or not self.cadastro.pessoa(*linha[1:4]):  # demitida, desativada ou com senha nova: não vale mais
            return None
        cliente, slug, pessoa, _, recurso, expira = linha
        return {"token": segredo, "client_id": cliente, "scopes": [ESCOPO], "expires_at": int(expira), "resource": recurso, "subject": f"{slug}/{pessoa}"}

    async def load_authorization_code(self, client, authorization_code):
        guardado = self.codigos.get(authorization_code)
        return guardado[0] if guardado and guardado[0].client_id == client.client_id else None

    async def exchange_authorization_code(self, client, authorization_code):
        guardado = self.codigos.pop(authorization_code.code, None)
        if not guardado or not self.cadastro.pessoa(guardado[1], guardado[0].subject, guardado[2]):
            raise TokenError("invalid_grant", "Código já usado ou vencido.")
        with closing(self.abrir()) as db, db:
            return self._dar(client.client_id, guardado[1], guardado[0].subject, guardado[2], authorization_code.scopes, db=db)

    async def load_refresh_token(self, client, refresh_token):
        lido = self._ler(refresh_token, "renovacao")
        return RefreshToken(**lido) if lido and lido["client_id"] == client.client_id else None

    async def exchange_refresh_token(self, client, refresh_token, scopes):
        with closing(self.abrir()) as db, db:
            db.execute("begin immediate")
            linha = db.execute("select slug, pessoa, marca, familia from acessos where resumo = ? and tipo = 'renovacao'", (resumo(refresh_token.token),)).fetchone()
            if not linha:  # já trocado
                raise TokenError("invalid_grant", "Acesso já renovado.")
            db.execute("delete from acessos where resumo = ? or expira < ?", (resumo(refresh_token.token), time.time()))
            return self._dar(client.client_id, *linha[:3], scopes, linha[3], db)

    async def load_access_token(self, token):
        lido = self._ler(token, "acesso")
        return AccessToken(**lido) if lido else None

    async def revoke_token(self, token):
        with closing(self.abrir()) as db, db:
            db.execute("delete from acessos where familia = (select familia from acessos where resumo = ?)", (resumo(token.token),))


def montar(raiz, endereco):
    cadastro = Cadastro(raiz)
    portaria = Portaria(cadastro, endereco)
    servidor = MCPServer("rag-with-tag", instructions=ferramentas.INSTRUCOES, auth_server_provider=portaria, log_level="WARNING", auth=AuthSettings(
        issuer_url=endereco, resource_server_url=portaria.recurso, required_scopes=[ESCOPO], scopes_supported=[ESCOPO], validate_token_resource=True,
        client_registration_options=ClientRegistrationOptions(enabled=True, valid_scopes=[ESCOPO], default_scopes=[ESCOPO]),
        revocation_options=RevocationOptions(enabled=True)))

    def contexto():
        slug, _, identificador = get_access_token().subject.partition("/")
        pessoa = pessoas.por_id(cadastro.config(slug) or {}, identificador)
        if not pessoa or not pessoa["ativo"]:
            raise PermissionError("Acesso encerrado.")
        return cadastro.contexto(slug, pessoa)

    ferramentas.registrar(servidor, contexto)
    servidor.custom_route("/entrar", methods=["GET", "POST"])(portaria.pagina)
    # Sem fluxo contínuo (SSE) nem estado entre pedidos: o endereço provisório da Cloudflare não aceita SSE
    return servidor.streamable_http_app(json_response=True, stateless_http=True, transport_security=TransportSecuritySettings(
        allowed_hosts=[urlsplit(endereco).netloc], allowed_origins=[endereco, "https://claude.ai", "https://claude.com", "https://chatgpt.com"]))


# ------------------------------------------------------- endereço provisório
def achar_cloudflared():
    candidatos = [shutil.which("cloudflared"), *(rf"{base}\cloudflared\cloudflared.exe" for base in (r"C:\Program Files (x86)", r"C:\Program Files"))]
    return next((c for c in candidatos if c and Path(c).is_file()), None)


def abrir_tunel(porta):
    """(processo, endereço). O endereço muda a cada vez que é ligado."""
    programa = achar_cloudflared()
    if not programa:
        sys.exit("Falta o cloudflared. No Windows, rode: winget install --id Cloudflare.cloudflared")
    processo = subprocess.Popen([programa, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{porta}"], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    achado, pronto, ultimas = [], threading.Event(), []

    def ler():  # continua lendo depois de achar: saída cheia travaria o túnel
        for linha in processo.stderr:
            ultimas[:] = (ultimas + [linha.strip()])[-4:]
            if not achado and (m := re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", linha)) and "api.trycloudflare" not in linha:
                achado.append(m[0])
                pronto.set()
        pronto.set()
    threading.Thread(target=ler, daemon=True).start()
    pronto.wait(45)
    if not achado:
        processo.kill()
        sys.exit("A Cloudflare não deu um endereço. Confira a internet e tente de novo.\n" + "\n".join(ultimas))
    return processo, achado[0]


def conferir_endereco(texto):
    p = urlsplit(texto.strip().rstrip("/"))
    local = p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost")
    if not (p.scheme == "https" or local) or not p.hostname or p.path or p.query or p.fragment or p.username:
        sys.exit("O endereço precisa ser só https:// e o nome, como https://rag.empresa.com")
    return f"{p.scheme}://{p.netloc.lower()}"


def main():
    opcoes = argparse.ArgumentParser(description="Conector do RAG with TAG para o Claude e o ChatGPT na web.")
    grupo = opcoes.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--tunel", action="store_true", help="endereço provisório da Cloudflare")
    grupo.add_argument("--endereco", help="endereço https que já aponta para esta porta")
    opcoes.add_argument("--porta", type=int, default=PORTA)
    opcoes.add_argument("--raiz", default=str(recorte.RAIZ), help=argparse.SUPPRESS)
    opcoes.add_argument("--filho", action="store_true", help=argparse.SUPPRESS)  # aberto pelo painel: fecha junto com ele
    args = opcoes.parse_args()
    tunel = None
    if args.endereco:
        endereco = conferir_endereco(args.endereco)
    else:
        tunel, endereco = abrir_tunel(args.porta)
    servidor = uvicorn.Server(uvicorn.Config(montar(args.raiz, endereco), host="127.0.0.1", port=args.porta, log_level="warning", access_log=False,
                                             server_header=False, timeout_graceful_shutdown=3))

    def vigiar():
        while not servidor.started:
            if servidor.should_exit:
                return
            time.sleep(0.05)
        print(f"PRONTO {endereco}/mcp", flush=True)
        if tunel:
            tunel.wait()
            print("O endereço provisório caiu.", file=sys.stderr, flush=True)
            servidor.should_exit = True

    def acompanhar_o_painel():
        sys.stdin.read()  # termina quando o painel fecha
        servidor.should_exit = True

    threading.Thread(target=vigiar, daemon=True).start()
    if args.filho:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        threading.Thread(target=acompanhar_o_painel, daemon=True).start()
    try:
        servidor.run()
    except KeyboardInterrupt:
        pass
    finally:
        if tunel and tunel.poll() is None:
            tunel.terminate()


if __name__ == "__main__":
    main()
