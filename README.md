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

Você precisa de um computador com [Python 3.10 ou mais novo](https://www.python.org/downloads/). No Windows, marque **Add python.exe to PATH** ao instalar. Não precisa saber programar.

1. **Baixe:** em **Code → Download ZIP**, e extraia a pasta.
2. **Abra:** dois cliques em **`Abrir painel.bat`** (Windows) ou **`abrir-painel.command`** (Mac: na primeira vez, botão direito → Abrir).
3. **Crie a senha do gestor**, cadastre os temas e pergunte.

![Tela do painel respondendo a uma pergunta](docs/imagens/painel.png)

Funciona **sem IA e sem custo**: o painel encontra e mostra o procedimento certo. Quer a resposta redigida? Use o botão **Copiar para usar no ChatGPT**, ou ligue a OpenAI, o Claude, o Gemini ou o Ollama em **Configurações**.

O guia do dia a dia está em [docs/usar-o-painel.md](docs/usar-o-painel.md).

## Outras formas de usar

| Quero usar em | Vá para |
|---|---|
| Projeto do ChatGPT ou do Claude | [docs/04-chatgpt-e-claude.md](docs/04-chatgpt-e-claude.md#a-projeto-sem-programar) |
| Claude Desktop ou Claude Code | [docs/04-chatgpt-e-claude.md](docs/04-chatgpt-e-claude.md#b-conector) |
| Meu sistema, com vários clientes | [docs/03-instalar-no-seu-sistema.md](docs/03-instalar-no-seu-sistema.md) |

Para entender melhor: [conceito](docs/01-conceito.md), [funcionamento](docs/02-como-funciona.md) e [limitações](docs/05-limitacoes.md).

## O que há aqui

| Item | Conteúdo |
|---|---|
| `Abrir painel.bat`, `abrir-painel.command` | Abrem o painel |
| `acervo/`, `dados/` | Os temas e as configurações da empresa. Ficam só no seu computador; o Git os ignora. |
| `instalar.py` | Liga o acervo ao Claude Desktop |
| `sql/`, `integracoes/` | Para quem tem sistema próprio |
| `programa/` | O código |

## Quanto economiza

O trabalho que deu origem ao mecanismo **estima** uma redução de 87,5% por requisição: cerca de 12.000 tokens enviando o acervo completo da empresa, contra cerca de 1.500 com o recorte por etiquetas. É uma estimativa e depende do tamanho do acervo. A comparação é com o envio do acervo completo; um RAG que já recupera poucos trechos economiza menos.

## Origem

Mecanismo proposto no Trabalho de Conclusão de Curso *O Paradigma do Kanban Semântico: otimização de performance operacional através do Mecanismo Kanban IA com contextualização autônoma via LLMs e controle de acesso por TAGS (RLS)*, de Vinicius Vilela Rufini, orientado pelo Prof. Dr. João Marcelo Rondina. Ciência da Computação, Universidade Paulista (UNIP), 2026.

O código deste repositório é uma implementação de referência, escrita para ser reaproveitada. Não é o código do sistema descrito no trabalho.

## Licença

[MIT](LICENSE)
