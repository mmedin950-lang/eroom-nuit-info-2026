#!/usr/bin/env node
// Project integrity check (zero dependency): every file named by a package.json
// script, by the deployment workflow or by the documentation must exist.
// Runs inside `npm run check`, so a stale path fails the build.
import { readFileSync, existsSync } from 'node:fs';

const problems = [];
const need = (f, where) => { if (!existsSync(f)) problems.push(`${where}: ${f} is missing`); };

const pkg = JSON.parse(readFileSync('package.json', 'utf8'));
for (const [name, cmd] of Object.entries(pkg.scripts)) {
  for (const f of cmd.match(/[\w./-]+\.(?:py|mjs|js)\b/g) || []) need(f, `package.json "${name}"`);
  for (const [, s] of cmd.matchAll(/npm run ([\w:-]+)/g)) if (!pkg.scripts[s]) problems.push(`package.json "${name}": unknown script ${s}`);
}
const wf = readFileSync('.github/workflows/pages.yml', 'utf8');
for (const f of wf.match(/[\w./-]+\.(?:py|mjs)\b/g) || []) need(f, 'pages.yml');

for (const doc of ['README.md', 'REQUIREMENTS.md', 'PERFORMANCE.md', 'docs/LOCAL.md', 'docs/DEPLOIEMENT.md']) {
  need(doc, 'project');
  if (!existsSync(doc)) continue;
  const t = readFileSync(doc, 'utf8');
  for (const [, f] of t.matchAll(/`((?:tools|src|docs|measures)\/[\w./-]+\.(?:py|mjs|md|json|png|txt))`/g)) need(f, doc);
  for (const [, f] of t.matchAll(/\]\(((?:docs\/)?[\w-]+\.md)\)/g)) need(f.startsWith('docs/') || !doc.startsWith('docs/') ? f : 'docs/' + f, doc);
  for (const [, s] of t.matchAll(/npm run ([\w:-]+)/g)) if (!pkg.scripts[s]) problems.push(`${doc}: unknown script npm run ${s}`);
}
for (const f of ['build.py', 'verify.mjs', 'serve.mjs', 'tools/make_wafer.py', 'tools/measure.py', 'tools/report.py',
  'src/assets/s.css', 'src/assets/fraunces-700.woff2', 'src/assets/FRAUNCES-OFL.txt', 'src/assets/wafer-source.png',
  'measures/run.json', 'measures/rapport.json', 'measures/verify.json', 'package-lock.json']) need(f, 'required');
for (const l of ['fr', 'en', 'ar']) for (const p of ['1-index', '2-methode', '3-mesure', '4-parcours', '5-apropos'])
  need(`src/content/${l}/${p}.md`, 'content');

if (problems.length) { console.log('FAIL — project integrity:'); problems.forEach((p) => console.log('  ' + p)); process.exit(1); }
console.log('PASS — project integrity: every script, workflow and document path exists.');
