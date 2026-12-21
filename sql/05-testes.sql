-- Prova o isolamento. Qualquer falha interrompe com erro. Nada fica gravado.
-- Depende dos dados de 04-dados-exemplo.sql.
begin;

create function pg_temp.entrar(usuario text) returns void language sql as $$
  select set_config('request.jwt.claims', json_build_object('sub', usuario)::text, true)
$$;

set local role authenticated;

do $$
declare n int; txt text;
begin
  -- 1. O recorte traz só o tema pedido, e só da própria empresa
  perform pg_temp.entrar('aaaaaaaa-0000-0000-0000-000000000002');
  select count(*), max(conteudo) into n, txt from recuperar_conhecimento('{convenio}');
  assert n = 1 and txt like 'Levar carteirinha%', 'recorte da Alfa';

  -- 2. A MESMA pergunta, feita pela Beta, traz o material da Beta
  perform pg_temp.entrar('bbbbbbbb-0000-0000-0000-000000000001');
  select count(*), max(conteudo) into n, txt from recuperar_conhecimento('{CONVENIO}');
  assert n = 1 and txt like 'Na Beta%', 'recorte da Beta';

  -- 3. Pedir explicitamente a outra empresa volta vazio
  select count(*) into n from base_conhecimento
   where empresa_id = 'aaaaaaaa-0000-0000-0000-000000000000';
  assert n = 0, 'leitura cruzada';

  -- 4. Tema inexistente e tema inativo voltam vazios
  perform pg_temp.entrar('aaaaaaaa-0000-0000-0000-000000000001');
  select count(*) into n from recuperar_conhecimento('{FUTEBOL}');        assert n = 0, 'tema inexistente';
  select count(*) into n from recuperar_conhecimento('{ESTACIONAMENTO}'); assert n = 0, 'tema inativo';

  -- 5. Gravar conhecimento em nome da outra empresa é recusado
  begin
    insert into base_conhecimento (empresa_id, titulo, conteudo, tags)
    values ('bbbbbbbb-0000-0000-0000-000000000000', 'x', 'x', '{CONVENIO}');
    raise exception 'FALHOU: gravação cruzada aceita';
  exception when insufficient_privilege then null; end;

  -- 6. Mudar a própria empresa no perfil é recusado
  begin
    update perfis set empresa_id = 'bbbbbbbb-0000-0000-0000-000000000000';
    raise exception 'FALHOU: usuário trocou de empresa';
  exception when insufficient_privilege then null; end;

  -- 7. Quem não é gestor não altera o acervo
  perform pg_temp.entrar('aaaaaaaa-0000-0000-0000-000000000002');
  update base_conhecimento set conteudo = 'adulterado';
  get diagnostics n = row_count;
  assert n = 0, 'operador alterou o acervo';

  -- 8. Sem usuário identificado, nada é visível
  perform set_config('request.jwt.claims', '', true);
  select count(*) into n from base_conhecimento; assert n = 0, 'anônimo leu o acervo';

  raise notice 'TODOS OS TESTES PASSARAM';
end $$;

rollback;
