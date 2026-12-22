"""Fala com o modelo de linguagem escolhido. Sem dependências."""
import base64
import json
import re
import urllib.error
import urllib.request

PROVEDORES = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "ollama": "http://localhost:11434/v1",
    "outro": "",  # qualquer serviço compatível com a API da OpenAI
}


class ErroDoModelo(Exception):
    """Mensagem pronta para mostrar a quem usa. codigo: a resposta HTTP do serviço, quando houve uma."""

    def __init__(self, mensagem, codigo=0, detalhe=""):
        super().__init__(mensagem)
        self.codigo, self.detalhe = codigo, detalhe


class _SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # evita reenviar a chave para outro endereço


abrir_sem_redirecionar = urllib.request.build_opener(_SemRedirecionar).open


def _chamar(config, caminho, corpo=None, espera=60):
    base = (config.get("endereco") or PROVEDORES.get(config["provedor"], "")).rstrip("/")
    if not base.startswith(("https://", "http://")):
        raise ErroDoModelo("Informe o endereço do serviço, começando com https://")
    cabecalhos = {"Content-Type": "application/json", "User-Agent": "rag-with-tag"}
    chave = config.get("chave", "")
    if config["provedor"] == "anthropic":
        cabecalhos.update({"x-api-key": chave, "anthropic-version": "2023-06-01"})
    elif chave:
        cabecalhos["Authorization"] = f"Bearer {chave}"
    dados = json.dumps(corpo).encode() if corpo is not None else None
    try:
        with abrir_sem_redirecionar(urllib.request.Request(base + caminho, dados, cabecalhos), timeout=espera) as r:
            return json.load(r)
    except urllib.error.HTTPError as erro:
        try:
            detalhe = erro.read(4000).decode("utf-8", "replace").lower()
        except OSError:
            detalhe = ""
        if "credit balance" in detalhe or "insufficient_quota" in detalhe:
            raise ErroDoModelo("A conta do serviço de IA está sem créditos.", erro.code, detalhe) from None
        raise ErroDoModelo({
            400: "O serviço recusou o pedido. Confira o modelo escolhido.",
            401: "A chave de API não foi aceita.",
            403: "Esta chave não tem permissão para usar o modelo.",
            404: "Modelo ou endereço não encontrado.",
            429: "Limite de uso atingido ou conta sem créditos.",
        }.get(erro.code, f"O serviço de IA respondeu com erro {erro.code}."), erro.code, detalhe) from None
    except (OSError, ValueError):
        raise ErroDoModelo("Não consegui falar com o serviço de IA. Confira a internet e o endereço.") from None


def listar(config):
    """Modelos disponíveis para esta chave. Consultar evita uma lista fixa que envelhece."""
    caminho = "/models?limit=100" if config["provedor"] == "anthropic" else "/models"
    dados = _chamar(config, caminho, espera=15).get("data") or []
    return sorted(m["id"].removeprefix("models/") for m in dados if m.get("id"))


def _montar(provedor, mensagem):
    """Uma mensagem no formato do serviço. As imagens, [(tipo, bytes)], vão antes do texto."""
    if not mensagem.get("imagens"):
        return {"role": mensagem["role"], "content": mensagem["content"]}
    partes = []
    for tipo, dados in mensagem["imagens"]:
        codigo = base64.b64encode(dados).decode()
        if tipo == "application/pdf":  # só a Claude recebe PDF por esta via
            partes.append({"type": "document", "source": {"type": "base64", "media_type": tipo, "data": codigo}})
            continue
        partes.append({"type": "image", "source": {"type": "base64", "media_type": tipo, "data": codigo}} if provedor == "anthropic"
                      else {"type": "image_url", "image_url": {"url": f"data:{tipo};base64,{codigo}"}})
    return {"role": mensagem["role"], "content": [*partes, {"type": "text", "text": mensagem["content"]}]}


def completar(config, prompt, anteriores=(), imagens=(), maximo=4096, espera=60):
    """anteriores: mensagens de antes na conversa, [{"role": ..., "content": texto, "imagens": [(tipo, bytes)]}]."""
    mensagens = [_montar(config["provedor"], m) for m in (*anteriores, {"role": "user", "content": prompt, "imagens": imagens})]
    corpo = {"model": config["modelo"]}
    try:
        if config["provedor"] == "anthropic":
            sistema = "\n\n".join(m["content"] for m in mensagens if m["role"] == "system")
            conversa = [m for m in mensagens if m["role"] != "system"]
            while conversa[0]["role"] != "user":
                conversa.pop(0)
            corpo |= {"max_tokens": maximo, "messages": conversa} | ({"system": sistema} if sistema else {})
            r = _chamar(config, "/messages", corpo, espera)
            return "".join(b.get("text", "") for b in r["content"] if b.get("type") == "text")
        r = _chamar(config, "/chat/completions", {**corpo, "messages": mensagens}, espera)
        return r["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise ErroDoModelo("O serviço de IA devolveu uma resposta inesperada.") from None


def pesquisar(config, prompt, anteriores=(), imagens=(), buscas=4):
    """Responde podendo procurar na internet. Só a Claude oferece isso por esta via.

    Devolve (texto, fontes), com fontes = [{"titulo", "url"}] das páginas citadas. O texto leva a marca [n] em cada citação.
    """
    mensagens = [*anteriores, {"role": "user", "content": prompt, "imagens": imagens}]
    corpo = {"model": config["modelo"], "max_tokens": 8192, "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": buscas}],
             "messages": [_montar("anthropic", m) for m in mensagens if m["role"] != "system"]}
    if sistema := "\n\n".join(m["content"] for m in mensagens if m["role"] == "system"):
        corpo["system"] = sistema
    blocos = []
    try:
        for _ in range(4):
            r = _chamar(config, "/messages", corpo, espera=180)
            blocos += r["content"]
            if r.get("stop_reason") != "pause_turn":  # a busca demorou e o serviço pediu para continuar
                break
            corpo["messages"].append({"role": "assistant", "content": r["content"]})
        return _com_fontes(blocos)
    except (KeyError, IndexError, TypeError, AttributeError):
        raise ErroDoModelo("O serviço de IA devolveu uma resposta inesperada.") from None


def _com_fontes(blocos):
    ultima = max((i for i, b in enumerate(blocos) if b.get("type") == "web_search_tool_result"), default=-1)
    # Antes da última busca vem o "vou procurar…". Se depois dela não houver texto, vale o que houver
    textos = [b for b in blocos[ultima + 1:] if b.get("type") == "text" and b["text"].strip()] and blocos[ultima + 1:] or blocos
    achadas = {}
    for b in blocos:
        if b.get("type") == "web_search_tool_result" and isinstance(b.get("content"), list):
            achadas.update({x["url"]: x.get("title") or x["url"] for x in b["content"] if str(x.get("url", "")).startswith(("https://", "http://"))})
    ordem, partes = [], []
    for b in textos:
        if b.get("type") != "text":
            continue
        marcas = []
        for c in b.get("citations") or ():
            url = str(c.get("url") or "")
            if not url.startswith(("https://", "http://")):
                continue
            achadas.setdefault(url, c.get("title") or url)
            if url not in ordem:
                ordem.append(url)
            marcas.append(ordem.index(url) + 1)
        limpo = b["text"].rstrip()
        partes.append(limpo + "".join(f" [{i}]({ordem[i - 1].replace('(', '%28').replace(')', '%29')})" for i in dict.fromkeys(marcas)) + b["text"][len(limpo):])
    texto = "".join(partes)
    ordem += [u for u in achadas if u not in ordem and re.search(re.escape(u) + r"(?![\w/?=&%-])", texto)]
    return texto, [{"titulo": achadas[u][:200], "url": u} for u in (ordem or list(achadas)[:4])[:12]]
