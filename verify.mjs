#!/usr/bin/env node
// Independent EROOM verifier (zero dependency).
// It ignores how the site was built: it parses every HTML page in dist/,
// finds every resource the page loads and every internal link it offers,
// then checks the challenge rule on EVERY real link (page P -> page Q):
//   weight(Q) <= 2/3 * weight(P)        while weight(P) > threshold
//   weight(Q) <= threshold              once the threshold is reached
// for three metrics: raw bytes, gzip (level 6) and brotli (quality 11).
// Exit code 1 on any violation, so it can gate a deployment.
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import { join, dirname, resolve, relative } from 'node:path';
import { gzipSync, brotliCompressSync, constants } from 'node:zlib';

const DIST = resolve(process.argv[2] || 'dist');
const THRESHOLD = 10 * 1024;
const LIMIT = 2 / 3;
const COMPRESSIBLE = /\.(html|css|js|json|svg|txt)$/;

const files = [];
(function walk(d) {
  for (const f of readdirSync(d)) {
    const p = join(d, f);
    statSync(p).isDirectory() ? walk(p) : f.endsWith('.html') && files.push(p);
  }
})(DIST);

const size = {};
function sizes(path) {
  if (size[path]) return size[path];
  const b = readFileSync(path);
  const c = COMPRESSIBLE.test(path);
  return (size[path] = {
    raw: b.length,
    gz: c ? gzipSync(b, { level: 6 }).length : b.length,
    br: c ? brotliCompressSync(b, { params: { [constants.BROTLI_PARAM_QUALITY]: 11 } }).length : b.length,
  });
}

const pages = {};
const problems = [];
for (const file of files) {
  const html = readFileSync(file, 'utf8');
  const res = new Set();
  const links = new Set();
  const local = (u) => !/^(https?:|data:|mailto:|#)/.test(u);
  for (const [, u] of html.matchAll(/<(?:link|script|img)\b[^>]*?\b(?:href|src)="([^"]+)"/g))
    if (local(u) && !/\.html$/.test(u)) res.add(resolve(dirname(file), u));
  for (const [, u] of html.matchAll(/url\(([^)"']+)\)/g)) if (local(u)) res.add(resolve(dirname(file), u));
  for (const [, u] of html.matchAll(/<a\b[^>]*?\bhref="([^"]+)"/g))
    if (local(u)) links.add(resolve(dirname(file), u.split('#')[0]));
  if (!/<link rel="icon" href="data:,">/.test(html)) problems.push(`${rel(file)}: no empty favicon (browser will request /favicon.ico)`);
  const w = { ...sizes(file) };
  for (const r of res) {
    if (!existsSync(r)) { problems.push(`${rel(file)}: missing resource ${rel(r)}`); continue; }
    const s = sizes(r);
    for (const m of ['raw', 'gz', 'br']) w[m] += s[m];
  }
  pages[file] = { w, links: [...links], res: [...res].map(rel) };
}
function rel(p) { return relative(DIST, p) || '.'; }

let checked = 0, worst = { raw: 0, gz: 0, br: 0 }, worstAt = {};
for (const [p, P] of Object.entries(pages)) {
  for (const q of P.links) {
    const Q = pages[q];
    if (!Q) { problems.push(`${rel(p)}: broken link ${rel(q)}`); continue; }
    checked++;
    for (const m of ['raw', 'gz', 'br']) {
      const a = P.w[m], b = Q.w[m];
      if (a > THRESHOLD) {
        const r = b / a;
        if (r > worst[m]) { worst[m] = r; worstAt[m] = `${rel(p)} -> ${rel(q)}`; }
        if (r > LIMIT) problems.push(`[${m}] ${rel(p)} (${a} B) -> ${rel(q)} (${b} B): ratio ${r.toFixed(3)} > 0.667`);
      } else if (b > THRESHOLD) {
        problems.push(`[${m}] ${rel(p)} is under the threshold but links to ${rel(q)} (${b} B) above it`);
      }
    }
  }
}

const n = Object.keys(pages).length;
const all = Object.values(pages).map((x) => x.w.raw);
console.log(`pages: ${n}   internal links checked: ${checked}   heaviest: ${Math.max(...all)} B   lightest: ${Math.min(...all)} B`);
for (const m of ['raw', 'gz', 'br']) console.log(`worst ratio ${m.padEnd(3)}: ${worst[m].toFixed(3)}  (${worstAt[m]})`);
if (problems.length) {
  console.log(`\nFAIL — ${problems.length} problem(s):`);
  problems.slice(0, 40).forEach((x) => console.log('  ' + x));
  process.exit(1);
}
console.log('\nPASS — every link of the site respects the EROOM rule (2/3 per page change, floor 10 KB).');
