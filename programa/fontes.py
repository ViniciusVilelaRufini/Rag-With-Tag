"""Lê os temas direto da API do cliente (CRM, ERP, central de ajuda). Sem dependências.

Aceita qualquer endereço que responda JSON com uma lista de itens. Quem configura diz
qual campo é o título, o texto e a etiqueta; aqui só se faz a leitura.
"""
import base64
import ipaddress
import json
import re
import socket
import urllib.error
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from modelos import abrir_sem_redirecionar

MAXIMO = 10 * 1024 * 1024
PAGINAS = 100
ITENS = 5000
PALPITES = {
    "titulo": ("titulo", "title", "nome", "name", "assunto", "subject", "pergunta", "question"),
    "conteudo": ("conteudo", "content", "texto", "text", "corpo", "body", "resposta", "answer", "descricao", "description"),
    "tags": ("tags", "etiquetas", "labels", "label_names", "categoria", "category", "categories", "departamento", "setor"),
    "palavras": ("palavras", "palavras_chave", "keywords", "sinonimos"),
    "id": ("id", "_id", "uuid", "codigo", "key", "slug"),
}


class ErroDaFonte(Exception):
    """Mensagem pronta para mostrar a quem usa."""


class _Texto(HTMLParser):
    QUEBRAS = {"p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "table"}

    def __init__(self):
        super().__init__()
        self.partes, self.calado = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.calado += 1
        elif tag in self.QUEBRAS:
            self.partes.append("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.calado = max(0, self.calado - 1)
        elif tag in self.QUEBRAS and tag != "li":
            self.partes.append("\n")

    def handle_data(self, dados):
        if not self.calado:
            self.partes.append(re.sub(r"\s+", " ", dados))


def sem_html(texto):
    if not re.search(r"</?(p|br|div|li|ul|ol|h[1-6]|span|strong|b|em|a|table)\b[^>]*>", texto, re.I):
        return texto.strip()
    leitor = _Texto()
    leitor.feed(texto)
    leitor.close()
    linhas = [linha.strip() for linha in "".join(leitor.partes).split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(linhas)).strip()


def conferir_endereco(endereco, neste_computador):
    """Endereço público exige HTTPS. Endereço interno só pode ser ligado por quem está no computador
    do programa: do contrário, um gestor remoto alcançaria a rede de quem hospeda."""
    partes = urlsplit(endereco)
    if partes.scheme not in ("http", "https") or not partes.hostname or partes.username:
        raise ErroDaFonte("Escreva o endereço completo da API, começando com https://")
    try:
        ips = {ipaddress.ip_address(i[4][0].split("%")[0]) for i in socket.getaddrinfo(partes.hostname, partes.port or 443)}
    except (OSError, ValueError):
        raise ErroDaFonte("Não encontrei este endereço. Confira se está escrito certo.") from None
    if any(not ip.is_global for ip in ips):
        if not neste_computador:
            raise ErroDaFonte("Esta API fica na rede interna. Ligue-a no computador onde o programa está instalado.")
    elif partes.scheme != "https":
        raise ErroDaFonte("Use https:// para uma API na internet. Com http:// a chave passaria sem proteção.")


def _cabecalhos(fonte):
    tipo, chave = fonte.get("auth", ""), fonte.get("chave", "")
    nome, valor = {"bearer": ("Authorization", f"Bearer {chave}"),
                   "basic": ("Authorization", "Basic " + base64.b64encode(chave.encode()).decode()),
                   "cabecalho": (fonte.get("cabecalho", ""), chave)}.get(tipo, ("", ""))
    base = {"Accept": "application/json", "User-Agent": "rag-with-tag"}
    if tipo:
        if not re.fullmatch(r"[A-Za-z0-9-]{1,60}", nome) or not chave or not re.fullmatch(r"[\x20-\x7e]+", valor):
            raise ErroDaFonte("Confira a chave e o nome do cabeçalho.")
        base[nome] = valor
    return base


def _pagina(endereco, cabecalhos):
    try:
        with abrir_sem_redirecionar(urllib.request.Request(endereco, headers=cabecalhos), timeout=30) as r:
            bruto, elo = r.read(MAXIMO + 1), r.headers.get("Link") or ""
    except urllib.error.HTTPError as erro:
        raise ErroDaFonte({
            401: "A API não aceitou a chave.", 403: "A chave não tem permissão para ler esta lista.",
            404: "A API respondeu que este endereço não existe.", 429: "A API pediu para esperar: muitos pedidos.",
        }.get(erro.code, "A API manda para outro endereço. Use o endereço final." if 300 <= erro.code < 400
              else f"A API respondeu com erro {erro.code}.")) from None
    except (OSError, ValueError):
        raise ErroDaFonte("Não consegui falar com a API. Confira o endereço e a internet.") from None
    if len(bruto) > MAXIMO:
        raise ErroDaFonte("A resposta da API é grande demais. Peça menos itens por página.")
    try:
        return json.loads(bruto), elo
    except ValueError:
        raise ErroDaFonte("O endereço não respondeu JSON. Confira se é o da API, e não o do site.") from None


def achar_lista(dados):
    """A maior lista de objetos da resposta, esteja ela na raiz ou em 'data', 'items', 'records'..."""
    if isinstance(dados, list):
        return [i for i in dados if isinstance(i, dict)]
    achadas, fila = [], [(dados, 0)]
    while fila:
        atual, nivel = fila.pop(0)
        for valor in atual.values() if isinstance(atual, dict) else ():
            if isinstance(valor, list) and valor and isinstance(valor[0], dict):
                achadas.append([i for i in valor if isinstance(i, dict)])
            elif isinstance(valor, dict) and nivel < 3:
                fila.append((valor, nivel + 1))
    return max(achadas, key=len, default=[])


def _proxima(dados, elo):
    achado = re.search(r'<([^>]+)>\s*;[^,]*rel="?next"?', elo)
    if achado:
        return achado[1]
    for caminho in ("next", "next_page", "next_page_url", "links.next", "links.next.href", "_links.next.href",
                    "paging.next.link", "meta.next", "@odata.nextLink"):
        valor = dados.get(caminho) if caminho.startswith("@") and isinstance(dados, dict) else pegar(dados, caminho)
        if isinstance(valor, str) and valor.startswith(("http://", "https://", "/", "?")):
            return valor
    return ""


def _tem_mais(dados, lidos):
    """Sinais comuns de que ficou coisa de fora em um tipo de paginação que não sabemos seguir."""
    if not isinstance(dados, dict):
        return False
    niveis = [dados, *(dados[k] for k in ("meta", "pagination", "paging") if isinstance(dados.get(k), dict))]
    return any(n.get("has_more") is True or n.get("next_cursor") or isinstance(n.get("offset"), str) or
               any(isinstance(n.get(k), int) and n[k] > lidos for k in ("total", "total_count", "totalCount", "count")) for n in niveis)


def ler(fonte, so_primeira=False):
    """Devolve (itens, aviso)."""
    cabecalhos, endereco, itens, vistos = _cabecalhos(fonte), fonte["endereco"], [], set()
    origem = urlsplit(endereco)[:2]
    while True:
        vistos.add(endereco)
        dados, elo = _pagina(endereco, cabecalhos)
        novos = achar_lista(dados)
        itens += novos
        proxima = _proxima(dados, elo)
        proxima = urljoin(endereco, proxima) if proxima else ""
        if so_primeira:
            return itens, "Esta é só a primeira página. As outras vêm ao salvar." if proxima else (
                "A API indica que há mais itens, em um tipo de página que o painel não segue. Aumente o limite no endereço." if _tem_mais(dados, len(itens)) else "")
        if not proxima or proxima in vistos or not novos:
            return itens, "A API indica que há mais itens do que os lidos. Aumente o limite no endereço." if not proxima and _tem_mais(dados, len(itens)) else ""
        if urlsplit(proxima)[:2] != origem:  # não leva a chave para outro servidor
            return itens, "A próxima página fica em outro endereço e não foi lida."
        if len(vistos) >= PAGINAS or len(itens) >= ITENS:
            return itens[:ITENS], f"Foram lidos só os primeiros {min(len(itens), ITENS)} itens."
        endereco = proxima


# --------------------------------------------------------------- campos
def pegar(item, caminho):
    for parte in caminho.split(".") if caminho else ():
        item = item.get(parte) if isinstance(item, dict) else None
    return item if caminho else None


def textos(valor):
    """Uma lista de textos, venha o campo como texto, número, lista ou lista de objetos."""
    if isinstance(valor, bool) or valor is None:
        return []
    if isinstance(valor, (str, int, float)):
        return [str(valor)] if str(valor).strip() else []
    if isinstance(valor, list):
        return [t for v in valor for t in textos(v)]
    if isinstance(valor, dict):
        return textos(next((valor[k] for k in ("nome", "name", "label", "title", "titulo", "rendered") if valor.get(k)), None))
    return []


def campos(itens):
    """Todos os campos que aparecem, com um exemplo: {'title.rendered': 'Prazo de...'}."""
    achados = {}

    def andar(valor, caminho, nivel):
        if isinstance(valor, dict) and nivel < 3:
            for k, v in valor.items():
                if "." not in k:
                    andar(v, f"{caminho}.{k}" if caminho else k, nivel + 1)
        elif caminho and caminho not in achados and textos(valor):
            achados[caminho] = sem_html(", ".join(textos(valor)))[:80]

    for item in itens[:50]:
        andar(item, "", 0)
    return achados


def sugerir(achados):
    """Palpite de qual campo é qual, para a pessoa só conferir."""
    def simples(caminho):
        return [re.sub(r"[^a-z_]", "", p.lower().replace("ç", "c").replace("ã", "a").replace("í", "i").replace("ú", "u")) for p in caminho.split(".")]
    saida, usados = {}, set()
    for destino, nomes in PALPITES.items():
        opcoes = [(nomes.index(p), len(c), c) for c in achados if c not in usados for p in simples(c) if p in nomes]
        if destino in ("tags", "palavras"):  # categorias que vêm como número não servem de etiqueta
            opcoes = [o for o in opcoes if re.search(r"[^\W\d]", achados[o[2]])]
        saida[destino] = min(opcoes)[2] if opcoes else ""
        usados.add(saida[destino])
    return saida


def montar(item, mapa, etiqueta):
    """Um item da API vira os campos de um tema."""
    partes = lambda campo: [p.strip() for t in textos(pegar(item, mapa.get(campo, ""))) for p in sem_html(t).split(",") if p.strip()]  # noqa: E731
    return {
        "id": "".join(textos(pegar(item, mapa.get("id", "")))[:1])[:200],
        "titulo": " ".join(sem_html(" ".join(textos(pegar(item, mapa.get("titulo", ""))))).split())[:150],
        "conteudo": sem_html("\n".join(textos(pegar(item, mapa.get("conteudo", ""))))),
        "tags": partes("tags") or ([etiqueta] if etiqueta else []),
        "palavras": partes("palavras"),
    }
