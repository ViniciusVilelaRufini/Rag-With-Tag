---
tags: [REFORMA_TRIBUTARIA]
palavras: [cbs, ibs, imposto seletivo, calculadora de tributos, regime regular, lc 214, cclasstrib, alíquota de referência]
status: ativo
---

A Receita Federal publicou um programa gratuito e de código aberto que calcula **CBS, IBS e Imposto Seletivo** no regime geral, conforme a LC 214/2025.

**Serve para:** calcular os tributos de uma operação item por item, consultar as tabelas oficiais (CST, cClassTrib, NCM, NBS e alíquotas de referência) e gerar e validar a parte de tributos do XML da nota.

**É para quem programa.** Não é um site com telas: é uma API instalada no computador ou no servidor, usada pelo sistema da empresa. Quem usa um ERP deve perguntar ao fornecedor se ele já faz esse cálculo.

**Para instalar (equipe técnica):**
1. Java 25 e Git.
2. Baixar o repositório e **gerar o banco de dados** com o Flyway. Sem ele, o programa não abre.
3. Rodar com o perfil `offline`. Fica em `http://localhost:8080/api`, com a documentação em `/swagger-ui.html`.

**Atenção:**
- A resposta pode vir como sucesso mesmo com itens errados. Confira o `estadoItem` de cada um.
- Para fatos geradores a partir de 2027, informar as alíquotas é obrigatório, e o resultado sai como **simulado**.

*Fonte: [ReceitaFederal/calculadora-rtc-regime-regular](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular), licença MIT. Conferido em 21/12/2026. Os programas mudam com frequência: confira o repositório antes de usar.*
