-- Prova o isolamento entre empresas. Cria dados fictícios e desfaz tudo no fim.
-- Rode depois de instalar.sql, de preferência em um projeto de testes.
begin;

insert into rag_empresas (id, nome) values
  ('aaaaaaaa-0000-4000-8000-000000000000', '__teste Alfa'),
  ('bbbbbbbb-0000-4000-8000-000000000000', '__teste Beta');
insert into rag_perfis (id, empresa_id, gestor) values
  ('aaaaaaaa-0000-4000-8000-000000000001', 'aaaaaaaa-0000-4000-8000-000000000000', true),
  ('aaaaaaaa-0000-4000-8000-000000000002', 'aaaaaaaa-0000-4000-8000-000000000000', false),
  ('bbbbbbbb-0000-4000-8000-000000000001', 'bbbbbbbb-0000-4000-8000-000000000000', true);
insert into rag_conhecimento (empresa_id, titulo, conteudo, tags, palavras, ativo) values
  ('aaaaaaaa-0000-4000-8000-000000000000', 'Documentos', 'material da Alfa', '{Convênio}', '{plano de saúde}', true),
  ('aaaaaaaa-0000-4000-8000-000000000000', 'Antigo', 'regra antiga', '{ANTIGO}', '{}', false),
  ('bbbbbbbb-0000-4000-8000-000000000000', 'Documentos', 'material da Beta', '{CONVENIO}', '{}', true);

set local role authenticated;

do $$
declare
  n int; txt text;
  alfa_gestor text := '{"sub":"aaaaaaaa-0000-4000-8000-000000000001","role":"authenticated"}';
  alfa_comum  text := '{"sub":"aaaaaaaa-0000-4000-8000-000000000002","role":"authenticated"}';
  beta        text := '{"sub":"bbbbbbbb-0000-4000-8000-000000000001","role":"authenticated"}';
begin
  -- 1 e 2. A mesma pergunta devolve a cada empresa só o que é dela
  perform set_config('request.jwt.claims', alfa_comum, true);
  select count(*), max(conteudo) into n, txt from rag_buscar('{ convênio }');
  if n <> 1 or txt <> 'material da Alfa' then raise exception 'FALHOU: recorte da Alfa'; end if;
  perform set_config('request.jwt.claims', beta, true);
  select count(*), max(conteudo) into n, txt from rag_buscar('{CONVENIO}');
  if n <> 1 or txt <> 'material da Beta' then raise exception 'FALHOU: recorte da Beta'; end if;

  -- 3. Pedir explicitamente a outra empresa volta vazio
  select count(*) into n from rag_conhecimento where empresa_id = 'aaaaaaaa-0000-4000-8000-000000000000';
  if n <> 0 then raise exception 'FALHOU: leitura cruzada'; end if;

  -- 4. Tema inexistente e tema inativo voltam vazios
  perform set_config('request.jwt.claims', alfa_gestor, true);
  select count(*) into n from rag_buscar('{FUTEBOL,ANTIGO}');
  if n <> 0 then raise exception 'FALHOU: tema inexistente ou inativo'; end if;

  -- 5. Gravar em nome da outra empresa é recusado
  begin
    insert into rag_conhecimento (empresa_id, titulo, conteudo, tags)
    values ('bbbbbbbb-0000-4000-8000-000000000000', 'x', 'x', '{X}');
    raise exception 'FALHOU: gravação cruzada';
  exception when insufficient_privilege then null; end;

  -- 6. Trocar a própria empresa é recusado
  begin
    update rag_perfis set empresa_id = 'bbbbbbbb-0000-4000-8000-000000000000';
    raise exception 'FALHOU: usuário trocou de empresa';
  exception when insufficient_privilege then null; end;

  -- 7. Usuário comum não vincula ninguém
  begin
    perform rag_privado.vincular('x', 'y', true);
    raise exception 'FALHOU: usuário comum usou a função administrativa';
  exception when insufficient_privilege then null; end;

  -- 8. Quem não é gestor não altera o acervo
  perform set_config('request.jwt.claims', alfa_comum, true);
  update rag_conhecimento set conteudo = 'adulterado';
  get diagnostics n = row_count;
  if n <> 0 then raise exception 'FALHOU: usuário comum alterou o acervo'; end if;

  -- 9. Usuário sem empresa não vê nada
  perform set_config('request.jwt.claims', '{"sub":"cccccccc-0000-4000-8000-000000000001"}', true);
  select count(*) into n from rag_conhecimento;
  if n <> 0 then raise exception 'FALHOU: usuário sem empresa leu o acervo'; end if;

  -- 10. A pergunta encontra o tema por palavra relacionada, sem etiqueta
  perform set_config('request.jwt.claims', alfa_comum, true);
  select count(*), max(conteudo) into n, txt from rag_perguntar('Vocês aceitam PLANOS de Saude?');
  if n <> 1 or txt <> 'material da Alfa' then raise exception 'FALHOU: pergunta sem etiqueta'; end if;

  -- 11. A mesma frase não encontra nada na Beta, que não tem essa palavra
  perform set_config('request.jwt.claims', beta, true);
  select count(*) into n from rag_perguntar('Vocês aceitam planos de saúde?');
  if n <> 0 then raise exception 'FALHOU: tema de outra empresa'; end if;

  -- 12. Sem tema: anotada uma vez, contada duas, visível só ao gestor da mesma empresa
  perform set_config('request.jwt.claims', alfa_comum, true);
  perform rag_perguntar('Tem estacionamento?');
  perform rag_perguntar('tem  ESTACIONAMENTOS');
  select count(*) into n from rag_sem_resposta;
  if n <> 0 then raise exception 'FALHOU: usuário comum leu as perguntas'; end if;
  perform set_config('request.jwt.claims', alfa_gestor, true);
  select count(*), max(vezes)::text into n, txt from rag_sem_resposta;
  if n <> 1 or txt <> '2' then raise exception 'FALHOU: perguntas sem resposta'; end if;

  -- 13. Ninguém grava direto na lista
  begin
    insert into rag_sem_resposta (empresa_id, chave, pergunta) values ('bbbbbbbb-0000-4000-8000-000000000000', 'x', 'x');
    raise exception 'FALHOU: gravação direta em rag_sem_resposta';
  exception when insufficient_privilege then null; end;

  -- 14. A expressão inteira vem antes da palavra solta
  insert into rag_conhecimento (empresa_id, titulo, conteudo, tags, palavras) values
    ('aaaaaaaa-0000-4000-8000-000000000000', 'A pagamento', 'x', '{X}', '{dinheiro}'),
    ('aaaaaaaa-0000-4000-8000-000000000000', 'B reembolso', 'x', '{X}', '{dinheiro de volta}');
  select (array_agg(titulo))[1], count(*) into txt, n from rag_perguntar('quero meu dinheiro de volta');
  if n <> 2 or txt <> 'B reembolso' then raise exception 'FALHOU: ordem das expressões'; end if;

  -- 15. Sem etiqueta nem palavra, o título encontra; palavra genérica e tema inativo, não
  insert into rag_conhecimento (empresa_id, titulo, conteudo, tags, ativo) values
    ('aaaaaaaa-0000-4000-8000-000000000000', 'Troca de produto', 'troca', '{X}', true),
    ('aaaaaaaa-0000-4000-8000-000000000000', 'Prazo de garantia', 'garantia', '{X}', false);
  select count(*), max(conteudo) into n, txt from rag_perguntar('como funcionam as trocas?');
  if n <> 1 or txt <> 'troca' then raise exception 'FALHOU: busca pelo título'; end if;
  select count(*) into n from rag_perguntar('qual o prazo do processo?');
  if n <> 0 then raise exception 'FALHOU: palavra genérica trouxe tema'; end if;
  select count(*) into n from rag_perguntar('tem garantia?');
  if n <> 0 then raise exception 'FALHOU: título de tema inativo'; end if;

  -- 16. Tema que só repete parte dos motivos de outro fica de fora
  insert into rag_conhecimento (empresa_id, titulo, conteudo, tags, palavras) values
    ('aaaaaaaa-0000-4000-8000-000000000000', 'Dado pessoal', 'x', '{LGPD}', '{}'),
    ('aaaaaaaa-0000-4000-8000-000000000000', 'Vazamento', 'x', '{LGPD}', '{vazamento de dados}');
  select max(titulo), count(*) into txt, n from rag_perguntar('o que a LGPD diz sobre vazamento de dados?');
  if n <> 1 or txt <> 'Vazamento' then raise exception 'FALHOU: tema que não acrescenta nada'; end if;
end $$;

reset role;
select 'TODOS OS TESTES PASSARAM' as resultado;
rollback;
