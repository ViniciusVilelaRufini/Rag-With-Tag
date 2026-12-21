-- SOMENTE para PostgreSQL puro (testes na sua máquina).
-- No Supabase, PULE este arquivo: o papel "authenticated" e auth.uid() já existem.

do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then
    create role authenticated nologin;
  end if;
end $$;

create schema if not exists auth;

-- Imita o auth.uid() do Supabase: lê o usuário das claims da sessão.
create or replace function auth.uid() returns uuid
language sql stable as $$
  select (nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub')::uuid
$$;

grant usage on schema auth, public to authenticated;
grant execute on function auth.uid() to authenticated;
