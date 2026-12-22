# Claude e ChatGPT na internet, com login

Com este conector, a pessoa usa os temas da empresa no Claude ou no ChatGPT, no navegador ou no celular. Ela entra com o usuário dela e só recebe os temas do setor dela.

## Antes de ligar

1. Em **Pessoas**, cadastre quem vai usar. Se algum tema não é para todos, crie os setores primeiro.
2. Instale o `cloudflared`, o programa gratuito que dá um endereço de internet ao computador. No Windows, abra o Terminal e rode `winget install --id Cloudflare.cloudflared`. No Mac, `brew install cloudflared`.
3. Feche e abra o painel.

## Testar em 5 minutos

1. No painel, abra **Onde usar → Claude ou ChatGPT na internet**.
2. Deixe o endereço vazio e clique em **Ligar na internet**.
3. Copie o endereço, que termina em `/mcp`.
4. **No Claude:** em Configurações → Conectores, adicione um conector personalizado, cole o endereço e conecte. **No ChatGPT:** crie um conector com servidor MCP e escolha OAuth. Pode ser preciso ligar o modo de desenvolvedor, e nem todo plano tem.
5. Na página que abrir, entre com o usuário e a senha cadastrados em **Pessoas**.

Este endereço é provisório: muda a cada vez que você liga, e aí é preciso refazer o conector.

## Usar no dia a dia: endereço próprio

É preciso ter um domínio na Cloudflare e um computador que fique ligado.

1. No site da Cloudflare, crie um **túnel** e instale-o neste computador, como a página ensina.
2. No túnel, publique um nome, como `rag.suaempresa.com`, apontando para `http://127.0.0.1:8767`.
3. No painel, em **Onde usar → Claude ou ChatGPT na internet**, escreva `https://rag.suaempresa.com` e ligue.

Em um servidor, sem o painel aberto: `python programa/servidor_web.py --endereco https://rag.suaempresa.com`, com o Python que tem as dependências (`python instalar.py --preparar` cria um em `.venv`). Outro serviço que entregue HTTPS nessa porta também serve.

O conector para quando o painel é fechado. Ao abrir de novo, ligue outra vez.

## O que protege

| Cuidado | Como funciona |
|---|---|
| Só entra quem está cadastrado | A senha geral do gestor e a da equipe não valem na internet |
| Cada um vê o seu setor | O filtro é feito aqui, antes de o texto sair |
| Cortar o acesso | Apagar, desmarcar **Pode entrar** ou trocar a senha vale na consulta seguinte |
| O login só volta para o Claude, o ChatGPT ou um programa do computador da pessoa | Outro site que peça o login é recusado |
| Tentativas de senha | 5 por minuto para cada usuário |
| Acessos guardados | Só um resumo fica em `dados/conector-web.db`, e não serve para entrar |
| O painel | Não fica nesse endereço. Lá só existem o login e as três ferramentas de consulta |

O texto que a pessoa consulta passa a fazer parte da conversa dela no Claude ou no ChatGPT e segue as regras da conta dela. Cortar o acesso não apaga o que já foi lido.

O login, a separação por setor e o corte de acesso são testados automaticamente em Windows, Mac e Linux. A conexão pelas telas do Claude e do ChatGPT não é testada.

[← ChatGPT e Claude](04-chatgpt-e-claude.md) · [Início](../README.md)
