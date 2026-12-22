# Gaveta DANFSE

## DANFSe - gerar o PDF da nota de serviço
Etiquetas: DANFSE
Palavras: pdf da nota de serviço, pdf da nfs-e, imprimir nota de serviço, xml da nota de serviço
Status: ATIVO

O **DANFSe** é o documento em PDF que representa a nota fiscal de serviço eletrônica (NFS-e). A Receita Federal publicou um programa gratuito e de código aberto que gera esse PDF a partir do **XML da nota**.

**Ele não emite nota.** Só transforma em PDF uma nota que já existe.

**É para quem programa.** É um serviço sem telas, usado pelo sistema da empresa.

**Para usar (equipe técnica):**
1. Rodar com Go 1.27 ou com Docker. Fica na porta 8080.
2. Enviar o XML para `POST /api/danfse`. A resposta é o PDF.
3. Opções: `stc` indica nota válida (0), substituída (1) ou cancelada (2); `canhoto=false` esconde o canhoto.

O XML pode ter até 5 MB, limite que pode ser aumentado.

*Fonte: [ReceitaFederal/calculadora-rtc-gerador-danfse](https://github.com/ReceitaFederal/calculadora-rtc-gerador-danfse), licença MIT. Conferido em 21/12/2026. Os programas mudam com frequência: confira o repositório antes de usar.*

---

Responda só com o que está escrito aqui e cite o título do tema e a fonte dele. Índice das outras gavetas: https://github.com/ViniciusVilelaRufini/Rag-With-Tag#para-o-assistente-de-ia
