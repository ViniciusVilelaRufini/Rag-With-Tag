# 3. Instalar no seu sistema

## Supabase

Use um projeto novo ou de testes na primeira vez. No **SQL Editor**, execute nesta ordem:

1. `sql/01-schema.sql`
2. `sql/02-rls.sql`
3. `sql/03-recorte.sql`

Pule o `00`, que é só para PostgreSQL local. O `04` traz dados fictícios e o `05` testa o isolamento usando esses dados.

Já tem tabelas próprias? Não rode o `01`. Adicione `tags text[]` e `ativo boolean` à sua tabela de conhecimento e adapte os nomes no `02` e no `03`.

Depois crie a empresa e ligue cada usuário a ela, pelo painel ou por uma rotina administrativa:

```sql
insert into empresas (nome) values ('Minha Empresa') returning id;
insert into perfis (id, empresa_id, gestor)
values ('<id do usuário em auth.users>', '<id da empresa>', true);
```

## PostgreSQL local

```bash
createdb rag_tag
for f in sql/0*.sql; do psql -v ON_ERROR_STOP=1 -d rag_tag -f "$f"; done
```

O último arquivo deve terminar com `TODOS OS TESTES PASSARAM`.

## No backend

Chame o recorte **com o token do usuário**, para a RLS valer:

```js
import { createClient } from "@supabase/supabase-js";

const supabase = createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
  global: { headers: { Authorization: `Bearer ${tokenDoUsuario}` } },
});

const { data: trechos, error } = await supabase.rpc("recuperar_conhecimento", {
  p_tags: cartao.tags,
});
if (error) throw error;
if (trechos.length === 0) return "Este assunto não está autorizado.";

const material = trechos.map((t) => `${t.titulo}\n${t.conteudo}`).join("\n\n");
return chamarModelo(montarPrompt(cartao.titulo, material));
```

`chamarModelo` é a chamada ao LLM que você já usa e `montarPrompt` aplica o texto de [`prompts/sistema.md`](../prompts/sistema.md). A versão em Python está em [`exemplo/recorte.py`](../exemplo/recorte.py).

## Antes de ir para produção

- [ ] A chave `service_role` não é usada para buscar conhecimento. Ela ignora a RLS.
- [ ] O usuário logado não consegue alterar o próprio vínculo com a empresa.
- [ ] Toda tabela com dado de cliente tem RLS, inclusive logs e históricos.
- [ ] Você testou com dois usuários de empresas diferentes.
- [ ] A chave do LLM fica no servidor, nunca no navegador.

[← Como funciona](02-como-funciona.md) · [ChatGPT e Claude →](04-chatgpt-e-claude.md)
