# Ligar um CRM ou outro sistema

O seu sistema pergunta, o painel devolve a resposta usando só os temas da empresa. Não precisa trocar de sistema.

## 1. Gere uma chave

No painel, abra **Onde usar → CRM ou outro sistema**, dê um nome e clique em **Gerar chave**. Copie na hora: ela não aparece de novo.

- A chave dá acesso a **uma empresa só**. Atende várias? Gere uma em cada.
- Guarde-a no **servidor** do seu sistema, nunca no navegador ou no aplicativo do cliente.
- Vazou ou não usa mais? Apague no painel. Para de funcionar na hora.

## 2. Escolha como ligar

### O sistema já usa a API da OpenAI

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

### O sistema faz chamadas HTTP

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

Perguntas sem resposta aparecem em **Sem resposta**, no painel.

## 3. Onde está o seu sistema?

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

## O que foi testado

Os endereços são testados automaticamente no Windows, no Mac e no Linux, com uma IA simulada. A compatibilidade foi conferida com a biblioteca oficial da OpenAI em Python. Nenhum CRM específico foi testado.

[← Usar o painel](usar-o-painel.md) · [Início](../README.md)
