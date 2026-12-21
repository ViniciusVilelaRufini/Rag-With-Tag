-- Tabelas do mecanismo.

create table empresas (
  id   uuid primary key default gen_random_uuid(),
  nome text not null
);

-- Liga cada usuário autenticado a uma empresa.
-- id = auth.uid(): um identificador estável, ao contrário do e-mail.
create table perfis (
  id         uuid primary key,
  empresa_id uuid not null references empresas(id),
  gestor     boolean not null default false
);

-- O acervo: cada linha é um trecho de conhecimento, com dono e etiquetas.
create table base_conhecimento (
  id         uuid primary key default gen_random_uuid(),
  empresa_id uuid not null references empresas(id),
  titulo     text not null,
  conteudo   text not null,
  tags       text[] not null check (cardinality(tags) > 0),
  ativo      boolean not null default true,
  prioridade integer not null default 0
);

-- O item que pergunta: cartão, ticket, chamado, mensagem.
create table cartoes (
  id         uuid primary key default gen_random_uuid(),
  empresa_id uuid not null references empresas(id),
  titulo     text not null,
  tags       text[] not null default '{}'
);

-- Etiquetas sempre em MAIÚSCULAS e sem espaços nas pontas. Sem isso,
-- 'Convenio' e 'CONVENIO' não se cruzam e o trecho some sem dar erro.
create function normalizar_tags() returns trigger
language plpgsql as $$
begin
  new.tags := array(select distinct upper(btrim(t)) from unnest(new.tags) t
                    where btrim(t) <> '' order by 1);
  return new;
end $$;

create trigger base_conhecimento_tags before insert or update on base_conhecimento
  for each row execute function normalizar_tags();
create trigger cartoes_tags before insert or update on cartoes
  for each row execute function normalizar_tags();

-- Com RLS ativa, este é o índice que trabalha: primeiro a empresa, depois as
-- etiquetas. Veja docs/02-como-funciona.md sobre o motivo de não ser um GIN.
create index base_conhecimento_empresa on base_conhecimento (empresa_id) where ativo;
create index cartoes_empresa on cartoes (empresa_id);
