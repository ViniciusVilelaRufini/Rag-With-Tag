"""Usado pelos testes automáticos: abre o painel pelo atalho e instala o conector, como um cliente faria."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"

# 1. O atalho abre o painel
atalho = ["cmd", "/c", "Abrir painel.bat"] if WINDOWS else ["./abrir-painel.command"]
processo = subprocess.Popen(atalho + ["--sem-navegador"], cwd=RAIZ, stdin=subprocess.DEVNULL)
try:
    for tentativa in range(40):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8765/api/estado", timeout=2) as r:
                assert json.load(r)["programa"] == "rag-with-tag"
            break
        except OSError:
            time.sleep(0.5)
    else:
        sys.exit("O painel não abriu.")
    with urllib.request.urlopen("http://127.0.0.1:8765/", timeout=5) as r:
        assert "Consulta de procedimentos" in r.read().decode()

    # O gestor cadastra a empresa, gera uma chave e o "CRM" pergunta, pelas duas portas
    navegador = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())

    def pedir(endereco, corpo, abrir=navegador.open, **cabecalhos):
        with abrir(urllib.request.Request("http://127.0.0.1:" + endereco, json.dumps(corpo).encode(), cabecalhos), timeout=20) as r:
            return json.load(r)

    painel = {"X-Painel": "1"}
    pedir("8765/api/criar", {"empresa": "Clínica São João", "senha": "senha-de-teste", "ramo": "clínica"}, **painel)
    pedir("8765/api/temas", {"titulo": "Documentos para convênio", "etiquetas": "convênio", "palavras": "plano de saúde", "conteudo": "Levar carteirinha."}, **painel)
    chave = pedir("8765/api/chave", {"nome": "CRM"}, **painel)["chave"]
    for porta in ("8765", "8766"):
        r = pedir(porta + "/v1/perguntar", {"pergunta": "Aceitam plano de saúde?"}, urllib.request.urlopen, Authorization="Bearer " + chave)
        assert "carteirinha" in r["resposta"], r
finally:
    if WINDOWS:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(processo.pid)], capture_output=True)
    else:
        processo.terminate()
print("painel: ok")

# 2. O instalador configura o Claude Desktop, e o que ele escreveu funciona
casa = Path(tempfile.mkdtemp(prefix="casa com espaço "))
ambiente = {**os.environ, "HOME": str(casa), "USERPROFILE": str(casa), "APPDATA": str(casa / "Roaming"),
            "LOCALAPPDATA": str(casa / "Local"), "XDG_CONFIG_HOME": str(casa / "config")}
pasta = {"win32": casa / "Roaming/Claude", "darwin": casa / "Library/Application Support/Claude"}.get(sys.platform, casa / "config/Claude")
pasta.mkdir(parents=True)
subprocess.run([sys.executable, "instalar.py", "--empresa", "clinica-sao-joao"], cwd=RAIZ, env=ambiente, check=True)
entrada = json.loads((pasta / "claude_desktop_config.json").read_text(encoding="utf-8"))["mcpServers"]["rag-clinica-sao-joao"]
cliente = """
import asyncio, json, sys
from mcp import ClientSession, StdioServerParameters, stdio_client
async def main():
    async with stdio_client(StdioServerParameters(**json.loads(sys.argv[1]))) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            async def chamar(nome, **a):
                return (await s.call_tool(nome, a)).content[0].text
            assert "CONVENIO" in await chamar("listar_etiquetas")
            assert "carteirinha" in await chamar("buscar_conhecimento", tags=["convênio"])
            assert "não está autorizado" in await chamar("buscar_conhecimento", tags=["futebol"])
            assert await chamar("registrar_sem_resposta", pergunta="Tem wifi?") == "Anotado."
asyncio.run(asyncio.wait_for(main(), 60))
"""
subprocess.run([entrada["command"], "-c", cliente, json.dumps(entrada)], check=True)
print("conector: ok")

# 3. O conector da internet, com login por pessoa, no mesmo Python que o cliente usaria
subprocess.run([entrada["command"], "-m", "unittest", "test_web"], cwd=RAIZ / "programa", check=True)
print("conector na internet: ok")
