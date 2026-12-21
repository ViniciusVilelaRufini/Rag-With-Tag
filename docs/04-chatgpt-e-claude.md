# 4. Instalar no ChatGPT e no Claude

*Telas e planos conferidos na documentação oficial em dezembro de 2026. Esses produtos mudam rápido.*

Há dois caminhos:

| | A. Projeto | B. Conector MCP |
|---|---|---|
| Dificuldade | Copiar e colar | Exige rodar um programa |
| Quem faz o recorte | O próprio modelo, seguindo instruções | O seu servidor |
| O modelo vê o acervo inteiro? | **Pode ver** | Não, só o trecho devolvido |
| Serve para separar clientes? | **Não** | Sim, com autenticação |

> **O caminho A é orientação, não segurança.** Os arquivos ficam todos disponíveis para o modelo, e ele pode errar ou ser convencido a ignorar a regra. Use um projeto por empresa e não coloque ali nada que as pessoas com acesso ao projeto não possam ler.

E os **GPTs personalizados**? A OpenAI os está encerrando: a data padrão foi 11/12/2026. Por isso este guia não os usa.

## A. Projeto

Prepare o acervo no formato de [`prompts/acervo-modelo.md`](../prompts/acervo-modelo.md).

**ChatGPT**
1. Na barra lateral, crie um projeto em **Projetos → +**.
2. Abra **••• → Configurações do projeto** e cole o texto de [`prompts/projeto.md`](../prompts/projeto.md) nas instruções.
3. Envie o arquivo do acervo ao projeto.

**Claude**
1. Em [claude.ai/projects](https://claude.ai/projects), clique em **+ Novo projeto**.
2. Em **Definir instruções do projeto**, cole o mesmo [`prompts/projeto.md`](../prompts/projeto.md).
3. No **+** do conhecimento do projeto, envie o arquivo do acervo.

**Teste:** faça uma pergunta coberta pelo acervo e outra fora dele, como o resultado de um jogo. A segunda deve ser recusada.

## B. Conector MCP

MCP é o padrão aberto que liga assistentes a ferramentas externas. O [`exemplo/servidor_mcp.py`](../exemplo/servidor_mcp.py) oferece duas: `listar_temas` e `buscar_conhecimento`. A empresa é definida no servidor, e o modelo não consegue trocá-la.

Precisa de Python 3.10 ou mais novo:

```bash
cd exemplo
pip install -r requirements.txt
```

**Claude Code**

```bash
claude mcp add rag-with-tag --env EMPRESA=clinica-alfa -- python3 /caminho/completo/rag-with-tag/exemplo/servidor_mcp.py
```

**Claude Desktop**: em **Configurações → Desenvolvedor → Editar configuração**, adicione o trecho abaixo e reinicie o aplicativo. No Windows, use `python` e barras duplas no caminho (`C:\\pasta\\...`).

```json
{
  "mcpServers": {
    "rag-with-tag": {
      "command": "python3",
      "args": ["/caminho/completo/rag-with-tag/exemplo/servidor_mcp.py"],
      "env": { "EMPRESA": "clinica-alfa" }
    }
  }
}
```

**ChatGPT e Claude na web**: eles não alcançam o seu computador. O servidor precisa estar em um endereço HTTPS público.

- ChatGPT: em [chatgpt.com/plugins](https://chatgpt.com/plugins), **+ → Add custom MCP server**, informe o endereço terminado em `/mcp`, crie e instale o plugin. A disponibilidade depende do plano e das permissões da conta.
- Claude: em **Conectores**, adicione um conector personalizado do tipo **Web** com o mesmo endereço.

> **O modo `--http` do exemplo não tem autenticação.** Qualquer pessoa com o endereço lê o acervo. Não publique dados reais com ele: antes, adicione OAuth e troque o `acervo.json` pela função `recuperar_conhecimento` do banco, chamada com o usuário autenticado.

O servidor foi testado com um cliente MCP, nos modos local e HTTP. A conexão pela interface do ChatGPT e do Claude não foi testada neste repositório.

## Outros modelos

Gemini, Llama e qualquer modelo acessado por API: use [`exemplo/recorte.py`](../exemplo/recorte.py). A função `responder` recebe qualquer função que transforme texto em texto.

[← Instalar no seu sistema](03-instalar-no-seu-sistema.md) · [Limitações →](05-limitacoes.md)
