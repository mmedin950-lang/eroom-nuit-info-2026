#!/usr/bin/env python3
"""EROOM static site generator (FR / EN / AR).

Each content page exists in one version per step ("étape"). Links of step k
always lead to step k+1, so a page's weight depends on how many pages the
visitor has already seen, not on which page they open.

Step 0 is built the normal way (no padding, no added noise): WebP image sized
for high-density screens, a subset web font, an external stylesheet.
Each later step DEGRADES AS LITTLE AS POSSIBLE: the generator searches the best
image that keeps the heaviest page of the step under SAFE x the lightest page
of the previous step. It never fills a budget. The official rule is
    weight(next) <= 2/3 * weight(previous)   or   weight(next) <= THRESHOLD.

Every page carries the EROOM meter: exact page weight (computed here), and a
small inline script that measures, in the visitor's own browser, the page
weight and the running session total (sessionStorage), as the challenge asks.

Usage: python3 build.py [outdir]
"""
import gzip, html, io, json, re, shutil, sys
from pathlib import Path
import brotli
from PIL import Image

ROOT = Path(__file__).parent
SRC = ROOT / "src"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"

LIMIT = 2 / 3          # rule of the challenge
SAFE = 0.62            # our target, leaves room for gzip / brotli
THRESHOLD = 10 * 1024  # our minimum threshold, bytes
LANGS = ["fr", "en", "ar"]
METRICS = ("raw", "gz", "br")

# Steps. "fit": the image is searched, never padded.
TIERS = [
    {"font": True,  "css": "full", "img": "webp",   "fit": False},
    {"font": False, "css": "full", "img": "webp",   "fit": True},
    {"font": False, "css": "full", "img": "webp",   "fit": True},
    {"font": False, "css": "lite", "img": "dither", "fit": True},
    {"font": False, "css": "mini", "img": None,     "fit": False},
]
N = len(TIERS)
FLOOR = N - 1
NATURAL_WEBP = (1600, 80)  # step 0: common practice for a hero image on retina screens

UI = {
 "fr": {"dir": "ltr", "name": "Français", "dec": ",", "kb": "ko",
   "steps": ["complète", "sans police", "image allégée", "tramage", "l'essentiel"],
   "desc": ["police dessinée, image WebP {w} px, feuille de style",
            "polices du système, image WebP {w} px", "image WebP {w} px",
            "image en deux tons {w} px, styles intégrés", "texte structuré, sans image"],
   "step": "Étape {k} sur {n}", "page": "Cette page", "session": "Votre session",
   "pages": "pages vues :", "sent": "transférés", "atleast": "≥ {p} %", "cut": "Réduction garantie", "ref": "page de référence",
   "full": "Économie vs version complète", "floor": "Seuil de {t} ko atteint",
   "live": "Mesuré par votre navigateur : {d} ko pour cette page, dont {t} ko transférés{r}.",
   "rel": " · {p} % par rapport à la page précédente",
   "wait": "Mesure en direct…", "nojs": "Le total de session est mesuré par un petit script, désactivé ici.",
   "fig": "Image réencodée pour l'étape {k}.", "gone": "Image retirée à cette étape. Elle montrait : {alt}",
   "next": "Continuer la visite", "skip": "Aller au contenu", "nav": "Principale", "langs": "Langues",
   "meter": "Compteur EROOM", "foot": "Nuit de l'Info 2026 · défi EROOM (Université d'Angers) · méthode",
   "th": ["Étape", "min", "max", "brut", "gzip", "brotli"], "cap": "Poids par étape ({u}, sans cache) et pire rapport avec l'étape précédente (limite 0,667)",
   "stepli": "<strong>Étape {k} · {name}</strong> : {desc}. Au plus {max} ko."},
 "en": {"dir": "ltr", "name": "English", "dec": ".", "kb": "KB",
   "steps": ["complete", "no web font", "lighter image", "dithered", "essentials"],
   "desc": ["designed typeface, {w} px WebP image, stylesheet",
            "system fonts, {w} px WebP image", "{w} px WebP image",
            "two-tone {w} px image, inline styles", "structured text, no image"],
   "step": "Step {k} of {n}", "page": "This page", "session": "Your session",
   "pages": "pages viewed:", "sent": "transferred", "atleast": "≥ {p} %", "cut": "Guaranteed reduction", "ref": "reference page",
   "full": "Saving vs full version", "floor": "{t} KB threshold reached",
   "live": "Measured by your browser: {d} KB for this page, {t} KB of it transferred{r}.",
   "rel": " · {p} % vs the previous page",
   "wait": "Live measurement…", "nojs": "The session total is measured by a small script, disabled here.",
   "fig": "Image re-encoded for step {k}.", "gone": "Image removed at this step. It showed: {alt}",
   "next": "Continue your visit", "skip": "Skip to content", "nav": "Main", "langs": "Languages",
   "meter": "EROOM meter", "foot": "Nuit de l'Info 2026 · EROOM challenge (Université d'Angers) · method",
   "th": ["Step", "min", "max", "raw", "gzip", "brotli"], "cap": "Weight per step ({u}, no cache) and worst ratio to the previous step (limit 0.667)",
   "stepli": "<strong>Step {k} · {name}</strong>: {desc}. At most {max} KB."},
 "ar": {"dir": "rtl", "name": "العربية", "dec": ",", "kb": "ك.ب",
   "steps": ["كاملة", "بلا خط مخصص", "صورة أخف", "صورة نقطية", "الأساسي"],
   "desc": ["صورة WebP بعرض {w} بكسل وملف تنسيق",
            "خطوط النظام وصورة WebP بعرض {w} بكسل", "صورة WebP بعرض {w} بكسل",
            "صورة بلونين بعرض {w} بكسل وتنسيق داخلي", "نص منظم بلا صورة"],
   "step": "الخطوة {k} من {n}", "page": "هذه الصفحة", "session": "جلستك",
   "pages": "الصفحات المعروضة:", "sent": "منقولة", "atleast": "{p} % على الأقل", "cut": "التخفيض المضمون", "ref": "الصفحة المرجعية",
   "full": "التوفير مقارنة بالنسخة الكاملة", "floor": "تم بلوغ حد {t} ك.ب",
   "live": "قاسها متصفحك: {d} ك.ب لهذه الصفحة، منها {t} ك.ب منقولة{r}.",
   "rel": " · {p} % مقارنة بالصفحة السابقة",
   "wait": "قياس مباشر…", "nojs": "يُقاس مجموع الجلسة بسكربت صغير معطّل هنا.",
   "fig": "صورة أُعيد ترميزها للخطوة {k}.", "gone": "أُزيلت الصورة في هذه الخطوة. كانت تُظهر: {alt}",
   "next": "تابع الزيارة", "skip": "انتقل إلى المحتوى", "nav": "القائمة الرئيسية", "langs": "اللغات",
   "meter": "عدّاد EROOM", "foot": "Nuit de l'Info 2026 · تحدي EROOM (جامعة أنجيه) · المنهجية",
   "th": ["الخطوة", "الأدنى", "الأقصى", "خام", "gzip", "brotli"], "cap": "الوزن لكل خطوة ({u}، بلا ذاكرة مؤقتة) وأسوأ نسبة مقارنة بالخطوة السابقة (الحد 0,667)",
   "stepli": "<strong>الخطوة {k} · {name}</strong>: {desc}. {max} ك.ب على الأكثر."},
}

CSS_LITE = ("body{max-width:42rem;margin:0 auto;padding:0 1rem;font:1rem/1.6 system-ui,sans-serif;color:#1b1f2a;"
            "background:#f6f3ec}a{color:#245046}header ul{list-style:none;padding:0;display:flex;flex-wrap:wrap;"
            "gap:0 1rem;margin:.3rem 0}.m{border-inline-start:4px solid #245046;padding:.5rem .8rem;background:#fff;"
            "font-size:.9rem}.m dl{display:flex;flex-wrap:wrap;gap:.2rem 1.4rem;margin:.3rem 0}.m dd{margin:0;"
            "font-weight:600}.m dt{font-size:.8rem}img{width:min(100%,640px);height:auto;image-rendering:pixelated}"
            "td,th{padding:0 .4rem;text-align:end}table{font-size:.85rem;display:block;overflow-x:auto}.sk{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}.sk:focus{width:auto;height:auto;clip-path:none}")
CSS_MINI = ("body{max-width:42rem;margin:auto;padding:0 1rem;font:1rem/1.6 sans-serif}header ul{padding:0}"
            "header li{display:inline;margin-inline-end:1em}dd{margin:0 0 .3rem;font-weight:bold}table{display:block;overflow-x:auto}.sk{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}.sk:focus{width:auto;height:auto;clip-path:none}")

# Inline meter: measures this page with the Resource Timing API and keeps a
# session total in sessionStorage. Back/forward and reload are not page changes:
# they add only the bytes really transferred, never a page view.
JS = ('<script>(function(){var D=document,h=D.documentElement,c=h.lang=="en"?".":",",K="eroom",'
      '$=function(i){return D.getElementById(i)},f=function(b){return(b/1024).toFixed(1).replace(".",c)};'
      'function get(){try{return JSON.parse(sessionStorage.getItem(K))}catch(e){}}'
      'function show(S){$("es").textContent=f(S.d);$("en").textContent=S.n;$("et").textContent=f(S.t)}'
      'addEventListener("load",function(){setTimeout(function(){var d=0,t=0,S=get()||{d:0,t:0,n:0,p:0},l=$("el");'
      'performance.getEntriesByType("navigation").concat(performance.getEntriesByType("resource"))'
      '.forEach(function(e){d+=e.decodedBodySize||0;t+=e.transferSize||0});'
      'var v=performance.getEntriesByType("navigation")[0],y=v&&v.type,o=y=="back_forward"||y=="reload",'
      'r=!o&&S.p?l.dataset.r.replace("{p}",Math.round((d/S.p-1)*100)):"";S.t+=t;if(!o){S.d+=d;S.n++;S.p=d}'
      'try{sessionStorage.setItem(K,JSON.stringify(S))}catch(e){}show(S);'
      'l.textContent=l.dataset.t.replace("{d}",f(d)).replace("{t}",f(t)).replace("{r}",r)},50)});'
      'addEventListener("pageshow",function(e){var S=e.persisted&&get();S&&show(S)})})()</script>')

# ---------------------------------------------------------------- content ---
def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)
    t = re.sub(r"\[(.+?)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', t)
    return t

def md(text):
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().split("\n")
        if block.startswith("## "):
            out.append(f"<h2>{inline(block[3:].strip())}</h2>")
        elif re.fullmatch(r"\{\{[A-Z]+\}\}", block.strip()):
            out.append(block.strip())
        elif all(l.startswith("- ") for l in lines):
            out.append("<ul>" + "".join(f"<li>{inline(l[2:])}</li>" for l in lines) + "</ul>")
        elif all(re.match(r"\d+\. ", l) for l in lines):
            out.append("<ol>" + "".join(f"<li>{inline(l.split('. ', 1)[1])}</li>" for l in lines) + "</ol>")
        else:
            out.append(f"<p>{inline(' '.join(lines))}</p>")
    return "\n".join(out)

def load_pages():
    site = {}
    for lang in LANGS:
        pages = []
        for f in sorted((SRC / "content" / lang).glob("*.md")):
            head, body = f.read_text("utf-8").split("\n---\n", 1)
            meta = dict(l.split(": ", 1) for l in head.strip().split("\n"))
            pages.append({"slug": f.stem.split("-", 1)[1], "lang": lang, **meta, "body": md(body)})
        site[lang] = pages
    slugs = [[p["slug"] for p in site[l]] for l in LANGS]
    assert all(s == slugs[0] for s in slugs), "every language must have the same pages"
    return site

# ---------------------------------------------------------------- numbers ---
# Fixed width: a page has the same byte length before and after its own
# weight is written into it.
def kb(b, lang): return f"{b / 1024:6.1f}".replace(".", UI[lang]["dec"])
def pct(r):      return f"{max(0, round((1 - r) * 100)):3d}"
def rat(r, lang): return f"{r:5.3f}".replace(".", UI[lang]["dec"])

# ---------------------------------------------------------------- render ----
def uses_font(k, lang): return TIERS[k]["font"] and lang != "ar"   # Fraunces has no Arabic glyphs

def render(p, k, site, n, img):
    lang, u, t = p["lang"], UI[p["lang"]], TIERS[k]
    up, nxt = "../../", min(k + 1, FLOOR)
    pages = site[lang]
    head = ['<!doctype html>', f'<html lang="{lang}" dir="{u["dir"]}">', '<head>', '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width,initial-scale=1">',
            f'<title>{html.escape(p["title"])} · EROOM {k + 1}/{N}</title>',
            '<link rel="icon" href="data:,">']
    if t["css"] == "full": head.append(f'<link rel="stylesheet" href="{up}a/s.css">')
    if uses_font(k, lang):
        head.append(f'<style>@font-face{{font-family:F;src:url({up}a/fraunces-700.woff2) format("woff2");'
                    'font-weight:700;font-display:swap}:root{--fh:F,Georgia,serif}</style>')
    if t["css"] == "lite": head.append(f"<style>{CSS_LITE}</style>")
    if t["css"] == "mini": head.append(f"<style>{CSS_MINI}</style>")
    head.append(JS)
    head.append("</head>")

    nav = "".join(f'<li><a href="{up}{lang}/{nxt}/{q["slug"]}.html"' + (' aria-current="page"' if q is p else "")
                  + f'>{html.escape(q["nav"])}</a></li>' for q in pages)
    langs = "".join(f'<li><a href="{up}{l}/{nxt}/{p["slug"]}.html" lang="{l}" hreflang="{l}"'
                    + (' aria-current="true"' if l == lang else "") + f'>{UI[l]["name"]}</a></li>' for l in LANGS)
    hdr = (f'<a class="sk" href="#c">{u["skip"]}</a><header><div class="w">'
           f'<a class="brand" href="{up}{lang}/{nxt}/index.html">EROOM</a>'
           f'<nav aria-label="{u["nav"]}"><ul>{nav}</ul></nav>'
           f'<nav aria-label="{u["langs"]}" class="lg"><ul>{langs}</ul></nav></div></header>')

    me = n.get(("w", lang, p["slug"], k), 0)
    full = n.get(("w", lang, p["slug"], 0), 0)
    rows = [(u["page"], f'<b>{kb(me, lang)}</b> {u["kb"]}'),
            (u["session"], f'<b id="es">—</b> {u["kb"]} · {u["pages"]} <span id="en">0</span> · '
                           f'<span id="et">—</span> {u["kb"]} {u["sent"]}')]
    if k == 0:
        rows.append((u["cut"], u["ref"]))
    else:
        lo = n.get(("min", k - 1), 0)
        rows.append((u["cut"], u["atleast"].format(p=pct(me / lo if lo else 0))))
        rows.append((u["full"], f"{pct(me / full if full else 0)} %"))
    dl = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in rows)
    m = [f'<aside class="m" aria-label="{u["meter"]}"><p><strong>{u["step"].format(k=k + 1, n=N)}</strong> · '
         f'{u["steps"][k]}' + (f' · {u["floor"].format(t=THRESHOLD // 1024)}' if k == FLOOR else "") + "</p>",
         f"<dl>{dl}</dl>"]
    if t["css"] == "full":
        bars = "".join(f'<span class="{"on" if i == k else "done" if i < k else ""}" '
                       f'style="height:{n.get(("hpct", i), 0):3d}%"></span>' for i in range(N))
        m.append(f'<div class="lad" aria-hidden="true">{bars}</div>')
    m.append(f'<p id="el" class="s" data-t="{html.escape(u["live"])}" data-r="{html.escape(u["rel"])}">'
             f'{u["wait"]}</p><noscript><p>{u["nojs"]}</p></noscript></aside>')

    if img:
        src, w, h = img
        fig = (f'<figure><img src="{up}a/i/{src}" width="{w}" height="{h}" alt="{html.escape(p["alt"])}">'
               f'<figcaption>{u["fig"].format(k=k + 1)}</figcaption></figure>')
    else:
        fig = f'<p class="gone"><em>{html.escape(u["gone"].format(alt=p["alt"]))}</em></p>'

    body = (p["body"].replace("{{RAPPORT}}", report_table(lang, n))
                     .replace("{{ETAPES}}", steps_list(lang, n))
                     .replace("{{SEUIL}}", str(THRESHOLD // 1024)).replace("{{N}}", str(N)))
    other = [q for q in pages if q is not p][0]
    nxt_link = (f'<p class="next">{u["next"]} : <a href="{up}{lang}/{nxt}/{other["slug"]}.html">'
                f'{html.escape(other["title"])}</a></p>')
    foot = f'<footer><div class="w">{u["foot"]} <a href="https://boavizta.org/eroom">Boavizta</a> (CC BY-SA 4.0)</div></footer>'
    main = (f'<main class="w" id="c">{"".join(m)}<h1>{html.escape(p["title"])}</h1>{fig}'
            f'<article>{body}</article>{nxt_link}</main>')
    return "\n".join(head) + f"\n<body>\n{hdr}\n{main}\n{foot}\n</body>\n</html>\n"

def report_table(lang, n):
    u = UI[lang]
    out = [f'<table><caption>{u["cap"].format(u=u["kb"])}</caption><thead><tr>'
           + "".join(f"<th>{h}</th>" for h in u["th"]) + "</tr></thead><tbody>"]
    for k in range(N):
        cells = [kb(n.get(("min", k), 0), lang), kb(n.get(("max", k), 0), lang)]
        cells += ["—"] * 3 if k == 0 else [rat(n.get(("ratio", m, k), 0), lang) for m in METRICS]
        out.append(f"<tr><td>{k + 1}</td>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)

def steps_list(lang, n):
    u = UI[lang]
    items = [u["stepli"].format(k=k + 1, name=u["steps"][k],
                                desc=u["desc"][k].format(w=f'{n.get(("imgw", k), 0):4d}'),
                                max=kb(n.get(("max", k), 0), lang)) for k in range(N)]
    return "<ol>" + "".join(f"<li>{i}</li>" for i in items) + "</ol>"

# ---------------------------------------------------------------- images ----
SOURCE = Image.open(SRC / "assets" / "wafer-source.png").convert("RGB")

def scaled(width):
    return SOURCE.resize((width, round(width * SOURCE.height / SOURCE.width)), Image.LANCZOS)

def enc_webp(width, q):
    im = scaled(width); b = io.BytesIO(); im.save(b, "WEBP", quality=q, method=6)
    return b.getvalue(), im.width, im.height

def enc_dither(width):
    g = scaled(width).convert("L").point(lambda v: min(255, int(v * 1.6)))
    pal = g.convert("1").convert("P")                      # Floyd-Steinberg
    pal.putpalette([27, 31, 42, 246, 243, 236] + [0] * 762)
    b = io.BytesIO(); pal.save(b, "PNG", optimize=True, bits=1)
    return b.getvalue(), pal.width, pal.height

def best_webp(budget):
    """Largest width that still allows quality >= 50, else the best we can get."""
    fallback = None
    for width in (1600, 1400, 1200, 1000, 860, 720, 600, 480, 400, 320, 240):
        lo, hi, got = 25, 85, None
        while lo <= hi:
            q = (lo + hi) // 2
            data = enc_webp(width, q)
            if len(data[0]) <= budget: got, lo = (data, q), q + 1
            else: hi = q - 1
        if got and got[1] >= 50: return got[0], got[1]
        if got and not fallback: fallback = got
    if fallback: return fallback
    raise SystemExit(f"no WebP fits in {budget} B")

def best_dither(budget):
    best = None
    for width in range(800, 79, -16):  # displayed width is at most ~800 px: never larger
        data = enc_dither(width)
        if len(data[0]) <= budget: best = data; break
    if not best: raise SystemExit(f"no dithered image fits in {budget} B")
    return best, None

# ---------------------------------------------------------------- build -----
def main():
    site = load_pages()
    allp = [p for l in LANGS for p in site[l]]
    if OUT.exists(): shutil.rmtree(OUT)
    (OUT / "a" / "i").mkdir(parents=True)
    for f in ("s.css", "fraunces-700.woff2", "FRAUNCES-OFL.txt"):
        shutil.copy(SRC / "assets" / f, OUT / "a" / f)
    asset = {f: (OUT / "a" / f).read_bytes() for f in ("s.css", "fraunces-700.woff2")}

    def deps(k, lang):
        return ([asset["s.css"]] if TIERS[k]["css"] == "full" else []) + \
               ([asset["fraunces-700.woff2"]] if uses_font(k, lang) else [])

    images, imgq = {}, {}
    def page_bytes(p, k, n):
        im = images.get(k)
        return render(p, k, site, n, (im[0], im[2], im[3]) if im else None).encode()

    # top-down: step 0 natural, each later step searched against the previous one
    raw = {}
    for k in range(N):
        t = TIERS[k]
        name = f"wafer-{k + 1}." + ("webp" if t["img"] == "webp" else "png")
        if t["img"]:
            images[k] = (name, b"", 1600, 900)  # placeholder with 4-digit sizes
        fixed = {p_id(p): len(page_bytes(p, k, {})) + sum(map(len, deps(k, p["lang"]))) for p in allp}
        if k == 0:
            data, w, h = enc_webp(*NATURAL_WEBP); imgq[k] = NATURAL_WEBP[1]
        elif t["img"]:
            prev_min = min(raw[(i, k - 1)] for i in fixed)
            budget = int(SAFE * prev_min) - max(fixed.values())
            (data, w, h), imgq[k] = best_webp(budget) if t["img"] == "webp" else best_dither(budget)
        if t["img"]:
            images[k] = (name, data, w, h)
        for p in allp:
            raw[(p_id(p), k)] = len(page_bytes(p, k, {})) + sum(map(len, deps(k, p["lang"]))) + \
                                (len(images[k][1]) if t["img"] else 0)

    comp = {"raw": len, "gz": lambda b: len(gzip.compress(b, 6, mtime=0)),
            "br": lambda b: len(brotli.compress(b, quality=11))}

    def weights(n):
        w = {m: {} for m in METRICS}
        for k in range(N):
            for p in allp:
                pb = page_bytes(p, k, n)
                img = len(images[k][1]) if k in images else 0
                for m in METRICS:
                    w[m][(p_id(p), k)] = comp[m](pb) + sum(comp[m](d) for d in deps(k, p["lang"])) + img
        return w

    n = {}
    for _ in range(3):  # numbers are fixed width; gz/br move by a few bytes, then stabilise
        w = weights(n)
        n = {("imgw", k): images[k][2] for k in images}
        for (pid, k), v in w["raw"].items():
            n[("w", *pid.split("/"), k)] = v
        top = max(w["raw"].values())
        for k in range(N):
            vals = [w["raw"][(p_id(p), k)] for p in allp]
            n[("min", k)], n[("max", k)] = min(vals), max(vals)
            n[("hpct", k)] = max(3, round(100 * n[("max", k)] / top))
            if k:
                for m in METRICS:
                    n[("ratio", m, k)] = max(w[m][(p_id(p), k)] for p in allp) / \
                                         min(w[m][(p_id(p), k - 1)] for p in allp)
    assert w["raw"] == raw, "fixed-width numbers changed a page length"

    for k in range(N):
        for lang in LANGS:
            d = OUT / lang / str(k); d.mkdir(parents=True, exist_ok=True)
            for p in site[lang]:
                (d / f'{p["slug"]}.html').write_bytes(page_bytes(p, k, n))
        if k in images:
            (OUT / "a" / "i" / images[k][0]).write_bytes(images[k][1])
    # entry point: French step 1 home at the site root
    (OUT / "index.html").write_text((OUT / "fr" / "0" / "index.html").read_text("utf-8").replace("../../", ""), "utf-8")

    report = {
        "rule": "weight(next) <= 2/3 * weight(previous) or weight(next) <= threshold; "
                "checked as max(step k+1) vs min(step k)",
        "threshold_bytes": THRESHOLD, "safety_target": SAFE, "steps": [
            {"step": k + 1, "name": UI["fr"]["steps"][k],
             "image": ({"file": images[k][0], "bytes": len(images[k][1]), "width": images[k][2],
                        "quality": imgq.get(k)} if k in images else None),
             **{m: {"min": min(w[m][(p_id(p), k)] for p in allp), "max": max(w[m][(p_id(p), k)] for p in allp),
                    **({"worst_ratio": round(n[("ratio", m, k)], 4)} if k else {})} for m in METRICS},
             "pages": {p_id(p): w["raw"][(p_id(p), k)] for p in allp}}
            for k in range(N)]}
    (OUT / "rapport.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), "utf-8")

    print(f"{'step':>4} {'image':>22} {'raw min':>8} {'raw max':>8} " + " ".join(f"{m:>6}" for m in METRICS))
    for s in report["steps"]:
        im = f'{s["image"]["width"]}px {s["image"]["bytes"]}B' if s["image"] else "-"
        print(f"{s['step']:>4} {im:>22} {s['raw']['min']:>8} {s['raw']['max']:>8} "
              + " ".join(f"{s[m].get('worst_ratio', 0):6.3f}" for m in METRICS))
    bad = [(s["step"], m) for s in report["steps"][1:] for m in METRICS
           if s[m]["worst_ratio"] > LIMIT and s[m]["max"] > THRESHOLD]
    if report["steps"][-1]["raw"]["max"] > THRESHOLD: bad.append("floor above threshold")
    if bad: raise SystemExit(f"RULE VIOLATED: {bad}")
    print("OK: every possible page change respects the rule.")

def p_id(p): return f'{p["lang"]}/{p["slug"]}'

if __name__ == "__main__":
    main()
