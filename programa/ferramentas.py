"""As três ferramentas que o Claude e o ChatGPT recebem, iguais no conector deste computador e no da internet.

contexto() devolve (temas que esta pessoa pode ver, histórico da empresa) a cada consulta: mudou um tema
ou o acesso de alguém no painel, vale na hora.
"""
from mcp.types import ToolAnnotations

import contratos
import recorte

INSTRUCOES = (
    "Para perguntas sobre os procedimentos da empresa, chame listar_etiquetas, escolha as que "
    "correspondem à pergunta e chame buscar_conhecimento com elas e a pergunta. Responda só com o material devolvido. "
    "Se nenhuma etiqueta corresponder, ou se o material não responder à pergunta, chame "
    f"registrar_sem_resposta e responda: {recorte.RECUSA}"
)
SO_LE = ToolAnnotations(read_only_hint=True, open_world_hint=False)
ANOTA = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)


def registrar(servidor, contexto):
    @servidor.tool(annotations=SO_LE)
    def listar_etiquetas() -> str:
        """Lista as etiquetas da empresa e os temas de cada uma."""
        acervo = recorte.ativos(contexto()[0])
        return "\n".join(f"{tag}: {'; '.join(t['titulo'] for t in acervo if tag in t['tags'])}" for tag in recorte.etiquetas(acervo)) or "Nenhum tema disponível."

    @servidor.tool(annotations=SO_LE)
    def buscar_conhecimento(tags: list[str], pergunta: str = "") -> str:
        """Devolve os procedimentos da empresa que têm ao menos uma das etiquetas informadas, no máximo 5.
        Informe também a pergunta, ou o título do tema: se a etiqueta tem muitos temas, vêm os mais próximos dela."""
        acervo = contratos.so_deste(contexto()[0], pergunta)
        temas = recorte.buscar(acervo, tags, pergunta)
        if not temas:
            return recorte.RECUSA
        vizinhos = recorte.relacionados(acervo, temas)
        return recorte.material(temas) + ("\n\nSe isto não bastar, há temas relacionados: " + "; ".join(
            f"{t['titulo']} [{', '.join(t['tags'])}]" for t, _ in vizinhos) + ". Busque pela etiqueta." if vizinhos else "")

    @servidor.tool(annotations=ANOTA)
    def registrar_sem_resposta(pergunta: str) -> str:
        """Anota uma pergunta que os procedimentos não cobrem, para o gestor cadastrar o tema.
        Não inclua nomes, documentos nem outros dados pessoais."""
        contexto()[1].lacuna(pergunta[:2000], "sem tema")
        return "Anotado."
