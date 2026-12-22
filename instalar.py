"""Liga uma empresa ao Claude Desktop e mostra o comando para o Claude Code.
O botão "Ligar ao Claude", no painel, faz o mesmo que este arquivo.

  python instalar.py                       se só houver uma empresa
  python instalar.py --empresa NOME        escolhe a empresa (nome da pasta em empresas/)
  python instalar.py --empresa NOME --remover

Só altera a entrada desta empresa na configuração do Claude Desktop e guarda uma
cópia de segurança antes. Os outros conectores ficam como estão.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
AMBIENTE = RAIZ / ".venv"
PYTHON = AMBIENTE / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
sys.path.insert(0, str(RAIZ / "programa"))


def pastas_no_windows(roaming, local):
    """O aplicativo já mudou de lugar mais de uma vez. Como não dá para saber de fora qual
    pasta a versão instalada lê, gravamos em todas as que existem."""
    return [*sorted((local / "Claude-Data").glob("[Cc]laude_*")),                          # versões atuais
            *(p / "LocalCache/Roaming/Claude" for p in (local / "Packages").glob("Claude_*")),  # versões anteriores
            roaming / "Claude"]                                                            # instalador antigo


def pastas_do_claude():
    casa = Path.home()
    if sys.platform == "darwin":
        candidatas = [casa / "Library/Application Support/Claude"]
    elif os.name == "nt":
        candidatas = pastas_no_windows(Path(os.environ.get("APPDATA", casa / "AppData/Roaming")),
                                       Path(os.environ.get("LOCALAPPDATA", casa / "AppData/Local")))
    else:
        candidatas = [Path(os.environ.get("XDG_CONFIG_HOME", casa / ".config")) / "Claude"]
    return [p for p in candidatas if p.is_dir()]


def alterar_configuracao(pasta, nome, entrada):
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
        if servidores.pop(nome, None) is None:
            return False
    else:
        servidores[nome] = entrada
    if texto:
        copia = arquivo.with_name(arquivo.name + ".antes-do-rag-with-tag")
        if not copia.exists():
            shutil.copy2(arquivo, copia)
    temporario = arquivo.with_name(arquivo.name + ".tmp")
    temporario.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporario, arquivo)
    return True


def situacao(empresa):
    """O que está escrito na configuração do Claude deste computador sobre esta empresa:
    sem-claude, desligado, mudou (o programa trocou de pasta) ou ligado."""
    pastas, achadas = pastas_do_claude(), []
    for pasta in pastas:
        try:
            config = json.loads((pasta / "claude_desktop_config.json").read_text(encoding="utf-8-sig"))
            achadas.append(config["mcpServers"][f"rag-{empresa}"]["args"][0])
        except (OSError, ValueError, LookupError, TypeError):
            continue
    if not achadas:
        return "desligado" if pastas else "sem-claude"
    certo = str(RAIZ / "programa" / "servidor_mcp.py")
    return "ligado" if PYTHON.exists() and certo in achadas else "mudou"


def escolher_empresa(pedida):
    import recorte

    existentes = sorted(p.name for p in recorte.EMPRESAS.glob("*") if p.is_dir())
    if pedida is None and len(existentes) == 1:
        return existentes[0]
    if pedida in existentes:
        return pedida
    if not existentes:
        sys.exit("Nenhuma empresa cadastrada. Abra o painel e crie a primeira.")
    sys.exit(f"Escolha a empresa com --empresa. Disponíveis: {', '.join(existentes)}")


def preparar():
    """O Python só desta pasta, com as dependências do conector."""
    if sys.version_info < (3, 10):
        sys.exit("Precisa de Python 3.10 ou mais novo: https://www.python.org/downloads/")
    if not PYTHON.exists() or subprocess.run([str(PYTHON), "-c", "import mcp.server"], capture_output=True).returncode:
        print("Instalando dependências (só dentro desta pasta)...", flush=True)
        venv.create(AMBIENTE, with_pip=True)
        subprocess.run(
            [str(PYTHON), "-m", "pip", "install", "-q", "--disable-pip-version-check",
             "-r", str(RAIZ / "programa" / "requirements.txt")],
            check=True,
        )


def main():
    opcoes = argparse.ArgumentParser(description="Liga uma empresa ao Claude Desktop.")
    opcoes.add_argument("--empresa", help="nome da pasta em empresas/")
    opcoes.add_argument("--remover", action="store_true")
    opcoes.add_argument("--preparar", action="store_true", help="só instala as dependências")
    args = opcoes.parse_args()
    if args.preparar:
        return preparar()
    empresa = args.empresa if args.remover and args.empresa else escolher_empresa(args.empresa)
    nome = f"rag-{empresa}"

    if args.remover:
        feitas = [p for p in pastas_do_claude() if alterar_configuracao(p, nome, None)]
        print("Removido do Claude Desktop. Reinicie o aplicativo." if feitas else "Nada a remover no Claude Desktop.")
        print(f"No Claude Code, rode: claude mcp remove {nome}")
        return

    preparar()
    entrada = {"command": str(PYTHON), "args": [str(RAIZ / "programa" / "servidor_mcp.py"), empresa]}
    pastas = pastas_do_claude()
    for pasta in pastas:
        alterar_configuracao(pasta, nome, entrada)
    if pastas:
        print("Claude Desktop configurado em:")
        for pasta in pastas:
            print(f"  {pasta}")
        print("Se o Claude estava aberto, feche-o por completo (no Windows, pelo ícone perto do relógio) e abra de novo.")
    else:
        print("Claude Desktop não encontrado neste computador. Para outro cliente MCP, use esta configuração:")
        print(json.dumps({"mcpServers": {nome: entrada}}, indent=2, ensure_ascii=False))
    print(f'\nPara o Claude Code, rode:\nclaude mcp add {nome} -- "{PYTHON}" "{entrada["args"][0]}" {empresa}')
    print("\nNão mova a pasta do programa depois de ligar. Se mover, faça de novo.")


if __name__ == "__main__":
    main()
