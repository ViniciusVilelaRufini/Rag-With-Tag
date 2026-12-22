"""As imagens do chat: as que a pessoa cola e as fotos das páginas que a busca encontrou. Sem dependências."""
import base64
import binascii
import http.client
import ipaddress
import re
import secrets
import socket
import ssl
import time
from html import unescape
from pathlib import Path
from urllib.parse import urljoin, urlsplit

QUANTAS = 4                      # por mensagem
MAIOR = 3 * 1024 * 1024          # de cada uma; o painel já reduz antes de enviar
NOME = re.compile(r"[0-9a-f]{32}\.(png|jpg|gif|webp)")
TIPOS = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}


class ImagemRecusada(Exception):
    """Mensagem pronta para mostrar a quem usa."""


def tipo(dados):
    """O formato pelo conteúdo, não pelo que o arquivo diz ser. SVG fica de fora: pode carregar código."""
    if dados.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if dados.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if dados[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    return "webp" if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP" else ""


def ler_envio(lista):
    """Textos "data:image/...;base64,..." vindos do navegador -> [(extensão, bytes)]."""
    if not lista:
        return []
    if not isinstance(lista, list) or len(lista) > QUANTAS:
        raise ImagemRecusada(f"Envie até {QUANTAS} imagens por mensagem.")
    prontas = []
    for texto in lista:
        try:
            dados = base64.b64decode(texto.split(",", 1)[1], validate=True)
        except (AttributeError, IndexError, binascii.Error, ValueError):
            raise ImagemRecusada("Não consegui ler a imagem.") from None
        if not tipo(dados):
            raise ImagemRecusada("Formato não aceito. Use PNG, JPG, GIF ou WebP.")
        if len(dados) > MAIOR:
            raise ImagemRecusada("Imagem grande demais.")
        prontas.append((tipo(dados), dados))
    return prontas


class Pasta:
    def __init__(self, caminho):
        self.caminho = Path(caminho)

    def guardar(self, imagens):
        self.caminho.mkdir(parents=True, exist_ok=True)
        nomes = [f"{secrets.token_hex(16)}.{extensao}" for extensao, _ in imagens]
        for nome, (_, dados) in zip(nomes, imagens):
            (self.caminho / nome).write_bytes(dados)
        return nomes

    def ler(self, nome):
        """(extensão, bytes), ou None se não existe."""
        if not NOME.fullmatch(nome) or not (self.caminho / nome).is_file():
            return None
        return nome.rsplit(".", 1)[1], (self.caminho / nome).read_bytes()

    def limpar(self, usadas):
        """Apaga as que não estão em nenhuma conversa. As muito novas esperam: a mensagem ainda pode estar sendo gravada."""
        for arquivo in self.caminho.glob("*") if self.caminho.is_dir() else ():
            if arquivo.name not in usadas and time.time() - arquivo.stat().st_mtime > 600:
                arquivo.unlink(missing_ok=True)

    def apagar(self, nomes):
        for nome in nomes:
            if NOME.fullmatch(nome):
                (self.caminho / nome).unlink(missing_ok=True)


# ----------------------------------------------- a foto de uma página encontrada na busca
def publico(endereco):
    """Só endereços da internet: uma página não pode fazer o painel olhar a rede interna da empresa."""
    ip = ipaddress.ip_address(endereco)
    return (getattr(ip, "ipv4_mapped", None) or ip).is_global


def _ligar(destino, espera, *_):
    """Confere o endereço e se liga exatamente a ele, sem consultar o DNS de novo."""
    achados = socket.getaddrinfo(destino[0], destino[1], type=socket.SOCK_STREAM)
    if not achados or not all(publico(a[4][0]) for a in achados):
        raise OSError("endereço não permitido")
    return socket.create_connection(achados[0][4][:2], espera)


def _baixar(url, limite, espera=6):
    """(endereço final, bytes). Segue poucos redirecionamentos, conferindo cada um."""
    for _ in range(4):
        partes = urlsplit(url)
        if partes.scheme not in ("http", "https") or not partes.hostname or partes.port not in (None, 80, 443) or partes.username:
            raise OSError("endereço não permitido")
        ligacao = (http.client.HTTPSConnection(partes.hostname, partes.port, timeout=espera, context=ssl.create_default_context()) if partes.scheme == "https"
                   else http.client.HTTPConnection(partes.hostname, partes.port, timeout=espera))
        ligacao._create_connection = _ligar
        try:
            ligacao.request("GET", (partes.path or "/") + (f"?{partes.query}" if partes.query else ""),
                            headers={"User-Agent": "Mozilla/5.0 (compatible; RAG-with-TAG)", "Accept": "text/html,image/*", "Accept-Language": "pt-BR,pt;q=0.9"})
            r = ligacao.getresponse()
            if r.status in (301, 302, 303, 307, 308) and r.headers.get("Location"):
                url = urljoin(url, r.headers["Location"])
                continue
            if r.status != 200:
                raise OSError(f"resposta {r.status}")
            return url, r.read(limite)
        finally:
            ligacao.close()
    raise OSError("redirecionamentos demais")


META = re.compile(r"<meta\b[^>]*>", re.I)


def foto_da_pagina(html):
    """O endereço da imagem que a própria página indica para quando alguém compartilha o link."""
    for marca in META.findall(html):
        atributos = {a.lower(): b or c for a, b, c in re.findall(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""", marca)}
        if (atributos.get("property") or atributos.get("name") or "").lower() in ("og:image", "og:image:url", "og:image:secure_url", "twitter:image"):
            if atributos.get("content"):
                return unescape(atributos["content"])
    return ""


def previa(url):
    """(extensão, bytes) da foto da página, ou None. Muitos sites não têm ou não deixam."""
    try:
        final, pagina = _baixar(url, 800_000)
        if tipo(pagina):
            return tipo(pagina), pagina
        foto = foto_da_pagina(pagina.decode("utf-8", "replace"))
        if not foto:
            return None
        _, dados = _baixar(urljoin(final, foto), MAIOR + 1)
        return (tipo(dados), dados) if tipo(dados) and len(dados) <= MAIOR else None
    except (OSError, ValueError, http.client.HTTPException):
        return None
