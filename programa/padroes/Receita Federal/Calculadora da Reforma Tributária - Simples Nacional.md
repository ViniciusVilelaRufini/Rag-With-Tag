---
tags: [REFORMA_TRIBUTARIA]
palavras: [calculadora do simples nacional, reforma tributária no simples, cbs no simples, pgdas, rbt12]
status: ativo
---

A Receita Federal publicou um programa gratuito e de código aberto que calcula **CBS e IBS** nas operações de quem está no **Simples Nacional**, conforme a LC 214/2025. Atende NFS-e, NF-e e NFC-e, e também a empresa do Simples que optar pelo regime regular desses tributos.

**O que ele não faz:** não substitui o **PGDAS-D**. A alíquota efetiva, que depende da receita dos últimos 12 meses, continua sendo calculada lá. O programa traz só os percentuais da primeira faixa de cada anexo.

**É para quem programa.** É uma API, sem telas, usada pelo sistema da empresa. Para saber quanto a empresa paga, fale com a contabilidade.

**Para instalar (equipe técnica):**
1. Java 25 e Git.
2. Gerar o banco de dados com a pasta `flyway` do repositório do **regime regular**, copiada para este projeto.
3. Rodar com o perfil `offline`. Fica em `http://localhost:8082/api`, com a documentação em `/swagger-ui.html`.

*Fonte: [ReceitaFederal/calculadora-rtc-simples-nacional](https://github.com/ReceitaFederal/calculadora-rtc-simples-nacional), licença MIT. Conferido em 21/12/2026. Os programas mudam com frequência: confira o repositório antes de usar.*
