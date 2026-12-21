# Usar o painel no dia a dia

## Primeira semana

1. Cadastre os 10 assuntos que a equipe mais pergunta. Já tem uma lista? Em **Temas → Planilha**, baixe o modelo, preencha no Excel e importe.
2. Em **Configurações**, crie a senha da equipe e marque **Permitir acesso de outros computadores da rede**. O painel mostra o endereço para abrir nos outros computadores.
3. Uma vez por semana, abra **Aprendizado** e crie os temas que faltam. A pergunta sai da lista quando o tema passa a respondê-la.

## Os primeiros temas

O caderno começa **vazio**. Em **Temas**, há três caminhos:

- **Escrever um tema:** comece pela dúvida que a equipe mais tem.
- **Importar uma planilha:** se a empresa já tem uma lista.
- **Ver sugestões da minha área:** o painel usa o ramo que você escreveu no cadastro e mostra temas comuns nele. Marque só os que servem.

As sugestões trazem perguntas, não respostas: "Até quando remarca sem custo?". Cada uma entra como **a preencher** e só vale depois que você escreve como a sua empresa faz.

Há sugestões prontas para clínica, oficina, condomínio, loja, restaurante, escola, salão, academia, contabilidade, imobiliária, hotel, pet shop, tecnologia e obras. Para outros ramos, há temas gerais, e com uma IA ligada o painel também pede sugestões a ela. O ramo pode ser mudado em **Configurações**.

Sua empresa foi criada em uma versão antiga e veio com exemplos? Em **Temas**, clique em **Retirar os exemplos**. O que você editou fica.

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

## Planilha de temas e etiquetas

Em **Temas → Planilha**, clique em **Exportar planilha**. O arquivo `.xlsx` abre no Excel, no Google Planilhas e no LibreOffice e tem duas abas:

- **Temas:** uma linha por tema. Mude o que quiser e acrescente linhas para criar temas. Não mexa na coluna **Código**: é por ela que o painel reconhece o tema quando o título muda.
- **Etiquetas:** todas as etiquetas e quantos temas usam cada uma. Preencha **Novo nome** para trocar a etiqueta em todos os temas de uma vez. Dar o mesmo nome a duas junta as duas.

Para trazer de volta, escolha o arquivo e clique em **Conferir planilha**. O painel mostra o que é novo e o que muda, e só grava quando você confirmar. Se uma linha tiver erro, nada é gravado. Apagar uma linha **não** apaga o tema.

Cada planilha é de uma empresa só. Também dá para importar CSV.

## Os procedimentos já estão em outro sistema?

Não precisa copiar. O painel lê a API desse sistema e mantém os temas atualizados: [como ligar](integrar-crm.md#b-o-painel-busca-no-sistema).

## Várias empresas

Em **Configurações → Cadastrar outra empresa**, no computador do programa. A partir da segunda, a tela de entrada pede também o nome da empresa.

Todos os dados ficam no mesmo computador: quem mexe nele consegue abrir as pastas de todas. A separação vale para quem entra pelo painel ou por uma chave.

## O sistema aprende com o uso

Quando o painel recusa uma pergunta, ele mostra os temas mais parecidos e pergunta: **Era sobre um destes?** A pessoa escolhe, vê o procedimento na hora e o sistema anota.

| O que ensina | Como conta |
|---|---|
| Escolher o tema certo depois de uma recusa | 1 confirmação |
| Clicar em **Ajudou** | 1 confirmação |
| A IA encontrar o tema e responder | 1 confirmação |
| O CRM avisar que a resposta serviu | 1 confirmação ([como enviar](integrar-crm.md#4-conte-se-a-resposta-serviu)) |
| O gestor usar **Já existe um tema** em **Aprendizado** | Aprende na hora |

Com **3 confirmações** para o mesmo tema, as palavras da pergunta viram palavras relacionadas dele. A partir daí a pergunta é respondida sem ajuda e sem gastar com IA.

- **Se aprendeu errado:** com 2 avisos de **Não ajudou**, a palavra aprendida sozinha é retirada e não volta. O gestor também pode clicar em **Desfazer**.
- **O que nunca muda sozinho:** o texto dos temas e as palavras que uma pessoa escreveu.
- **Na dúvida, não aprende:** se a palavra já indica outro tema, ou se as pessoas apontaram temas diferentes, a decisão fica com o gestor.
- **Repetir o clique não adianta:** cada acesso ao painel conta uma vez. Como a senha da equipe é uma só, quem sair e entrar de novo conta outra vez.
- **Prefere decidir tudo?** Desmarque **Aprender sozinho** em **Aprendizado**. As confirmações viram sugestões.

## Quadro de tarefas

Na aba **Quadro**, a equipe cria tarefas e acompanha o andamento de todos, em quatro colunas: **A fazer**, **IA responde**, **Fazendo** e **Feito**.

### A coluna IA responde

Arraste um chamado para ela, ou clique em **IA responde** no cartão. A resposta aparece no próprio cartão, em segundo plano.

1. O painel encontra o procedimento que vale para o chamado e manda à IA **só ele** e o texto do chamado.
2. Uma pessoa confere. **Aprovar** manda para Feito; **Passar para a equipe** manda para Fazendo.
3. Dá para ajustar o texto e usar **Copiar resposta** ao abrir o cartão.

| Situação | O que acontece |
|---|---|
| Nenhum tema cobre o chamado | A IA não inventa: o cartão avisa, e o assunto vai para **Aprendizado** |
| Não há IA ligada | A resposta é o próprio procedimento, sem custo |
| A IA está fora do ar | O cartão avisa, com o botão **Tentar de novo** |
| O chamado foi editado | A IA responde de novo |

**O painel não envia nada ao cliente.** Cada resposta usa a sua chave de API, um chamado por vez. Aprovar também [ensina o sistema](#o-sistema-aprende-com-o-uso).

### O dia a dia

- **Mover:** arraste o cartão ou use o botão **Começar**, **Concluir** ou **Reabrir**. No celular, use os botões.
- **Procedimento:** abra o cartão para ver como a empresa faz aquilo. O painel descobre pelo texto da tarefa. Se vier o errado, escreva a etiqueta certa no cartão.
- **Sem procedimento?** O gestor cadastra o tema a partir do próprio cartão, e ele passa a aparecer nos outros parecidos.
- **Atualização:** o que os outros mudam aparece em até 10 segundos.
- **Concluídas:** saem da tela depois de 30 dias, mas continuam guardadas em `dados/<empresa>/quadro.db`.

Como a equipe usa uma senha só, o quadro não registra quem moveu cada cartão. **Quem faz** é um texto livre. Evite escrever dados pessoais de clientes nas tarefas: na coluna **IA responde**, o texto do chamado vai para o serviço de IA.

## Quem pode o quê

| | Gestor | Equipe |
|---|---|---|
| Perguntar e avisar que não ajudou | Sim | Sim |
| Criar, editar e mover tarefas, aprovar respostas da IA | Sim | Sim |
| Apagar tarefas | Sim | Não |
| Temas, planilha, aprendizado, chaves e configurações | Sim | Não |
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
- **Atualizar:** baixe a versão nova e copie essas duas pastas para dentro dela. Ao abrir, ela toma o lugar da que estiver rodando. Se aparecer "Coluna desconhecida" ou outro erro estranho depois de atualizar, há uma janela preta antiga aberta: feche todas e abra o painel de novo.

## Segurança

- O acesso pela rede usa HTTP, sem criptografia. Use só na rede da empresa, nunca em Wi-Fi público, e **não** libere a porta 8765 na internet. Para um CRM na nuvem, veja [este guia](integrar-crm.md).
- As senhas não são guardadas em texto. A chave de API fica em `dados/<empresa>/config.json`, neste computador: quem usa o computador pode ler esse arquivo.
- O texto da pergunta só é gravado quando ela fica sem resposta, e é apagado depois de 90 dias. Oriente a equipe a não escrever nome ou documento de clientes nas perguntas.

[← Início](../README.md)
