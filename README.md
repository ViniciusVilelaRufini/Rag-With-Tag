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

## Comece em 5 minutos

**1. Baixe.** No GitHub, **Code → Download ZIP**, e extraia. Ou:

```bash
git clone https://github.com/ViniciusVilelaRufini/Rag-With-Tag
```

**2. Coloque os seus procedimentos.** Edite [`acervo/minha-empresa.md`](acervo/minha-empresa.md) em qualquer editor de texto. Cada tema é assim:

```markdown
## Prazo de reembolso
Etiquetas: FINANCEIRO
Status: ATIVO

O reembolso é pago em até 30 dias.
```

**3. Escolha onde usar.**

| Quero usar em | O que fazer |
|---|---|
| **ChatGPT ou Claude, sem programar** | Criar um projeto e colar dois textos: [passo a passo](docs/04-chatgpt-e-claude.md#a-projeto-sem-programar) |
| **Claude Desktop ou Claude Code** | `python instalar.py` ([detalhes](docs/04-chatgpt-e-claude.md#b-conector)) |
| **Meu sistema, com vários clientes** | Um arquivo SQL e um arquivo JS: [passo a passo](docs/03-instalar-no-seu-sistema.md) |

Quer só ver funcionando? `python demo.py` roda sem instalar nada. No Mac e no Linux, use `python3`.

Para entender melhor: [conceito](docs/01-conceito.md), [funcionamento](docs/02-como-funciona.md) e [limitações](docs/05-limitacoes.md).

## O que há aqui

| Item | Conteúdo |
|---|---|
| `acervo/` | Os procedimentos da empresa. **É o que você edita.** |
| `instalar.py` | Instala o conector no Claude Desktop |
| `prompts/` | Instruções prontas para colar |
| `sql/` | Instalação completa no Supabase ou PostgreSQL, com testes |
| `integracoes/` | Código pronto para chamar do seu backend |
| `conector/` | O conector MCP e o mecanismo em Python |

> Vai publicar uma cópia deste repositório? Não envie o seu acervo real junto.

## Quanto economiza

O trabalho que deu origem ao mecanismo **estima** uma redução de 87,5% por requisição: cerca de 12.000 tokens enviando o acervo completo da empresa, contra cerca de 1.500 com o recorte por etiquetas. É uma estimativa e depende do tamanho do acervo. A comparação é com o envio do acervo completo; um RAG que já recupera poucos trechos economiza menos.

## Origem

Mecanismo proposto no Trabalho de Conclusão de Curso *O Paradigma do Kanban Semântico: otimização de performance operacional através do Mecanismo Kanban IA com contextualização autônoma via LLMs e controle de acesso por TAGS (RLS)*, de Vinicius Vilela Rufini, orientado pelo Prof. Dr. João Marcelo Rondina. Ciência da Computação, Universidade Paulista (UNIP), 2026.

O código deste repositório é uma implementação de referência, escrita para ser reaproveitada. Não é o código do sistema descrito no trabalho.

## Licença

[MIT](LICENSE)
