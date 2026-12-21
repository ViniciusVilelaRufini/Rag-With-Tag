-- Isolamento entre empresas, garantido pela tabela.

create schema if not exists privado;
grant usage on schema privado to authenticated;

-- Descobre a empresa de quem está logado. Vem do banco, nunca do que o
-- cliente enviou na requisição.
create function privado.empresa_atual() returns uuid
language sql stable security definer set search_path = '' as $$
  select empresa_id from public.perfis where id = auth.uid()
$$;

create function privado.e_gestor() returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce((select gestor from public.perfis where id = auth.uid()), false)
$$;

revoke all on function privado.empresa_atual(), privado.e_gestor() from public;
grant execute on function privado.empresa_atual(), privado.e_gestor() to authenticated;

alter table empresas          enable row level security;
alter table perfis            enable row level security;
alter table base_conhecimento enable row level security;
alter table cartoes           enable row level security;

create policy empresa_propria on empresas for select to authenticated
  using (id = (select privado.empresa_atual()));

-- perfis: SOMENTE leitura. O vínculo usuário-empresa é a raiz de todo o
-- isolamento, então quem está logado não pode alterá-lo. Se precisar deixar o
-- usuário editar nome ou foto, use outra tabela ou GRANT UPDATE por coluna.
create policy perfil_proprio on perfis for select to authenticated
  using (id = (select auth.uid()));

-- Acervo: todos da empresa leem; só o gestor cadastra e altera.
create policy acervo_leitura on base_conhecimento for select to authenticated
  using (empresa_id = (select privado.empresa_atual()));
create policy acervo_insere on base_conhecimento for insert to authenticated
  with check (empresa_id = (select privado.empresa_atual()) and (select privado.e_gestor()));
create policy acervo_altera on base_conhecimento for update to authenticated
  using      (empresa_id = (select privado.empresa_atual()) and (select privado.e_gestor()))
  with check (empresa_id = (select privado.empresa_atual()) and (select privado.e_gestor()));
create policy acervo_apaga on base_conhecimento for delete to authenticated
  using (empresa_id = (select privado.empresa_atual()) and (select privado.e_gestor()));

create policy cartoes_da_empresa on cartoes for all to authenticated
  using      (empresa_id = (select privado.empresa_atual()))
  with check (empresa_id = (select privado.empresa_atual()));

-- Permissões mínimas. A RLS decide QUAIS linhas; o GRANT decide QUAIS operações.
revoke all on empresas, perfis, base_conhecimento, cartoes from public, authenticated;
grant select on empresas, perfis to authenticated;
grant select, insert, update, delete on base_conhecimento, cartoes to authenticated;
