# RAG with TAG

**RAG busca. A TAG decide o que pode ser buscado.**

Um mecanismo para dar a um LLM (ChatGPT, Claude, Gemini ou outro) só o trecho de conhecimento que interessa à pergunta e que pertence à empresa de quem perguntou. O recorte acontece no banco de dados, antes de o modelo ser chamado.

## Para que serve

- **Gastar menos tokens.** O modelo recebe os trechos do assunto, não o acervo inteiro.
- **Não misturar clientes.** Uma empresa não recebe conteúdo de outra, porque o banco não entrega a linha.
- **Recusar o que está fora do escopo.** Se nenhum tema ativo cobre a pergunta, o modelo nem é chamado.

## Como funciona

```
  pergunta + etiquetas         banco de dados                    LLM
 ┌────────────────────┐   ┌──────────────────────────┐   ┌───────────────────┐
 │ "Quais documentos  │   │ 1. é da minha empresa?   │   │ responde só com o │
 │  levar?"           │──▶│ 2. tem etiqueta em comum?│──▶│ trecho recebido   │
 │ [CONVENIO]         │   │ 3. está ativo?           │   │                   │
 └────────────────────┘   └──────────────────────────┘   └───────────────────┘
                                       │ nada encontrado
                                       └──▶ "Este assunto não está autorizado."
```

## Veja rodando

Precisa só de Python 3.9 ou mais novo. Sem banco, sem chave de API, sem instalar nada.

```bash
git clone https://github.com/ViniciusVilelaRufini/rag-with-tag
cd rag-with-tag/exemplo
python3 demo.py
```

## Instale onde você precisa

| Quero usar em | Vá para |
|---|---|
| ChatGPT ou Claude | [docs/04-chatgpt-e-claude.md](docs/04-chatgpt-e-claude.md) |
| Meu próprio sistema | [docs/03-instalar-no-seu-sistema.md](docs/03-instalar-no-seu-sistema.md) |

Para entender antes de instalar: [conceito](docs/01-conceito.md), [funcionamento](docs/02-como-funciona.md) e [limitações](docs/05-limitacoes.md).

## O que há aqui

| Pasta | Conteúdo |
|---|---|
| `sql/` | Tabelas, políticas de acesso, função de recorte e testes de isolamento (PostgreSQL e Supabase) |
| `exemplo/` | Demonstração em Python e um conector MCP para Claude e ChatGPT |
| `prompts/` | Instruções prontas para colar |
| `docs/` | Explicação e instalação |

## Quanto economiza

O trabalho que deu origem ao mecanismo **estima** uma redução de 87,5% por requisição: cerca de 12.000 tokens enviando o acervo completo da empresa, contra cerca de 1.500 com o recorte por etiquetas. É uma estimativa e depende do tamanho do acervo. A comparação é com o envio do acervo completo; um RAG que já recupera poucos trechos economiza menos.

## Origem

Mecanismo proposto no Trabalho de Conclusão de Curso *O Paradigma do Kanban Semântico: otimização de performance operacional através do Mecanismo Kanban IA com contextualização autônoma via LLMs e controle de acesso por TAGS (RLS)*, de Vinicius Vilela Rufini, orientado pelo Prof. Dr. João Marcelo Rondina. Ciência da Computação, Universidade Paulista (UNIP), 2026.

O código deste repositório é uma implementação de referência, escrita para ser reaproveitada. Não é o código do sistema descrito no trabalho.

## Licença

[MIT](LICENSE)
