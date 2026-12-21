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
3. **Cadastre a empresa**, dizendo o ramo dela, e a senha do gestor. O caderno já vem com temas prontos de [LGPD e da Receita Federal](docs/usar-o-painel.md#temas-prontos), que podem ser desligados. Escreva os da empresa ou importe uma planilha.
4. Em **Onde usar**, veja como ligar ao Claude, ao ChatGPT ou ao seu CRM.

![Tela do painel respondendo a uma pergunta](docs/imagens/painel.png)

Funciona **sem IA e sem custo**: o painel encontra e mostra o procedimento certo. Quer a resposta redigida? Use o botão **Copiar para usar no ChatGPT**, ou ligue a OpenAI, o Claude, o Gemini ou o Ollama em **Configurações**.

O guia do dia a dia está em [docs/usar-o-painel.md](docs/usar-o-painel.md).

## Onde usar

| Você usa | Como fica |
|---|---|
| **Claude no computador** | Um clique em **Ligar ao Claude**. Ele consulta os temas sozinho e recebe só o trecho da pergunta. O painel mostra se está conectado. |
| **ChatGPT** | Você sobe os temas em um [Projeto](docs/04-chatgpt-e-claude.md#a-projeto-sem-programar), ou copia o trecho certo pelo painel. |
| **API** (OpenAI, Claude, Gemini ou Ollama) | A equipe pergunta no próprio painel, pelo navegador. |
| **CRM ou outro sistema, pela nossa API** | Ele consulta o painel com uma chave. Se já usa a OpenAI, troca só o endereço: [guia](docs/integrar-crm.md#a-o-sistema-pergunta-ao-painel). |
| **CRM ou outro sistema, pela API dele** | O painel lê os procedimentos onde já estão e os mantém atualizados: [guia](docs/integrar-crm.md#b-o-painel-busca-no-sistema). |
| **Sistema próprio, com banco** | O recorte entra no Supabase ou PostgreSQL: [guia](docs/03-instalar-no-seu-sistema.md). |

## Caderno de temas

O caderno é onde a empresa escreve os procedimentos: lista por etiqueta, leitura e edição lado a lado, ligações entre temas, planilha para importar e exportar, versões anteriores e um mapa de como tudo se conecta. Já vem no painel, sem instalar mais nada. [Como usar](docs/usar-o-painel.md#o-caderno-de-temas).

![Caderno com um tema aberto](docs/imagens/caderno.png)

## Aprende com o uso

Quando a pergunta não encontra resposta, a pessoa aponta o tema certo. Depois de três confirmações, o sistema passa a encontrá-lo sozinho, sem IA. Se aprendeu errado, desfaz. [Como funciona](docs/usar-o-painel.md#o-sistema-aprende-com-o-uso).

## Quadro de tarefas

A aba **Quadro** é um Kanban da equipe: A fazer, **IA responde**, Fazendo e Feito. Na coluna da IA, o chamado recebe uma resposta tirada só do procedimento da empresa, e uma pessoa aprova. Cada cartão mostra o procedimento da empresa que vale para aquela tarefa, encontrado pela etiqueta, sem IA e sem custo. [Como usar](docs/usar-o-painel.md#quadro-de-tarefas).

![Quadro com tarefas em três colunas](docs/imagens/quadro.png)

## Várias empresas

Cada empresa tem a sua pasta de temas, senhas, chaves e perguntas sem resposta. No painel, uma não vê os dados da outra.

Os temas ficam em arquivos de texto (`.md`) no computador da empresa, sem depender de outro programa:

```
empresas/
  clinica-aurora/
    Documentos para convênio.md
    Prazo de reembolso.md
  oficina-beta/
    Garantia.md
```

```markdown
---
tags: [FINANCEIRO]
palavras: [devolução, dinheiro de volta, nota fiscal]
status: ATIVO
---
O reembolso é pago em até 30 dias após a entrega da nota fiscal.
```

Para entender melhor: [conceito](docs/01-conceito.md), [funcionamento](docs/02-como-funciona.md) e [limitações](docs/05-limitacoes.md).

## O que há aqui

| Item | Conteúdo |
|---|---|
| `Abrir painel.bat`, `abrir-painel.command` | Abrem o painel |
| `empresas/`, `dados/` | Os temas e as configurações de cada empresa, criados no primeiro uso. Ficam só no seu computador; o Git os ignora. |
| `exemplo/` | Temas de demonstração, usados pelo `demo.py` e pelos testes |
| `instalar.py` | Liga uma empresa ao Claude Desktop pelo terminal |
| `sql/`, `integracoes/` | Para quem tem sistema próprio |
| `programa/` | O código e os [temas prontos](programa/padroes/CREDITOS.md) |

## Quanto economiza

O trabalho que deu origem ao mecanismo **estima** uma redução de 87,5% por requisição: cerca de 12.000 tokens enviando o acervo completo da empresa, contra cerca de 1.500 com o recorte por etiquetas. É uma estimativa e depende do tamanho do acervo. A comparação é com o envio do acervo completo; um RAG que já recupera poucos trechos economiza menos.

## Origem

Mecanismo proposto no Trabalho de Conclusão de Curso *O Paradigma do Kanban Semântico: otimização de performance operacional através do Mecanismo Kanban IA com contextualização autônoma via LLMs e controle de acesso por TAGS (RLS)*, de Vinicius Vilela Rufini, orientado pelo Prof. Dr. João Marcelo Rondina. Ciência da Computação, Universidade Paulista (UNIP), 2026.

O código deste repositório é uma implementação de referência, escrita para ser reaproveitada. Não é o código do sistema descrito no trabalho.

## Licença

[MIT](LICENSE). As letras em `programa/fontes-tipograficas` seguem a SIL Open Font License, incluída na pasta.
