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
import gzip, html, io, json, math, re, shutil, sys
from pathlib import Path
import brotli
from PIL import Image
from PIL import features
try:
    import numpy, oxipng   # display-quality search, lossless PNG optimisation
    from zlib_ng import gzip_ng   # pinned gzip: the same sizes on every machine (stdlib zlib varies by Python build)
except ImportError as e:
    raise SystemExit(f"missing dependency ({e.name}): pip install -r requirements.txt")
if not features.check("avif"):
    raise SystemExit("this Pillow cannot write AVIF: pip install -r requirements.txt (Pillow >= 11.3 wheels include it)")

ROOT = Path(__file__).parent
SRC = ROOT / "src"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"

LIMIT = 2 / 3          # rule of the challenge
SAFE = 0.655           # our target under 2/3 (0.667); checked on raw, gzip and brotli at every build
THRESHOLD = 10 * 1024  # our minimum threshold, bytes
LANGS = ["fr", "en", "ar"]
METRICS = ("raw", "gz", "br")

# Steps. "fit": the image is searched, never padded.
TIERS = [
    {"font": True,  "css": "full", "img": "avif",   "fit": False},
    {"font": False, "css": "full", "img": "avif",   "fit": True},
    {"font": False, "css": "full", "img": "avif",   "fit": True},
    {"font": False, "css": "lite", "img": "dither", "fit": True},
    {"font": False, "css": "mini", "img": None,     "fit": False},
]
N = len(TIERS)
FLOOR = N - 1
NATURAL_WEBP = (1600, 80)  # step 0 fallback: common practice for a hero image on retina screens
# Experiment A: AVIF first, WebP as <picture> fallback. Qualities calibrated by
# tools/avif_calibrate.py: AVIF q56 has the SSIM of WebP q80 at 1600 px, and
# Later steps: the AVIF with the best display quality that fits (see best_avif).
NATURAL_AVIF = (1600, 56)
AVIF_SPEED = 4
FONT = "fraunces-700-latin.woff2"   # tools/subset_font.py: Latin + French, all OpenType features

UI = {
 "fr": {"dir": "ltr", "name": "Français", "dec": ",", "kb": "ko",
   "steps": ["complète", "sans police", "image allégée", "tramage", "l'essentiel"],
   "desc": ["police dessinée, image AVIF {w} px ou WebP {wf} px selon le navigateur, feuille de style",
            "polices du système, image AVIF {w} px ou WebP {wf} px selon le navigateur",
            "image AVIF {w} px ou WebP {wf} px selon le navigateur",
            "image en deux tons {w} px, styles intégrés", "texte structuré, sans image"],
   "step": "Étape {k} sur {n}", "page": "Cette page", "session": "Votre session",
   "pages": "pages vues :", "sent": "transférés", "atleast": "≥ {p} %", "cut": "Réduction garantie", "ref": "page de référence", "under": "page sous le seuil de {t} ko",
   "full": "Économie vs version complète", "floor": "Seuil de {t} ko atteint",
   "live": "Mesuré par votre navigateur : {d} ko pour cette page, dont {t} ko transférés{r}.",
   "rel": " · {p} % par rapport à la page précédente",
   "wait": "Mesure en direct…", "nojs": "Le total de session est mesuré par un petit script, désactivé ici.",
   "nojsf": "Sans script, le poids affiché est celui d'un navigateur qui lit AVIF ; avec WebP, cette page pèse {wf} ko. Le total de session n'est pas mesuré.",
   "fig": "Image réencodée pour l'étape {k}.", "gone": "Image retirée à cette étape. Elle montrait : {alt}",
   "next": "Continuer la visite", "skip": "Aller au contenu", "nav": "Principale", "langs": "Langues",
   "meter": "Compteur EROOM", "foot": "Nuit de l'Info 2026 · défi EROOM (Université d'Angers) · méthode",
   "th": ["Étape", "min", "max", "max WebP", "brut", "gzip", "brotli"], "cap": "Poids par étape ({u}, sans cache ; min et max avec AVIF, puis max avec WebP) et pire rapport avec l'étape précédente (limite 0,667)",
   "stepli": "<strong>Étape {k} · {name}</strong> : {desc}. Au plus {max} ko{alt}.", "alt": " avec AVIF, {maxf} ko avec WebP"},
 "en": {"dir": "ltr", "name": "English", "dec": ".", "kb": "KB",
   "steps": ["complete", "no web font", "lighter image", "dithered", "essentials"],
   "desc": ["designed typeface, {w} px AVIF or {wf} px WebP image depending on the browser, stylesheet",
            "system fonts, {w} px AVIF or {wf} px WebP image depending on the browser",
            "{w} px AVIF or {wf} px WebP image depending on the browser",
            "two-tone {w} px image, inline styles", "structured text, no image"],
   "step": "Step {k} of {n}", "page": "This page", "session": "Your session",
   "pages": "pages viewed:", "sent": "transferred", "atleast": "≥ {p} %", "cut": "Guaranteed reduction", "ref": "reference page", "under": "page under the {t} KB threshold",
   "full": "Saving vs full version", "floor": "{t} KB threshold reached",
   "live": "Measured by your browser: {d} KB for this page, {t} KB of it transferred{r}.",
   "rel": " · {p} % vs the previous page",
   "wait": "Live measurement…", "nojs": "The session total is measured by a small script, disabled here.",
   "nojsf": "Without the script, the weight shown is the one for a browser that reads AVIF; with WebP, this page weighs {wf} KB. The session total is not measured.",
   "fig": "Image re-encoded for step {k}.", "gone": "Image removed at this step. It showed: {alt}",
   "next": "Continue your visit", "skip": "Skip to content", "nav": "Main", "langs": "Languages",
   "meter": "EROOM meter", "foot": "Nuit de l'Info 2026 · EROOM challenge (Université d'Angers) · method",
   "th": ["Step", "min", "max", "max WebP", "raw", "gzip", "brotli"], "cap": "Weight per step ({u}, no cache; min and max with AVIF, then max with WebP) and worst ratio to the previous step (limit 0.667)",
   "stepli": "<strong>Step {k} · {name}</strong>: {desc}. At most {max} KB{alt}.", "alt": " with AVIF, {maxf} KB with WebP"},
 "ar": {"dir": "rtl", "name": "العربية", "dec": ",", "kb": "ك.ب",
   "steps": ["كاملة", "بلا خط مخصص", "صورة أخف", "صورة نقطية", "الأساسي"],
   "desc": ["صورة AVIF بعرض {w} بكسل أو WebP بعرض {wf} بكسل حسب المتصفح، وملف تنسيق",
            "خطوط النظام وصورة AVIF بعرض {w} بكسل أو WebP بعرض {wf} بكسل حسب المتصفح",
            "صورة AVIF بعرض {w} بكسل أو WebP بعرض {wf} بكسل حسب المتصفح",
            "صورة بلونين بعرض {w} بكسل وتنسيق داخلي", "نص منظم بلا صورة"],
   "step": "الخطوة {k} من {n}", "page": "هذه الصفحة", "session": "جلستك",
   "pages": "الصفحات المعروضة:", "sent": "منقولة", "atleast": "{p} % على الأقل", "cut": "التخفيض المضمون", "ref": "الصفحة المرجعية", "under": "صفحة تحت حد {t} ك.ب",
   "full": "التوفير مقارنة بالنسخة الكاملة", "floor": "تم بلوغ حد {t} ك.ب",
   "live": "قاسها متصفحك: {d} ك.ب لهذه الصفحة، منها {t} ك.ب منقولة{r}.",
   "rel": " · {p} % مقارنة بالصفحة السابقة",
   "wait": "قياس مباشر…", "nojs": "يُقاس مجموع الجلسة بسكربت صغير معطّل هنا.",
   "nojsf": "من دون السكربت، الوزن المعروض هو وزنها في متصفح يقرأ AVIF؛ ومع WebP تزن هذه الصفحة {wf} ك.ب. ولا يُقاس مجموع الجلسة.",
   "fig": "صورة أُعيد ترميزها للخطوة {k}.", "gone": "أُزيلت الصورة في هذه الخطوة. كانت تُظهر: {alt}",
   "next": "تابع الزيارة", "skip": "انتقل إلى المحتوى", "nav": "القائمة الرئيسية", "langs": "اللغات",
   "meter": "عدّاد EROOM", "foot": "Nuit de l'Info 2026 · تحدي EROOM (جامعة أنجيه) · المنهجية",
   "th": ["الخطوة", "الأدنى", "الأقصى", "الأقصى WebP", "خام", "gzip", "brotli"], "cap": "الوزن لكل خطوة ({u}، بلا ذاكرة مؤقتة؛ الأدنى والأقصى مع AVIF ثم الأقصى مع WebP) وأسوأ نسبة مقارنة بالخطوة السابقة (الحد 0,667)",
   "stepli": "<strong>الخطوة {k} · {name}</strong>: {desc}. {max} ك.ب على الأكثر{alt}.", "alt": " مع AVIF، و{maxf} ك.ب مع WebP"},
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
      'r=!o&&S.p?l.dataset.r.replace("{p}",(d>S.p?"+":"")+Math.round((d/S.p-1)*100)):"";S.t+=t;if(!o){S.d+=d;S.n++;S.p=d}'
      'try{sessionStorage.setItem(K,JSON.stringify(S))}catch(e){}show(S);$("ew").textContent=f(d);'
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
def pct_floor(r): return f"{max(0, math.floor((1 - r) * 100 + 1e-9)):3d}"   # for "at least" claims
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
        head.append(f'<style>@font-face{{font-family:F;src:url({up}a/{FONT}) format("woff2");'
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
    mef, fullf = n.get(("wf", lang, p["slug"], k), 0), n.get(("wf", lang, p["slug"], 0), 0)
    # "This page": computed here for an AVIF browser; the script replaces it with the weight the
    # browser really loaded (AVIF or WebP). Guarantees: lower bounds valid with AVIF AND with WebP.
    rows = [(u["page"], f'<b id="ew">{kb(me, lang)}</b> {u["kb"]}'),
            (u["session"], f'<b id="es">—</b> {u["kb"]} · {u["pages"]} <span id="en">0</span> · '
                           f'<span id="et">—</span> {u["kb"]} {u["sent"]}')]
    if k == 0:
        rows.append((u["cut"], u["ref"]))
    else:
        lo, lof = n.get(("min", k - 1), 0), n.get(("minf", k - 1), 0)
        worst = max(me / lo if lo else 1, mef / lof if lof else 1)
        # last step: its links lead to pages of the same step, so no reduction is promised there:
        # the page is under the threshold, which is what the official rule asks
        rows.append((u["cut"], u["under"].format(t=THRESHOLD // 1024) if k == FLOOR else u["atleast"].format(p=pct_floor(worst))))
        worst = max(me / full if full else 1, mef / fullf if fullf else 1)
        rows.append((u["full"], u["atleast"].format(p=pct_floor(worst))))
    dl = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in rows)
    m = [f'<aside class="m" aria-label="{u["meter"]}"><p><strong>{u["step"].format(k=k + 1, n=N)}</strong> · '
         f'{u["steps"][k]}' + (f' · {u["floor"].format(t=THRESHOLD // 1024)}' if k == FLOOR else "") + "</p>",
         f"<dl>{dl}</dl>"]
    # without JavaScript: a page with <picture> also gives its weight in the WebP world
    nojs = u["nojsf"].format(wf=f"<b>{kb(mef, lang)}</b>") if img and img[3] else u["nojs"]
    if t["css"] == "full":
        bars = "".join(f'<span class="{"on" if i == k else "done" if i < k else ""}" '
                       f'style="height:{n.get(("hpct", i), 0):3d}%"></span>' for i in range(N))
        m.append(f'<div class="lad" aria-hidden="true">{bars}</div>')
    m.append(f'<p id="el" class="s" data-t="{html.escape(u["live"])}" data-r="{html.escape(u["rel"])}">'
             f'{u["wait"]}</p><noscript><p>{nojs}</p></noscript></aside>')

    if img:
        src, w, h, avif = img
        tag = f'<img src="{up}a/i/{src}" width="{w}" height="{h}" alt="{html.escape(p["alt"])}">'
        if avif: tag = f'<picture><source srcset="{up}a/i/{avif}" type="image/avif">{tag}</picture>'
        fig = f'<figure>{tag}<figcaption>{u["fig"].format(k=k + 1)}</figcaption></figure>'
    else:
        fig = f'<p class="gone"><em>{html.escape(u["gone"].format(alt=p["alt"]))}</em></p>'

    body = (p["body"].replace("{{RAPPORT}}", report_table(lang, n))
                     .replace("{{ETAPES}}", steps_list(lang, n))
                     .replace("{{SEUIL}}", str(THRESHOLD // 1024)).replace("{{MARGE}}", f"{SAFE * 100:g}".replace(".", u["dec"])).replace("{{N}}", str(N)))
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
        cells = [kb(n.get(("min", k), 0), lang), kb(n.get(("max", k), 0), lang), kb(n.get(("maxf", k), 0), lang)]
        cells += ["—"] * 3 if k == 0 else [rat(n.get(("ratio", m, k), 0), lang) for m in METRICS]
        out.append(f"<tr><td>{k + 1}</td>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)

def steps_list(lang, n):
    u = UI[lang]
    def alt(k):
        if TIERS[k]["img"] != "avif": return ""
        return u["alt"].format(maxf=kb(n.get(("maxf", k), 0), lang))
    items = [u["stepli"].format(k=k + 1, name=u["steps"][k],
                                desc=u["desc"][k].format(w=f'{n.get(("imgw", k), 0):4d}', wf=f'{n.get(("imgwf", k), 0):4d}'),
                                max=kb(n.get(("max", k), 0), lang), alt=alt(k)) for k in range(N)]
    return "<ol>" + "".join(f"<li>{i}</li>" for i in items) + "</ol>"

# ---------------------------------------------------------------- images ----
SOURCE = Image.open(SRC / "assets" / "wafer-source.png").convert("RGB")

def scaled(width):
    return SOURCE.resize((width, round(width * SOURCE.height / SOURCE.width)), Image.LANCZOS)

def enc_webp(width, q):
    im = scaled(width); b = io.BytesIO(); im.save(b, "WEBP", quality=q, method=6)
    return b.getvalue(), im.width, im.height

_avif = {}
def enc_avif(width, q):
    if (width, q) not in _avif:
        im = scaled(width); b = io.BytesIO(); im.save(b, "AVIF", quality=q, speed=AVIF_SPEED)
        _avif[(width, q)] = (b.getvalue(), im.width, im.height)
    return _avif[(width, q)]

# Display quality: the image as the visitor sees it, i.e. resized to the display
# width (1600 px = about 800 CSS px on a DPR-2 screen), compared with the source.
# SSIM with a 7x7 uniform window, identical to skimage.metrics.structural_similarity
# (default parameters, channel_axis=2), written with numpy only.
DISPLAY = (1600, 900)
def _ssim(a, b):
    import numpy as np
    def win(x):  # mean over every 7x7 window (valid region)
        c = np.cumsum(np.cumsum(np.pad(x, ((1, 0), (1, 0))), 0), 1)
        return (c[7:, 7:] - c[:-7, 7:] - c[7:, :-7] + c[:-7, :-7]) / 49
    out = []
    for ch in range(3):
        x, y = a[..., ch].astype(np.float64), b[..., ch].astype(np.float64)
        ux, uy = win(x), win(y); norm = 49 / 48
        vx, vy, vxy = norm * (win(x * x) - ux * ux), norm * (win(y * y) - uy * uy), norm * (win(x * y) - ux * uy)
        c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
        out.append((((2 * ux * uy + c1) * (2 * vxy + c2)) / ((ux * ux + uy * uy + c1) * (vx + vy + c2))).mean())
    return float(sum(out) / 3)
_REF = None
def display_quality(data):
    import numpy as np
    global _REF
    if _REF is None: _REF = np.asarray(SOURCE.resize(DISPLAY, Image.LANCZOS))
    im = Image.open(io.BytesIO(data)).convert("RGB").resize(DISPLAY, Image.BILINEAR)
    return _ssim(_REF, np.asarray(im))

def best_avif(budget):
    """Among all widths, the AVIF that fits the budget with the best display quality."""
    best = None
    for width in range(1600, 399, -80):
        lo, hi, got = 1, 90, None
        while lo <= hi:
            q = (lo + hi) // 2
            data = enc_avif(width, q)
            if len(data[0]) <= budget: got, lo = (data, q), q + 1
            else: hi = q - 1
        if got:
            dq = display_quality(got[0][0])
            if not best or dq > best[2]: best = (got[0], got[1], dq)
    if not best: raise SystemExit(f"no AVIF fits in {budget} B")
    return best[0], best[1]

# Ordered (Bayer 8x8) dithering: a regular pattern, like a printed halftone. It compresses
# 2.5 to 3 times better than Floyd-Steinberg error diffusion, so the image can be much wider
# for the same bytes (page 4 must stay under the 10 KB threshold).
BAYER8 = [[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26], [12, 44, 4, 36, 14, 46, 6, 38],
          [60, 28, 52, 20, 62, 30, 54, 22], [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
          [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]

def enc_dither(width):
    g = numpy.asarray(scaled(width).convert("L").point(lambda v: min(255, int(v * 1.6))), dtype=numpy.float32) / 255
    t = (numpy.tile(numpy.array(BAYER8), (g.shape[0] // 8 + 1, g.shape[1] // 8 + 1))[:g.shape[0], :g.shape[1]] + 0.5) / 64
    pal = Image.fromarray(((g > t) * 255).astype(numpy.uint8)).convert("1").convert("P")
    pal.putpalette([27, 31, 42, 246, 243, 236] + [0] * 762)
    b = io.BytesIO(); pal.save(b, "PNG", optimize=True, bits=1)
    data = b.getvalue()
    data = oxipng.optimize_from_memory(data, level=6, strip=oxipng.StripChunks.safe())
    return data, pal.width, pal.height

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
    for f in ("s.css", FONT, "FRAUNCES-OFL.txt"):
        shutil.copy(SRC / "assets" / f, OUT / "a" / f)
    asset = {f: (OUT / "a" / f).read_bytes() for f in ("s.css", FONT)}

    def deps(k, lang):
        return ([asset["s.css"]] if TIERS[k]["css"] == "full" else []) + \
               ([asset[FONT]] if uses_font(k, lang) else [])

    # images[k] = {"main": (name, data, w, h), "avif": (name, data, w, h) | None}
    # Two worlds are built and checked: "modern" downloads the AVIF, "fallback" the <img src>.
    images, imgq = {}, {}
    def page_bytes(p, k, n):
        im = images.get(k)
        if not im: return render(p, k, site, n, None).encode()
        mn, av = im["main"], im["avif"]
        dims = av or mn   # width/height attributes: the image modern browsers display
        return render(p, k, site, n, (mn[0], dims[2], dims[3], av[0] if av else None)).encode()
    def img_len(k, world):
        im = images.get(k)
        if not im: return 0
        return len((im["avif"] if world == "modern" and im["avif"] else im["main"])[1])

    # top-down: step 0 natural, each later step searched against the previous one,
    # separately in each world; a page under the threshold is always allowed.
    raw = {}
    for k in range(N):
        t = TIERS[k]
        if t["img"]:
            ext = "png" if t["img"] == "dither" else "webp"
            ph = (f"wafer-{k + 1}.{ext}", b"", 1600, 900)
            images[k] = {"main": ph, "avif": (f"wafer-{k + 1}.avif", b"", 1600, 900) if t["img"] == "avif" else None}
        fixed = {p_id(p): len(page_bytes(p, k, {})) + sum(map(len, deps(k, p["lang"]))) for p in allp}
        def budget(world):
            prev_min = min(raw[(i, k - 1, world)] for i in fixed)
            return int(max(SAFE * prev_min, THRESHOLD)) - max(fixed.values())
        if t["img"] == "avif":
            if k == 0:
                av, imgq[(k, "avif")] = enc_avif(*NATURAL_AVIF), NATURAL_AVIF[1]
                wb, imgq[(k, "webp")] = enc_webp(*NATURAL_WEBP), NATURAL_WEBP[1]
            else:
                av, imgq[(k, "avif")] = best_avif(budget("modern"))
                wb, imgq[(k, "webp")] = best_webp(budget("fallback"))
            images[k] = {"main": (f"wafer-{k + 1}.webp", *wb), "avif": (f"wafer-{k + 1}.avif", *av)}
        elif t["img"] == "dither":
            data, imgq[(k, "png")] = best_dither(min(budget("modern"), budget("fallback")))
            images[k] = {"main": (f"wafer-{k + 1}.png", *data), "avif": None}
        for p in allp:
            for world in ("modern", "fallback"):
                raw[(p_id(p), k, world)] = len(page_bytes(p, k, {})) + sum(map(len, deps(k, p["lang"]))) + img_len(k, world)

    comp = {"raw": len, "gz": lambda b: len(gzip_ng.compress(b, 6, mtime=0)),
            "br": lambda b: len(brotli.compress(b, quality=11))}

    def weights(n, world="modern"):
        w = {m: {} for m in METRICS}
        for k in range(N):
            for p in allp:
                pb = page_bytes(p, k, n)
                img = img_len(k, world)
                for m in METRICS:
                    w[m][(p_id(p), k)] = comp[m](pb) + sum(comp[m](d) for d in deps(k, p["lang"])) + img
        return w

    n = {}
    for _ in range(3):  # numbers are fixed width; gz/br move by a few bytes, then stabilise
        w, wfl = weights(n), weights(n, "fallback")
        n = {("imgw", k): (images[k]["avif"] or images[k]["main"])[2] for k in images}
        n.update({("imgwf", k): images[k]["main"][2] for k in images})
        for (pid, k), v in w["raw"].items():
            n[("w", *pid.split("/"), k)] = v
        for (pid, k), v in wfl["raw"].items():
            n[("wf", *pid.split("/"), k)] = v
        for k in range(N):
            vals = [wfl["raw"][(p_id(p), k)] for p in allp]
            n[("minf", k)], n[("maxf", k)] = min(vals), max(vals)
        top = max(w["raw"].values())
        for k in range(N):
            vals = [w["raw"][(p_id(p), k)] for p in allp]
            n[("min", k)], n[("max", k)] = min(vals), max(vals)
            n[("hpct", k)] = max(3, round(100 * n[("max", k)] / top))
            if k:
                for m in METRICS:
                    n[("ratio", m, k)] = max(w[m][(p_id(p), k)] for p in allp) / \
                                         min(w[m][(p_id(p), k - 1)] for p in allp)
    assert w["raw"] == {(i, k): v for (i, k, wd), v in raw.items() if wd == "modern"}, "fixed-width numbers changed a page length"
    wf = weights(n, "fallback")

    for k in range(N):
        for lang in LANGS:
            d = OUT / lang / str(k); d.mkdir(parents=True, exist_ok=True)
            for p in site[lang]:
                (d / f'{p["slug"]}.html').write_bytes(page_bytes(p, k, n))
        if k in images:
            for im in (images[k]["main"], images[k]["avif"]):
                if im: (OUT / "a" / "i" / im[0]).write_bytes(im[1])
    # entry point: French step 1 home at the site root
    # The root copy has shorter paths, so it is a few bytes lighter: it prints its OWN weight
    # (fixed-width number, so writing it does not change the length).
    root = (OUT / "fr" / "0" / "index.html").read_text("utf-8").replace("../../", "")
    rw = len(root.encode()) + sum(map(len, deps(0, "fr"))) + img_len(0, "modern")
    old, new = f'<b id="ew">{kb(n[("w", "fr", "index", 0)], "fr")}</b>', f'<b id="ew">{kb(rw, "fr")}</b>'
    assert root.count(old) == 1 and len(old) == len(new)
    root = root.replace(old, new)
    rwf = len(root.encode()) + sum(map(len, deps(0, "fr"))) + img_len(0, "fallback")
    old, new = f'<b>{kb(n[("wf", "fr", "index", 0)], "fr")}</b>', f'<b>{kb(rwf, "fr")}</b>'
    assert root.count(old) == 1 and len(old) == len(new)
    (OUT / "index.html").write_text(root.replace(old, new), "utf-8")

    report = {
        "rule": "weight(next) <= 2/3 * weight(previous) or weight(next) <= threshold; "
                "checked as max(step k+1) vs min(step k)",
        "threshold_bytes": THRESHOLD, "safety_target": SAFE, "steps": [
            {"step": k + 1, "name": UI["fr"]["steps"][k],
             "image": ({"file": (images[k]["avif"] or images[k]["main"])[0],
                        "bytes": len((images[k]["avif"] or images[k]["main"])[1]),
                        "width": (images[k]["avif"] or images[k]["main"])[2],
                        "quality": imgq.get((k, "avif"), imgq.get((k, "png"))),
                        **({"fallback": {"file": images[k]["main"][0], "bytes": len(images[k]["main"][1]),
                                         "width": images[k]["main"][2], "quality": imgq.get((k, "webp"))}}
                           if images[k]["avif"] else {})} if k in images else None),
             **{m: {"min": min(w[m][(p_id(p), k)] for p in allp), "max": max(w[m][(p_id(p), k)] for p in allp),
                    **({"worst_ratio": round(n[("ratio", m, k)], 4)} if k else {})} for m in METRICS},
             "pages": {p_id(p): w["raw"][(p_id(p), k)] for p in allp},
             "fallback_world": {m: {"min": min(wf[m][(p_id(p), k)] for p in allp), "max": max(wf[m][(p_id(p), k)] for p in allp),
                                    **({"worst_ratio": round(max(wf[m][(p_id(p), k)] for p in allp) /
                                                             min(wf[m][(p_id(p), k - 1)] for p in allp), 4)} if k else {})}
                                for m in METRICS}}
            for k in range(N)]}
    (OUT / "rapport.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), "utf-8")

    print(f"{'step':>4} {'image':>22} {'raw min':>8} {'raw max':>8} " + " ".join(f"{m:>6}" for m in METRICS))
    for s in report["steps"]:
        im = f'{s["image"]["width"]}px {s["image"]["bytes"]}B' if s["image"] else "-"
        if s["image"] and s["image"].get("fallback"): im += f' (webp {s["image"]["fallback"]["width"]}px {s["image"]["fallback"]["bytes"]}B)'
        print(f"{s['step']:>4} {im:>22} {s['raw']['min']:>8} {s['raw']['max']:>8} "
              + " ".join(f"{s[m].get('worst_ratio', 0):6.3f}" for m in METRICS))
    bad = [(s["step"], m) for s in report["steps"][1:] for m in METRICS
           if s[m]["worst_ratio"] > LIMIT and s[m]["max"] > THRESHOLD]
    bad += [(s["step"], "fallback " + m) for s in report["steps"][1:] for m in METRICS
            if s["fallback_world"][m]["worst_ratio"] > LIMIT and s["fallback_world"][m]["max"] > THRESHOLD]
    if report["steps"][-1]["raw"]["max"] > THRESHOLD: bad.append("floor above threshold")
    if bad: raise SystemExit(f"RULE VIOLATED: {bad}")
    print("OK: every possible page change respects the rule.")

def p_id(p): return f'{p["lang"]}/{p["slug"]}'

if __name__ == "__main__":
    main()
