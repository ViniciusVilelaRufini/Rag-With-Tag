# Usar o painel no dia a dia

## Primeira semana

1. Cadastre os 10 assuntos que a equipe mais pergunta. Já tem uma lista? Em **Temas → Importar planilha**, baixe o modelo, preencha no Excel e salve como CSV.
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

## Quem pode o quê

| | Gestor | Equipe |
|---|---|---|
| Perguntar e avisar que não ajudou | Sim | Sim |
| Temas, perguntas sem resposta e configurações | Sim | Não |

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
| Quero recuperar um tema antigo | As últimas 30 versões ficam em `dados/copias`. |

## Cópia de segurança e atualização

- **Cópia:** guarde as pastas `acervo` e `dados`. A `dados` contém a chave de API; não a envie a ninguém.
- **Atualizar:** baixe a versão nova e copie essas duas pastas para dentro dela.

## Segurança

- O acesso pela rede usa HTTP, sem criptografia. Use só na rede da empresa, nunca em Wi-Fi público, e **não** libere a porta na internet.
- As senhas não são guardadas em texto. A chave de API fica em `dados/config.json`, neste computador: quem usa o computador pode ler esse arquivo.
- O texto da pergunta só é gravado quando ela fica sem resposta, e é apagado depois de 90 dias. Oriente a equipe a não escrever nome ou documento de clientes nas perguntas.

[← Início](../README.md)
