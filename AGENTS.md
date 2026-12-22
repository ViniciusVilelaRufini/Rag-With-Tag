# Para assistentes que trabalham com este repositório

**A pessoa quer usar os temas ou criar os dela, sem instalar:** siga `ia/roteiro.md` e `ia/criar-temas.md`. Abra só o arquivo da etiqueta em `ia/`, não a pasta toda.

**A pessoa quer instalar:** siga "Comece em 5 minutos" no `README.md`. Precisa de Python 3.10 ou mais novo. O painel abre em http://127.0.0.1:8765.

**A pessoa quer mudar o código:**
- O programa usa só a biblioteca padrão do Python. A exceção é o conector (`programa/requirements.txt`).
- Testes: `python -m unittest discover programa`, `python demo.py` e `node integracoes/teste.mjs`.
- Mudou algo em `programa/padroes`, `programa/recorte.py`, `ia/skill` ou nos textos de `ia/`? Rode `python programa/gerar_ia.py`.
- `empresas/` e `dados/` têm os temas, as senhas e as chaves de quem usa. Nunca envie ao Git.
- Tema pronto cita a fonte. Não invente prazo, valor nem artigo de lei.
