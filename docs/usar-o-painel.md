# Usar o painel no dia a dia

## Primeira semana

1. Apague os temas de exemplo e cadastre os 10 assuntos que a equipe mais pergunta. Já tem uma lista? Em **Temas → Importar planilha**, baixe o modelo, preencha no Excel e salve como CSV.
2. Em **Configurações**, crie a senha da equipe e marque **Permitir acesso de outros computadores da rede**. O painel mostra o endereço para abrir nos outros computadores.
3. Uma vez por semana, abra **Sem resposta** e crie os temas que faltam. A pergunta sai da lista quando o tema passa a respondê-la.

## Como escrever um bom tema

| Campo | Dica |
|---|---|
| **Título** | Como você chamaria o assunto: "Prazo de reembolso" |
| **Etiquetas** | Uma ou duas, curtas. Reaproveite as que já existem. |
| **Palavras relacionadas** | Como o cliente fala: "devolução, dinheiro de volta, nota fiscal". **É o campo que mais melhora o resultado.** |
| **Procedimento** | Curto e completo, com prazos e exceções |

Um assunto que não vale mais? Desmarque **Ativo** em vez de apagar.

## O caderno de temas

A aba **Temas** é o caderno da empresa. Só o gestor escreve nele.

| Quero | Como |
|---|---|
| Formatar o texto | Use os botões acima do texto: título, negrito, lista, passos. Ao lado, aparece como vai ficar. |
| Ligar um tema a outro | Escreva `[[` e escolha o tema na lista. Se ele mudar de título, a ligação acompanha. |
| Criar o tema que falta | Escreva `[[Nome do tema]]`. Na leitura, ele aparece em laranja: clique para criar. |
| Saber quem fala deste tema | Veja **Citado em**, no fim do tema |
| Ver tudo de uma vez | **Ver o mapa**. As linhas laranja são ligações entre temas. |
| Desfazer uma mudança | **Versões anteriores**, no tema aberto. Mostra até 20. |

Trocou de aba sem salvar? O texto volta quando você abrir o tema de novo, enquanto a página não for fechada ou recarregada.

As ligações servem para quem lê o caderno. A pergunta continua trazendo só o tema que bate com ela, sem puxar os ligados.

Cada tema é um arquivo `.md` em `empresas/<nome-da-empresa>`. Um arquivo sem etiqueta não é usado: aparece em **Precisam de conserto**, no começo da lista.

## Os procedimentos já estão em outro sistema?

Não precisa copiar. O painel lê a API desse sistema e mantém os temas atualizados: [como ligar](integrar-crm.md#b-o-painel-busca-no-sistema).

## Várias empresas

Em **Configurações → Cadastrar outra empresa**, no computador do programa. A partir da segunda, a tela de entrada pede também o nome da empresa.

Todos os dados ficam no mesmo computador: quem mexe nele consegue abrir as pastas de todas. A separação vale para quem entra pelo painel ou por uma chave.

## Quadro de tarefas

Na aba **Quadro**, a equipe cria tarefas e acompanha o andamento de todos.

- **Mover:** arraste o cartão ou use o botão **Começar**, **Concluir** ou **Reabrir**. No celular, use os botões.
- **Procedimento:** abra o cartão para ver como a empresa faz aquilo. O painel descobre pelo texto da tarefa. Se vier o errado, escreva a etiqueta certa no cartão.
- **Sem procedimento?** O gestor cadastra o tema a partir do próprio cartão, e ele passa a aparecer nos outros parecidos.
- **Atualização:** o que os outros mudam aparece em até 5 segundos.
- **Concluídas:** saem da tela depois de 30 dias, mas continuam guardadas em `dados/<empresa>/quadro.db`.

Como a equipe usa uma senha só, o quadro não registra quem moveu cada cartão. **Quem faz** é um texto livre. Evite escrever dados pessoais de clientes nas tarefas.

## Quem pode o quê

| | Gestor | Equipe |
|---|---|---|
| Perguntar e avisar que não ajudou | Sim | Sim |
| Criar, editar e mover tarefas | Sim | Sim |
| Apagar tarefas | Sim | Não |
| Temas, perguntas sem resposta, chaves e configurações | Sim | Não |
| Cadastrar empresa e liberar a rede | Só no computador do programa | Não |

## Ligar uma IA (opcional)

Em **Configurações → Inteligência artificial**, escolha o serviço, cole a chave de API, clique em **Ver modelos disponíveis**, escolha um e salve. O painel testa antes de guardar.

A chave é criada no site do serviço, que cobra pelo uso. Ela é diferente da assinatura do ChatGPT ou do Claude. O **Ollama** roda no próprio computador, sem custo por uso e sem enviar dados para fora, mas exige uma máquina boa.

Com IA, se nenhuma palavra bater, ela escolhe a etiqueta vendo só a lista de etiquetas e títulos. O texto dos procedimentos só é enviado depois disso, e só o dos temas escolhidos.

## Problemas comuns

| Problema | Solução |
|---|---|
| O outro computador não abre o painel | O computador principal precisa estar ligado e com o painel aberto. No Windows, permita o Python em **redes privadas** no firewall. Os dois precisam estar na mesma rede. |
| O endereço mudou | O roteador trocou o número do computador. Peça a quem cuida da rede para fixar o IP. |
| Esqueci a senha | Feche o painel, abra o terminal na pasta e rode `python programa/painel.py --nova-senha`. Os temas não são apagados. |
| Apaguei um tema sem querer | As últimas 1.000 cópias ficam em `dados/<empresa>/copias`. |

## Cópia de segurança e atualização

- **Cópia:** guarde as pastas `empresas` e `dados`. A `dados` contém a chave de API; não a envie a ninguém.
- **Atualizar:** baixe a versão nova e copie essas duas pastas para dentro dela.

## Segurança

- O acesso pela rede usa HTTP, sem criptografia. Use só na rede da empresa, nunca em Wi-Fi público, e **não** libere a porta 8765 na internet. Para um CRM na nuvem, veja [este guia](integrar-crm.md).
- As senhas não são guardadas em texto. A chave de API fica em `dados/<empresa>/config.json`, neste computador: quem usa o computador pode ler esse arquivo.
- O texto da pergunta só é gravado quando ela fica sem resposta, e é apagado depois de 90 dias. Oriente a equipe a não escrever nome ou documento de clientes nas perguntas.

[← Início](../README.md)
