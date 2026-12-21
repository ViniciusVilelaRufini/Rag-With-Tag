-- RAG with TAG: instalação completa. Cole tudo no SQL Editor do Supabase e execute.
-- Pode ser executado de novo sem perder dados. Se algo falhar, nada é aplicado.
-- Todos os nomes começam com rag_, para não conflitar com as suas tabelas.

begin;

-- ---------------------------------------------------------------- tabelas
create table if not exists rag_empresas (
  id   uuid primary key default gen_random_uuid(),
  nome text not null unique
);

-- Liga cada usuário a uma empresa. id = auth.uid(), que não muda como o e-mail.
create table if not exists rag_perfis (
  id         uuid primary key,
  empresa_id uuid not null references rag_empresas(id),
  gestor     boolean not null default false
);

create table if not exists rag_conhecimento (
  id         uuid primary key default gen_random_uuid(),
  empresa_id uuid not null references rag_empresas(id),
  titulo     text not null,
  conteudo   text not null,
  tags       text[] not null check (cardinality(tags) > 0),
  ativo      boolean not null default true,
  prioridade integer not null default 0
);

-- Com RLS, é este o índice que trabalha (motivo em docs/02-como-funciona.md).
create index if not exists rag_conhecimento_empresa on rag_conhecimento (empresa_id) where ativo;

-- --------------------------------------------- etiquetas sempre no mesmo formato
-- ' Convênio médico ' -> 'CONVENIO_MEDICO'
create or replace function rag_normalizar(p_tags text[]) returns text[]
language sql immutable set search_path = '' as $$
  select coalesce(array_agg(distinct t order by t), '{}') from (
    select upper(translate(regexp_replace(btrim(x), '\s+', '_', 'g'),
      'áàâãäéèêëíìîïóòôõöúùûüçñÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑ',
      'aaaaaeeeeiiiiooooouuuucnAAAAAEEEEIIIIOOOOOUUUUCN')) as t
    from unnest(p_tags) x where btrim(x) <> ''
  ) n
$$;

create or replace function rag_conhecimento_antes() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.tags := public.rag_normalizar(new.tags);
  return new;
end $$;

drop trigger if exists rag_conhecimento_antes on rag_conhecimento;
create trigger rag_conhecimento_antes before insert or update on rag_conhecimento
  for each row execute function rag_conhecimento_antes();

-- ------------------------------------------------------------- isolamento
create schema if not exists rag_privado;
revoke all on schema rag_privado from public;
grant usage on schema rag_privado to authenticated;

-- A empresa vem do banco, nunca do que o cliente enviou na requisição.
create or replace function rag_privado.empresa_atual() returns uuid
language sql stable security definer set search_path = '' as $$
  select empresa_id from public.rag_perfis where id = auth.uid()
$$;

create or replace function rag_privado.e_gestor() returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce((select gestor from public.rag_perfis where id = auth.uid()), false)
$$;

alter table rag_empresas     enable row level security;
alter table rag_perfis       enable row level security;
alter table rag_conhecimento enable row level security;

drop policy if exists rag_empresa_propria on rag_empresas;
create policy rag_empresa_propria on rag_empresas for select to authenticated
  using (id = (select rag_privado.empresa_atual()));

-- SOMENTE leitura: o vínculo usuário-empresa é a raiz do isolamento, então
-- quem está logado não pode alterá-lo.
drop policy if exists rag_perfil_proprio on rag_perfis;
create policy rag_perfil_proprio on rag_perfis for select to authenticated
  using (id = (select auth.uid()));

-- Todos da empresa leem; só o gestor cadastra, altera e apaga.
drop policy if exists rag_leitura on rag_conhecimento;
create policy rag_leitura on rag_conhecimento for select to authenticated
  using (empresa_id = (select rag_privado.empresa_atual()));

drop policy if exists rag_insere on rag_conhecimento;
create policy rag_insere on rag_conhecimento for insert to authenticated
  with check (empresa_id = (select rag_privado.empresa_atual()) and (select rag_privado.e_gestor()));

drop policy if exists rag_altera on rag_conhecimento;
create policy rag_altera on rag_conhecimento for update to authenticated
  using      (empresa_id = (select rag_privado.empresa_atual()) and (select rag_privado.e_gestor()))
  with check (empresa_id = (select rag_privado.empresa_atual()) and (select rag_privado.e_gestor()));

drop policy if exists rag_apaga on rag_conhecimento;
create policy rag_apaga on rag_conhecimento for delete to authenticated
  using (empresa_id = (select rag_privado.empresa_atual()) and (select rag_privado.e_gestor()));

-- ---------------------------------------------------------------- recorte
-- SECURITY INVOKER: roda com a permissão de quem chama, portanto com a RLS
-- aplicada. NÃO troque para SECURITY DEFINER: isso desligaria o isolamento.
create or replace function rag_buscar(p_tags text[], p_limite integer default 5)
returns table (titulo text, conteudo text, tags text[])
language sql stable security invoker set search_path = '' as $$
  select c.titulo, c.conteudo, c.tags
  from public.rag_conhecimento c
  where c.ativo and c.tags && public.rag_normalizar(p_tags)
  order by c.prioridade desc, c.titulo
  limit least(greatest(p_limite, 0), 20)
$$;

-- --------------------------------------------------------- administração
-- Liga um usuário já cadastrado a uma empresa, criando a empresa se preciso.
-- Use no SQL Editor:  select rag_privado.vincular('ana@x.com', 'Empresa X', true);
create or replace function rag_privado.vincular(p_email text, p_empresa text, p_gestor boolean default false)
returns text language plpgsql set search_path = '' as $$
declare v_usuario uuid; v_empresa uuid;
begin
  select id into v_usuario from auth.users where lower(email) = lower(btrim(p_email));
  if v_usuario is null then
    raise exception 'Nenhum usuário com o e-mail %. Ele precisa criar a conta antes.', p_email;
  end if;
  insert into public.rag_empresas (nome) values (btrim(p_empresa)) on conflict (nome) do nothing;
  select id into v_empresa from public.rag_empresas where nome = btrim(p_empresa);
  insert into public.rag_perfis (id, empresa_id, gestor) values (v_usuario, v_empresa, p_gestor)
    on conflict (id) do update set empresa_id = excluded.empresa_id, gestor = excluded.gestor;
  return format('%s vinculado a %s', p_email, btrim(p_empresa));
end $$;

-- ------------------------------------------------------------- permissões
-- A RLS decide QUAIS linhas; o GRANT decide QUAIS operações.
revoke all on rag_empresas, rag_perfis, rag_conhecimento from public, anon, authenticated;
grant select on rag_empresas, rag_perfis to authenticated;
grant select, insert, update, delete on rag_conhecimento to authenticated;

revoke all on function rag_buscar(text[], integer), rag_normalizar(text[]) from public, anon;
grant execute on function rag_buscar(text[], integer), rag_normalizar(text[]) to authenticated;
revoke all on all functions in schema rag_privado from public, anon, authenticated;
grant execute on function rag_privado.empresa_atual(), rag_privado.e_gestor() to authenticated;

commit;
