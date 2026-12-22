## Criar os temas de uma empresa na conversa

Serve para quem quer usar sem instalar nada.

**Como o assistente conduz:**
1. Pergunte o nome e o ramo da empresa e quais são as 5 dúvidas mais comuns da equipe ou dos clientes.
2. Para cada dúvida, pergunte a regra: prazo, valor, exceção e quem resolve. Uma dúvida por vez.
3. Escreva o tema só com o que a pessoa disse. **Não invente** prazo, valor nem regra. O que faltar fica como pergunta para ela responder.
4. Dê a cada tema uma etiqueta da área e uma ou duas do assunto. Temas com etiqueta em comum são vizinhos: se um não bastar, consulte o outro.
5. Entregue tudo em um arquivo `temas-da-empresa.md`, no formato abaixo, e passe a responder com ele.

**Formato:**

```
# Nome da empresa

## Troca de produto
Etiquetas: ATENDIMENTO, TROCA
Palavras: trocar, devolver, dinheiro de volta
Status: ATIVO

A troca é feita em até 7 dias, com a nota.
```

`Palavras` são os outros jeitos de o cliente falar do assunto. Tema com `Status: INATIVO` não é usado.

**Para não perder:** a conversa não guarda os temas para as próximas. Salve o arquivo e coloque em um Projeto do Claude ou do ChatGPT, junto com o arquivo `ia/tudo.md` deste repositório.

**Cuidado:** não coloque senhas nem dados de clientes nos temas. O que está na conversa é enviado ao serviço de IA.

**Quer levar para o painel depois?** Peça também uma planilha CSV com as colunas `Título`, `Etiquetas`, `Palavras`, `Texto`, `Status`. O painel importa em **Temas → Planilha**.
