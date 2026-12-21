-- Dados fictícios: duas empresas com um tema de MESMO nome, de propósito.

insert into empresas (id, nome) values
  ('aaaaaaaa-0000-0000-0000-000000000000', 'Clínica Alfa'),
  ('bbbbbbbb-0000-0000-0000-000000000000', 'Clínica Beta');

insert into perfis (id, empresa_id, gestor) values
  ('aaaaaaaa-0000-0000-0000-000000000001', 'aaaaaaaa-0000-0000-0000-000000000000', true),
  ('aaaaaaaa-0000-0000-0000-000000000002', 'aaaaaaaa-0000-0000-0000-000000000000', false),
  ('bbbbbbbb-0000-0000-0000-000000000001', 'bbbbbbbb-0000-0000-0000-000000000000', true);

insert into base_conhecimento (empresa_id, titulo, conteudo, tags, ativo) values
  ('aaaaaaaa-0000-0000-0000-000000000000', 'Documentos para convênio',
   'Levar carteirinha, documento com foto, CPF, pedido médico e guia autorizada.',
   '{PROCEDIMENTO, convenio}', true),
  ('aaaaaaaa-0000-0000-0000-000000000000', 'Prazo de reembolso',
   'O reembolso é pago em até 30 dias.', '{FINANCEIRO}', true),
  ('aaaaaaaa-0000-0000-0000-000000000000', 'Estacionamento (regra antiga)',
   'Estacionamento gratuito.', '{ESTACIONAMENTO}', false),
  ('bbbbbbbb-0000-0000-0000-000000000000', 'Documentos para convênio',
   'Na Beta basta a carteirinha digital.', '{CONVENIO}', true);
