"""O painel no navegador e a API para outros sistemas.

  python programa/painel.py [--porta 8765] [--sem-navegador]

Porta 8765: o painel e a API. Porta 8766: só a API, para quando for preciso liberá-la
para um sistema de fora (veja docs/integrar-crm.md) sem expor o painel.
"""
import argparse
import getpass
import hashlib
import ipaddress
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.append(str(Path(__file__).resolve().parent.parent))  # onde está o instalar.py
import fontes  # noqa: E402
import imagens  # noqa: E402
import instalar  # noqa: E402
import modelos  # noqa: E402
import pessoas  # noqa: E402
import recorte  # noqa: E402
from empresas import SESSAO, Central, Recusado, uma_linha  # noqa: E402

# Lida uma vez só: se os arquivos forem atualizados com o painel aberto, tela e programa continuam combinando
PAGINA = Path(__file__).with_name("painel.html").read_text(encoding="utf-8")
VERSAO = hashlib.sha256(b"".join(p.read_bytes() for p in sorted(Path(__file__).parent.rglob("*.*")) if p.suffix in (".py", ".html", ".md"))).hexdigest()[:12]
LETRAS = {p.name: p for p in Path(__file__).with_name("fontes-tipograficas").glob("*.woff2")}
INSTRUCOES = recorte.RAIZ / "prompts" / "projeto.md"
MAXIMO = 5 * 1024 * 1024


def enderecos_na_rede():
    """Pergunta ao sistema qual placa de rede ele usaria. Nada é enviado, e não consulta o DNS,
    que em alguns Macs demora dezenas de segundos para desistir."""
    achados = set()
    for destino in ("192.168.254.254", "10.254.254.254", "172.30.254.254"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect((destino, 9))
                achados.add(s.getsockname()[0])
        except OSError:
            pass
    return sorted(a for a in achados if not a.startswith(("127.", "0.")))


class ConectorWeb:
    """Liga e desliga o servidor_web.py. Ele fecha junto com o painel."""

    def __init__(self):
        self.trava, self.processo, self.ligando, self.cancelar, self.endereco, self.erro = threading.Lock(), None, False, False, "", ""

    def situacao(self):
        with self.trava:
            if self.endereco and self.processo.poll() is not None:
                self.endereco, self.erro = "", "O conector parou. Ligue de novo."
            return {"ligado": bool(self.endereco), "ligando": self.ligando, "endereco": self.endereco, "erro": self.erro}

    def ligar(self, proprio, porta):
        with self.trava:
            if self.ligando or self.endereco:
                return
            self.ligando, self.erro, self.cancelar = True, "", False
        threading.Thread(target=self._abrir, args=(proprio, porta), daemon=True).start()

    def _abrir(self, proprio, porta):
        endereco = erro = ""
        processo = None
        try:
            with TRAVA_INSTALADOR:
                r = subprocess.run([sys.executable, str(recorte.RAIZ / "instalar.py"), "--preparar"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   timeout=600, stdin=subprocess.DEVNULL, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            if r.returncode:
                raise RuntimeError((r.stderr or r.stdout).strip()[-600:])
            processo = subprocess.Popen([str(instalar.PYTHON), str(recorte.RAIZ / "programa" / "servidor_web.py"), "--filho", "--porta", str(porta),
                                         *(["--endereco", proprio] if proprio else ["--tunel"])],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                                        env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            ultimas = []

            def ler_erros():
                for linha in processo.stderr:
                    ultimas[:] = (ultimas + [linha.strip()])[-6:]
            leitor = threading.Thread(target=ler_erros, daemon=True)
            leitor.start()
            linha = processo.stdout.readline().strip()
            if linha.startswith("PRONTO "):
                endereco = linha[7:]
            else:
                processo.wait(10)
                leitor.join(2)
                erro = "\n".join(ultimas) or "O conector não abriu."
        except Exception as falha:  # noqa: BLE001 - qualquer falha vira recado na tela
            erro = f"Não consegui ligar: {falha}"
        with self.trava:
            self.ligando, self.erro = False, erro
            self.processo, self.endereco = (processo, endereco) if endereco and not self.cancelar else (None, "")
            sobrou = processo if not self.endereco else None
        if sobrou and sobrou.poll() is None:  # desligaram enquanto abria
            self._fechar(sobrou)

    def desligar(self):
        with self.trava:
            self.cancelar = True
            processo, self.processo, self.endereco, self.erro = self.processo, None, "", ""
        if processo and processo.poll() is None:
            self._fechar(processo)

    @staticmethod
    def _fechar(processo):
        processo.stdin.close()
        try:
            processo.wait(8)
        except subprocess.TimeoutExpired:
            processo.kill()


CONECTOR_WEB = ConectorWeb()


class Pedido(BaseHTTPRequestHandler):
    server_version = "RagWithTag"
    sys_version = ""
    timeout = 90

    # --------------------------------------------------------- protocolo
    def log_message(self, *args):
        pass

    def enviar(self, codigo, corpo, tipo="application/json; charset=utf-8", extras=(), guardar=False):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        for nome, valor in (("Content-Type", tipo), ("Content-Length", str(len(corpo))), ("Cache-Control", "max-age=604800" if guardar else "no-store"),
                            ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
                            ("Referrer-Policy", "no-referrer"), *extras):
            self.send_header(nome, valor)
        self.end_headers()
        self.wfile.write(corpo)

    def host_conhecido(self):
        """Barra sites que apontem o próprio domínio para este computador."""
        nome = (self.headers.get("Host") or "").rsplit(":", 1)[0].lower()
        if nome in {"localhost", socket.gethostname().lower(), f"{socket.gethostname().lower()}.local"}:
            return True
        try:
            return bool(ipaddress.ip_address(nome))
        except ValueError:
            return False

    @property
    def neste_computador(self):
        return self.client_address[0] == "127.0.0.1"

    def ler_corpo(self):
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            tamanho = -1
        if not 0 <= tamanho <= MAXIMO:
            raise Recusado(413, "Arquivo grande demais (máximo de 5 MB).")
        return self.rfile.read(tamanho)

    @staticmethod
    def ler_json(corpo):
        try:
            dados = json.loads(corpo or b"{}")
        except ValueError:
            dados = None
        if not isinstance(dados, dict):
            raise Recusado(400, "Pedido inválido: envie um objeto JSON.")
        return dados

    def cookie(self):
        achado = re.search(r"(?:^|;\s*)rag_sessao=([\w-]+)", self.headers.get("Cookie") or "")
        return achado[1] if achado else ""

    def atender(self, metodo):
        caminho = self.path.split("?")[0]
        externo = caminho.startswith("/v1/")
        try:
            if externo:
                return self.atender_api(metodo, caminho)
            if self.server.so_api:
                raise Recusado(404, "Não encontrado.")
            return self.atender_painel(metodo, caminho)
        except Recusado as erro:
            codigo, mensagem = erro.codigo, str(erro)
        except recorte.AcervoInvalido as erro:
            codigo, mensagem = 422, str(erro)
        except (modelos.ErroDoModelo, fontes.ErroDaFonte) as erro:
            codigo, mensagem = 502, str(erro)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return None
        except Exception as erro:  # noqa: BLE001 - o programa não pode cair por causa de um pedido
            print(f"Erro em {caminho}: {erro!r}", file=sys.stderr)
            codigo, mensagem = 500, "Algo deu errado no programa. Veja a janela do painel para detalhes."
        # A API usa o formato de erro da OpenAI, que os sistemas compatíveis já entendem
        self.enviar(codigo, {"error": {"message": mensagem, "code": codigo}} if externo else {"erro": mensagem})

    def do_GET(self):
        self.atender("GET")

    def do_POST(self):
        self.atender("POST")

    # ------------------------------------------------- API para outros sistemas
    def atender_api(self, metodo, caminho):
        corpo = self.ler_corpo() if metodo == "POST" else b""
        tipo, _, chave = (self.headers.get("Authorization") or "").partition(" ")
        empresa, self.escopo = self.server.central.por_chave(chave.strip()) if tipo.lower() == "bearer" else (None, ())
        if not empresa:
            raise Recusado(401, "Chave ausente ou inválida. Envie o cabeçalho: Authorization: Bearer rag_...")
        if (metodo, caminho) == ("GET", "/v1/models"):
            return self.enviar(200, {"object": "list", "data": [{"id": "rag-with-tag", "object": "model", "created": 0, "owned_by": "rag-with-tag"}]})
        if (metodo, caminho) == ("POST", "/v1/perguntar"):
            d = self.ler_json(corpo)
            r = empresa.perguntar(d.get("pergunta"), d.get("tags"), escopo=self.escopo)
            return self.enviar(200, {"situacao": r["situacao"], "resposta": texto_da_resposta(r), "temas": r["temas"], "motivos": r["motivos"], "relacionados": [t["titulo"] for t in r["relacionados"]],
                                     "aviso": r["aviso"], "tokens": {"enviados": r["enviados"], "acervo_completo": r["completo"]}})
        if (metodo, caminho) == ("POST", "/v1/recortar"):
            d = self.ler_json(corpo)
            r = empresa.perguntar(d.get("pergunta"), d.get("tags"), com_ia=False, escopo=self.escopo)
            achou = r["situacao"] != "recusada"
            return self.enviar(200, {"situacao": "encontrada" if achou else "recusada", "prompt": r["prompt"], "resposta": "" if achou else r["resposta"],
                                     "temas": r["temas"], "motivos": r["motivos"], "tokens": {"enviados": r["enviados"], "acervo_completo": r["completo"]}})
        if (metodo, caminho) == ("POST", "/v1/retorno"):
            return self.enviar(200, self.retorno(empresa, self.ler_json(corpo)))
        if (metodo, caminho) == ("POST", "/v1/chat/completions"):
            return self.conversa(empresa, self.ler_json(corpo))
        raise Recusado(404, "Endereço não encontrado. Use /v1/perguntar, /v1/recortar ou /v1/chat/completions.")

    def retorno(self, empresa, d):
        """O outro sistema conta se a resposta serviu. É assim que o uso pelo CRM também ensina."""
        if not isinstance(d.get("ajudou"), bool) or not isinstance(d.get("pergunta"), str):
            raise Recusado(400, "Envie 'pergunta' (texto) e 'ajudou' (true ou false).")
        # Sem dizer quem respondeu, a mesma pergunta conta uma vez por dia
        origem = str(d.get("usuario") or f"{time.strftime('%Y-%m-%d')} {recorte.radicais(d['pergunta'])}")
        quem = "api:" + hashlib.sha256(origem.encode()).hexdigest()[:16]
        if not d["ajudou"]:
            empresa.nao_ajudou(d["pergunta"], quem, escopo=self.escopo)
            return {"ok": True, "aprendidas": []}
        tema = next((t for t in recorte.ativos(empresa.visiveis(self.escopo)) if recorte.mesmo_titulo(t["titulo"], str(d.get("tema") or ""))), None)
        if not tema:
            raise Recusado(404, "Informe em 'tema' o título de um tema ativo.")
        return {"ok": True, "aprendidas": empresa.confirmar(d["pergunta"][:2000], tema["arquivo"], quem, escopo=self.escopo)}

    def conversa(self, empresa, d):
        """Compatível com a API da OpenAI: o sistema só troca o endereço e a chave."""
        mensagens = []
        for m in d.get("messages") if isinstance(d.get("messages"), list) else []:
            conteudo = m.get("content") if isinstance(m, dict) else None
            if isinstance(conteudo, list):
                conteudo = "\n".join(p.get("text", "") for p in conteudo if isinstance(p, dict) and isinstance(p.get("text", ""), str))
            papel = {"developer": "system"}.get(m.get("role"), m.get("role")) if isinstance(m, dict) else None
            if isinstance(conteudo, str) and conteudo.strip() and papel in ("system", "user", "assistant"):
                mensagens.append({"role": papel, "content": conteudo})
        if not mensagens or mensagens[-1]["role"] != "user":
            raise Recusado(400, "A última mensagem precisa ser do usuário (role: user), em texto.")
        sistema = [m for m in mensagens if m["role"] == "system"]
        antes = [m for m in mensagens[:-1] if m["role"] != "system"][-10:]
        r = empresa.perguntar(mensagens[-1]["content"], anteriores=sistema + antes, escopo=self.escopo)
        texto, agora = texto_da_resposta(r), int(time.time())
        base = {"id": f"chatcmpl-{secrets.token_hex(12)}", "created": agora, "model": "rag-with-tag"}
        if d.get("stream"):
            partes = [{**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": fim}]}
                      for delta, fim in (({"role": "assistant", "content": texto}, None), ({}, "stop"))]
            fluxo = "".join(f"data: {json.dumps(p, ensure_ascii=False)}\n\n" for p in partes) + "data: [DONE]\n\n"
            return self.enviar(200, fluxo.encode(), "text/event-stream; charset=utf-8")
        saida = len(texto) // 4
        return self.enviar(200, {**base, "object": "chat.completion",
                                 "choices": [{"index": 0, "message": {"role": "assistant", "content": texto}, "finish_reason": "stop"}],
                                 "usage": {"prompt_tokens": r["enviados"], "completion_tokens": saida, "total_tokens": r["enviados"] + saida},
                                 "rag": {"situacao": r["situacao"], "temas": [t["titulo"] for t in r["temas"]], "motivos": r["motivos"]}})

    # ------------------------------------------------------------ painel
    def atender_painel(self, metodo, caminho):
        corpo = self.ler_corpo() if metodo == "POST" else b""
        if not self.host_conhecido():
            raise Recusado(403, "Endereço não reconhecido.")
        if metodo == "GET" and caminho == "/":
            nonce = secrets.token_urlsafe(16)
            politica = (f"default-src 'none'; connect-src 'self'; img-src 'self' data:; font-src 'self'; form-action 'none'; base-uri 'none'; "
                        f"script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'")
            return self.enviar(200, PAGINA.replace("{{nonce}}", nonce).encode(),
                               "text/html; charset=utf-8", [("Content-Security-Policy", politica)])
        if metodo == "GET" and caminho.startswith("/letras/") and caminho[8:] in LETRAS:
            return self.enviar(200, LETRAS[caminho[8:]].read_bytes(), "font/woff2", guardar=True)
        foto = re.fullmatch(r"/api/(imagem|previa)/([\w.]{1,40})(?:/(\d{1,2}))?", caminho) if metodo == "GET" else None
        exigido, funcao = ("equipe", Pedido.r_foto) if foto else ROTAS.get((metodo, caminho), (None, None))
        if not funcao:
            raise Recusado(404, "Não encontrado.")
        if metodo == "POST" and self.headers.get("X-Painel") != "1":  # outro site não consegue enviar este cabeçalho
            raise Recusado(403, "Pedido recusado.")
        self.empresa, self.papel, self.pessoa = self.server.central.sessao(self.cookie())
        if exigido and not self.papel:
            raise Recusado(401, "Entre com a senha.")
        if exigido == "gestor" and self.papel != "gestor":
            raise Recusado(403, "Só o gestor pode fazer isso.")
        resultado = funcao(self, foto.groups() if foto else corpo if caminho in ("/api/importar", "/api/conferir") else self.ler_json(corpo))
        return None if resultado is None else self.enviar(200, resultado)

    def exigir_este_computador(self, acao):
        if not self.neste_computador:
            raise Recusado(403, f"{acao} só no computador onde o programa está instalado.")

    def r_estado(self, _):
        central = self.server.central
        return {"programa": "rag-with-tag", "versao": VERSAO, "configurado": bool(central.empresas), "varias": len(central.empresas) > 1, "papel": self.papel, "pessoa": self.pessoa["nome"] if self.pessoa else "",
                "pessoas": any(e.config["pessoas"] for e in central.empresas.values()),
                "contratos": len(self.empresa.alertas_de_contrato()) if self.papel == "gestor" else 0, "empresa": self.empresa.config["empresa"] if self.empresa else "", "local": self.neste_computador}

    def r_encerrar(self, _):
        """Uma versão nova foi aberta neste computador e pede o lugar desta."""
        self.exigir_este_computador("Encerre o painel")
        self.enviar(200, {"ok": True})
        print("Uma versão mais nova do painel foi aberta. Esta janela pode ser fechada.", flush=True)
        threading.Thread(target=self.server.shutdown, daemon=True).start()

    def r_foto(self, pedido):
        """As imagens da conversa: a que a pessoa colou, ou a foto de uma página que a busca encontrou."""
        qual, nome, numero = pedido
        foto = self.empresa.imagem(nome, self.dono) if qual == "imagem" else self.empresa.previa(int(nome) if nome.isdecimal() else 0, int(numero or 0), self.dono)
        if not foto:
            return self.enviar(204, b"", "image/png", guardar=True)  # a página não tem foto: o painel mostra só o link
        return self.enviar(200, foto[1], imagens.TIPOS[foto[0]], guardar=qual == "previa")

    def _sessao(self, chave):
        self.enviar(200, {"ok": True}, extras=[
            ("Set-Cookie", f"rag_sessao={chave}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSAO}")])

    def r_criar(self, d):
        """A primeira empresa é criada por quem instala. As outras, por um gestor já dentro do painel."""
        self.exigir_este_computador("Cadastre empresas")
        central = self.server.central
        with central.trava:
            if central.empresas and self.papel != "gestor":
                raise Recusado(403, "Entre como gestor para cadastrar outra empresa.")
            nova = central.criar(d.get("empresa"), str(d.get("senha") or ""), d.get("ramo"))
        self._sessao(central.abrir_sessao(nova, "gestor"))

    def r_entrar(self, d):
        self._sessao(self.server.central.entrar(d.get("empresa"), str(d.get("senha") or ""), self.client_address[0], str(d.get("usuario") or "")))

    def r_sair(self, _):
        self.server.central.sessoes.pop(self.cookie(), None)
        self.enviar(200, {"ok": True}, extras=[("Set-Cookie", "rag_sessao=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0")])

    def r_perguntar(self, d):
        return self.empresa.perguntar(d.get("pergunta"), quem=self.quem, escopo=self.alcance)

    def r_nao_ajudou(self, d):
        return self.empresa.nao_ajudou(d.get("pergunta"), self.quem, self.papel == "gestor", self.alcance)

    def r_resolver(self, d):
        self.empresa.historico.resolver(str(d.get("chave") or ""))
        return {"ok": True}

    def r_baixar(self, _):
        texto = recorte.exportar(recorte.carregar(self.empresa.pasta), self.empresa.config["empresa"])
        self.enviar(200, texto.encode(), "text/markdown; charset=utf-8", [("Content-Disposition", 'attachment; filename="acervo.md"')])

    def _planilha(self, nome, conteudo):
        self.enviar(200, conteudo, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", [("Content-Disposition", f'attachment; filename="{nome}.xlsx"')])

    def r_exportar(self, _):
        self._planilha(f"temas-{self.empresa.slug}-{time.strftime('%Y-%m-%d')}", self.empresa.exportar())

    def r_modelo(self, _):
        self._planilha("modelo-de-temas", self.empresa.exportar(modelo=True))

    @property
    def quem(self):
        """Identifica a pessoa, ou a sessão de quem usa a senha geral, para um voto não contar duas vezes."""
        return hashlib.sha256((f"pessoa {self.pessoa['id']}" if self.pessoa else self.cookie()).encode()).hexdigest()[:16]

    @property
    def alcance(self):
        """O que esta pessoa enxerga. Quem entra com a senha geral da equipe só vê o que é de todos."""
        return pessoas.escopo_de(self.pessoa) if self.pessoa else pessoas.TUDO if self.papel == "gestor" else ()

    @property
    def dono(self):
        """De quem são as conversas. A senha geral da equipe é de várias pessoas: a conversa fica só na sessão."""
        return f"pessoa:{self.pessoa['id']}" if self.pessoa else "gestor" if self.papel == "gestor" else f"sessao:{self.quem}"

    def r_apontar(self, d):
        r = self.empresa.apontar(d.get("pergunta"), d.get("arquivo"), self.quem, self.papel == "gestor", self.alcance)
        if isinstance(d.get("mensagem"), int):
            self.empresa.conversas.trocar(self.dono, d["mensagem"], r)
        return r

    def r_minha_senha(self, d):
        if not self.pessoa:
            raise Recusado(400, "Quem entra com a senha geral pede ao gestor para trocar.")
        # passa pelo mesmo limite de tentativas da entrada
        self.server.central.conferir(self.empresa.config["empresa"], str(d.get("atual") or ""), self.client_address[0], self.pessoa["usuario"])
        self.empresa.salvar_pessoa({**self.pessoa, "senha": str(d.get("nova") or "") or "-"})
        self._sessao(self.server.central.abrir_sessao(self.empresa, self.papel, pessoas.por_id(self.empresa.config, self.pessoa["id"])))

    def r_ajudou(self, d):
        return {"aprendidas": self.empresa.confirmar(str(d.get("pergunta") or "")[:2000], d.get("arquivo"), self.quem, self.papel == "gestor", self.alcance)}

    def r_aprender(self, d):
        with self.empresa.trava:
            self.empresa.config["aprender"] = bool(d.get("ligado"))
            self.empresa.salvar_config()
        return self.empresa.lacunas()

    def r_esquecer(self, d):
        self.empresa.esquecer(str(d.get("tema") or ""), str(d.get("termo") or ""))
        return self.empresa.lacunas()

    def r_config(self, _=None):
        porta, central = self.server.server_port, self.server.central
        return {**self.empresa.ver_config(), "rede": central.geral["rede"], "local": self.neste_computador, "porta": porta,
                "porta_api": self.server.porta_api, "enderecos": [f"http://{e}:{porta}" for e in enderecos_na_rede()],
                "instrucoes": INSTRUCOES.read_text(encoding="utf-8").split("```")[1].strip()}

    def r_modelos(self, d):
        return {"modelos": modelos.listar(self.empresa.ler_ia(d))}

    def r_ia(self, d):
        self.empresa.salvar_ia(d)
        return self.r_config()

    def r_alem(self, d):
        self.empresa.salvar_alem(d)
        return self.r_config()

    def r_chave(self, d):
        return {"chave": self.empresa.criar_chave(d.get("nome"), d.get("setores") if isinstance(d.get("setores"), list) else None), **self.r_config()}

    def r_apagar_chave(self, d):
        self.empresa.apagar_chave(d.get("id"))
        return self.r_config()

    def r_fonte_testar(self, d):
        return self.empresa.testar_fonte(d, self.neste_computador)

    def r_fonte(self, d):
        self.empresa.salvar_fonte(d, self.neste_computador)
        return self.r_config()

    def r_fonte_atualizar(self, d):
        self.empresa.atualizar_fonte(d.get("id"))
        return self.r_config()

    def r_fonte_desligar(self, d):
        self.empresa.desligar_fonte(d.get("id"))
        return self.r_config()

    def r_ligar_claude(self, _):
        self.exigir_este_computador("Ligue ao Claude")
        with TRAVA_INSTALADOR:
            r = subprocess.run([sys.executable, str(recorte.RAIZ / "instalar.py"), "--empresa", self.empresa.slug],
                               capture_output=True, text=True, encoding="utf-8", timeout=600, stdin=subprocess.DEVNULL,
                               env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        if r.returncode:
            raise Recusado(500, "Não consegui instalar o conector:\n" + (r.stderr or r.stdout).strip()[-600:])
        return {**self.r_claude(None), "mensagem": r.stdout.strip()}

    def r_claude(self, _):
        """O Claude está ligado a esta empresa? O sinal vem do próprio conector, enquanto ele está aberto."""
        sinal = self.empresa.dados / "conector.txt"
        try:
            visto, consulta = sinal.stat().st_mtime, float(sinal.read_text(encoding="utf-8") or 0)
        except (OSError, ValueError):
            visto = consulta = 0
        return {"situacao": instalar.situacao(self.empresa.slug), "conectado": abs(time.time() - visto) < 50, "consulta": consulta}

    def r_desligar_claude(self, _):
        self.exigir_este_computador("Desligue o Claude")
        with TRAVA_INSTALADOR:
            for pasta in instalar.pastas_do_claude():
                try:
                    instalar.alterar_configuracao(pasta, f"rag-{self.empresa.slug}", None)
                except SystemExit as erro:
                    raise Recusado(500, str(erro)) from None
        return self.r_claude(None)

    def r_web(self, _):
        return {**CONECTOR_WEB.situacao(), "proprio": self.server.central.geral.get("endereco_web", ""), "porta": self.server.server_port + 2, "local": self.neste_computador,
                "pessoas": sum(p["ativo"] for p in self.empresa.config["pessoas"])}

    def r_web_ligar(self, d):
        self.exigir_este_computador("Ligue o conector na internet")
        proprio, central = str(d.get("endereco") or "").strip().rstrip("/"), self.server.central
        if proprio and not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?", proprio):
            raise Recusado(400, "O endereço precisa ser só https:// e o nome, como https://rag.empresa.com")
        if not any(p["ativo"] for p in self.empresa.config["pessoas"]):
            raise Recusado(400, "Cadastre pelo menos uma pessoa em Pessoas. A senha geral não vale na internet.")
        with central.trava:
            central.geral["endereco_web"] = proprio
            central.salvar_geral()
        CONECTOR_WEB.ligar(proprio, self.server.server_port + 2)
        return self.r_web(None)

    def r_web_desligar(self, _):
        self.exigir_este_computador("Desligue o conector")
        CONECTOR_WEB.desligar()
        return self.r_web(None)

    def r_geral(self, d):
        central, empresa = self.server.central, self.empresa
        gestor, equipe = d.get("senha_gestor") or None, d.get("senha_equipe") or None
        nome = uma_linha(d.get("empresa")) or empresa.config["empresa"]
        rede = bool(d.get("rede", central.geral["rede"]))
        mudou = rede != central.geral["rede"]
        if mudou:
            self.exigir_este_computador("Mude o acesso pela rede")
        with central.trava, empresa.trava:
            if central.achar(nome) not in (None, empresa):
                raise Recusado(409, "Já existe uma empresa com este nome.")
            empresa.definir_senhas(gestor, equipe)
            empresa.config["empresa"], empresa.config["ramo"] = nome, uma_linha(d.get("ramo", empresa.config["ramo"]), 120)
            empresa.salvar_config()
            central.geral["rede"] = rede
            central.salvar_geral()
        for papel, senha in (("gestor", gestor), ("equipe", equipe)):
            if senha:
                central.encerrar(empresa, papel)
        self.enviar(200, {**self.r_config(), "reiniciando": mudou})
        if mudou:
            self.server.reiniciar = True
            threading.Thread(target=self.server.shutdown, daemon=True).start()


TRAVA_INSTALADOR = threading.Lock()

ROTAS = {
    ("GET", "/api/estado"): (None, Pedido.r_estado),
    ("POST", "/api/encerrar"): (None, Pedido.r_encerrar),
    ("POST", "/api/criar"): (None, Pedido.r_criar),
    ("POST", "/api/entrar"): (None, Pedido.r_entrar),
    ("POST", "/api/sair"): (None, Pedido.r_sair),
    ("POST", "/api/perguntar"): ("equipe", Pedido.r_perguntar),
    ("GET", "/api/etiquetas"): ("equipe", lambda p, _: p.empresa.etiquetas(p.alcance)),
    ("GET", "/api/quadro"): ("equipe", lambda p, _: p.empresa.ver_quadro(p.alcance)),
    ("POST", "/api/tarefa"): ("equipe", lambda p, d: p.empresa.salvar_tarefa(d, p.alcance)),
    ("POST", "/api/mover"): ("equipe", lambda p, d: p.empresa.mover_tarefa(d, p.alcance)),
    ("POST", "/api/refazer-resposta"): ("equipe", lambda p, d: p.empresa.refazer_resposta(d, p.alcance)),
    ("POST", "/api/aprovar-resposta"): ("equipe", lambda p, d: p.empresa.aprovar_resposta(d, p.quem, p.alcance)),
    ("POST", "/api/conferir-contrato"): ("equipe", lambda p, d: p.empresa.conferir_contrato(d, p.alcance)),
    ("GET", "/api/contratos"): ("gestor", lambda p, _: p.empresa.ver_contratos()),
    ("POST", "/api/contrato"): ("gestor", lambda p, d: p.empresa.salvar_contrato(d)),
    ("POST", "/api/apagar-contrato"): ("gestor", lambda p, d: p.empresa.apagar_contrato(d)),
    ("POST", "/api/ler-contrato"): ("gestor", lambda p, d: p.empresa.ler_contrato(d)),
    ("POST", "/api/apagar-tarefa"): ("gestor", lambda p, d: p.empresa.apagar_tarefa(d)),
    ("POST", "/api/nao-ajudou"): ("equipe", Pedido.r_nao_ajudou),
    ("POST", "/api/minha-senha"): ("equipe", Pedido.r_minha_senha),
    ("GET", "/api/pessoas"): ("gestor", lambda p, _: p.empresa.ver_pessoas()),
    ("POST", "/api/pessoa"): ("gestor", lambda p, d: p.empresa.salvar_pessoa(d)),
    ("POST", "/api/apagar-pessoa"): ("gestor", lambda p, d: p.empresa.apagar_pessoa(d)),
    ("POST", "/api/setor"): ("gestor", lambda p, d: p.empresa.salvar_setor(d)),
    ("POST", "/api/apagar-setor"): ("gestor", lambda p, d: p.empresa.apagar_setor(d)),
    ("GET", "/api/temas"): ("gestor", lambda p, _: p.empresa.temas()),
    ("POST", "/api/temas"): ("gestor", lambda p, d: p.empresa.salvar_tema(d)),
    ("POST", "/api/sugestoes"): ("gestor", lambda p, d: p.empresa.sugerir(d)),
    ("POST", "/api/pacote"): ("gestor", lambda p, d: p.empresa.mudar_pacote(d)),
    ("POST", "/api/testar"): ("gestor", lambda p, d: p.empresa.testar_tema(d)),
    ("POST", "/api/rascunhos"): ("gestor", lambda p, d: p.empresa.criar_rascunhos(d)),
    ("POST", "/api/versoes"): ("gestor", lambda p, d: p.empresa.versoes(d)),
    ("POST", "/api/apagar"): ("gestor", lambda p, d: p.empresa.apagar_tema(d)),
    ("POST", "/api/ajudou"): ("equipe", Pedido.r_ajudou),
    ("POST", "/api/apontar"): ("equipe", Pedido.r_apontar),
    ("GET", "/api/conversas"): ("equipe", lambda p, _: {"conversas": p.empresa.conversas.listar(p.dono), "tem_ia": bool(p.empresa.config["ia"].get("modelo")), "alem": p.empresa.alem()}),
    ("POST", "/api/conversar"): ("equipe", lambda p, d: p.empresa.conversar(d, p.dono, p.quem, p.alcance)),
    ("POST", "/api/guardar-no-cartao"): ("equipe", lambda p, d: p.empresa.guardar_no_cartao(d, p.dono, p.alcance)),
    ("POST", "/api/abrir-conversa"): ("equipe", lambda p, d: p.empresa.abrir_conversa(d, p.dono, p.alcance)),
    ("POST", "/api/apagar-conversa"): ("equipe", lambda p, d: p.empresa.apagar_conversa(d, p.dono)),
    ("GET", "/api/titulos"): ("equipe", lambda p, _: p.empresa.titulos(p.alcance)),
    ("POST", "/api/abrir"): ("equipe", lambda p, d: p.empresa.abrir(d.get("arquivo"), p.alcance)),
    ("POST", "/api/conversam"): ("gestor", lambda p, d: p.empresa.conversam_com(d)),
    ("POST", "/api/ensinar"): ("gestor", lambda p, d: p.empresa.ensinar(d)),
    ("POST", "/api/esquecer"): ("gestor", Pedido.r_esquecer),
    ("POST", "/api/aprender"): ("gestor", Pedido.r_aprender),
    ("POST", "/api/conferir"): ("gestor", lambda p, corpo: p.empresa.importar(corpo, gravar_mesmo=False)),
    ("POST", "/api/importar"): ("gestor", lambda p, corpo: p.empresa.importar(corpo)),
    ("GET", "/api/acervo.md"): ("gestor", Pedido.r_baixar),
    ("GET", "/api/temas.xlsx"): ("gestor", Pedido.r_exportar),
    ("GET", "/api/modelo.xlsx"): ("gestor", Pedido.r_modelo),
    ("GET", "/api/lacunas"): ("gestor", lambda p, _: p.empresa.lacunas()),
    ("POST", "/api/resolver"): ("gestor", Pedido.r_resolver),
    ("GET", "/api/config"): ("gestor", Pedido.r_config),
    ("POST", "/api/modelos"): ("gestor", Pedido.r_modelos),
    ("POST", "/api/ia"): ("gestor", Pedido.r_ia),
    ("POST", "/api/alem"): ("gestor", Pedido.r_alem),
    ("POST", "/api/chave"): ("gestor", Pedido.r_chave),
    ("POST", "/api/apagar-chave"): ("gestor", Pedido.r_apagar_chave),
    ("POST", "/api/fonte-testar"): ("gestor", Pedido.r_fonte_testar),
    ("POST", "/api/fonte"): ("gestor", Pedido.r_fonte),
    ("POST", "/api/fonte-atualizar"): ("gestor", Pedido.r_fonte_atualizar),
    ("POST", "/api/fonte-desligar"): ("gestor", Pedido.r_fonte_desligar),
    ("GET", "/api/claude"): ("gestor", Pedido.r_claude),
    ("POST", "/api/ligar-claude"): ("gestor", Pedido.r_ligar_claude),
    ("POST", "/api/desligar-claude"): ("gestor", Pedido.r_desligar_claude),
    ("GET", "/api/web"): ("gestor", Pedido.r_web),
    ("POST", "/api/web-ligar"): ("gestor", Pedido.r_web_ligar),
    ("POST", "/api/web-desligar"): ("gestor", Pedido.r_web_desligar),
    ("POST", "/api/geral"): ("gestor", Pedido.r_geral),
}


def texto_da_resposta(r):
    """Sem IA, a resposta é o próprio procedimento."""
    return r["resposta"] or "\n\n".join(f"{t['titulo']}\n{t['conteudo']}" for t in r["temas"])


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # o padrão é 5: com muita gente ao mesmo tempo, conexões seriam recusadas
    # No Windows esta opção deixaria dois programas usarem a mesma porta
    allow_reuse_address = os.name != "nt"
    reiniciar = False
    porta_api = 0

    def __init__(self, central, porta, so_api=False):
        self.central, self.so_api = central, so_api
        # Sem empresa e senha definidas, o painel nunca fica visível na rede
        aberto = central.geral["rede"] and central.empresas and not so_api
        super().__init__(("0.0.0.0" if aberto else "127.0.0.1", porta), Pedido)

    def server_bind(self):  # o original consulta o DNS e pode travar por segundos
        if self.allow_reuse_address:
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()
        self.server_name, self.server_port = self.server_address[:2]


def ja_aberto(endereco):
    """A versão do painel que já está rodando, "antiga" se ele nem sabe dizer, ou "" se não há nenhum."""
    try:
        with urllib.request.urlopen(f"{endereco}/api/estado", timeout=3) as r:
            estado = json.load(r)
            return (estado.get("versao") or "antiga") if estado.get("programa") == "rag-with-tag" else ""
    except (OSError, ValueError):
        return ""


def porta_em_uso(porta):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", porta)) == 0


def substituir(endereco):
    """Pede para a versão anterior sair e espera a porta ficar livre."""
    try:
        urllib.request.urlopen(urllib.request.Request(f"{endereco}/api/encerrar", b"{}", {"X-Painel": "1"}), timeout=5).close()
    except OSError:
        return False
    porta = endereco.rsplit(":", 1)[1]
    for _ in range(40):
        time.sleep(0.25)
        if not ja_aberto(endereco) and not porta_em_uso(int(porta) + 1):
            return True
    return False


def trocar_senha(central):
    if not central.empresas:
        sys.exit("Ainda não há empresas. Abra o painel para criar a primeira.")
    print("Empresas:", ", ".join(e.config["empresa"] for e in central.empresas.values()))
    empresa = central.achar(input("De qual empresa? "))
    if not empresa:
        sys.exit("Empresa não encontrada.")
    try:
        empresa.definir_senhas(gestor=getpass.getpass("Nova senha do gestor (não aparece ao digitar): "))
    except Recusado as erro:
        sys.exit(str(erro))
    empresa.salvar_config()
    print("Senha trocada.")


def manter_atualizado(central):
    """Busca de tempos em tempos os temas que vêm da API do cliente."""
    while True:
        for empresa in list(central.empresas.values()):
            try:
                empresa.chamar_ia()  # o que ficou pela metade se o programa foi fechado
                empresa.atualizar_vencidas()
            except Exception as erro:  # noqa: BLE001 - uma empresa com problema não para as outras
                print(f"Erro ao atualizar {empresa.slug}: {erro!r}", file=sys.stderr)
        time.sleep(60)


def main():
    opcoes = argparse.ArgumentParser(description="Abre o painel do RAG with TAG.")
    opcoes.add_argument("--porta", type=int, default=8765)
    opcoes.add_argument("--sem-navegador", action="store_true")
    opcoes.add_argument("--nova-senha", action="store_true", help="esqueceu a senha do gestor")
    args = opcoes.parse_args()
    endereco = f"http://127.0.0.1:{args.porta}"

    aberta = ja_aberto(endereco)
    if aberta and args.nova_senha:
        sys.exit("Feche o painel antes de trocar a senha.")
    if aberta and aberta != VERSAO:
        print("Há uma versão anterior do painel aberta. Trocando pela nova...", flush=True)
        if not substituir(endereco):
            sys.exit("Não consegui fechar a versão anterior. Feche a outra janela preta do painel e abra de novo.")
    elif aberta:
        print("O painel já está aberto. Abrindo no navegador.")
        webbrowser.open(endereco)
        return

    central = Central()
    if args.nova_senha:
        trocar_senha(central)
        return

    try:
        api = Servidor(central, args.porta + 1, so_api=True)
        threading.Thread(target=api.serve_forever, daemon=True).start()
        porta_api = args.porta + 1
    except OSError:
        porta_api = 0
        print(f"Aviso: a porta {args.porta + 1} está ocupada. A API continua disponível na porta {args.porta}.")

    threading.Thread(target=manter_atualizado, args=(central,), daemon=True).start()
    primeira = True
    while True:
        try:
            servidor = Servidor(central, args.porta)
        except OSError:
            sys.exit(f"A porta {args.porta} está ocupada por outro programa. Use --porta com outro número.")
        servidor.porta_api = porta_api
        if primeira:
            print(f"Painel aberto em {endereco}")
            print("Deixe esta janela aberta enquanto usar. Para encerrar, feche-a.", flush=True)
            if not args.sem_navegador:
                threading.Timer(0.5, webbrowser.open, [endereco]).start()
            primeira = False
        if central.geral["rede"] and central.empresas:
            print("Nos outros computadores da rede:", " ou ".join(f"http://{e}:{args.porta}" for e in enderecos_na_rede()), flush=True)
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            return
        finally:
            servidor.server_close()
        if not servidor.reiniciar:
            CONECTOR_WEB.desligar()
            return


if __name__ == "__main__":
    main()
