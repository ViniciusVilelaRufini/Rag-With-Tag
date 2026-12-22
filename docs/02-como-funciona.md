# 2. Como funciona

1. **A pergunta chega**, com ou sem etiquetas.
2. **O sistema identifica o usuário.** Com vários clientes no mesmo banco, a empresa é descoberta no banco, nunca aceita do que o cliente enviou.
3. **O banco recorta.** A RLS limita às linhas da empresa; a consulta exige etiqueta em comum e tema ativo.
4. **Nada encontrado? Pare.** Responda "Este assunto não está autorizado." sem pedir a resposta ao modelo. Se pedir, ele pode responder com o que aprendeu no treinamento.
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

Ninguém precisa digitá-las. Em ordem:

1. **Palavras da pergunta.** Cada tema tem etiquetas e *palavras relacionadas* ("plano de saúde", "carteirinha"). Se uma aparece na pergunta, o tema entra. Acento, maiúscula e plural não importam. É imediato, sem custo, e o motivo é visível. Um tema que só repete parte dos motivos de outro fica de fora: em "o que a LGPD diz sobre vazamento de dados", entra só o do vazamento.
2. **Sentido aproximado, sem IA.** Se nenhuma palavra bater, o sistema compara variações ("vazaram", "vazamento") e sinônimos comuns ("deletar", "apagar"). Exige pelo menos dois indícios, para "vazamento no teto" não cair em vazamento de dados. Existe no painel, na API e na skill; a versão em SQL não tem este passo.
3. **Título do tema, se nada bater e não houver IA.** "Como faço a troca?" encontra "Troca de produto". Palavras genéricas, como "prazo" e "regra", não contam. Entre os títulos, só entra o que tem mais palavras em comum. Os temas prontos ficam fora deste passo, para não ocupar o lugar de um assunto da empresa.
4. **IA, se houver uma ligada.** Se as palavras do passo 1 não baterem, ela entra no lugar dos passos 2 e 3. Ela recebe a lista de etiquetas e títulos e escolhe. Só vale etiqueta que exista na lista, e o texto dos procedimentos não é enviado nessa etapa. Isso vale para o painel e o conector; a integração para sistemas próprios usa os passos 1 e 3.
5. **Nada?** O painel mostra os temas mais parecidos, e a escolha da pessoa [ensina o sistema](usar-o-painel.md#o-sistema-aprende-com-o-uso). A pergunta é recusada e anotada para o gestor cadastrar o tema. No chat do painel, a IA ainda pode [ajudar com o que está fora dos temas](usar-o-painel.md#quando-os-temas-não-bastam), com aviso.

Se o seu sistema já tem um campo de categoria, você pode enviar as etiquetas direto.

[← Conceito](01-conceito.md) · [Instalar no seu sistema →](03-instalar-no-seu-sistema.md)
