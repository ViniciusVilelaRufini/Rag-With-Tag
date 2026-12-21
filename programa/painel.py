"""Painel no navegador, para um computador ou para a rede interna da empresa.

  python programa/painel.py [--porta 8765] [--sem-navegador]
"""
import argparse
import csv
import hashlib
import hmac
import io
import ipaddress
import json
import os
import re
import secrets
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import modelos  # noqa: E402
import recorte  # noqa: E402
from historico import Historico  # noqa: E402

PAGINA = Path(__file__).with_name("painel.html")
SESSAO = 12 * 3600
MAXIMO = 5 * 1024 * 1024
SENHA_MINIMA = 8


class Recusado(Exception):
    def __init__(self, codigo, mensagem):
        super().__init__(mensagem)
        self.codigo = codigo


def tokens(texto):
    return len(texto) // 4  # aproximação; a contagem real depende do modelo


def gravar(caminho, texto, privado=False):
    """Escreve de uma vez: uma queda de energia não deixa o arquivo pela metade."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(caminho.name + ".tmp")
    temporario.unlink(missing_ok=True)
    with os.fdopen(os.open(temporario, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if privado else 0o644), "w",
                   encoding="utf-8", newline="\n") as f:
        f.write(texto)
    os.replace(temporario, caminho)


def resumir_senha(senha, sal=None):
    sal = sal or secrets.token_hex(16)
    return f"{sal}${hashlib.pbkdf2_hmac('sha256', senha.encode(), bytes.fromhex(sal), 400_000).hex()}"


def confere_senha(senha, guardada):
    return bool(guardada) and hmac.compare_digest(resumir_senha(senha, guardada.split("$")[0]), guardada)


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


class Painel:
    """O estado do programa. Não sabe nada de HTTP."""

    def __init__(self, acervo=recorte.PADRAO, dados=recorte.RAIZ / "dados"):
        self.dados = Path(dados)
        self.acervo = recorte.garantir_acervo(acervo)
        self.historico = Historico(self.dados / "historico.db")
        self.arquivo_config = self.dados / "config.json"
        self.trava = threading.RLock()
        self.sessoes = {}
        self.falhas = {}
        self.config = {"empresa": "Minha Empresa", "senhas": {}, "rede": False, "ia": {}}
        if self.arquivo_config.exists():
            self.config.update(json.loads(self.arquivo_config.read_text(encoding="utf-8")))

    def salvar_config(self):
        gravar(self.arquivo_config, json.dumps(self.config, indent=2, ensure_ascii=False), privado=True)

    # ---------------------------------------------------------- acesso
    @property
    def configurado(self):
        return bool(self.config["senhas"].get("gestor"))

    def definir_senhas(self, gestor=None, equipe=None):
        for nome, senha in (("gestor", gestor), ("equipe", equipe)):
            if senha is not None and len(senha) < SENHA_MINIMA:
                raise Recusado(400, f"A senha de {nome} precisa ter pelo menos {SENHA_MINIMA} caracteres.")
        novas = dict(self.config["senhas"])
        outra = {"gestor": "equipe", "equipe": "gestor"}
        for nome, senha in (("gestor", gestor), ("equipe", equipe)):
            if senha is not None:
                par = {"gestor": gestor, "equipe": equipe}[outra[nome]]
                if senha == par or (par is None and confere_senha(senha, novas.get(outra[nome]))):
                    raise Recusado(400, "As senhas de gestor e de equipe precisam ser diferentes.")
        for nome, senha in (("gestor", gestor), ("equipe", equipe)):
            if senha is not None:
                novas[nome] = resumir_senha(senha)
                self.sessoes = {k: s for k, s in self.sessoes.items() if s[0] != nome}
        self.config["senhas"] = novas

    def entrar(self, senha, origem):
        agora = time.time()
        with self.trava:
            recentes = [t for t in self.falhas.get(origem, []) if agora - t < 60]
            if len(recentes) >= 5:
                raise Recusado(429, "Muitas tentativas. Espere um minuto e tente de novo.")
            self.falhas[origem] = recentes + [agora]  # conta antes de conferir: tentativas paralelas não escapam
        for papel in ("gestor", "equipe"):
            if confere_senha(senha, self.config["senhas"].get(papel)):
                with self.trava:
                    self.falhas.pop(origem, None)
                    self.sessoes = {k: s for k, s in self.sessoes.items() if s[1] > agora}
                    chave = secrets.token_urlsafe(32)
                    self.sessoes[chave] = (papel, agora + SESSAO)
                return chave
        raise Recusado(401, "Senha incorreta.")

    def papel(self, chave):
        papel, validade = self.sessoes.get(chave, (None, 0))
        return papel if validade > time.time() else None

    # --------------------------------------------------------- perguntas
    def modelo(self):
        ia = self.config["ia"]
        return (lambda prompt: modelos.completar(ia, prompt)) if ia.get("modelo") else None

    def perguntar(self, pergunta):
        pergunta = pergunta.strip()
        if not pergunta or len(pergunta) > 2000:
            raise Recusado(400, "Escreva uma pergunta de até 2.000 caracteres.")
        acervo, aviso = recorte.carregar(self.acervo), ""
        try:
            r = recorte.responder(acervo, pergunta, self.modelo())
        except modelos.ErroDoModelo as erro:
            aviso = f"A IA não respondeu: {erro} Mostrando o procedimento."
            r = recorte.responder(acervo, pergunta)
            if r["situacao"] == "recusada":  # sem a IA não dá para saber se é lacuna de verdade
                raise Recusado(502, f"A IA não respondeu, e nenhuma palavra da pergunta bate com um tema. {erro}")
        boa = r["situacao"] in ("respondida", "procedimento")
        completo = tokens(recorte.montar_prompt(pergunta, recorte.ativos(acervo)))
        self.historico.registrar(boa, tokens(r["prompt"]), completo)
        if not boa:
            self.historico.lacuna(pergunta, "sem tema" if r["situacao"] == "recusada" else "tema incompleto")
        return {**r, "aviso": aviso, "enviados": tokens(r["prompt"]), "completo": completo}

    def lacunas(self):
        """O que já ganhou um tema sai da lista sozinho."""
        acervo, pendentes = recorte.carregar(self.acervo), []
        for lacuna in self.historico.lacunas():
            if lacuna["motivo"] == "sem tema" and recorte.encontrar(acervo, lacuna["pergunta"]):
                self.historico.resolver(lacuna["chave"])
            else:
                pendentes.append(lacuna)
        return {"lacunas": pendentes, "resumo": self.historico.resumo()}

    # ------------------------------------------------------------ temas
    def temas(self):
        texto = recorte.ler_texto(self.acervo)
        return {"temas": recorte.interpretar(texto), "versao": recorte.versao(texto)}

    def _gravar_temas(self, temas, anterior):
        novo = recorte.escrever(temas, self.config["empresa"])
        if recorte.interpretar(novo) != temas:  # nunca grava algo que não consiga ler de volta igual
            raise Recusado(400, "Não consegui salvar este texto. Tire linhas que começam com '#' e tente de novo.")
        copias = self.dados / "copias"
        gravar(copias / f"acervo-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}.md", anterior)
        for velha in sorted(copias.glob("acervo-*.md"))[:-30]:
            velha.unlink(missing_ok=True)
        gravar(self.acervo, novo)

    def alterar(self, versao, mudar):
        with self.trava:
            texto = recorte.ler_texto(self.acervo)
            if recorte.versao(texto) != versao:
                raise Recusado(409, "Outra pessoa alterou os temas agora há pouco. Atualizei a lista; refaça a mudança.")
            temas = recorte.interpretar(texto)
            mudar(temas)
            self._gravar_temas(temas, texto)
        return self.temas()

    @staticmethod
    def montar_tema(d):
        tema = {
            "titulo": " ".join(str(d.get("titulo", "")).split()),
            "tags": list(dict.fromkeys(recorte.normalizar(t) for t in recorte.lista(str(d.get("etiquetas", ""))))),
            "palavras": [" ".join(p.split()) for p in recorte.lista(str(d.get("palavras", "")).replace("\n", ","))],
            "status": str(d.get("status") or "ATIVO").strip().upper(),
            "conteudo": re.sub(r"(?m)^## ", "### ", str(d.get("conteudo", "")).replace("\r\n", "\n").strip()),
        }
        erros = recorte.validar(tema)
        if erros:
            raise Recusado(400, f"{tema['titulo'] or 'Tema'}: {'; '.join(erros)}.")
        return tema

    def salvar_tema(self, d):
        tema, indice = self.montar_tema(d), d.get("indice")

        def mudar(temas):
            if indice is None:
                temas.append(tema)
            else:
                temas[self._posicao(indice, temas)] = tema
        return self.alterar(d.get("versao"), mudar)

    @staticmethod
    def _posicao(indice, temas):
        if type(indice) is not int or not 0 <= indice < len(temas):
            raise Recusado(400, "Tema não encontrado.")
        return indice

    def apagar_tema(self, d):
        return self.alterar(d.get("versao"), lambda temas: temas.pop(self._posicao(d.get("indice"), temas)))

    def importar(self, conteudo):
        """Planilha CSV com título, etiquetas e texto; palavras e status são opcionais."""
        try:
            texto = conteudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = conteudo.decode("cp1252", "replace")  # como o Excel costuma salvar no Brasil
        primeira = texto.split("\n", 1)[0]
        leitor = csv.DictReader(io.StringIO(texto), delimiter=max(";,\t", key=primeira.count))
        nomes = {"TITULO": "titulo", "ETIQUETAS": "etiquetas", "TEXTO": "conteudo", "PALAVRAS": "palavras", "STATUS": "status"}
        colunas = {c: nomes[recorte.normalizar(c)] for c in leitor.fieldnames or [] if c and recorte.normalizar(c) in nomes}
        if not {"titulo", "etiquetas", "conteudo"} <= set(colunas.values()):
            raise Recusado(400, "A planilha precisa das colunas Título, Etiquetas e Texto. Baixe o modelo.")
        novos = []
        try:
            for linha in leitor:
                d = {destino: linha.get(origem) or "" for origem, destino in colunas.items()}
                if any(d.values()):
                    try:
                        novos.append(self.montar_tema(d))
                    except Recusado as erro:
                        raise Recusado(400, f"Linha {leitor.line_num} da planilha. {erro} Nada foi importado.") from None
        except csv.Error:
            raise Recusado(400, "Não consegui ler o arquivo. Salve a planilha como CSV e tente de novo.") from None
        if not novos:
            raise Recusado(400, "A planilha está vazia.")
        self.alterar(self.temas()["versao"], lambda temas: temas.extend(novos))
        return {"importados": len(novos)}

    # ----------------------------------------------------- configurações
    def ver_config(self, porta):
        ia = self.config["ia"]
        return {
            "empresa": self.config["empresa"], "rede": self.config["rede"], "tem_equipe": "equipe" in self.config["senhas"],
            "enderecos": [f"http://{e}:{porta}" for e in enderecos_na_rede()],
            "ia": {**{k: ia.get(k, "") for k in ("provedor", "modelo", "endereco")}, "tem_chave": bool(ia.get("chave"))},
        }

    def ler_ia(self, d):
        provedor = d.get("provedor", "")
        if provedor not in modelos.PROVEDORES:
            raise Recusado(400, "Escolha o serviço de IA.")
        atual = self.config["ia"]
        nova = {"provedor": provedor, "endereco": str(d.get("endereco") or "").strip() if provedor in ("ollama", "outro") else "",
                "modelo": str(d.get("modelo") or "").strip(), "chave": str(d.get("chave") or "").strip()}
        # A chave guardada só é reaproveitada para o mesmo serviço e endereço
        if not nova["chave"] and (atual.get("provedor"), atual.get("endereco")) == (provedor, nova["endereco"]):
            nova["chave"] = atual.get("chave", "")
        return nova


class Pedido(BaseHTTPRequestHandler):
    server_version = "RagWithTag"
    sys_version = ""
    timeout = 90

    # --------------------------------------------------------- protocolo
    def log_message(self, *args):
        pass

    def enviar(self, codigo, corpo, tipo="application/json; charset=utf-8", extras=()):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        for nome, valor in (("Content-Type", tipo), ("Content-Length", str(len(corpo))), ("Cache-Control", "no-store"),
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

    def sessao(self):
        achada = re.search(r"(?:^|;\s*)rag_sessao=([\w-]+)", self.headers.get("Cookie") or "")
        return achada[1] if achada else ""

    def atender(self, metodo):
        painel = self.server.painel
        try:
            if not self.host_conhecido():
                raise Recusado(403, "Endereço não reconhecido.")
            caminho = self.path.split("?")[0]
            if metodo == "GET" and caminho == "/":
                nonce = secrets.token_urlsafe(16)
                politica = (f"default-src 'none'; connect-src 'self'; img-src data:; form-action 'none'; base-uri 'none'; "
                            f"script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'")
                return self.enviar(200, PAGINA.read_text(encoding="utf-8").replace("{{nonce}}", nonce).encode(),
                                   "text/html; charset=utf-8", [("Content-Security-Policy", politica)])
            exigido, funcao = ROTAS.get((metodo, caminho), (None, None))
            if not funcao:
                raise Recusado(404, "Não encontrado.")
            corpo = b""
            if metodo == "POST":
                if self.headers.get("X-Painel") != "1":  # outro site não consegue enviar este cabeçalho
                    raise Recusado(403, "Pedido recusado.")
                try:
                    tamanho = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    tamanho = -1
                if not 0 <= tamanho <= MAXIMO:
                    raise Recusado(413, "Arquivo grande demais (máximo de 5 MB).")
                corpo = self.rfile.read(tamanho)
            papel = painel.papel(self.sessao())
            if exigido and not papel:
                raise Recusado(401, "Entre com a senha.")
            if exigido == "gestor" and papel != "gestor":
                raise Recusado(403, "Só o gestor pode fazer isso.")
            if caminho != "/api/importar" and metodo == "POST":
                try:
                    corpo = json.loads(corpo or b"{}")
                    if not isinstance(corpo, dict):
                        raise ValueError
                except ValueError:
                    raise Recusado(400, "Pedido inválido.") from None
            resultado = funcao(self, painel, corpo)
            if resultado is not None:
                self.enviar(200, resultado)
        except Recusado as erro:
            self.enviar(erro.codigo, {"erro": str(erro)})
        except recorte.AcervoInvalido as erro:
            self.enviar(422, {"erro": f"O arquivo {painel.acervo.name} tem um problema:\n{erro}"})
        except modelos.ErroDoModelo as erro:
            self.enviar(502, {"erro": str(erro)})
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        except Exception as erro:  # noqa: BLE001 - o painel não pode cair por causa de um pedido
            print(f"Erro em {self.path}: {erro!r}", file=sys.stderr)
            self.enviar(500, {"erro": "Algo deu errado no programa. Veja a janela preta para detalhes."})

    def do_GET(self):
        self.atender("GET")

    def do_POST(self):
        self.atender("POST")

    # ------------------------------------------------------------- rotas
    def r_estado(self, p, _):
        return {"programa": "rag-with-tag", "configurado": p.configurado, "papel": p.papel(self.sessao()),
                "empresa": p.config["empresa"], "ia": bool(p.config["ia"].get("modelo"))}

    def _abrir_sessao(self, chave):
        self.enviar(200, {"ok": True}, extras=[
            ("Set-Cookie", f"rag_sessao={chave}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSAO}")])

    def r_iniciar(self, p, d):
        if self.client_address[0] != "127.0.0.1":
            raise Recusado(403, "Faça a primeira configuração no computador onde o programa está instalado.")
        with p.trava:
            if p.configurado:
                raise Recusado(409, "O painel já foi configurado.")
            p.definir_senhas(gestor=str(d.get("senha", "")))
            p.config["empresa"] = " ".join(str(d.get("empresa", "")).split())[:80] or "Minha Empresa"
            p.salvar_config()
        self._abrir_sessao(p.entrar(str(d["senha"]), self.client_address[0]))

    def r_entrar(self, p, d):
        self._abrir_sessao(p.entrar(str(d.get("senha", "")), self.client_address[0]))

    def r_sair(self, p, _):
        p.sessoes.pop(self.sessao(), None)
        self.enviar(200, {"ok": True}, extras=[("Set-Cookie", "rag_sessao=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0")])

    def r_nao_ajudou(self, p, d):
        p.historico.lacuna(str(d.get("pergunta", "")), "não ajudou")
        return {"ok": True}

    def r_resolver(self, p, d):
        p.historico.resolver(str(d.get("chave", "")))
        return {"ok": True}

    def r_baixar(self, p, _):
        self.enviar(200, p.acervo.read_bytes(), "text/markdown; charset=utf-8",
                    [("Content-Disposition", 'attachment; filename="acervo.md"')])

    def r_modelo_csv(self, p, _):
        linhas = "Título;Etiquetas;Palavras;Texto;Status\r\nPrazo de reembolso;FINANCEIRO;reembolso, devolução;O reembolso é pago em até 30 dias.;ATIVO\r\n"
        self.enviar(200, linhas.encode("utf-8-sig"), "text/csv; charset=utf-8",
                    [("Content-Disposition", 'attachment; filename="modelo-de-temas.csv"')])

    def r_config(self, p, _):
        return p.ver_config(self.server.server_port)

    def r_listar_modelos(self, p, d):
        return {"modelos": modelos.listar(p.ler_ia(d))}

    def r_salvar_ia(self, p, d):
        if not d.get("provedor"):
            p.config["ia"] = {}
        else:
            nova = p.ler_ia(d)
            if not nova["modelo"]:
                raise Recusado(400, "Escolha o modelo.")
            modelos.completar(nova, "Responda apenas: ok")  # só salva se funcionar
            p.config["ia"] = nova
        p.salvar_config()
        return p.ver_config(self.server.server_port)

    def r_salvar_geral(self, p, d):
        with p.trava:
            p.definir_senhas(d.get("senha_gestor") or None, d.get("senha_equipe") or None)
            p.config["empresa"] = " ".join(str(d.get("empresa", "")).split())[:80] or p.config["empresa"]
            rede = bool(d.get("rede"))
            mudou, p.config["rede"] = rede != p.config["rede"], rede
            p.salvar_config()
        resposta = {**p.ver_config(self.server.server_port), "reiniciando": mudou}
        if mudou:
            self.enviar(200, resposta)
            self.server.reiniciar = True
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return None
        return resposta


ROTAS = {
    ("GET", "/api/estado"): (None, Pedido.r_estado),
    ("POST", "/api/iniciar"): (None, Pedido.r_iniciar),
    ("POST", "/api/entrar"): (None, Pedido.r_entrar),
    ("POST", "/api/sair"): (None, Pedido.r_sair),
    ("POST", "/api/perguntar"): ("equipe", lambda _, p, d: p.perguntar(str(d.get("pergunta", "")))),
    ("POST", "/api/nao-ajudou"): ("equipe", Pedido.r_nao_ajudou),
    ("GET", "/api/temas"): ("gestor", lambda _, p, d: p.temas()),
    ("POST", "/api/temas"): ("gestor", lambda _, p, d: p.salvar_tema(d)),
    ("POST", "/api/apagar"): ("gestor", lambda _, p, d: p.apagar_tema(d)),
    ("POST", "/api/importar"): ("gestor", lambda _, p, d: p.importar(d)),
    ("GET", "/api/acervo.md"): ("gestor", Pedido.r_baixar),
    ("GET", "/api/modelo.csv"): ("gestor", Pedido.r_modelo_csv),
    ("GET", "/api/lacunas"): ("gestor", lambda _, p, d: p.lacunas()),
    ("POST", "/api/resolver"): ("gestor", Pedido.r_resolver),
    ("GET", "/api/config"): ("gestor", Pedido.r_config),
    ("POST", "/api/modelos"): ("gestor", Pedido.r_listar_modelos),
    ("POST", "/api/ia"): ("gestor", Pedido.r_salvar_ia),
    ("POST", "/api/geral"): ("gestor", Pedido.r_salvar_geral),
}


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    # No Windows esta opção deixaria dois programas usarem a mesma porta
    allow_reuse_address = os.name != "nt"
    reiniciar = False

    def __init__(self, painel, porta):
        # Sem senha definida, o painel nunca fica visível na rede
        aberto = painel.config["rede"] and painel.configurado
        super().__init__(("0.0.0.0" if aberto else "127.0.0.1", porta), Pedido)
        self.painel = painel

    def server_bind(self):  # o original consulta o DNS e pode travar por segundos
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1) if self.allow_reuse_address else None
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()
        self.server_name, self.server_port = self.server_address[:2]


def ja_aberto(endereco):
    try:
        with urllib.request.urlopen(f"{endereco}/api/estado", timeout=3) as r:
            return json.load(r).get("programa") == "rag-with-tag"
    except (OSError, ValueError):
        return False


def main():
    opcoes = argparse.ArgumentParser(description="Abre o painel do RAG with TAG.")
    opcoes.add_argument("--porta", type=int, default=8765)
    opcoes.add_argument("--sem-navegador", action="store_true")
    opcoes.add_argument("--nova-senha", action="store_true", help="esqueceu a senha: apaga as senhas e pede uma nova")
    args = opcoes.parse_args()
    endereco = f"http://127.0.0.1:{args.porta}"

    if ja_aberto(endereco):
        if args.nova_senha:
            sys.exit("Feche o painel antes de trocar a senha.")
        print("O painel já está aberto. Abrindo no navegador.")
        webbrowser.open(endereco)
        return

    painel = Painel()
    if args.nova_senha:
        painel.config.update(senhas={}, rede=False)
        painel.salvar_config()

    primeira = True
    while True:
        try:
            servidor = Servidor(painel, args.porta)
        except OSError:
            sys.exit(f"A porta {args.porta} está ocupada por outro programa. Use --porta com outro número.")
        if primeira:
            print(f"Painel aberto em {endereco}")
            print("Deixe esta janela aberta enquanto usar. Para encerrar, feche-a.")
            if not args.sem_navegador:
                threading.Timer(0.5, webbrowser.open, [endereco]).start()
            primeira = False
        if painel.config["rede"] and painel.configurado:
            print("Nos outros computadores da rede:", " ou ".join(f"http://{e}:{args.porta}" for e in enderecos_na_rede()))
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            return
        finally:
            servidor.server_close()
        if not servidor.reiniciar:
            return


if __name__ == "__main__":
    main()
