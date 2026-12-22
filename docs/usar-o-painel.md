# Usar o painel no dia a dia

## Primeira semana

1. Cadastre os 10 assuntos que a equipe mais pergunta. Já tem uma lista? Em **Temas → Planilha**, baixe o modelo, preencha no Excel e importe.
2. Em **Pessoas**, cadastre a equipe. Em **Configurações**, marque **Permitir acesso de outros computadores da rede**. O painel mostra o endereço para abrir nos outros computadores.
3. Uma vez por semana, abra **Aprendizado** e crie os temas que faltam. A pergunta sai da lista quando o tema passa a respondê-la.

## Os primeiros temas

Em **Temas**, há três caminhos:

- **Escrever um tema:** comece pela dúvida que a equipe mais tem.
- **Importar uma planilha:** se a empresa já tem uma lista.
- **Pedir ideias à IA:** aparece quando há uma IA ligada. Ela sugere assuntos para o ramo da empresa, só com as perguntas a responder. Cada um entra como **a preencher** e só vale depois que você escreve a resposta.

## Temas prontos

O caderno já vem com dois conjuntos, e cada tema mostra a fonte:

| Conjunto | O que tem |
|---|---|
| **LGPD** (11 temas) | O que é dado pessoal, quando pode usar, consentimento, pedidos do cliente, crianças, vazamento, prazo de guarda, multas e cuidados do dia a dia. Resumo da lei, com os artigos citados. |
| **Receita Federal** (3 temas) | Um para cada [repositório aberto da Receita](https://github.com/ReceitaFederal): calculadora da Reforma Tributária no regime regular, no Simples Nacional e PDF da nota de serviço (DANFSe). Explicam para que serve cada programa e como instalar; não fazem o cálculo. |

- **Não quer usar?** Clique em **Desligar**, em **Temas → Temas prontos**. Os que a sua empresa mudou ficam.
- **Mudou o texto de um tema?** Ele passa a ser da empresa. Os que você não mudou recebem o texto novo quando o programa é atualizado.
- **Comece pelo tema Encarregado de dados (DPO):** escreva nele o nome e o e-mail do responsável na sua empresa.
- São resumos, conferidos em 21/12/2026. Não substituem o advogado nem o contador.

Empresas criadas em versões antigas recebem os temas prontos ao abrir o painel, e os exemplos que vinham junto saem sozinhos. O que você editou fica.

## Conversar

**Perguntar** é um chat. Escreva a dúvida e continue: "e qual o prazo?" segue no mesmo tema; citar outro assunto muda de tema.

- **À esquerda, as conversas.** Ficam guardadas até você apagar, no máximo 200, e só você as vê. Quem entra com a senha geral da equipe tem a conversa só enquanto está dentro.
- **À direita, as gavetas.** Cada etiqueta é uma gaveta. A da resposta abre sozinha; você também pode abrir um tema direto, sem perguntar. Isso não ensina nada ao sistema.
- **Um cartão do quadro entra na conversa.** À direita, troque **Gavetas** por **Quadro** e arraste o cartão, ou clique nele. No Quadro, o botão **Conversar** faz o mesmo. Envie vazio para saber como resolver, ou diga o que quer. **Guardar no cartão** leva a resposta de volta.
- **Com IA**, dá para pedir resumo, explicação de outro jeito ou um texto pronto para enviar. Cada mensagem leva as anteriores, então conversas longas gastam mais. **Sem IA**, a continuação mostra a parte do tema que fala do que você perguntou.
- **"Fale mais" ou "o que você sabe?"** mostram outros temas e etiquetas para continuar.
- **Imagens.** Cole um print com Ctrl+V, arraste a imagem ou use o botão **Imagem**: até 4 por mensagem. Precisa de uma IA que leia imagens. Elas ficam no computador da empresa, só você as vê, e somem com a conversa.
- **Links e fotos.** Peça "me mande os links" ou use **Buscar na internet** em uma resposta. As páginas aparecem com nome, endereço e, quando o site permite, a foto. Por enquanto, só com a IA da Claude.

### Quando os temas não bastam

Com uma IA ligada, o chat responde mesmo assim e marca de onde veio: **Dos temas da empresa**, **Dos temas e de fora** ou **Fora dos temas da empresa**. O que vem de fora não é regra da empresa: confira antes de usar. A pergunta sem tema continua indo para **Aprendizado**.

O gestor desliga isso em **Configurações → Inteligência artificial**: uma opção para responder além dos temas, outra para pesquisar na internet. Desligado, ou sem IA, o que não está cadastrado é recusado.

- **Custo:** a Anthropic cobra US$ 10 a cada mil buscas, além dos tokens. Cada pergunta usa até 4. Imagens gastam mais tokens que texto.
- **Dados:** a imagem inteira vai para o serviço de IA. Cubra dados pessoais antes de colar. A IA é orientada a não pôr dados de pessoas nas buscas, mas isso é uma instrução, não uma trava.
- **Só vale no chat do painel.** O quadro, a API, o CRM e os conectores continuam respondendo só com os temas.

## Contratos e SLA

Em **Temas → Contratos e SLA**, cadastre o contrato de cada cliente. Com uma IA ligada, escolha o arquivo (PDF com a Claude, Word ou texto) e ela preenche os campos. **Confira tudo antes de salvar:** a IA pode errar ou deixar algo de fora. O arquivo não fica guardado aqui, mas é enviado inteiro ao serviço de IA.

O que o painel faz com ele:

- **Avisa o vencimento.** O número em **Temas** e a faixa no **Quadro** mostram os contratos vencidos ou perto de vencer. Você escolhe com quantos dias de antecedência.
- **Conta o SLA.** O cartão do cliente mostra até quando começar e até quando resolver, em horas corridas ou no horário comercial. A conta parte da criação do cartão; **Fazendo** marca o começo e **Feito**, o fim. Feriados não são descontados.
- **Confere o que vai ser feito.** Com IA, cada cartão novo é comparado com as cláusulas, e o aviso diz qual pode ser quebrada, por quê e como evitar. Abra o cartão e escreva **O que você vai fazer** para uma conferência mais precisa. Sem IA, o painel mostra as cláusulas que falam do assunto.

O painel avisa, mas não impede. A conferência não substitui a leitura do contrato nem um advogado.

- **Como o cartão acha o contrato:** pelo nome do cliente no título ou nos detalhes. "Boa Vista" basta para "Residencial Boa Vista". Se não achar, ou se dois clientes forem citados, escolha no próprio cartão.
- **Custo:** uma consulta à IA por cartão com contrato, e outra se o texto do cartão ou as cláusulas mudarem.
- **Quem vê:** o contrato é um tema com a etiqueta CONTRATO. Todos da equipe veem as cláusulas no cartão, a não ser que você ponha a etiqueta de um [setor](#pessoas-e-setores).

## Pessoas e setores

Em **Pessoas**, cada um ganha usuário, senha e um papel: equipe ou gestor.

O **setor** é dono de algumas etiquetas. O tema com uma delas só aparece para quem é do setor e para os gestores. Vale nas perguntas, nas gavetas, no quadro e no [Claude ou ChatGPT na internet](conector-na-internet.md).

| Tema | Quem vê |
|---|---|
| Sem etiqueta de setor | Todos |
| Com etiqueta de um setor | O setor e os gestores |
| Com etiquetas de dois setores | Os dois e os gestores |

- Ao escrever um tema, o painel mostra **Quem vê este tema**.
- Pergunta sobre um tema de outro setor é recusada como qualquer outra. O gestor a encontra em **Aprendizado**, marcada como "tema de outro setor".
- Apagar um setor deixa os temas dele abertos a todos. O painel avisa antes.
- A pessoa troca a própria senha clicando no nome dela, no alto.
- Ao gerar uma chave para outro sistema, escolha o que ele pode ver.

## Como escrever um bom tema

| Campo | Dica |
|---|---|
| **1. Qual é o assunto?** | O título, como você chamaria: "Prazo de reembolso" |
| **2. O que responder?** | Curto e completo, com prazos e exceções. É este texto que vira a resposta. |
| **3. Etiqueta** | Uma ou duas, curtas. Reaproveite as que já existem. |
| **4. De que outros jeitos perguntam?** | As palavras relacionadas, como o cliente fala: "devolução, dinheiro de volta". **É o campo que mais melhora o resultado.** |

Antes de salvar, use **Teste uma pergunta**: escreva como o cliente perguntaria e veja se ela chega no tema. Se não chegar, o painel oferece as palavras que faltam; um clique acrescenta.

Um assunto que não vale mais? Desmarque **Ativo** em vez de apagar.

## O caderno de temas

A aba **Temas** é o caderno da empresa. Só o gestor escreve nele.

| Quero | Como |
|---|---|
| Formatar o texto | Use os botões acima do texto: título, negrito, lista, passos. Ao lado, aparece como vai ficar. |
| Ligar um tema a outro | Escreva `[[` e escolha o tema na lista. Se ele mudar de título, a ligação acompanha. |
| Criar o tema que falta | Escreva `[[Nome do tema]]`. Na leitura, ele aparece em laranja: clique para criar. |
| Saber quem fala deste tema | Veja **Citado em**, no fim do tema |
| Ver tudo de uma vez | **Ver o mapa**. Em **Cartões**, há um bloco por etiqueta com o nome de todos os temas; passe o mouse em um com borda azul para ver as ligações. **Teia** mostra o desenho com linhas. |
| Desfazer uma mudança | **Versões anteriores**, no tema aberto. Mostra até 20. |

Trocou de aba sem salvar? O texto volta quando você abrir o tema de novo, enquanto a página não for fechada ou recarregada.

### Os temas conversam pelas etiquetas

Dois temas com uma etiqueta em comum são vizinhos. Quanto mais rara a etiqueta, mais próximos; uma ligação `[[escrita]]` por você vale mais que qualquer etiqueta. Isso aparece em três lugares:

- **No tema:** **Conversa com** mostra os vizinhos e por qual etiqueta.
- **Na resposta:** **Veja também** traz até 3 vizinhos, para abrir se precisar.
- **Na IA:** se o tema encontrado não bastar para responder, ela tenta mais uma vez, agora com os vizinhos. É um segundo uso da IA, só nesses casos.

A primeira resposta continua usando só o tema que bate com a pergunta. Para a conversa ser boa, dê a cada tema a etiqueta da área e uma ou duas do assunto: `CONTROLE_DE_ACESSO, VISITANTE`. Se todos tiverem só a etiqueta da área, todos ficam vizinhos de todos.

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

Quando o painel recusa uma pergunta, ele mostra os temas mais parecidos e pergunta: **Era sobre um destes?** A pessoa escolhe, vê o procedimento na hora e o sistema anota. Quando a resposta vem errada, **Não ajudou** faz a mesma pergunta. Se o certo não estiver entre as opções, use **Outro tema**.

| O que ensina | Como conta |
|---|---|
| O gestor escolher o tema certo ou clicar em **Ajudou** | Aprende na hora |
| A equipe escolher o tema certo | 1 confirmação |
| A equipe clicar em **Ajudou** | 1 confirmação |
| A IA encontrar o tema e responder | 1 confirmação |
| O CRM avisar que a resposta serviu | 1 confirmação ([como enviar](integrar-crm.md#4-conte-se-a-resposta-serviu)) |
| O gestor usar **Já existe um tema** em **Aprendizado** | Aprende na hora |

Com **3 confirmações** para o mesmo tema, as palavras da pergunta viram palavras relacionadas dele. A partir daí a pergunta é respondida sem ajuda e sem gastar com IA.

- **Se aprendeu errado:** com 1 aviso de **Não ajudou** do gestor, ou 2 da equipe, a palavra aprendida sozinha é retirada e não volta. O gestor também pode clicar em **Desfazer**.
- **O que nunca muda sozinho:** o texto dos temas e as palavras que uma pessoa escreveu.
- **Na dúvida, não aprende:** se a palavra é comum demais ("hora", "sábado"), aparece em muitos temas, já indica outro tema, ou se as pessoas apontaram temas diferentes, a decisão fica com o gestor.
- **Repetir o clique não adianta:** cada pessoa cadastrada conta uma vez. Com a senha geral da equipe, quem sair e entrar de novo conta outra vez.
- **Prefere decidir tudo?** Desmarque **Aprender sozinho** em **Aprendizado**. As confirmações viram sugestões.

## Quadro de tarefas

Na aba **Quadro**, a equipe cria tarefas e acompanha o andamento de todos, em quatro colunas: **A fazer**, **IA responde**, **Fazendo** e **Feito**. Cada coluna rola sozinha. Os botões do cartão aparecem ao passar o mouse; no celular, ficam sempre à vista.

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

O quadro não registra quem moveu cada cartão. **Quem faz** é um texto livre. Evite escrever dados pessoais de clientes nas tarefas: na coluna **IA responde**, o texto do chamado vai para o serviço de IA.

## Quem pode o quê

| | Gestor | Equipe |
|---|---|---|
| Perguntar e avisar que não ajudou | Sim | Sim |
| Criar, editar e mover tarefas, aprovar respostas da IA | Sim | Sim |
| Apagar tarefas | Sim | Não |
| Ver temas de um setor | Todos | Só do próprio setor |
| Pessoas, setores, temas, planilha, aprendizado, chaves e configurações | Sim | Não |
| Cadastrar empresa, liberar a rede e ligar o conector na internet | Só no computador do programa | Não |

## Ligar uma IA (opcional)

Em **Configurações → Inteligência artificial**, clique em **Ligar uma IA** e siga os três passos: escolha o serviço, cole a chave de API e escolha o modelo. Há um link para a página em que cada serviço cria a chave. O painel testa antes de ligar e mostra o serviço, o modelo e o último teste. Para sair, **Desligar IA** apaga a chave deste computador.

A API é cobrada à parte: a assinatura do ChatGPT ou do Claude não inclui esse uso.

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
- As perguntas ficam nas conversas de quem as fez, em `dados/<empresa>/conversas.db`, até a pessoa apagar. As que ficam sem resposta também vão para o gestor, por 90 dias. Oriente a equipe a não escrever nome ou documento de clientes nas perguntas.

[← Início](../README.md)
