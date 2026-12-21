// Rode: node integracoes/teste.mjs
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { RECUSA, responder } from "./recorte.js";

let recebido;
const servidor = createServer(async (req, res) => {
  let corpo = "";
  for await (const parte of req) corpo += parte;
  recebido = { url: req.url, auth: req.headers.authorization, corpo: JSON.parse(corpo) };
  const achou = (recebido.corpo.p_tags ?? []).includes("CONVENIO") || /convênio/.test(recebido.corpo.p_pergunta);
  res.end(JSON.stringify(achou ? [{ titulo: "Docs", conteudo: "carteirinha", tags: ["CONVENIO"] }] : []));
});
await new Promise((ok) => servidor.listen(0, "127.0.0.1", ok));
const base = { supabaseUrl: `http://127.0.0.1:${servidor.address().port}`, chavePublica: "k", tokenDoUsuario: "jwt", pergunta: "?" };

const prompt = await responder({ ...base, tags: ["CONVENIO"], chamarModelo: async (p) => p });
assert.match(prompt, /carteirinha/);
assert.deepEqual([recebido.url, recebido.auth], ["/rest/v1/rpc/rag_buscar", "Bearer jwt"]);
const proibido = async () => assert.fail("o modelo não deveria ter sido chamado");
assert.equal(await responder({ ...base, tags: ["FUTEBOL"], chamarModelo: proibido }), RECUSA);
assert.match(await responder({ ...base, pergunta: "aceita convênio?", chamarModelo: async (p) => p }), /carteirinha/);
assert.equal(recebido.url, "/rest/v1/rpc/rag_perguntar");
await assert.rejects(responder({ ...base, tokenDoUsuario: "", tags: [], chamarModelo: proibido }));
servidor.close();
console.log("OK");
