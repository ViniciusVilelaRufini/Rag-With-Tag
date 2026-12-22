# 4. Instalar no ChatGPT e no Claude

*Telas e planos conferidos na documentação oficial em dezembro de 2026. Esses produtos mudam rápido.*

> **Quer só experimentar, sem instalar?** Cole o link do repositório na conversa: [como fazer](../README.md#usar-só-com-o-link-sem-instalar). Nesse modo a IA usa os temas prontos ou cria os seus na conversa.

Para usar os temas que você cadastrou no painel, há dois caminhos:

| | A. Projeto | B. Conector MCP |
|---|---|---|
| Dificuldade | Copiar e colar | Um clique no painel |
| Quem faz o recorte | O próprio modelo, seguindo instruções | O seu servidor |
| O modelo vê o acervo inteiro? | **Pode ver** | Não, só o trecho devolvido |
| Serve para separar clientes? | **Não** | Sim, cada empresa tem o seu conector |

> **O caminho A é orientação, não segurança.** Os arquivos ficam todos disponíveis para o modelo, e ele pode errar ou ser convencido a ignorar a regra. Use um projeto por empresa e não coloque ali nada que as pessoas com acesso ao projeto não possam ler.

E os **GPTs personalizados**? A OpenAI os está encerrando: a data padrão foi 11/12/2026. Por isso este guia não os usa.

## A. Projeto, sem programar

No [painel](usar-o-painel.md), cadastre os temas e abra **Onde usar → ChatGPT**. Ali você baixa o arquivo `acervo.md` e copia as instruções. O mesmo arquivo serve para o Claude.

**ChatGPT**
1. Na barra lateral, crie um projeto em **Projetos → +**.
2. Abra **••• → Configurações do projeto** e cole o texto de [`prompts/projeto.md`](../prompts/projeto.md) nas instruções.
3. Envie o `acervo.md` ao projeto.

**Claude**
1. Em [claude.ai/projects](https://claude.ai/projects), clique em **+ Novo projeto**.
2. Em **Definir instruções do projeto**, cole o mesmo [`prompts/projeto.md`](../prompts/projeto.md).
3. No **+** do conhecimento do projeto, envie o `acervo.md`.

**Teste:** faça uma pergunta coberta pelo acervo e outra fora dele, como o resultado de um jogo. A segunda deve ser recusada.

## B. Conector

Com ele, o modelo recebe só o trecho do assunto, e não o acervo. Precisa de [Python 3.10 ou mais novo](https://www.python.org/downloads/).

1. Cadastre os temas no [painel](usar-o-painel.md).
2. Abra **Onde usar → Claude no computador** e clique em **Ligar ao Claude**.
3. Feche o Claude Desktop por completo e abra de novo. No Windows, fechar a janela não basta: use o ícone perto do relógio.
4. Volte ao painel. O aviso muda sozinho para **Conectado** e passa a mostrar a última consulta.

Isso cria um conector chamado `rag-<empresa>`. Ele guarda uma cópia da configuração anterior e não mexe nos outros conectores. Para o **Claude Code**, o painel mostra o comando pronto para copiar.

Ligou duas empresas no mesmo Claude? Ele enxerga as duas. Para manter separado, ligue só uma por computador.

| Quero | Como |
|---|---|
| Mudar um procedimento | Altere no painel. Vale na próxima pergunta. |
| Ver o que o Claude não soube responder | Em **Aprendizado**, no painel |
| Ligar pelo terminal | `python instalar.py --empresa nome-da-pasta` |
| Desligar | **Desligar do Claude**, no painel, ou `python instalar.py --empresa nome-da-pasta --remover` |

**ChatGPT e Claude na web**: eles não alcançam o seu computador. O conector (`programa/servidor_mcp.py`, com `--http`) precisa estar em um endereço HTTPS público.

- ChatGPT: em [chatgpt.com/plugins](https://chatgpt.com/plugins), **+ → Add custom MCP server**, informe o endereço terminado em `/mcp`, crie e instale o plugin. A disponibilidade depende do plano e das permissões da conta.
- Claude: em **Conectores**, adicione um conector personalizado do tipo **Web** com o mesmo endereço.

> **O modo `--http` do exemplo não tem autenticação.** Qualquer pessoa com o endereço lê o acervo. Não publique dados reais com ele: antes, adicione OAuth e busque no banco com a função `rag_buscar`, chamada com o usuário autenticado.

O instalador e o conector são testados automaticamente no Windows, no Mac e no Linux, com um cliente MCP. O uso pela interface do ChatGPT e do Claude não é testado.

## Outros modelos

Gemini, Llama e qualquer modelo acessado por API: use [`programa/recorte.py`](../programa/recorte.py). A função `responder` aceita qualquer função que receba e devolva texto.

[← Instalar no seu sistema](03-instalar-no-seu-sistema.md) · [Limitações →](05-limitacoes.md)
