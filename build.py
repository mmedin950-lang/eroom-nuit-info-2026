#!/usr/bin/env python3
"""EROOM static site generator.

Every content page is rendered in N_TIERS versions ("étapes"). Links of tier k
always lead to tier k+1, so the weight depends on how many pages the visitor
has already seen, not on which page they open.

Budgets are derived bottom-up: the floor tier (pure HTML) is measured first,
then each tier above gets W(k) = W(k+1) / RATIO. The single source image is
re-encoded per page and per tier so that every page of a tier lands within
[FILL * W(k), W(k)]. Hence for ANY path:
    max(tier k+1) / min(tier k) <= RATIO / FILL < 2/3.

Usage: python3 build.py [outdir]
"""
import gzip, html, io, json, re, shutil, sys
from pathlib import Path
import brotli
from PIL import Image

ROOT = Path(__file__).parent
SRC = ROOT / "src"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"

N_TIERS = 8
RATIO = 0.57          # target ratio between consecutive tier budgets (margin under 2/3 for gzip/brotli too)
FILL = 0.95           # each page fills at least 95 % of its tier budget
LIMIT = 2 / 3         # rule of the challenge
THRESHOLD = 10 * 1024 # our minimum threshold (bytes, raw)
FLOOR = N_TIERS - 1

# What each tier keeps. Order of removal matches the content of the site.
TIERS = [
    # name,                font,  js,    css,     image
    ("abondance",          True,  True,  "full",  "jpeg"),
    ("premier régime",     True,  True,  "full",  "jpeg"),
    ("polices du système", False, True,  "full",  "jpeg"),
    ("image réduite",      False, True,  "full",  "jpeg"),
    ("sans script",        False, False, "full",  "jpeg"),
    ("tramage",            False, False, "lite",  "dither"),
    ("vignette",           False, False, "lite",  "dither"),
    ("l'essentiel",        False, False, "mini",  None),
]
assert len(TIERS) == N_TIERS

CSS_LITE = ("body{max-width:42rem;margin:0 auto;padding:0 1rem;font:1rem/1.6 system-ui,sans-serif;"
            "color:#1b1f2a;background:#f6f3ec}a{color:#2f5d50}nav ul{list-style:none;padding:0;display:flex;"
            "flex-wrap:wrap;gap:0 1rem}.m{border-left:4px solid #2f5d50;padding:.5rem .8rem;background:#fff;"
            "font-size:.9rem}img{width:100%;height:auto;image-rendering:pixelated}td,th{padding:0 .4rem;"
            "text-align:right}table{font-size:.85rem}")
CSS_MINI = "body{max-width:42rem;margin:auto;padding:0 1rem;font:1rem/1.6 sans-serif}nav ul{padding:0}nav li{display:inline;margin-right:1em}"

# ---------------------------------------------------------------- content ---
def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)
    t = re.sub(r"\[(.+?)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', t)
    return t

def md(text):
    out, lst = [], None
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().split("\n")
        if block.startswith("## "):
            out.append(f"<h2>{inline(block[3:].strip())}</h2>")
        elif block.strip() == "{{RAPPORT}}":
            out.append("{{RAPPORT}}")
        elif all(re.match(r"- ", l) for l in lines):
            out.append("<ul>" + "".join(f"<li>{inline(l[2:])}</li>" for l in lines) + "</ul>")
        elif all(re.match(r"\d+\. ", l) for l in lines):
            out.append("<ol>" + "".join(f"<li>{inline(l.split('. ', 1)[1])}</li>" for l in lines) + "</ol>")
        else:
            out.append(f"<p>{inline(' '.join(lines))}</p>")
    return "\n".join(out)

def load_pages():
    pages = []
    for f in sorted((SRC / "content").glob("*.md")):
        head, body = f.read_text("utf-8").split("\n---\n", 1)
        meta = dict(l.split(": ", 1) for l in head.strip().split("\n"))
        slug = f.stem.split("-", 1)[1]
        pages.append({"slug": slug, **meta, "body": md(body)})
    return pages

# ---------------------------------------------------------------- numbers ---
# All numbers printed in pages have a fixed width, so a page has the same byte
# length before and after its own weight is written into it.
def kb(b):  return f"{b / 1024:6.1f}".replace(".", ",")
def pct(r): return f"{max(0, round((1 - r) * 100)):3d}"
def rat(r): return f"{r:5.3f}".replace(".", ",")

# ---------------------------------------------------------------- render ----
def render(p, k, pages, n, img=None):
    """n: numbers dict (zeros on the first pass). img: (src, w, h) or None."""
    name, font, js, css, mode = TIERS[k]
    up = "../"
    nxt = min(k + 1, FLOOR)
    head = ['<!doctype html>', '<html lang="fr">', '<head>', '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width,initial-scale=1">',
            f'<title>{html.escape(p["title"])} · EROOM étape {k + 1}</title>',
            '<link rel="icon" href="data:,">',
            '<meta name="description" content="EROOM : chaque page pèse au moins un tiers de moins que la précédente.">']
    if css == "full":
        head.append(f'<link rel="stylesheet" href="{up}a/s.css">')
    if font:
        head.append(f'<style>@font-face{{font-family:F;src:url({up}a/fraunces-700.woff2) format("woff2");'
                    'font-weight:700;font-display:swap}:root{--fh:F,Georgia,serif}</style>')
    if css == "lite":
        head.append(f"<style>{CSS_LITE}</style>")
    if css == "mini":
        head.append(f"<style>{CSS_MINI}</style>")
    if js:
        head.append(f'<script src="{up}a/m.js" defer></script>')
    head.append("</head>")

    nav = "".join(
        f'<li><a href="{up}{nxt}/{q["slug"]}.html"' + (' aria-current="page"' if q is p else "")
        + f'>{html.escape(q["nav"])}</a></li>' for q in pages)
    hdr = (f'<header><div class="w"><a class="brand" href="{up}{nxt}/index.html">EROOM</a>'
           f'<nav aria-label="Principale"><ul>{nav}</ul></nav></div></header>')

    # ---- EROOM meter
    me = n.get(("w", p["slug"], k), 0)
    m = [f'<aside class="m" aria-label="Compteur EROOM"><p><strong>Étape {k + 1} sur {N_TIERS}</strong> · {name}</p>',
         f'<p>Poids de cette page, sans cache : <strong>{kb(me)} ko</strong></p>']
    if k == 0:
        m.append("<p>Point haut de référence : la page suivante pèsera au moins un tiers de moins.</p>")
    else:
        lo = n.get(("min", k - 1), 0)
        r = me / lo if lo else 0
        m.append(f"<p>Page la plus légère de l'étape précédente : {kb(lo)} ko · réduction d'au moins {pct(r)} %</p>")
    if k == FLOOR:
        m.append(f"<p>Seuil minimum atteint : chaque page reste sous {THRESHOLD // 1024} ko.</p>")
    if css == "full":
        bars = "".join(
            f'<span class="{"on" if i == k else "done" if i < k else ""}" '
            f'style="height:{n.get(("hpct", i), 0):3d}%"></span>' for i in range(N_TIERS))
        m.append(f'<div class="lad" aria-hidden="true">{bars}</div>')
    if js:
        m.append('<p id="live" aria-live="polite">Mesure en direct…</p>')
    m.append("</aside>")

    # ---- figure
    if img:
        src, w, h = img
        fig = (f'<figure><img src="{up}a/i/{src}" width="{w}" height="{h}" alt="{html.escape(p["alt"])}">'
               f'<figcaption>Image réencodée pour tenir le budget de l\'étape {k + 1}.</figcaption></figure>')
    else:
        fig = f'<p><em>Image retirée à cette étape. Elle montrait : {html.escape(p["alt"][0].lower() + p["alt"][1:])}</em></p>'

    body = p["body"].replace("{{RAPPORT}}", report_table(n))
    nexts = [q for q in pages if q is not p]
    nxt_link = (f'<p class="next">Continuer la visite : <a href="{up}{nxt}/{nexts[0]["slug"]}.html">'
                f'{html.escape(nexts[0]["title"])}</a></p>')
    foot = ('<footer><div class="w">Nuit de l\'Info 2026 · défi EROOM (Université d\'Angers) · '
            'méthode <a href="https://boavizta.org/eroom">Boavizta</a>, CC BY-SA 4.0</div></footer>')
    main = (f'<main class="w" id="contenu">{"".join(m)}<h1>{html.escape(p["title"])}</h1>'
            f'{fig}{body}{nxt_link}</main>')
    return "\n".join(head) + f"\n<body>\n{hdr}\n{main}\n{foot}\n</body>\n</html>\n"

def report_table(n):
    rows = ["<table><caption>Poids par étape (ko, sans cache) et pire rapport avec l'étape précédente</caption>",
            "<thead><tr><th>Étape</th><th>min</th><th>max</th><th>brut</th><th>gzip</th><th>brotli</th></tr></thead><tbody>"]
    for k in range(N_TIERS):
        cells = [kb(n.get(("min", k), 0)), kb(n.get(("max", k), 0))]
        if k == 0:
            cells += ["réf.", "réf.", "réf."]
        else:
            cells += [rat(n.get(("ratio", m, k), 0)) for m in ("raw", "gz", "br")]
        rows.append(f"<tr><td>{k + 1}</td>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    rows.append(f"</tbody></table><p>Limite du défi : 0,667. Seuil minimum fixé : {THRESHOLD // 1024} ko.</p>")
    return "".join(rows)

# ---------------------------------------------------------------- images ----
SOURCE = Image.open(SRC / "assets" / "wafer-source.jpg").convert("RGB")

def enc_jpeg(width, q):
    h = round(width * SOURCE.height / SOURCE.width)
    im = SOURCE.resize((width, h), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=q, optimize=True, progressive=True)
    return b.getvalue(), width, h

def enc_dither(width):
    h = round(width * SOURCE.height / SOURCE.width)
    g = SOURCE.convert("L").resize((width, h), Image.LANCZOS)
    g = g.point(lambda v: min(255, int(v * 1.6)))        # lift the dark background
    bw = g.convert("1")                                  # Floyd-Steinberg
    pal = bw.convert("P"); pal.putpalette([27, 31, 42, 246, 243, 236] + [0] * 762)
    b = io.BytesIO(); pal.save(b, "PNG", optimize=True, bits=1)
    return b.getvalue(), width, h

def fit_image(mode, budget):
    """Largest encoding <= budget, as close to it as possible."""
    best = None
    if mode == "jpeg":
        for width in (1600, 1400, 1200, 1000, 860, 720, 600, 480, 400, 320, 240):
            lo, hi = 20, 95
            while lo <= hi:
                q = (lo + hi) // 2
                data = enc_jpeg(width, q)
                if len(data[0]) <= budget:
                    if not best or len(data[0]) > len(best[0]): best = data
                    lo = q + 1
                else:
                    hi = q - 1
            if best and len(best[0]) >= FILL * budget: break
    else:
        lo, hi = 40, 1600
        while lo <= hi:
            w = (lo + hi) // 2
            data = enc_dither(w)
            if len(data[0]) <= budget:
                if not best or len(data[0]) > len(best[0]): best = data
                lo = w + 1
            else:
                hi = w - 1
        for w in range((best or (0, 40))[1] + 1, (best or (0, 40))[1] + 40):  # png size is not monotone
            data = enc_dither(w)
            if best[0] and len(best[0]) < len(data[0]) <= budget: best = data
    if not best:
        raise SystemExit(f"cannot fit {mode} image in {budget} B")
    return best

# ---------------------------------------------------------------- build -----
def main():
    pages = load_pages()
    if OUT.exists(): shutil.rmtree(OUT)
    (OUT / "a" / "i").mkdir(parents=True)
    for f in ("s.css", "m.js", "fraunces-700.woff2", "FRAUNCES-OFL.txt"):
        shutil.copy(SRC / "assets" / f, OUT / "a" / f)
    asset = lambda f: (OUT / "a" / f).read_bytes()

    def deps(k):
        _, font, js, css, _ = TIERS[k]
        return ([asset("s.css")] if css == "full" else []) + \
               ([asset("fraunces-700.woff2")] if font else []) + ([asset("m.js")] if js else [])

    zero = {}
    html_len = {(p["slug"], k): len(render(p, k, pages, zero, ("x", 0, 0) if TIERS[k][4] else None).encode())
                for p in pages for k in range(N_TIERS)}

    # floor first, then budgets bottom-up
    floor_max = max(html_len[(p["slug"], FLOOR)] for p in pages)
    if floor_max > THRESHOLD:
        raise SystemExit(f"floor page too heavy: {floor_max} B > threshold")
    budget = {FLOOR: floor_max}
    for k in range(FLOOR - 1, -1, -1):
        budget[k] = round(budget[k + 1] / RATIO)

    images = {}
    for k in range(N_TIERS):
        mode = TIERS[k][4]
        for p in pages:
            if mode:
                ext = "jpg" if mode == "jpeg" else "png"
                # html length grows by len(src) - 1 vs the "x" placeholder
                name = f'{p["slug"]}-{k + 1}.{ext}'
                fixed = html_len[(p["slug"], k)] + len(name) - 1 + sum(map(len, deps(k)))
                data, w, h = fit_image(mode, budget[k] - fixed)
                # width/height digits may change html length: account and refit if needed
                images[(p["slug"], k)] = (name, data, w, h)

    # pass 1: compute exact raw weights with zero numbers (fixed width => same length)
    def page_html(p, k, n):
        im = images.get((p["slug"], k))
        return render(p, k, pages, n, (im[0], im[2], im[3]) if im else None).encode()

    def weights(n, metric):
        comp = {"raw": lambda b: len(b), "gz": lambda b: len(gzip.compress(b, 6, mtime=0)),
                "br": lambda b: len(brotli.compress(b, quality=11))}[metric]
        out = {}
        for k in range(N_TIERS):
            dep = sum(comp(d) for d in deps(k))
            for p in pages:
                im = images.get((p["slug"], k))
                out[(p["slug"], k)] = comp(page_html(p, k, n)) + dep + (len(im[1]) if im else 0)
        return out

    n = {}
    for _ in range(4):  # converge: numbers are fixed width, gz/br move by a few bytes
        w = {m: weights(n, m) for m in ("raw", "gz", "br")}
        n = {}
        for (slug, k), v in w["raw"].items():
            n[("w", slug, k)] = v
        for k in range(N_TIERS):
            vals = [w["raw"][(p["slug"], k)] for p in pages]
            n[("min", k)], n[("max", k)] = min(vals), max(vals)
            n[("hpct", k)] = max(3, round(100 * n[("max", k)] / max(w["raw"].values())))
            if k:
                for m in ("raw", "gz", "br"):
                    n[("ratio", m, k)] = (max(w[m][(p["slug"], k)] for p in pages)
                                          / min(w[m][(p["slug"], k - 1)] for p in pages))

    # write
    for k in range(N_TIERS):
        (OUT / str(k)).mkdir(exist_ok=True)
        for p in pages:
            (OUT / str(k) / f'{p["slug"]}.html').write_bytes(page_html(p, k, n))
            im = images.get((p["slug"], k))
            if im: (OUT / "a" / "i" / im[0]).write_bytes(im[1])
    # entry point: tier 0 home, served at the root (paths rewritten one level up)
    root = (OUT / "0" / "index.html").read_text("utf-8").replace("../", "")
    (OUT / "index.html").write_text(root, "utf-8")

    report = {
        "rule": "max(tier k+1) <= 2/3 * min(tier k), for raw, gzip and brotli",
        "threshold_bytes": THRESHOLD, "tiers": [
            {"step": k + 1, "name": TIERS[k][0], "budget": budget[k],
             **{m: {"min": min(w[m][(p["slug"], k)] for p in pages),
                    "max": max(w[m][(p["slug"], k)] for p in pages),
                    **({"worst_ratio": round(n[("ratio", m, k)], 4)} if k else {})}
                for m in ("raw", "gz", "br")},
             "pages": {p["slug"]: w["raw"][(p["slug"], k)] for p in pages}}
            for k in range(N_TIERS)]}
    (OUT / "rapport.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), "utf-8")

    print(f"{'step':>4} {'budget':>8} {'raw min':>8} {'raw max':>8} {'raw':>6} {'gz':>6} {'br':>6}")
    for t in report["tiers"]:
        print(f"{t['step']:>4} {t['budget']:>8} {t['raw']['min']:>8} {t['raw']['max']:>8} "
              + " ".join(f"{t[m].get('worst_ratio', 0):6.3f}" for m in ("raw", "gz", "br")))
    bad = [(t["step"], m) for t in report["tiers"][1:] for m in ("raw", "gz", "br")
           if t[m]["worst_ratio"] > LIMIT]
    if report["tiers"][-1]["raw"]["max"] > THRESHOLD:
        bad.append(("floor above threshold",))
    if bad:
        raise SystemExit(f"RULE VIOLATED: {bad}")
    print("OK: every possible transition respects the 2/3 rule.")

if __name__ == "__main__":
    main()
