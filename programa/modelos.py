"""Fala com o modelo de linguagem escolhido. Sem dependências."""
import json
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
    """Mensagem pronta para mostrar a quem usa."""


class _SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # evita reenviar a chave para outro endereço


_ABRIR = urllib.request.build_opener(_SemRedirecionar).open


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
        with _ABRIR(urllib.request.Request(base + caminho, dados, cabecalhos), timeout=espera) as r:
            return json.load(r)
    except urllib.error.HTTPError as erro:
        raise ErroDoModelo({
            400: "O serviço recusou o pedido. Confira o modelo escolhido.",
            401: "A chave de API não foi aceita.",
            403: "Esta chave não tem permissão para usar o modelo.",
            404: "Modelo ou endereço não encontrado.",
            429: "Limite de uso atingido ou conta sem créditos.",
        }.get(erro.code, f"O serviço de IA respondeu com erro {erro.code}.")) from None
    except (OSError, ValueError):
        raise ErroDoModelo("Não consegui falar com o serviço de IA. Confira a internet e o endereço.") from None


def listar(config):
    """Modelos disponíveis para esta chave. Consultar evita uma lista fixa que envelhece."""
    caminho = "/models?limit=100" if config["provedor"] == "anthropic" else "/models"
    dados = _chamar(config, caminho, espera=15).get("data") or []
    return sorted(m["id"].removeprefix("models/") for m in dados if m.get("id"))


def completar(config, prompt):
    corpo = {"model": config["modelo"], "messages": [{"role": "user", "content": prompt}]}
    try:
        if config["provedor"] == "anthropic":
            r = _chamar(config, "/messages", {**corpo, "max_tokens": 2048})
            return "".join(b.get("text", "") for b in r["content"] if b.get("type") == "text")
        return _chamar(config, "/chat/completions", corpo)["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise ErroDoModelo("O serviço de IA devolveu uma resposta inesperada.") from None
