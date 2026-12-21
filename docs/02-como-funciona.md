# 2. Como funciona

1. **O item chega** com pergunta e etiquetas.
2. **O backend identifica o usuário** pelo token de autenticação. A empresa é descoberta no banco, nunca aceita do que o cliente enviou.
3. **O banco recorta.** A RLS limita às linhas da empresa; a consulta exige etiqueta em comum e tema ativo.
4. **Nada encontrado? Pare.** Responda "Este assunto não está autorizado." sem chamar o modelo. Se chamar, ele pode responder com o que aprendeu no treinamento.
5. **Encontrou? Monte o prompt** só com esses trechos e chame o modelo.

## A consulta

```sql
select titulo, conteudo
from rag_conhecimento
where ativo
  and tags && '{CONVENIO}'   -- && = têm etiqueta em comum
order by prioridade desc
limit 5;
```

Não há filtro de empresa porque a RLS já o aplica. A versão completa está em [`sql/instalar.sql`](../sql/instalar.sql), na função `rag_buscar`.

## O índice certo

O instinto é criar um índice GIN em `tags`. Com RLS ativa, ele **não é usado**: o operador `&&` não é marcado como `leakproof`, e o PostgreSQL só o aplica depois de verificar a política de acesso. Verificado com `EXPLAIN` no PostgreSQL 16.

Quem trabalha é o índice por empresa: o banco vai direto às linhas dela e testa as etiquetas uma a uma, o que é rápido para acervos de centenas ou poucos milhares de trechos por empresa.

## De onde vêm as etiquetas da pergunta

- **Escolhidas por pessoa** ao criar o cartão. É o mais previsível.
- **Herdadas** de um campo que já existe, como categoria, setor ou fila.
- **Sugeridas pelo modelo** a partir da lista de temas ativos. É o que o conector MCP deste repositório faz. O modelo pode errar o tema, mas só enxerga os temas da própria empresa.

[← Conceito](01-conceito.md) · [Instalar no seu sistema →](03-instalar-no-seu-sistema.md)
