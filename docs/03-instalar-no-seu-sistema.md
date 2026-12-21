# 3. Instalar no seu sistema

Para quem tem um sistema próprio e atende vários clientes no mesmo banco. Só quer ligar um CRM que já existe? Veja [Ligar um CRM](integrar-crm.md), que é mais simples.

## 1. Banco

**Supabase:** abra o **SQL Editor**, cole [`sql/instalar.sql`](../sql/instalar.sql) inteiro e execute. Todos os nomes começam com `rag_`, para não conflitar com as suas tabelas. Pode executar de novo sem perder dados, e se algo falhar nada é aplicado.

Para conferir o isolamento, execute [`sql/testes.sql`](../sql/testes.sql). O resultado deve ser `TODOS OS TESTES PASSARAM`. Ele desfaz os próprios dados no fim.

## 2. Clientes

O usuário precisa já ter conta. Ligue cada um à sua empresa, no SQL Editor:

```sql
select rag_privado.vincular('ana@clientex.com', 'Cliente X', true);   -- gestora: cadastra temas
select rag_privado.vincular('joao@clientex.com', 'Cliente X');        -- só consulta
```

A empresa é criada na primeira vez. Novo cliente? Repita com outro nome.

## 3. Conhecimento

```sql
insert into rag_conhecimento (empresa_id, titulo, conteudo, tags, palavras)
select id, 'Prazo de reembolso', 'O reembolso é pago em até 30 dias.', '{Financeiro}', '{devolução, nota fiscal}'
from rag_empresas where nome = 'Cliente X';
```

O gestor também pode fazer isso pela sua tela: a RLS só aceita gravações na empresa dele.

## 4. Backend

Copie [`integracoes/recorte.js`](../integracoes/recorte.js) para o seu projeto. Precisa de Node 18 ou mais novo, sem dependências:

```js
import { responder } from "./recorte.js";

const resposta = await responder({
  supabaseUrl: process.env.SUPABASE_URL,
  chavePublica: process.env.SUPABASE_ANON_KEY,
  tokenDoUsuario,              // o token de quem está logado
  pergunta: cartao.titulo,
  tags: cartao.tags,           // opcional: sem etiquetas, o tema é descoberto pela pergunta
  chamarModelo: async (prompt) => meuModelo(prompt),   // a chamada ao LLM que você já usa
});
```

As perguntas sem tema ficam em `rag_sem_resposta`, visível só ao gestor de cada empresa. É a lista do que cadastrar em seguida. São apagadas depois de 90 dias.

Usa Python? O mesmo fluxo está em [`programa/recorte.py`](../programa/recorte.py).

## Antes de ir para produção

- [ ] A chave `service_role` não é usada para buscar conhecimento. Ela ignora a RLS.
- [ ] Toda tabela com dado de cliente tem RLS, inclusive logs e históricos.
- [ ] Nenhum usuário logado consegue alterar o próprio vínculo com a empresa. Vale conferir também nas suas tabelas de perfil.
- [ ] Você testou com dois usuários de empresas diferentes.
- [ ] A chave do LLM fica no servidor, nunca no navegador.

## PostgreSQL na sua máquina

```bash
createdb rag_tag
psql -v ON_ERROR_STOP=1 -d rag_tag -f sql/ambiente-local.sql -f sql/instalar.sql -f sql/testes.sql
```

O SQL é testado no PostgreSQL 16 e 17 com um ambiente que imita o Supabase, não em um projeto Supabase real.

[← Como funciona](02-como-funciona.md) · [ChatGPT e Claude →](04-chatgpt-e-claude.md)
