-- O recorte: a única porta entre o acervo e o modelo de linguagem.

-- SECURITY INVOKER: roda com as permissões de quem chama, portanto com a RLS
-- aplicada. NÃO troque para SECURITY DEFINER: isso desligaria o isolamento.
create function recuperar_conhecimento(p_tags text[], p_limite integer default 5)
returns table (titulo text, conteudo text, tags text[])
language sql stable security invoker set search_path = '' as $$
  select b.titulo, b.conteudo, b.tags
  from public.base_conhecimento b
  where b.ativo
    and b.tags && array(select upper(btrim(t)) from unnest(p_tags) t)  -- "&&" = têm etiqueta em comum
  order by b.prioridade desc, b.titulo
  limit least(greatest(p_limite, 0), 20)
$$;

revoke all on function recuperar_conhecimento(text[], integer) from public;
grant execute on function recuperar_conhecimento(text[], integer) to authenticated;
