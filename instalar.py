"""Instala o conector no Claude Desktop e mostra o comando para o Claude Code.

  python instalar.py                          instala
  python instalar.py --acervo outro/arq.md    usa outro acervo
  python instalar.py --remover                desfaz a configuração

Só altera a entrada "rag-with-tag" da configuração do Claude Desktop e guarda
uma cópia de segurança antes. Os outros conectores ficam como estão.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

NOME = "rag-with-tag"
RAIZ = Path(__file__).resolve().parent
AMBIENTE = RAIZ / ".venv"
PYTHON = AMBIENTE / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
sys.path.insert(0, str(RAIZ / "programa"))


def pastas_do_claude():
    casa = Path.home()
    if sys.platform == "darwin":
        candidatas = [casa / "Library/Application Support/Claude"]
    elif os.name == "nt":
        candidatas = [Path(os.environ.get("APPDATA", casa / "AppData/Roaming")) / "Claude"]
        pacotes = Path(os.environ.get("LOCALAPPDATA", casa / "AppData/Local")) / "Packages"
        if pacotes.is_dir():
            candidatas += [p / "LocalCache/Roaming/Claude" for p in pacotes.glob("Claude_*")]
    else:
        candidatas = [Path(os.environ.get("XDG_CONFIG_HOME", casa / ".config")) / "Claude"]
    return [p for p in candidatas if p.is_dir()]


def alterar_configuracao(pasta, entrada):
    """Grava (ou remove, se entrada for None) só a nossa entrada."""
    arquivo = pasta / "claude_desktop_config.json"
    texto = arquivo.read_text(encoding="utf-8-sig") if arquivo.exists() else ""
    try:
        config = json.loads(texto) if texto.strip() else {}
        servidores = config.setdefault("mcpServers", {})
        if not isinstance(servidores, dict):
            raise ValueError
    except (ValueError, AttributeError):
        sys.exit(f"O arquivo {arquivo} não é um JSON válido. Não mexi nele; corrija-o e rode de novo.")
    if entrada is None:
        if servidores.pop(NOME, None) is None:
            return False
    else:
        servidores[NOME] = entrada
    if texto:
        copia = arquivo.with_name(arquivo.name + ".antes-do-rag-with-tag")
        if not copia.exists():
            shutil.copy2(arquivo, copia)
    temporario = arquivo.with_name(arquivo.name + ".tmp")
    temporario.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporario, arquivo)
    return True


def main():
    opcoes = argparse.ArgumentParser(description="Instala o conector RAG with TAG.")
    opcoes.add_argument("--acervo", type=Path, default=RAIZ / "acervo" / "minha-empresa.md")
    opcoes.add_argument("--remover", action="store_true")
    args = opcoes.parse_args()

    if args.remover:
        feitas = [p for p in pastas_do_claude() if alterar_configuracao(p, None)]
        print("Removido do Claude Desktop. Reinicie o aplicativo." if feitas else "Nada a remover no Claude Desktop.")
        print(f"No Claude Code, rode: claude mcp remove {NOME}")
        return

    if sys.version_info < (3, 10):
        sys.exit("Precisa de Python 3.10 ou mais novo: https://www.python.org/downloads/")

    import recorte

    acervo = recorte.garantir_acervo(args.acervo.resolve())
    try:
        temas = recorte.carregar(acervo)
    except (OSError, recorte.AcervoInvalido) as erro:
        sys.exit(f"Não consegui ler o acervo {acervo}:\n{erro}")
    print(f"1/3 Acervo certo: {len(recorte.ativos(temas))} temas ativos ({', '.join(recorte.etiquetas(temas))})")

    print("2/3 Instalando dependências (só dentro desta pasta)...", flush=True)
    venv.create(AMBIENTE, with_pip=True)
    subprocess.run(
        [str(PYTHON), "-m", "pip", "install", "-q", "--disable-pip-version-check",
         "-r", str(RAIZ / "programa" / "requirements.txt")],
        check=True,
    )

    entrada = {"command": str(PYTHON), "args": [str(RAIZ / "programa" / "servidor_mcp.py"), str(acervo)]}
    pastas = pastas_do_claude()
    for pasta in pastas:
        alterar_configuracao(pasta, entrada)
    if pastas:
        print("3/3 Claude Desktop configurado. Feche o aplicativo por completo e abra de novo.")
    else:
        print("3/3 Claude Desktop não encontrado neste computador. Para configurar outro cliente MCP, use:")
        print(json.dumps({"mcpServers": {NOME: entrada}}, indent=2, ensure_ascii=False))
    print(f'\nClaude Code: claude mcp add {NOME} -- "{PYTHON}" "{entrada["args"][0]}" "{acervo}"')
    print("Não mova esta pasta depois de instalar. Se mover, rode o instalador de novo.")


if __name__ == "__main__":
    main()
