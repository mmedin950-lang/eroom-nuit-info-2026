#!/usr/bin/env node
// Independent EROOM verifier (zero dependency). It ignores how the site was
// built: it parses every HTML page in dist/, adds up every resource the page
// loads and checks, on EVERY real internal link P -> Q, the official rule:
//   "Le poids d'une page doit être inférieur ou égal aux deux tiers de celui
//    de la précédente, ou inférieur ou égal à votre seuil."
// for three metrics: raw bytes, gzip (level 6), brotli (quality 11).
// It also checks that every page shows the EROOM meter (page + session), that
// the article text is identical at every step, and that no hidden request
// (favicon, third party) can add bytes. Exit code 1 on any problem.
// <picture> elements: a browser downloads ONE candidate. The rule is checked
// in two worlds, "modern" (first <source>, e.g. AVIF) and "fallback" (<img src>),
// so no browser can receive a page that breaks the rule.
import { readFileSync, readdirSync, statSync, existsSync, writeFileSync } from 'node:fs';
import { join, dirname, resolve, relative } from 'node:path';
import { gzipSync, brotliCompressSync, constants } from 'node:zlib';

const DIST = resolve(process.argv[2] || 'dist');
const THRESHOLD = 10 * 1024;
const LIMIT = 2 / 3;
const COMPRESSIBLE = /\.(html|css|js|json|svg|txt)$/;
const M = ['raw', 'gz', 'br'];

const files = [];
(function walk(d) {
  for (const f of readdirSync(d)) {
    const p = join(d, f);
    statSync(p).isDirectory() ? walk(p) : f.endsWith('.html') && files.push(p);
  }
})(DIST);

const cache = {};
function sizes(path) {
  if (cache[path]) return cache[path];
  const b = readFileSync(path), c = COMPRESSIBLE.test(path);
  return (cache[path] = {
    raw: b.length,
    gz: c ? gzipSync(b, { level: 6 }).length : b.length,
    br: c ? brotliCompressSync(b, { params: { [constants.BROTLI_PARAM_QUALITY]: 11 } }).length : b.length,
  });
}
const rel = (p) => relative(DIST, p) || '.';
const text = (h) => h.replace(/<[^>]+>/g, ' ').replace(/&[a-z#0-9]+;/g, ' ').replace(/[\d\s.,]+/g, ' ').trim();

const pages = {}, problems = [], articles = {};
let hasPicture = false;
for (const file of files) {
  const html = readFileSync(file, 'utf8');
  const res = new Set(), links = new Set(), modern = new Set(), fallback = new Set();
  const local = (u) => !/^(https?:|data:|mailto:|#)/.test(u);
  let flat = html;
  for (const [all, inner] of html.matchAll(/<picture>([\s\S]*?)<\/picture>/g)) {
    const src = inner.match(/<source\b[^>]*?\bsrcset="([^"]+)"/), img = inner.match(/<img\b[^>]*?\bsrc="([^"]+)"/);
    if (!src || !img) problems.push(`${rel(file)}: <picture> without <source srcset> and <img src>`);
    else { modern.add(resolve(dirname(file), src[1])); fallback.add(resolve(dirname(file), img[1])); }
    flat = flat.replace(all, '');
  }
  for (const [, u] of flat.matchAll(/<(?:link|script|img)\b[^>]*?\b(?:href|src)="([^"]+)"/g))
    if (!local(u) && !u.startsWith('data:') && !/^https?:/.test(u)) continue;
    else if (/^https?:/.test(u)) problems.push(`${rel(file)}: third-party resource ${u}`);
    else if (local(u) && !/\.html$/.test(u)) res.add(resolve(dirname(file), u));
  for (const [, u] of html.matchAll(/url\(([^)"']+)\)/g)) if (local(u)) res.add(resolve(dirname(file), u));
  for (const [, u] of html.matchAll(/<a\b[^>]*?\bhref="([^"]+)"/g))
    if (local(u)) links.add(resolve(dirname(file), u.split('#')[0]));
  if (!html.includes('<link rel="icon" href="data:,">')) problems.push(`${rel(file)}: favicon would be requested`);
  for (const id of ['es', 'en', 'et', 'el'])
    if (!html.includes(`id="${id}"`)) problems.push(`${rel(file)}: EROOM meter element #${id} missing`);
  if (!/getEntriesByType/.test(html)) problems.push(`${rel(file)}: live measurement script missing`);
  const art = html.match(/<article>([\s\S]*?)<\/article>/);
  if (!art) problems.push(`${rel(file)}: no <article>`);
  else {
    const key = rel(file).replace(/\/\d+\//, '/*/');
    (articles[key] ||= []).push([rel(file), text(art[1])]);
  }
  const weigh = (extra) => {
    const w = { ...sizes(file) };
    for (const r of [...res, ...extra]) {
      if (!existsSync(r)) { problems.push(`${rel(file)}: missing resource ${rel(r)}`); continue; }
      const s = sizes(r);
      for (const m of M) w[m] += s[m];
    }
    return w;
  };
  if (modern.size) hasPicture = true;
  pages[file] = { w: weigh(modern), wf: weigh(fallback), links: [...links] };
  // The weight printed in the page ("This page", first value of the meter) must be the page's
  // real weight, to the displayed precision (0.1 KB). For <picture> pages it is the AVIF world;
  // the live meter shows what the browser really loaded (checked in the browser, scenarios E and I).
  const printed = html.match(/<aside class="m"[\s\S]*?<dd><b[^>]*>\s*([\d.,]+)\s*<\/b>/);
  if (!printed) problems.push(`${rel(file)}: printed page weight not found`);
  else {
    const kb = parseFloat(printed[1].replace(',', '.')), real = pages[file].w.raw / 1024;
    if (Math.abs(kb - real) > 0.05 + 1e-9) problems.push(`${rel(file)}: prints ${kb} KB, real weight ${real.toFixed(3)} KB`);
  }
  // Without JavaScript a browser that cannot read AVIF loads the WebP: <noscript> must give that weight.
  if (modern.size) {
    const ns = html.match(/<noscript>[\s\S]*?<b>\s*([\d.,]+)\s*<\/b>[\s\S]*?<\/noscript>/);
    const realf = pages[file].wf.raw / 1024;
    if (!ns) problems.push(`${rel(file)}: <noscript> does not give the WebP weight`);
    else if (Math.abs(parseFloat(ns[1].replace(',', '.')) - realf) > 0.05 + 1e-9)
      problems.push(`${rel(file)}: <noscript> gives ${ns[1]} KB, real WebP weight ${realf.toFixed(3)} KB`);
  }
}

// same article text at every step (numbers excluded: the report tables hold measured values)
let textGroups = 0;
for (const [key, list] of Object.entries(articles)) {
  if (list.length < 2) continue;
  textGroups++;
  for (const [f, t] of list) if (t !== list[0][1]) problems.push(`text differs between ${list[0][0]} and ${f}`);
}

// ---- Every number the site claims must be true (both worlds when <picture> is used) ----
// Displayed precision: weights 0.1 KB, ratios 0.001, percentages 1 %.
const decimals = (t, d) => [...t.matchAll(new RegExp(`(?<![\\d.,])(\\d+)[.,](\\d{${d}})(?![\\d])`, 'g'))].map((m) => parseFloat(`${m[1]}.${m[2]}`));
const id = (f) => { const m = rel(f).match(/^(fr|en|ar)\/(\d+)\/([\w-]+)\.html$/); return m && { lang: m[1], k: +m[2], slug: m[3] }; };
const worlds = hasPicture ? [['w', 'AVIF'], ['wf', 'WebP']] : [['w', '']];
const stat = {};
for (const [f, P] of Object.entries(pages)) {
  const i = id(f); if (!i) continue;
  for (const [key] of worlds) for (const m of M) {
    const s = ((stat[key] ||= {})[m] ||= {})[i.k] ||= { min: Infinity, max: 0 };
    s.min = Math.min(s.min, P[key][m]); s.max = Math.max(s.max, P[key][m]);
  }
}
const N = Math.max(...Object.keys(stat.w.raw).map(Number)) + 1;
let claimsChecked = 0;
const near = (a, b, tol) => Math.abs(a - b) <= tol + 1e-9;
for (const [f, P] of Object.entries(pages)) {
  const html = readFileSync(f, 'utf8'), i = id(f);
  const meter = (html.match(/<aside class="m"[\s\S]*?<\/aside>/) || [''])[0];
  const dds = [...meter.matchAll(/<dd>([\s\S]*?)<\/dd>/g)].map((m) => m[1].replace(/<[^>]+>/g, ''));
  const pageK = i ? i.k : 0;
  if (pageK >= 1 && dds.length >= 4) {
    const pc = (t) => { const m = t.match(/(\d+)\s*%/); return m && { v: +m[1], atLeast: t.includes('≥') || /على الأقل/.test(t) }; };
    const cut = pc(dds[2]), eco = pc(dds[3]);
    // guaranteed reduction: on every real link P0 -> this page, in every world
    for (const [g, P0] of Object.entries(pages)) {
      if (!P0.links.includes(f)) continue;
      for (const [key, name] of worlds) {
        const real = (1 - P[key].raw / P0[key].raw) * 100; claimsChecked++;
        if (cut && cut.atLeast && real < cut.v - 1e-9)
          problems.push(`${rel(f)}: claims a reduction of at least ${cut.v} % but ${rel(g)} -> here is ${real.toFixed(2)} %${name && ' (' + name + ')'}`);
      }
    }
    // saving vs the full version of the same page (step 1)
    const full = pages[join(DIST, i.lang, '0', `${i.slug}.html`)];
    for (const [key, name] of worlds) {
      const real = (1 - P[key].raw / full[key].raw) * 100; claimsChecked++;
      if (eco && eco.atLeast && real < eco.v - 1e-9) problems.push(`${rel(f)}: claims a saving of at least ${eco.v} %, real ${real.toFixed(2)} %${name && ' (' + name + ')'}`);
      if (eco && !eco.atLeast && !near(real, eco.v, 0.5)) problems.push(`${rel(f)}: claims a saving of ${eco.v} %, real ${real.toFixed(2)} %${name && ' (' + name + ')'}`);
    }
  }
  const art = (html.match(/<article>([\s\S]*?)<\/article>/) || ['', ''])[1];
  // steps list: one <li> per step, its one-decimal numbers are: max [, max WebP]
  const items = [...art.matchAll(/<li><strong>[\s\S]*?<\/li>/g)].map((m) => m[0]);
  if (items.length === N) items.forEach((li, k) => {
    const d = decimals(li.replace(/<[^>]+>/g, ''), 1);
    worlds.forEach(([key, name], j) => {
      const want = (j === 0 ? stat.w.raw[k].max : stat.wf.raw[k].max) / 1024;
      const got = j < d.length ? d[j] : d[0]; claimsChecked++;
      if (got === undefined || !near(got, want, 0.05)) problems.push(`${rel(f)}: steps list, step ${k + 1}${name && ' ' + name}: shows ${got} KB, real max ${want.toFixed(3)} KB`);
    });
  });
  // report table: min, max [, max WebP] (0.1 KB) then worst ratios raw/gz/br (0.001)
  for (const [, kk, row] of art.matchAll(/<tr><td>(\d+)<\/td>([\s\S]*?)<\/tr>/g)) {
    const cells = [...row.matchAll(/<td>([^<]*)<\/td>/g)].map((m) => m[1].trim());
    const k = +kk - 1;
    const kb = cells.filter((c) => /^\d+[.,]\d$/.test(c)).map((c) => parseFloat(c.replace(',', '.')));
    const ra = cells.filter((c) => /^\d+[.,]\d{3}$/.test(c)).map((c) => parseFloat(c.replace(',', '.')));
    const wantKb = [stat.w.raw[k].min, stat.w.raw[k].max, ...(hasPicture ? [stat.wf.raw[k].max] : [])].map((b) => b / 1024);
    wantKb.forEach((w, j) => { claimsChecked++; if (!near(kb[j], w, 0.05)) problems.push(`${rel(f)}: table step ${k + 1} column ${j + 1}: ${kb[j]} KB, real ${w.toFixed(3)} KB`); });
    if (k >= 1) M.forEach((m, j) => {
      const want = stat.w[m][k].max / stat.w[m][k - 1].min; claimsChecked++;
      // display precision 0.0005; for gzip and brotli, + 1 % relative: the build (Python: zlib-ng, brotli 1.2)
      // and this checker (Node's own zlib and brotli) use different libraries that differ by a few bytes
      if (!near(ra[j], want, 0.0005 + (m === 'raw' ? 0 : 0.01 * want))) problems.push(`${rel(f)}: table step ${k + 1} ${m} ratio ${ra[j]}, real ${want.toFixed(4)}`);
    });
  }
}

let checked = 0;
const worst = Object.fromEntries(M.map((m) => [m, [0, '']]));
const worstF = Object.fromEntries(M.map((m) => [m, [0, '']]));
for (const [p, P] of Object.entries(pages)) {
  for (const q of P.links) {
    const Q = pages[q];
    if (!Q) { problems.push(`${rel(p)}: broken link ${rel(q)}`); continue; }
    checked++;
    for (const [key, W, tag] of [['w', worst, ''], ['wf', worstF, 'fallback ']]) {
      if (key === 'wf' && !hasPicture) continue;
      for (const m of M) {
        const a = P[key][m], b = Q[key][m], r = b / a;
        if (b > THRESHOLD && r > W[m][0]) W[m] = [r, `${rel(p)} -> ${rel(q)}`];
        if (!(b <= LIMIT * a || b <= THRESHOLD))
          problems.push(`[${tag}${m}] ${rel(p)} (${a} B) -> ${rel(q)} (${b} B): ratio ${r.toFixed(3)} and above threshold`);
      }
    }
  }
}

const all = Object.values(pages).map((x) => x.w.raw);
const summary = {
  pages: files.length, links_checked: checked, claims_checked: claimsChecked, article_groups_compared: textGroups,
  heaviest_raw: Math.max(...all), lightest_raw: Math.min(...all),
  worst_ratio_above_threshold: Object.fromEntries(M.map((m) => [m, { ratio: +worst[m][0].toFixed(4), link: worst[m][1] }])),
  ...(hasPicture ? { fallback_world: {
    heaviest_raw: Math.max(...Object.values(pages).map((x) => x.wf.raw)),
    worst_ratio_above_threshold: Object.fromEntries(M.map((m) => [m, { ratio: +worstF[m][0].toFixed(4), link: worstF[m][1] }])) } } : {}),
  problems,
};
writeFileSync(join(DIST, 'verify.json'), JSON.stringify(summary, null, 1));
console.log(`pages: ${files.length}   internal links checked: ${checked}   article texts compared: ${textGroups} groups   displayed claims checked: ${claimsChecked}`);
console.log(`heaviest: ${summary.heaviest_raw} B   lightest: ${summary.lightest_raw} B`);
for (const m of M) console.log(`worst ratio ${m.padEnd(3)} (pages above threshold): ${worst[m][0].toFixed(3)}  ${worst[m][1]}`);
if (hasPicture) for (const m of M) console.log(`fallback world (<img src>) worst ${m.padEnd(3)}: ${worstF[m][0].toFixed(3)}  ${worstF[m][1]}`);
if (problems.length) {
  console.log(`\nFAIL — ${problems.length} problem(s):`);
  problems.slice(0, 40).forEach((x) => console.log('  ' + x));
  process.exit(1);
}
console.log('\nPASS — every link respects the rule (≤ 2/3 of the previous page, or ≤ 10 KB); meter on every page; text identical at every step.');
