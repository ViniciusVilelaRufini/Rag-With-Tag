# 1. O conceito

**RAG** (*Retrieval-Augmented Generation*) é buscar material antes de responder: o sistema procura no conhecimento da empresa e entrega ao modelo junto com a pergunta.

**TAG** é uma etiqueta de assunto, como `CONVENIO` ou `FINANCEIRO`. Ela aparece em dois lugares: no trecho de conhecimento e no item que pergunta (cartão, ticket, chamado). Se há etiqueta em comum, o trecho entra no prompt.

```
acervo   [PROCEDIMENTO, CONVENIO]  "Levar carteirinha, documento com foto..."
         [FINANCEIRO]              "O reembolso é pago em até 30 dias."

cartão   [CONVENIO]                "Quais documentos levar?"
             └── cruza com a primeira linha; só ela vai para o modelo
```

## Duas decisões, uma consulta

São dois filtros diferentes, e vale não confundir:

| Filtro | Pergunta que responde | Quem garante |
|---|---|---|
| **Empresa** | De quem é este conhecimento? | Row Level Security (RLS), no banco |
| **Etiqueta** | É sobre este assunto? O tema está ativo? | A consulta de recorte |

A etiqueta sozinha **não** separa clientes: duas empresas podem ter a etiqueta `CONVENIO`. Quem separa é a RLS. O mecanismo é a união dos dois na mesma consulta, de modo que o que é autorizado define o que o modelo pode saber.

## Por que RLS e não um filtro no código

Com `WHERE empresa_id = ...` escrito na aplicação, cada consulta nova precisa se lembrar do filtro. Com RLS a regra fica na tabela, e uma consulta que esqueça o filtro continua devolvendo só as linhas certas.

Isso vale para conexões de usuário comum. Superusuário, dono da tabela e a chave `service_role` do Supabase **ignoram** a RLS.

## Por que etiqueta e não embeddings

| | Etiqueta | Embedding |
|---|---|---|
| Decisão | Tem ou não tem | Mais ou menos parecido |
| Explicação | "Entrou por causa de `CONVENIO`" | "A similaridade foi 0,83" |
| Infraestrutura | Uma coluna no banco | Modelo de embeddings e índice vetorial |
| Encontra sinônimos | Não | Sim |
| Trabalho humano | Etiquetar o acervo | Quase nenhum |

Os dois se combinam bem em acervos grandes: a etiqueta define o escopo e o vetor ordena dentro dele.

[Como funciona →](02-como-funciona.md)
