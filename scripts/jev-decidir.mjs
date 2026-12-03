#!/usr/bin/env node
// Jev (TypeSafe) como árbitro de decisões de arquitetura/padrões: devolve escolha tipada, não texto.
// Uso: node agent-team/scripts/jev-decidir.mjs <decisoes.json>   (grava a resposta em <decisoes>.resposta.json)
// <decisoes.json> = { "contexto": { "chave": "texto", ... }, "perguntas": { "id": { "type": "choice", "criteria": ["A","B"], "instructions": "..." } | { "type": "noul", "instructions": "..." } } }
// Chave: TYPESAFE_API_KEY / JEV_API_KEY ou ~/.config/luxor/jev.key (fora do projeto). Nunca mandar segredo nem dado de cliente no contexto.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const arq = process.argv[2]; if (!arq) { console.error('uso: jev-decidir.mjs <decisoes.json>'); process.exit(2); }
const chave = process.env.TYPESAFE_API_KEY || process.env.JEV_API_KEY || fs.readFileSync(path.join(os.homedir(), '.config/luxor/jev.key'), 'utf8').trim();
const { contexto, perguntas } = JSON.parse(fs.readFileSync(arq, 'utf8'));
// opções em lista viram {opcao_1: texto, ...} (o Jev exige objeto)
for (const q of Object.values(perguntas)) if (Array.isArray(q.criteria)) q.criteria = Object.fromEntries(q.criteria.map((t, i) => [`opcao_${i + 1}`, t]));
const r = await fetch('https://api.typesafe.ai/v1/systemone', { method: 'POST',
  headers: { Authorization: `Bearer ${chave}`, 'Content-Type': 'application/json' },
  body: JSON.stringify({ model: 'jev-latest', state: contexto, questions: perguntas }) });
const corpo = await r.json().catch(() => ({}));
if (!r.ok) { console.error('Jev HTTP', r.status, JSON.stringify(corpo).slice(0, 400)); process.exit(1); }
fs.writeFileSync(arq.replace(/\.json$/, '') + '.resposta.json', JSON.stringify(corpo, null, 2));
for (const [id, q] of Object.entries(perguntas)) { const a = corpo.answers?.[id]; console.log(`${id}: ${JSON.stringify(a)}${a?.choice && q.criteria ? '  → ' + q.criteria[a.choice] : ''}`); }
console.log('tokens de entrada:', corpo.usage?.input_tokens, '· custo aprox. US$', ((corpo.usage?.input_tokens || 0) * 0.042e-6).toFixed(5));
