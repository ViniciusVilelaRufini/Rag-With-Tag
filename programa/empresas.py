"""As empresas atendidas por esta instalação. Cada uma tem a sua pasta de temas, as suas
senhas, chaves e histórico. Nada aqui sabe de HTTP.

  empresas/<empresa>/*.md     os temas, no formato do Obsidian
  dados/<empresa>/            configuração, histórico e cópias de segurança
"""
import csv
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

import modelos
import recorte
from historico import Historico

SESSAO = 12 * 3600
SENHA_MINIMA = 8
COPIAS = 100


class Recusado(Exception):
    def __init__(self, codigo, mensagem):
        super().__init__(mensagem)
        self.codigo = codigo


def tokens(texto):
    return len(texto) // 4  # aproximação; a contagem real depende do modelo


def gravar(caminho, texto, privado=False):
    """Escreve de uma vez: uma queda de energia não deixa o arquivo pela metade."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(f".{secrets.token_hex(6)}.tmp")
    with os.fdopen(os.open(temporario, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if privado else 0o644), "w",
                   encoding="utf-8", newline="\n") as f:
        f.write(texto)
    os.replace(temporario, caminho)


def resumir_senha(senha, sal=None):
    sal = sal or secrets.token_hex(16)
    return f"{sal}${hashlib.pbkdf2_hmac('sha256', senha.encode(), bytes.fromhex(sal), 400_000).hex()}"


def confere_senha(senha, guardada):
    return hmac.compare_digest(resumir_senha(senha, guardada.split("$")[0]), guardada)


SENHA_FALSA = resumir_senha(secrets.token_hex(8))


def resumir_chave(chave):  # a chave já é aleatória e longa, então um resumo simples basta
    return hashlib.sha256(chave.encode()).hexdigest()


def uma_linha(texto, maximo=80):
    return " ".join(str(texto or "").split())[:maximo]


class Empresa:
    def __init__(self, slug, temas, dados):
        self.slug, self.pasta, self.dados = slug, Path(temas), Path(dados)
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.historico = Historico(self.dados / "historico.db")
        self.arquivo_config = self.dados / "config.json"
        self.trava = threading.RLock()
        self.config = {"empresa": slug, "senhas": {}, "ia": {}, "chaves": []}
        if self.arquivo_config.exists():
            self.config.update(json.loads(self.arquivo_config.read_text(encoding="utf-8")))

    def salvar_config(self):
        gravar(self.arquivo_config, json.dumps(self.config, indent=2, ensure_ascii=False), privado=True)

    # ---------------------------------------------------------- senhas
    def definir_senhas(self, gestor=None, equipe=None):
        novas, pedidas = dict(self.config["senhas"]), {"gestor": gestor, "equipe": equipe}
        for nome, senha in pedidas.items():
            if senha is None:
                continue
            if len(senha) < SENHA_MINIMA:
                raise Recusado(400, f"A senha de {nome} precisa ter pelo menos {SENHA_MINIMA} caracteres.")
            outra = "equipe" if nome == "gestor" else "gestor"
            if senha == pedidas[outra] or (pedidas[outra] is None and outra in novas and confere_senha(senha, novas[outra])):
                raise Recusado(400, "As senhas de gestor e de equipe precisam ser diferentes.")
        novas.update({nome: resumir_senha(senha) for nome, senha in pedidas.items() if senha is not None})
        self.config["senhas"] = novas

    # -------------------------------------------- chaves para outros sistemas
    def criar_chave(self, nome):
        nome = uma_linha(nome)
        if not nome:
            raise Recusado(400, "Dê um nome para a chave, como o do sistema que vai usá-la.")
        chave = f"rag_{secrets.token_urlsafe(32)}"
        with self.trava:
            self.config["chaves"].append({"id": secrets.token_hex(4), "nome": nome, "resumo": resumir_chave(chave),
                                          "criada": time.strftime("%d/%m/%Y")})
            self.salvar_config()
        return chave

    def apagar_chave(self, identificador):
        with self.trava:
            self.config["chaves"] = [c for c in self.config["chaves"] if c["id"] != identificador]
            self.salvar_config()

    # --------------------------------------------------------- perguntas
    def perguntar(self, pergunta, tags=None, com_ia=True, anteriores=()):
        pergunta = str(pergunta or "").strip()
        if not pergunta or len(pergunta) > 2000:
            raise Recusado(400, "Escreva uma pergunta de até 2.000 caracteres.")
        if tags is not None and not (isinstance(tags, list) and all(isinstance(t, str) for t in tags)):
            raise Recusado(400, "'tags' precisa ser uma lista de textos.")
        acervo, aviso, ia = recorte.carregar(self.pasta), "", self.config["ia"]
        modelo = None
        if com_ia and ia.get("modelo"):
            def modelo(prompt):  # a conversa anterior só acompanha a resposta, não a escolha da etiqueta
                return modelos.completar(ia, prompt, anteriores if "<material>" in prompt else ())
        try:
            r = recorte.responder(acervo, pergunta, modelo, tags)
        except modelos.ErroDoModelo as erro:
            aviso = f"A IA não respondeu: {erro} Mostrando o procedimento."
            r = recorte.responder(acervo, pergunta, None, tags)
            if r["situacao"] == "recusada":  # sem a IA não dá para saber se é lacuna de verdade
                raise Recusado(502, f"A IA não respondeu, e nenhuma palavra da pergunta bate com um tema. {erro}") from None
        boa = r["situacao"] in ("respondida", "procedimento")
        completo = tokens(recorte.montar_prompt(pergunta, recorte.ativos(acervo)))
        self.historico.registrar(boa, tokens(r["prompt"]), completo)
        if not boa:
            self.historico.lacuna(pergunta, "sem tema" if r["situacao"] == "recusada" else "tema incompleto")
        temas = [{k: t[k] for k in ("titulo", "tags", "conteudo", "arquivo")} for t in r["temas"]]
        return {**r, "temas": temas, "aviso": aviso, "enviados": tokens(r["prompt"]), "completo": completo}

    def lacunas(self):
        """O que já ganhou um tema sai da lista sozinho."""
        acervo, pendentes = recorte.carregar(self.pasta), []
        for lacuna in self.historico.lacunas():
            if lacuna["motivo"] == "sem tema" and recorte.encontrar(acervo, lacuna["pergunta"]):
                self.historico.resolver(lacuna["chave"])
            else:
                pendentes.append(lacuna)
        return {"lacunas": pendentes, "resumo": self.historico.resumo()}

    # ------------------------------------------------------------ temas
    def temas(self):
        temas, problemas = recorte.ler_pasta(self.pasta)
        for t in temas:
            t.pop("extras")
        return {"temas": temas, "problemas": problemas}

    @staticmethod
    def montar_tema(d):
        tema = {
            "titulo": uma_linha(d.get("titulo"), 150),
            "tags": list(dict.fromkeys(n for t in recorte.lista(str(d.get("etiquetas") or "")) if (n := recorte.normalizar(t.lstrip("#"))))),
            "palavras": [uma_linha(p) for p in recorte.lista(str(d.get("palavras") or "").replace("\n", ","))],
            "status": str(d.get("status") or "ATIVO").strip().upper(),
            "conteudo": str(d.get("conteudo") or "").replace("\r\n", "\n").strip(),
            "extras": [],
        }
        erros = recorte.validar(tema)
        if erros:
            raise Recusado(400, f"{tema['titulo'] or 'Tema'}: {'; '.join(erros)}.")
        return tema

    def _atual(self, d):
        """O tema que está no disco agora, se ninguém mexeu nele desde que a pessoa abriu."""
        tema = next((t for t in recorte.carregar(self.pasta) if t["arquivo"] == d.get("arquivo")), None)
        if not tema or tema["versao"] != d.get("versao"):
            raise Recusado(409, "Este tema foi alterado em outro lugar agora há pouco. Copie o seu texto, cancele e abra o tema de novo.")
        return tema

    def _guardar_copia(self, arquivo):
        copias = self.dados / "copias"
        copias.mkdir(exist_ok=True)
        shutil.copyfile(arquivo, copias / f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)} {arquivo.name}")
        for velha in sorted(copias.iterdir())[:-COPIAS]:
            velha.unlink(missing_ok=True)

    def _nome_livre(self, pasta, titulo, atual=None):
        base, usados = recorte.nome_de_arquivo(titulo), {p.name.lower() for p in pasta.iterdir() if p != atual}
        nome, n = base, 2
        while f"{nome}.md".lower() in usados:
            nome, n = f"{base} {n}", n + 1
        return nome

    def salvar_tema(self, d):
        novo = self.montar_tema(d)
        with self.trava:
            antigo = None
            if d.get("arquivo"):
                atual = self._atual(d)
                antigo, novo["extras"] = self.pasta / atual["arquivo"], atual["extras"]
                self._guardar_copia(antigo)
            pasta = antigo.parent if antigo else self.pasta
            nome = antigo.stem if antigo and atual["titulo"] == novo["titulo"] else self._nome_livre(pasta, novo["titulo"], antigo)
            destino = pasta / f"{nome}.md"
            gravar(destino, recorte.escrever_nota(novo, nome))
            if antigo and antigo != destino and not (destino.exists() and antigo.exists() and antigo.samefile(destino)):
                antigo.unlink(missing_ok=True)
        return self.temas()

    def apagar_tema(self, d):
        with self.trava:
            arquivo = self.pasta / self._atual(d)["arquivo"]
            self._guardar_copia(arquivo)
            arquivo.unlink()
        return self.temas()

    def importar(self, conteudo):
        """Planilha CSV com título, etiquetas e texto; palavras e status são opcionais."""
        try:
            texto = conteudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = conteudo.decode("cp1252", "replace")  # como o Excel costuma salvar no Brasil
        leitor = csv.DictReader(io.StringIO(texto), delimiter=max(";,\t", key=texto.split("\n", 1)[0].count))
        nomes = {"TITULO": "titulo", "ETIQUETAS": "etiquetas", "TEXTO": "conteudo", "PALAVRAS": "palavras", "STATUS": "status"}
        novos = []
        try:
            colunas = {c: nomes[recorte.normalizar(c)] for c in leitor.fieldnames or [] if c and recorte.normalizar(c) in nomes}
            if not {"titulo", "etiquetas", "conteudo"} <= set(colunas.values()):
                raise Recusado(400, "A planilha precisa das colunas Título, Etiquetas e Texto. Baixe o modelo.")
            for linha in leitor:
                d = {destino: linha.get(origem) or "" for origem, destino in colunas.items()}
                if any(d.values()):
                    try:
                        self.montar_tema(d)
                    except Recusado as erro:
                        raise Recusado(400, f"Linha {leitor.line_num} da planilha. {erro} Nada foi importado.") from None
                    novos.append(d)
        except csv.Error:
            raise Recusado(400, "Não consegui ler o arquivo. Salve a planilha como CSV e tente de novo.") from None
        if not novos:
            raise Recusado(400, "A planilha está vazia.")
        for d in novos:
            self.salvar_tema(d)
        return {"importados": len(novos)}

    # ----------------------------------------------------- configurações
    def ver_config(self):
        ia = self.config["ia"]
        return {
            "empresa": self.config["empresa"], "tem_equipe": "equipe" in self.config["senhas"], "pasta": str(self.pasta.resolve()),
            "chaves": [{k: c[k] for k in ("id", "nome", "criada")} for c in self.config["chaves"]],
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

    def salvar_ia(self, d):
        nova = {}
        if d.get("provedor"):
            nova = self.ler_ia(d)
            if not nova["modelo"]:
                raise Recusado(400, "Escolha o modelo.")
            modelos.completar(nova, "Responda apenas: ok")  # só salva se funcionar
        with self.trava:
            self.config["ia"] = nova
            self.salvar_config()


class Central:
    """Todas as empresas desta instalação, e quem está dentro de qual."""

    def __init__(self, raiz=recorte.RAIZ):
        self.raiz = Path(raiz)
        self.trava = threading.RLock()
        self.arquivo = self.raiz / "dados" / "instalacao.json"
        self.geral = {"rede": False}
        if self.arquivo.exists():
            self.geral.update(json.loads(self.arquivo.read_text(encoding="utf-8")))
        self.empresas = {}
        for config in sorted((self.raiz / "dados").glob("*/config.json")):
            self._abrir(config.parent.name)
        self.sessoes, self.falhas = {}, {}

    def _abrir(self, slug):
        self.empresas[slug] = Empresa(slug, self.raiz / "empresas" / slug, self.raiz / "dados" / slug)
        return self.empresas[slug]

    def salvar_geral(self):
        gravar(self.arquivo, json.dumps(self.geral, indent=2), privado=True)

    def criar(self, nome, senha):
        nome = uma_linha(nome)
        base = re.sub(r"[^a-z0-9]+", "-", recorte.sem_acento(nome).lower()).strip("-")[:40].strip("-")
        if not base:
            raise Recusado(400, "Escreva o nome da empresa.")
        with self.trava:
            if self.achar(nome):
                raise Recusado(409, "Já existe uma empresa com este nome.")
            if re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", base):  # nomes que o Windows não aceita
                base += "-empresa"
            slug, n = base, 2
            while slug in self.empresas or (self.raiz / "dados" / slug).exists():
                slug, n = f"{base}-{n}", n + 1
            guardada = resumir_senha(senha) if len(senha) >= SENHA_MINIMA else None
            if not guardada:
                raise Recusado(400, f"A senha do gestor precisa ter pelo menos {SENHA_MINIMA} caracteres.")
            nova = (self.raiz / "empresas" / slug).exists()
            empresa = self._abrir(slug)
            empresa.config.update(empresa=nome, senhas={"gestor": guardada})
            empresa.salvar_config()
            if not nova:  # começa com temas de exemplo, para a pessoa ver o formato
                for exemplo in (recorte.RAIZ / "exemplo").glob("*.md"):
                    shutil.copyfile(exemplo, empresa.pasta / exemplo.name)
        return empresa

    def achar(self, nome):
        alvo = recorte.radicais(uma_linha(nome))
        return next((e for e in self.empresas.values() if alvo and recorte.radicais(e.config["empresa"]) == alvo), None)

    # ---------------------------------------------------------- acesso
    def _contar(self, origem, conta):
        """Limita tentativas por computador e também por empresa."""
        agora = time.time()
        with self.trava:
            for alvo, limite in ((origem, 5), (("empresa", conta), 20)):
                recentes = [t for t in self.falhas.get(alvo, []) if agora - t < 60]
                if len(recentes) >= limite:
                    raise Recusado(429, "Muitas tentativas. Espere um minuto e tente de novo.")
                self.falhas[alvo] = recentes + [agora]  # conta antes de conferir: tentativas paralelas não escapam

    def entrar(self, nome, senha, origem):
        empresa = next(iter(self.empresas.values())) if len(self.empresas) == 1 else self.achar(nome)
        self._contar(origem, empresa.slug if empresa else "")
        if not empresa:
            confere_senha(senha, SENHA_FALSA)  # mesmo tempo de resposta: não revela quais empresas existem
            raise Recusado(401, "Empresa ou senha incorreta.")
        for papel, guardada in empresa.config["senhas"].items():
            if confere_senha(senha, guardada):
                with self.trava:
                    self.falhas.pop(origem, None)
                return self.abrir_sessao(empresa, papel)
        raise Recusado(401, "Senha incorreta." if len(self.empresas) == 1 else "Empresa ou senha incorreta.")

    def abrir_sessao(self, empresa, papel):
        agora, chave = time.time(), secrets.token_urlsafe(32)
        with self.trava:
            self.sessoes = {k: s for k, s in self.sessoes.items() if s[2] > agora}
            self.sessoes[chave] = (empresa, papel, agora + SESSAO)
        return chave

    def encerrar(self, empresa, papel):
        with self.trava:
            self.sessoes = {k: s for k, s in self.sessoes.items() if s[:2] != (empresa, papel)}

    def sessao(self, chave):
        empresa, papel, validade = self.sessoes.get(chave, (None, None, 0))
        return (empresa, papel) if validade > time.time() else (None, None)

    def por_chave(self, chave):
        resumo = resumir_chave(chave)
        for empresa in list(self.empresas.values()):
            if any(hmac.compare_digest(c["resumo"], resumo) for c in empresa.config["chaves"]):
                return empresa
        return None
