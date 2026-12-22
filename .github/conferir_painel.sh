#!/bin/sh
# Tira o programa de dentro do painel.html e confere se tudo o que ele chama existe
set -e
cd "$(dirname "$0")"
sed -n '/^<script/,/^<\/script>/p' ../programa/painel.html | grep -v '^<\/*script' > painel.gerado.js
grep -q 'function telaTemas' painel.gerado.js
npx --yes eslint@9 -c eslint.config.mjs painel.gerado.js
rm painel.gerado.js
echo "painel: ok"
