"""Quem é quem e o que cada um enxerga.

Um setor é dono de algumas etiquetas. O tema com uma etiqueta de setor só aparece para quem é daquele setor;
com etiquetas de dois setores, aparece para os dois. Tema sem etiqueta de setor é de todos. O gestor vê tudo.

escopo: None quer dizer "tudo"; qualquer outra coisa são os setores da pessoa. Lista vazia: só o que é de todos.
"""
import re
import secrets
import time

import recorte

TUDO = None
USUARIO = re.compile(r"[a-z0-9][a-z0-9._@+-]{1,59}")


def limpar_usuario(texto):
    return recorte.sem_acento(str(texto or "")).strip().lower()


def donos(config):
    """{etiqueta: setores que são donos dela}."""
    achados = {}
    for setor in config.get("setores", []):
        for tag in setor["etiquetas"]:
            achados.setdefault(tag, set()).add(setor["id"])
    return achados


def enxerga(config, escopo, tags):
    if escopo is TUDO:
        return True
    dono = donos(config)
    presos = [dono[tag] for tag in tags if tag in dono]
    return not presos or any(setores & set(escopo) for setores in presos)


def filtrar(config, escopo, temas):
    return temas if escopo is TUDO else [t for t in temas if enxerga(config, escopo, t["tags"])]


def achar(config, usuario):
    alvo = limpar_usuario(usuario)
    return next((p for p in config.get("pessoas", []) if alvo and p["usuario"] == alvo), None)


def por_id(config, identificador):
    return next((p for p in config.get("pessoas", []) if p["id"] == identificador), None)


def escopo_de(pessoa):
    return TUDO if pessoa["papel"] == "gestor" else tuple(pessoa["setores"])


def montar_setor(config, d):
    """(setor, erro)."""
    nome = " ".join(str(d.get("nome") or "").split())[:60]
    tags = list(dict.fromkeys(n for t in recorte.lista(str(d.get("etiquetas") or "")) if (n := recorte.normalizar(t.lstrip("#")))))
    outros = [s for s in config.get("setores", []) if s["id"] != d.get("id")]
    if d.get("id") and len(outros) == len(config.get("setores", [])):
        return None, "Este setor não existe mais."
    if not nome:
        return None, "Escreva o nome do setor."
    if any(recorte.sem_acento(s["nome"]).lower() == recorte.sem_acento(nome).lower() for s in outros):
        return None, "Já existe um setor com este nome."
    if not tags:
        return None, "Escolha pelo menos uma etiqueta para o setor."
    return {"id": d.get("id") or secrets.token_hex(4), "nome": nome, "etiquetas": tags}, ""


def ver(config):
    """Para a tela do gestor: tudo, menos as senhas."""
    return {"pessoas": [{k: p[k] for k in ("id", "nome", "usuario", "papel", "setores", "ativo")} for p in config.get("pessoas", [])],
            "setores": config.get("setores", [])}


def montar_pessoa(config, d, resumir):
    """(pessoa, erro). resumir transforma a senha no que fica guardado."""
    atual = por_id(config, d.get("id")) or {}
    nome, usuario, senha = " ".join(str(d.get("nome") or "").split())[:80], limpar_usuario(d.get("usuario")), str(d.get("senha") or "")
    outra = achar(config, usuario)
    if d.get("id") and not atual:
        return None, "Esta pessoa não existe mais."
    if not nome:
        return None, "Escreva o nome da pessoa."
    if not USUARIO.fullmatch(usuario):
        return None, "O usuário pode ser o e-mail ou um nome curto, sem espaços. Exemplo: ana.silva"
    if outra and outra["id"] != atual.get("id"):
        return None, "Já existe uma pessoa com este usuário."
    if not atual and not senha or senha and len(senha) < 8:
        return None, "A senha precisa ter pelo menos 8 caracteres."
    existentes = {s["id"] for s in config.get("setores", [])}
    return {"id": atual.get("id") or secrets.token_hex(6), "nome": nome, "usuario": usuario, "papel": "gestor" if d.get("papel") == "gestor" else "equipe",
            "setores": [s for s in d.get("setores") or [] if s in existentes], "ativo": bool(d.get("ativo", True)),
            "senha": resumir(senha) if senha else atual["senha"],
            # muda a cada troca de senha: os acessos dados antes deixam de valer
            "marca": secrets.token_hex(6) if senha else atual["marca"], "criada": atual.get("criada") or time.time()}, ""
