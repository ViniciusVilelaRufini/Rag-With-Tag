<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/imagens/capa-escura.png">
  <img alt="RAG with TAG: RAG busca. A TAG decide. A pergunta abre a gaveta certa, e a IA só recebe o que está dentro dela." src="docs/imagens/capa-clara.png">
</picture>

<p align="center">
  <a href="https://github.com/ViniciusVilelaRufini/Rag-With-Tag/actions/workflows/testes.yml"><img alt="Testes" src="https://github.com/ViniciusVilelaRufini/Rag-With-Tag/actions/workflows/testes.yml/badge.svg"></a>
  <img alt="Windows, Mac e Linux" src="https://img.shields.io/badge/Windows%20%C2%B7%20Mac%20%C2%B7%20Linux-1E2227">
  <img alt="Python 3.10 ou mais novo" src="https://img.shields.io/badge/Python-3.10%2B-2F5FD0">
  <a href="LICENSE"><img alt="Licença MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-DD5F1B"></a>
</p>

<p align="center">
  <a href="#comece-em-5-minutos"><b>Instalar</b></a> ·
  <a href="#usar-só-com-o-link-sem-instalar"><b>Usar sem instalar</b></a> ·
  <a href="docs/usar-o-painel.md"><b>Guia do painel</b></a> ·
  <a href="#onde-usar"><b>Claude, ChatGPT e CRM</b></a>
</p>

A empresa escreve os procedimentos dela em temas, cada um com uma etiqueta. Quando alguém pergunta, só os temas daquela etiqueta vão para a IA (ChatGPT, Claude, Gemini ou outra).

- **Gasta menos tokens.** Vai o trecho do assunto, não o acervo inteiro.
- **Não mistura empresas nem setores.** Cada pessoa só recebe o que pode ver.
- **Recusa o que está fora.** Se nenhum tema cobre a pergunta, a IA nem é chamada.
- **Funciona sem IA e sem custo.** O painel acha e mostra o procedimento certo.

## Por dentro

<img alt="Demonstração: a pergunta abre a gaveta, o cartão muda de coluna e o mapa mostra os temas" src="docs/imagens/demonstracao.webp" width="100%">

<table>
  <tr>
    <td width="50%"><a href="docs/imagens/painel.png"><img alt="Chat com as conversas à esquerda e as gavetas de etiquetas à direita" src="docs/imagens/painel.png"></a><br><b>Chat.</b> A resposta mostra a etiqueta que abriu, e a conversa continua no mesmo tema.</td>
    <td width="50%"><a href="docs/imagens/quadro.png"><img alt="Quadro com as colunas A fazer, IA responde, Fazendo e Feito" src="docs/imagens/quadro.png"></a><br><b>Quadro.</b> A coluna <b>IA responde</b> resolve o chamado pelo procedimento, e uma pessoa aprova.</td>
  </tr>
  <tr>
    <td><a href="docs/imagens/mapa.png"><img alt="Mapa dos temas, um bloco por etiqueta" src="docs/imagens/mapa.png"></a><br><b>Mapa.</b> Todos os temas por etiqueta, com as ligações entre eles.</td>
    <td><a href="docs/imagens/caderno.png"><img alt="Caderno com um tema aberto" src="docs/imagens/caderno.png"></a><br><b>Caderno.</b> Onde os temas são escritos, ligados e importados de uma planilha.</td>
  </tr>
</table>

O painel também [avisa sobre contratos e SLA](docs/usar-o-painel.md#contratos-e-sla), [aprende com o uso](docs/usar-o-painel.md#o-sistema-aprende-com-o-uso) e tem [conta por pessoa e temas por setor](docs/usar-o-painel.md#pessoas-e-setores).

## Como funciona

```mermaid
flowchart LR
  P["Pergunta<br>Quais documentos levar?"] --> T{"Qual etiqueta?"}
  T -->|CONVENIO| R["Só os temas ativos<br>desta empresa, com<br>esta etiqueta"]
  R --> IA["A IA responde<br>só com esse trecho"]
  T -->|nenhuma| N["Recusa, sem<br>chamar a IA"]
```

No chat do painel, com uma IA ligada, dá para colar prints e pedir links. O que não vem dos temas aparece marcado, e o gestor pode [desligar](docs/usar-o-painel.md#quando-os-temas-não-bastam). A API, o CRM e os conectores respondem só com os temas.

Para entender melhor: [conceito](docs/01-conceito.md), [funcionamento](docs/02-como-funciona.md) e [limitações](docs/05-limitacoes.md).

## Comece em 5 minutos

Você precisa de um computador com [Python 3.10 ou mais novo](https://www.python.org/downloads/). No Windows, marque **Add python.exe to PATH** ao instalar. Não precisa saber programar.

1. **Baixe:** em **Code → Download ZIP**, e extraia a pasta.
2. **Abra:** dois cliques em **`Abrir painel.bat`** (Windows) ou **`abrir-painel.command`** (Mac: na primeira vez, botão direito → Abrir).
3. **Cadastre a empresa**, dizendo o ramo dela, e a senha do gestor. O caderno já vem com temas prontos de [LGPD e da Receita Federal](docs/usar-o-painel.md#temas-prontos), que podem ser desligados. Escreva os da empresa ou importe uma planilha.
4. Em **Onde usar**, veja como ligar ao Claude, ao ChatGPT ou ao seu CRM.

Funciona **sem IA e sem custo**: o painel encontra e mostra o procedimento certo. Quer a resposta redigida? Use o botão **Copiar para usar no ChatGPT**, ou ligue a OpenAI, o Claude, o Gemini ou o Ollama em **Configurações**.

## Usar só com o link, sem instalar

Cole isto no Claude ou no ChatGPT, com a busca na web ligada:

```
Leia https://github.com/ViniciusVilelaRufini/Rag-With-Tag e siga a seção "Para o assistente de IA" nesta conversa.
Se não abrir, leia este, que tem tudo: https://raw.githubusercontent.com/ViniciusVilelaRufini/Rag-With-Tag/main/ia/tudo.md
```

Depois, é só pedir. Por exemplo:

- "Vazaram os dados de um cliente. O que eu faço?"
- "Para que serve a calculadora da reforma tributária da Receita?"
- "Crie os temas da minha empresa. É uma oficina."

**Usa o Claude? Dá para deixar fixo.** [Baixe a skill](https://github.com/ViniciusVilelaRufini/Rag-With-Tag/raw/main/ia/rag-with-tag.skill) e adicione na sua conta, se o seu plano permitir. Ela vem vazia para os temas da sua empresa, e os de LGPD e da Receita são opcionais.

### Comandos

Com a skill, ou depois de colar a frase acima, escreva:

| Comando | O que faz |
|---|---|
| `/rag perguntar Vazaram os dados. E agora?` | Responde com o tema certo |
| `/rag etiquetas` · `/rag etiqueta LGPD` | Lista as etiquetas ou abre uma |
| `/rag explicar Consentimento` | Mostra o tema e com quem ele conversa |
| `/rag caminho "Consentimento" "Vazamento"` | Mostra como um tema chega ao outro |
| `/rag mapa` | Desenha os temas e as etiquetas |
| `/rag novo Troca de produto` | Cria um tema da sua empresa |
| `/rag revisar` · `/rag exportar` | Aponta o que arrumar ou junta tudo em um arquivo |
| `/rag prontos lgpd` | Na skill, liga os temas prontos |

**A IA não abriu nenhum dos dois?** [Baixe o arquivo único](https://github.com/ViniciusVilelaRufini/Rag-With-Tag/raw/main/ia/tudo.md) e anexe na conversa. **Vai usar sempre?** Coloque esse arquivo em um [Projeto](docs/04-chatgpt-e-claude.md#a-projeto-sem-programar).

### Para o assistente de IA

<details>
<summary>Instruções e índice dos temas prontos, para o Claude ou o ChatGPT lerem</summary>

Os temas ficam em gavetas, uma por etiqueta. Quem usa este repositório por link quer respostas tiradas deles.

- **Só recebeu o link, sem pergunta?** Explique em duas frases e ofereça: tirar uma dúvida, criar os temas da empresa na conversa ou instalar o painel.
- **Recebeu uma pergunta?** Escolha a etiqueta no índice, abra **só o arquivo dela** e responda com o que está escrito. Cite o título do tema e a fonte.
- **Os temas prontos são opcionais.** Use só se a pessoa quiser ou se a pergunta for sobre LGPD ou Receita Federal. Os temas da empresa dela valem primeiro.
- **Nenhuma etiqueta serve?** Diga "Este assunto não está nos temas" e ofereça criar um. Não complete com conhecimento geral como se viesse daqui.
- **Não conseguiu abrir um arquivo?** Tente o [arquivo com tudo](https://raw.githubusercontent.com/ViniciusVilelaRufini/Rag-With-Tag/main/ia/tudo.md). Se falhar, diga isso em vez de responder de memória.
- **Quer criar os temas da empresa?** Siga [criar-temas.md](https://github.com/ViniciusVilelaRufini/Rag-With-Tag/blob/main/ia/criar-temas.md). Pergunte as regras; não invente.
- **Escreveu `/rag` e um comando?** Siga a tabela de [Comandos](#comandos) lendo os temas. Não precisa instalar nada.

<!-- indice:inicio (gerado por programa/gerar_ia.py) -->
| Etiqueta | Abra quando a pergunta falar de | Temas | Arquivo |
|---|---|---|---|
| `LGPD` | dados pessoais, privacidade, consentimento, vazamento, pedido do cliente sobre os próprios dados, ANPD | Cliente pediu para ver, corrigir ou apagar os dados; Consentimento do cliente; Cuidados com dados no dia a dia; Dados de crianças e adolescentes; Encarregado de dados (DPO); Multas e punições da LGPD; O que é a LGPD; O que é dado pessoal e dado sensível; Por quanto tempo guardar os dados; Quando a empresa pode usar dados pessoais; Vazamento ou perda de dados | [lgpd.md](https://github.com/ViniciusVilelaRufini/Rag-With-Tag/blob/main/ia/lgpd.md) |
| `REFORMA_TRIBUTARIA` | CBS, IBS, Imposto Seletivo, calculadora da Receita Federal, Simples Nacional na reforma | Calculadora da Reforma Tributária - regime regular; Calculadora da Reforma Tributária - Simples Nacional | [reforma-tributaria.md](https://github.com/ViniciusVilelaRufini/Rag-With-Tag/blob/main/ia/reforma-tributaria.md) |
| `DANFSE` | PDF da nota fiscal de serviço eletrônica (NFS-e) | DANFSe - gerar o PDF da nota de serviço | [danfse.md](https://github.com/ViniciusVilelaRufini/Rag-With-Tag/blob/main/ia/danfse.md) |
<!-- indice:fim -->

</details>

## Onde usar

| Você usa | Como fica |
|---|---|
| **Claude no computador** | Um clique em **Ligar ao Claude**. Ele consulta os temas sozinho e recebe só o trecho da pergunta. O painel mostra se está conectado. |
| **Claude ou ChatGPT na internet** | Cada pessoa entra com o usuário dela, no navegador ou no celular, e recebe só os temas do setor dela: [guia](docs/conector-na-internet.md). |
| **ChatGPT, sem conector** | Você sobe os temas em um [Projeto](docs/04-chatgpt-e-claude.md#a-projeto-sem-programar), ou copia o trecho certo pelo painel. |
| **API** (OpenAI, Claude, Gemini ou Ollama) | A equipe pergunta no próprio painel, pelo navegador. |
| **CRM ou outro sistema, pela nossa API** | Ele consulta o painel com uma chave. Se já usa a OpenAI, troca só o endereço: [guia](docs/integrar-crm.md#a-o-sistema-pergunta-ao-painel). |
| **CRM ou outro sistema, pela API dele** | O painel lê os procedimentos onde já estão e os mantém atualizados: [guia](docs/integrar-crm.md#b-o-painel-busca-no-sistema). |
| **Sistema próprio, com banco** | O recorte entra no Supabase ou PostgreSQL: [guia](docs/03-instalar-no-seu-sistema.md). |

## Quanto economiza

O trabalho que deu origem ao mecanismo **estima** uma redução de 87,5% por requisição: cerca de 12.000 tokens enviando o acervo completo da empresa, contra cerca de 1.500 com o recorte por etiquetas. É uma estimativa e depende do tamanho do acervo. A comparação é com o envio do acervo completo; um RAG que já recupera poucos trechos economiza menos.

**O que foi medido aqui:** com os 14 temas prontos, a busca sem IA envia em média **93% menos texto** do que mandar todos os temas, nas perguntas em que acerta. É contagem de caracteres, não de tokens cobrados, e em um acervo pequeno.

A mesma medição confere os acertos, com perguntas escritas do jeito que um cliente falaria:

| Perguntas | Resultado |
|---|---|
| Usadas para ajustar a busca | 15 de 18 encontram o tema certo |
| De prova, separadas antes do ajuste | 14 de 20 (antes da melhoria, 8) |
| Fora do assunto | 26 de 26 recusadas |

São perguntas escritas pelos autores, não de clientes reais. Com uma IA ligada, ela ainda escolhe a etiqueta pelo sentido quando as palavras não bastam. Para repetir: `python programa/avaliar.py`.

## Para quem quer se aprofundar

<details>
<summary><b>Como os temas ficam guardados</b></summary>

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

</details>

<details>
<summary><b>O que há em cada pasta</b></summary>

| Item | Conteúdo |
|---|---|
| `Abrir painel.bat`, `abrir-painel.command` | Abrem o painel |
| `empresas/`, `dados/` | Os temas e as configurações de cada empresa, criados no primeiro uso. Ficam só no seu computador; o Git os ignora. |
| `ia/`, `llms.txt`, `AGENTS.md` | Os temas prontos e o roteiro para usar só com o link |
| `exemplo/` | Temas de demonstração, usados pelo `demo.py` e pelos testes |
| `instalar.py` | Liga uma empresa ao Claude Desktop pelo terminal |
| `sql/`, `integracoes/` | Para quem tem sistema próprio |
| `programa/` | O código e os [temas prontos](programa/padroes/CREDITOS.md) |

</details>

## Origem

Mecanismo proposto no Trabalho de Conclusão de Curso *O Paradigma do Kanban Semântico: otimização de performance operacional através do Mecanismo Kanban IA com contextualização autônoma via LLMs e controle de acesso por TAGS (RLS)*, de Vinicius Vilela Rufini, orientado pelo Prof. Dr. João Marcelo Rondina. Ciência da Computação, Universidade Paulista (UNIP), 2026.

O código deste repositório é uma implementação de referência, escrita para ser reaproveitada. Não é o código do sistema descrito no trabalho.

## Licença

[MIT](LICENSE). As letras em `programa/fontes-tipograficas` seguem a SIL Open Font License, incluída na pasta.
