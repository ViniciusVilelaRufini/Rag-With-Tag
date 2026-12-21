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
  palavras   text[] not null default '{}',   -- outros jeitos de falar do assunto
  ativo      boolean not null default true,
  prioridade integer not null default 0
);

alter table rag_conhecimento add column if not exists palavras text[] not null default '{}';

-- Perguntas que ninguém conseguiu responder: a lista do que cadastrar em seguida.
create table if not exists rag_sem_resposta (
  empresa_id uuid not null references rag_empresas(id),
  chave      text not null,
  pergunta   text not null,
  vezes      integer not null default 1,
  ultima     timestamptz not null default now(),
  primary key (empresa_id, chave)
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

-- Minúsculas, sem acento, pontuação nem plural. As mesmas regras de programa/recorte.py.
create or replace function rag_radicais(p_texto text) returns text
language sql immutable set search_path = '' as $$
  select btrim(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(
    lower(translate(p_texto,
      'áàâãäéèêëíìîïóòôõöúùûüçñÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑ',
      'aaaaaeeeeiiiiooooouuuucnaaaaaeeeeiiiiooooouuuucn')),
    '[^a-z0-9]+', ' ', 'g'), '(oes|aes)\y', 'ao', 'g'), 'ns\y', 'm', 'g'),
    '([rz])es\y', '\1', 'g'), '(\w{3,})s\y', '\1', 'g'))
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
alter table rag_sem_resposta enable row level security;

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

-- Só o gestor lê e limpa a lista. A gravação passa apenas por rag_perguntar().
drop policy if exists rag_sem_resposta_le on rag_sem_resposta;
create policy rag_sem_resposta_le on rag_sem_resposta for select to authenticated
  using (empresa_id = (select rag_privado.empresa_atual()) and (select rag_privado.e_gestor()));
drop policy if exists rag_sem_resposta_apaga on rag_sem_resposta;
create policy rag_sem_resposta_apaga on rag_sem_resposta for delete to authenticated
  using (empresa_id = (select rag_privado.empresa_atual()) and (select rag_privado.e_gestor()));

create or replace function rag_privado.anotar_sem_resposta(p_pergunta text) returns void
language sql security definer set search_path = '' as $$
  delete from public.rag_sem_resposta where ultima < now() - interval '90 days';
  insert into public.rag_sem_resposta as s (empresa_id, chave, pergunta)
  select rag_privado.empresa_atual(), left(public.rag_radicais(p_pergunta), 500), left(btrim(p_pergunta), 500)
  where rag_privado.empresa_atual() is not null and public.rag_radicais(p_pergunta) <> ''
  on conflict (empresa_id, chave) do update set vezes = s.vezes + 1, ultima = now()
$$;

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

-- Palavras que aparecem em muitos títulos e não dizem o assunto. A mesma lista está em programa/recorte.py.
create or replace function rag_privado.genericas() returns text[]
language sql immutable set search_path = '' as $$
  select regexp_split_to_array('algum ajuda atendimento cada cliente como dentro depoi empresa estar fazer
      feito geral informacao isso mesmo muito nova novo nosso onde
      outro para pela pelo pessoa pode politica porque posso prazo preciso
      procedimento processo qual quando quanto quem quero regra sobre tenho todo
      usar voce', '\s+')
$$;

-- Descobre o tema pela própria pergunta, sem IA: compara com etiquetas e palavras
-- relacionadas e, se nada bater, com os títulos. Sem resultado, anota a pergunta para o gestor.
create or replace function rag_perguntar(p_pergunta text, p_limite integer default 5)
returns table (titulo text, conteudo text, tags text[], motivos text[])
language plpgsql volatile security invoker set search_path = '' as $$
begin
  return query
    with achados as (
    select c.titulo, c.conteudo, c.tags, m.motivos, c.prioridade,
           array(select public.rag_radicais(x) from unnest(m.motivos) x) as chaves
    from public.rag_conhecimento c
    cross join lateral (
      select array_agg(distinct f order by f) as motivos
      from unnest(array(select lower(replace(t, '_', ' ')) from unnest(c.tags) t) || c.palavras) f
      where public.rag_radicais(f) <> ''
        and position(' ' || public.rag_radicais(f) || ' ' in ' ' || public.rag_radicais(p_pergunta) || ' ') > 0
    ) m
    where c.ativo and m.motivos is not null)
    select c.titulo, c.conteudo, c.tags, c.motivos from achados c
    -- Um tema que só repete parte dos motivos de outro não acrescenta nada
    where not exists (select 1 from achados o where o.chaves @> c.chaves and not c.chaves @> o.chaves)
    -- "dinheiro de volta" vale mais que "dinheiro"
    order by (select sum(cardinality(string_to_array(public.rag_radicais(x), ' '))) from unnest(c.motivos) x) desc, c.prioridade desc, c.titulo
    limit least(greatest(p_limite, 0), 20);
  if not found then  -- segunda tentativa: os títulos com mais palavras em comum com a pergunta
    return query
      with alvo as (select distinct p from regexp_split_to_table(public.rag_radicais(p_pergunta), '\s+') p
                    where length(p) >= 4 and p <> all (rag_privado.genericas())),
      comuns as (
        select c.titulo, c.conteudo, c.tags, c.prioridade,
               array(select p from alvo where p = any (string_to_array(public.rag_radicais(c.titulo), ' ')) order by p) as palavras
        from public.rag_conhecimento c where c.ativo)
      select k.titulo, k.conteudo, k.tags, k.palavras from comuns k
      where cardinality(k.palavras) > 0 and cardinality(k.palavras) = (select max(cardinality(x.palavras)) from comuns x)
      order by k.prioridade desc, k.titulo
      limit least(greatest(p_limite, 0), 20);
  end if;
  if not found then
    perform rag_privado.anotar_sem_resposta(p_pergunta);
  end if;
end $$;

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
revoke all on rag_empresas, rag_perfis, rag_conhecimento, rag_sem_resposta from public, anon, authenticated;
grant select on rag_empresas, rag_perfis to authenticated;
grant select, insert, update, delete on rag_conhecimento to authenticated;
grant select, delete on rag_sem_resposta to authenticated;

revoke all on function rag_buscar(text[], integer), rag_perguntar(text, integer), rag_normalizar(text[]), rag_radicais(text) from public, anon;
grant execute on function rag_buscar(text[], integer), rag_perguntar(text, integer), rag_normalizar(text[]), rag_radicais(text) to authenticated;
revoke all on all functions in schema rag_privado from public, anon, authenticated;
grant execute on function rag_privado.empresa_atual(), rag_privado.e_gestor(), rag_privado.genericas(), rag_privado.anotar_sem_resposta(text) to authenticated;

commit;
