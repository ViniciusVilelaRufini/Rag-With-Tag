# Ligar um CRM ou outro sistema

Funciona nos dois sentidos, e dá para usar os dois juntos:

| | Quem fornece a API | Para quê |
|---|---|---|
| [**A. O sistema pergunta ao painel**](#a-o-sistema-pergunta-ao-painel) | Nós | O CRM envia a pergunta e recebe a resposta |
| [**B. O painel busca no sistema**](#b-o-painel-busca-no-sistema) | O cliente | Os procedimentos já estão no sistema dele, e o painel os lê de lá |

E se o cliente já tem a própria IA? Em **Configurações → Inteligência artificial**, escolha **Outro compatível com a OpenAI** e informe o endereço e a chave dela.

# A. O sistema pergunta ao painel

### 1. Gere uma chave

No painel, abra **Onde usar → CRM ou outro sistema → O sistema pergunta ao painel**, dê um nome e clique em **Gerar chave**. Copie na hora: ela não aparece de novo.

- Se a empresa tem setores, escolha o que o sistema pode ver. Se ele responde a clientes, evite **Todos os temas**.
- A chave dá acesso a **uma empresa só**. Atende várias? Gere uma em cada.
- Guarde-a no **servidor** do seu sistema, nunca no navegador ou no aplicativo do cliente.
- Vazou ou não usa mais? Apague no painel. Para de funcionar na hora.

### 2. Escolha como ligar

#### O sistema já usa a API da OpenAI

Troque só o endereço e a chave:

```python
from openai import OpenAI

ia = OpenAI(base_url="http://127.0.0.1:8765/v1", api_key="rag_...")
r = ia.chat.completions.create(
    model="rag-with-tag",
    messages=[{"role": "user", "content": "Aceitam plano de saúde?"}],
)
print(r.choices[0].message.content)
```

Quem escreve a resposta é a IA ligada em **Configurações**. Sem nenhuma, volta o próprio procedimento.

O tema é escolhido pela **última** mensagem. Uma continuação como "e o prazo?" pode não encontrar nada: envie a pergunta completa. São aceitas só mensagens de texto; ferramentas (`tools`), imagens e ajustes como `temperature` são ignorados.

#### O sistema faz chamadas HTTP

Serve para CRMs com webhook ou ação HTTP, n8n, Make e código próprio.

| Endereço | O que devolve |
|---|---|
| `POST /v1/perguntar` | A resposta pronta |
| `POST /v1/recortar` | Só o trecho, já em forma de prompt, para a **sua** IA. O painel não chama nenhuma. |

```bash
curl http://127.0.0.1:8765/v1/perguntar \
  -H "Authorization: Bearer rag_..." \
  -H "Content-Type: application/json" \
  -d '{"pergunta": "Aceitam plano de saúde?"}'
```

Se o sistema já tem uma categoria, envie junto: `"tags": ["convenio"]`. Sem ela, o tema é descoberto pela pergunta.

A resposta traz `situacao`, e é por ela que o seu sistema deve decidir:

| `situacao` | Significa |
|---|---|
| `respondida` | A IA respondeu. Use `resposta`. |
| `procedimento` | Não há IA, ou ela falhou (veja `aviso`). `resposta` traz o procedimento. |
| `incompleta` | O tema foi achado, mas não cobre a pergunta. Passe para uma pessoa. |
| `recusada` | Nenhum tema cobre o assunto. Passe para uma pessoa. |
| `encontrada` | Só em `/v1/recortar`: envie o `prompt` à sua IA. Se vier `recusada`, não chame a IA. |

Perguntas sem resposta aparecem em **Aprendizado**, no painel.

### 3. Onde está o seu sistema?

| O sistema roda | Endereço |
|---|---|
| No mesmo computador do painel | `http://127.0.0.1:8765/v1` |
| Em outro computador da empresa | `http://IP-DO-PAINEL:8765/v1`, com o acesso pela rede liberado em **Configurações** |
| Na internet (a maioria dos CRMs) | Um endereço HTTPS público que aponte para a porta **8766** |

A porta 8766 tem **só a API**: nela o painel não abre. Para testar, um túnel como o do [Cloudflare](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/) resolve:

```bash
cloudflared tunnel --url http://127.0.0.1:8766
```

> **Nunca exponha a porta 8765 na internet.** Ela é a do painel.

O computador precisa ficar ligado. Para atendimento que não pode parar, instale o painel em um servidor ou use o [banco com RLS](03-instalar-no-seu-sistema.md), que é o caminho para muitas empresas em produção.

### 4. Conte se a resposta serviu

Opcional. É assim que o uso pelo CRM também [ensina o sistema](usar-o-painel.md#o-sistema-aprende-com-o-uso):

```bash
curl http://127.0.0.1:8765/v1/retorno \
  -H "Authorization: Bearer rag_..." \
  -H "Content-Type: application/json" \
  -d '{"pergunta": "Meu filho pode ir sozinho?", "tema": "Menor de idade", "ajudou": true, "usuario": "17"}'
```

`tema` é o título do tema certo. `usuario` é qualquer código de quem respondeu, para a mesma pessoa não contar duas vezes. Com `"ajudou": false`, não precisa de `tema`: a pergunta vai para o gestor.

# B. O painel busca no sistema

Serve quando os procedimentos ou as perguntas frequentes já estão em um CRM, ERP ou central de ajuda.

1. Peça a quem cuida do sistema o **endereço da API** que lista os artigos e uma **chave só de leitura**.
2. No painel, abra **Onde usar → CRM ou outro sistema → O painel busca no sistema**.
3. Preencha e clique em **Ler a API**. O painel mostra os campos que encontrou, com um exemplo de cada, e sugere qual é o título, o procedimento e a etiqueta.
4. Confira, escolha de quanto em quanto tempo buscar de novo e salve.

| O que acontece | Como fica |
|---|---|
| O texto muda no sistema | Muda aqui na próxima busca |
| O item some no sistema | Sai daqui, com cópia em `dados/<empresa>/copias` |
| A API sai do ar | Os últimos temas continuam valendo, e o painel mostra o erro |
| O item não tem etiqueta | Usa a **etiqueta para quem não tiver**. Sem ela, fica de fora, e o painel conta quantos |
| Quero melhorar a busca | Edite as **palavras relacionadas** no painel. Elas são mantidas quando o tema é atualizado |

O painel **só lê**: não altera nada no sistema do cliente.

### O que a API precisa ter

- Responder a um `GET` com **JSON** que tenha uma lista de itens. HTML dentro do texto é limpo.
- Acesso por token (Bearer), chave em um cabeçalho, usuário e senha, ou aberto. **OAuth com login na tela não funciona.**
- Listas longas: o painel segue o link da próxima página (`next`, `links.next` ou o cabeçalho `Link`). Com outro tipo de paginação, ele avisa que há mais itens. Aumente o limite no próprio endereço, como `?per_page=100`.
- **Rascunhos:** se a API os devolver, filtre no endereço, como `?status=published`.

### Segurança

- A chave fica em `dados/<empresa>/config.json`, só neste computador. Não aparece no painel nem segue para outro servidor.
- Pela internet, só `https://`. API na rede interna só pode ser ligada no computador do programa.

Isso serve para **procedimentos**. Dados de um cliente específico, como o status de um pedido, mudam a cada momento e não devem virar tema.

## O que foi testado

Os endereços são testados automaticamente no Windows, no Mac e no Linux, com uma IA simulada. A compatibilidade foi conferida com a biblioteca oficial da OpenAI em Python. A leitura da API do cliente é testada com um sistema simulado, com chave, páginas e HTML. **Nenhum CRM específico foi testado.**

[← Usar o painel](usar-o-painel.md) · [Início](../README.md)
