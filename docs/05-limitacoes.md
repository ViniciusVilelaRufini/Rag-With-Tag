# 5. Limitações

**A qualidade depende de quem etiqueta.** Procedimento mal escrito gera resposta ruim. Etiqueta errada ou tema esquecido como inativo gera recusa indevida.

**Sem IA, a busca conhece poucos sinônimos.** Ela reconhece variações da mesma palavra e uma lista curta de sinônimos comuns. "Plano de saúde" só encontra `CONVENIO` se estiver nas palavras relacionadas ou no título do tema, ou com uma IA ligada. Na [medição](../README.md#quanto-economiza), 6 de 20 perguntas de prova ainda não chegaram ao tema certo.

**O modelo ainda pode errar.** O recorte reduz a chance de invenção, mas o modelo pode interpretar mal o trecho que recebeu. Em áreas sensíveis, mantenha uma pessoa revisando.

**Texto do acervo entra no prompt.** Quem edita o acervo pode influenciar o modelo. Por isso, só gestores o alteram.

**No chat do painel, a IA pode ir além dos temas.** A resposta vem marcada, mas a marca é a própria IA que informa e pode errar. Para respostas só com o que a empresa escreveu, [desligue em Configurações](usar-o-painel.md#quando-os-temas-não-bastam).

**Dados saem para o provedor do modelo.** O trecho e a pergunta são enviados a ele. Com dado pessoal, sobretudo de saúde, avalie a LGPD: base legal, contrato com o provedor e envio do mínimo necessário. Este repositório não resolve essa parte.

**No painel, a separação depende do computador.** Cada empresa tem senhas e chaves próprias, mas as pastas ficam na mesma máquina, sem criptografia: quem usa o computador abre tudo. Para hospedar muitos clientes, use o SQL, em que o banco faz a separação.

**Uma continuação pode não ser entendida.** No chat do painel, "e o prazo?" continua o tema aberto. Sem IA, ele só mostra a parte do texto que fala disso; não resume nem explica de outro jeito. Pela API, o tema é escolhido pela última pergunta.

**O aprendizado depende de quem confirma.** Se a equipe apontar o tema errado três vezes, ele aprende errado, até alguém avisar que não ajudou ou o gestor desfazer. Só o painel e a API aprendem; a integração por SQL, não. O mesmo vale para a conversa entre temas vizinhos, que existe no painel, na API e no conector.

**Palavra comum traz tema demais.** Uma palavra relacionada como "consulta" aparece em quase toda pergunta. Prefira termos específicos.

**O setor depende da etiqueta.** Tema sem etiqueta de setor é de todos, e trocar a etiqueta muda quem o vê. O conector do Claude neste computador mostra todos os temas, porque quem o liga é o gestor. No SQL, a RLS separa empresas, não setores: para restringir por cargo, acrescente essa regra à política de leitura.

**Os números são estimativas.** A redução de 87,5% em tokens vem do trabalho de origem, que a apresenta como estimada, e não foi medida com este código.

[← ChatGPT e Claude](04-chatgpt-e-claude.md) · [Início](../README.md)
