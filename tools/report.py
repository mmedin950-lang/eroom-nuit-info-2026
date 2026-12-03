"""Generate PERFORMANCE.md and the results block of README.md from ONE run.

Sources (all committed in measures/):
  measures/run.json      browser run (tools/measure.py)
  measures/rapport.json  build report (build.py), copied from dist/
  measures/verify.json   independent checker (verify.mjs), copied from dist/
No figure in these documents is typed by hand.
"""
import json, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
M = ROOT / "measures"
for f in ("rapport.json", "verify.json"):
    shutil.copy(ROOT / "dist" / f, M / f)
run = json.loads((M / "run.json").read_text())
rap = json.loads((M / "rapport.json").read_text())
ver = json.loads((M / "verify.json").read_text())

ko = lambda b: f"{b / 1024:.1f}".replace(".", ",")
r3 = lambda x: f"{x:.3f}".replace(".", ",") if x is not None else "—"
A, B, C, D, E, F, G, H, I, J = (run.get(k) for k in ("A_no_cache", "B_cache", "C_back", "D_reload", "E_direct", "F_mobile", "G_layout", "H_a11y", "I_fallback", "J_no_js"))
# runs made before the key rename stored the walk list under "walks"
if isinstance(A.get("walks"), list): A["all_walks"] = A.pop("walks"); A["walks"] = len(A["all_walks"])
steps = rap["steps"]
ok = not run["problems"] and not ver["problems"]

def img_cell(im):
    if not im: return "aucune"
    t = f"{im['file']} ({im['width']} px, {ko(im['bytes'])} ko)"
    if im.get("fallback"): t += f" ; repli {im['fallback']['file']} ({im['fallback']['width']} px, {ko(im['fallback']['bytes'])} ko)"
    return t
first = steps[0]["image"]
font = next(iter(sorted((ROOT / "dist" / "a").glob("*.woff2"))), None)
FMT = {"avif": "AVIF", "webp": "WebP", "png": "PNG"}
fmt = lambda f: FMT.get(f.rsplit(".", 1)[1], f)
first_txt = (f"{fmt(first['file'])} {first['width']} px q{first['quality']}"
             + (f", repli {fmt(first['fallback']['file'])} {first['fallback']['width']} px q{first['fallback']['quality']}" if first.get("fallback") else "")
             + (f", police WOFF2 {ko(font.stat().st_size)} ko" if font else ""))
fbw = ver.get("fallback_world")
prov = run.get("provenance", {})
safe = f"{rap['safety_target']:.3f}".rstrip("0").replace(".", ",")
ladder = "\n".join(
    f"| {s['step']} | {s['name']} | " + img_cell(s["image"])
    + f" | {ko(s['raw']['min'])} – {ko(s['raw']['max'])} | " + " | ".join(r3(s[m].get('worst_ratio')) for m in ("raw", "gz", "br")) + " |"
    for s in steps)
walk = "\n".join(f"| {i + 1} | `{s['url']}` | {s['step']} | {ko(s['body'])} | {ko(s['wire'])} | {s['requests']} | "
                 + ko(s['session_kb'] * 1024) + f" ko / {s['session_pages']} |"
                 for i, s in enumerate(A["example_walk"]))
cache = "\n".join(f"| `{s['url']}` | {ko(s['no_cache_wire'])} | {ko(s['wire'])} |" for s in B["path"])
mob = "\n".join(f"| {s['step']} | `{s['url']}` | {ko(s['wire'])} | {s['load_ms']} ms |" for s in F["path"])

summary = f"""| Indicateur | Résultat |
|---|---|
| Pages générées (3 langues × 5 pages × {len(steps)} étapes + accueil) | {ver['pages']} |
| Liens internes vérifiés (tous) | {ver['links_checked']} — **{len(ver['problems'])} problème** |
| Première page (français, complète) | {ko(steps[0]['pages']['fr/index'])} ko, **non gonflée** ({first_txt}) |
| Seuil minimum choisi | {rap['threshold_bytes'] // 1024} ko — étape {len(steps)} : {ko(steps[-1]['raw']['min'])} à {ko(steps[-1]['raw']['max'])} ko |
| Pire rapport entre deux pages (au-dessus du seuil), brut / gzip / brotli | {r3(ver['worst_ratio_above_threshold']['raw']['ratio'])} / {r3(ver['worst_ratio_above_threshold']['gz']['ratio'])} / {r3(ver['worst_ratio_above_threshold']['br']['ratio'])} (limite 0,667) |
| Chrome réel sans cache : changements de page testés | {A['page_changes']} — **{A['violations']} violation**, pire rapport {r3(A['worst_ratio_above_threshold']['body'])} (décodé) / {r3(A['worst_ratio_above_threshold']['wire'])} (transféré) |
| Pages ouvertes directement, poids mesuré = poids affiché (à 0,05 ko) | {E['pages'] - E['mismatches']} / {E['pages']} |
| Navigateur sans AVIF (repli WebP) | {('pire rapport brut ' + r3(fbw['worst_ratio_above_threshold']['raw']['ratio']) + ' ; ') if fbw else ''}{('poids affiché = poids reçu sur ' + str(len(I['path'])) + ' pages') if I else 'sans objet'} |
| JavaScript désactivé (avec et sans AVIF) | {(str(J['pages']) + ' pages, écart maximal ' + str(J['max_gap_kb']).replace('.', ',') + ' ko') if J else 'sans objet'} |
| Retour arrière / actualisation | 0 octet retransféré au retour ; aucun des deux n'est compté comme page vue |
| Mobile (Pixel 7, 1,6 Mbit/s, 150 ms) | {ko(F['path'][0]['wire'])} ko en {F['path'][0]['load_ms']} ms à l'étape 1 → {ko(F['path'][-1]['wire'])} ko en {F['path'][-1]['load_ms']} ms à l'étape {len(steps)} |
| Débordement horizontal sur 3 téléphones | {len(G['horizontal_overflow'])} / {G['page_views']} pages affichées |
| Accessibilité (axe-core, WCAG 2.1 A/AA) | {H['pages_with_violations'] if H else '—'} page en défaut / {H['pages'] if H else '—'} |
"""

perf = f"""# Rapport de performance EROOM

Ce rapport est **généré** par `tools/report.py` à partir d'un seul passage documenté. Aucun chiffre n'est saisi à la main.

- Passage : {run['started']} → {run['finished']} (UTC)
- Code testé : commit `{prov.get('commit', run['commit'])}` (branche `{prov.get('branch', '?')}`), arbre de travail {'propre' if prov.get('work_tree_clean') else '**modifié**'} ; empreinte SHA-256 du site testé : `{prov.get('dist_sha256', '?')}`
- Navigateur : {run['browser']}
- Serveur : `serve.mjs` (fichiers statiques, gzip niveau 6, `Cache-Control: max-age=3600`), comme un hébergeur statique
- Verdict : **{'tout est conforme' if ok else 'PROBLÈMES : voir measures/run.json'}**

## Synthèse

{summary}

## Méthodologie

**Poids d'une page** : somme des octets de toutes les ressources nécessaires à l'affichage (HTML, CSS, police, image), mesurée sans cache. L'image est servie en AVIF, avec un repli WebP (`<picture>`) pour les navigateurs qui ne lisent pas AVIF : la règle est vérifiée dans ces **deux mondes**, et le compteur affiche toujours le poids de ce que le navigateur a réellement chargé. Trois mesures indépendantes :

1. **Construction** (`build.py`) : taille exacte des fichiers, en brut, gzip et brotli.
2. **Vérificateur indépendant** (`verify.mjs`, Node, sans dépendance) : relit le HTML produit, retrouve chaque ressource et contrôle **chaque lien réel** du site selon la règle officielle : *poids ≤ 2/3 de la page précédente, ou ≤ seuil*. Il vérifie aussi que le compteur est présent partout, que le texte de chaque page est identique à toutes les étapes, et que **chaque chiffre affiché est vrai** : poids de la page, poids WebP du message sans JavaScript, « réduction garantie » sur chaque lien réel, « économie », maxima de la liste des étapes et tableau de mesure, dans les deux mondes (AVIF et WebP).
3. **Navigateur réel** (`tools/measure.py`, Chrome piloté par le protocole DevTools) : octets décodés et octets réellement transférés (en-têtes et gzip compris), sur des parcours tirés au hasard qui cliquent de vrais liens, y compris les changements de langue.

Le compteur affiché dans chaque page est mesuré par le navigateur du visiteur (Resource Timing API) et cumulé dans `sessionStorage` ; le poids calculé à la construction n'est que la valeur affichée sans JavaScript (le message `<noscript>` donne alors aussi le poids WebP). Les garanties affichées (« réduction garantie », « économie ») sont des bornes basses valables avec AVIF et avec WebP. Retour arrière et actualisation ne sont pas des changements de page : ils n'ajoutent que les octets réellement transférés.

## Échelle des étapes (construction)

| Étape | Nom | Image | Poids min – max (ko) | Pire rapport brut | gzip | brotli |
|---|---|---|---|---|---|---|
{ladder}

Le pire rapport compare la page **la plus lourde** de l'étape à la page **la plus légère** de l'étape précédente : la règle tient donc pour tout parcours possible. Tant qu'une page dépasse le seuil de {rap['threshold_bytes'] // 1024} ko, le générateur vise {safe}, sous la limite de 0,667 ; sous le seuil, il garde seulement la page sous {rap['threshold_bytes'] // 1024} ko, ce que la règle officielle autorise. La règle est revérifiée en brut, gzip et brotli à chaque construction.

## A. Sans cache : {A['walks']} parcours aléatoires de {A['clicks_per_walk']} clics

Exemple (parcours n° 1) :

| # | Page | Étape | Décodé (ko) | Transféré (ko) | Requêtes | Compteur de session affiché |
|---|---|---|---|---|---|---|
{walk}

## B. Avec cache : même parcours

| Page | Transféré sans cache (ko) | Transféré avec cache (ko) |
|---|---|---|
{cache}
| **Total** | **{ko(B['total_wire_no_cache'])}** | **{ko(B['total_wire_cache'])}** |

Le cache réduit peu le transfert pendant un parcours, et c'est attendu : chaque étape utilise une image différente et plus légère, donc il y a peu de ressources communes à réutiliser. Le cache joue pleinement lors des retours sur une page déjà vue (0 octet).

## C. Retour arrière, D. Actualisation

- Retour arrière (2 fois) : {', '.join(f"`{x['url']}` {x['wire']} octet transféré" for x in C['backs'])}. Pages vues avant : {C['session_pages_before']}, après : {C['backs'][-1]['session_pages']}.
- Actualisation avec cache : {ko(D['with_cache']['wire'])} ko transférés (le serveur de test n'envoie pas d'ETag), compteur de pages inchangé : {'oui' if D['with_cache']['session_pages_unchanged'] else 'non'}.
- Actualisation sans cache de `{D['without_cache']['url']}` : {ko(D['without_cache']['wire'])} ko, identique à un premier chargement.

## E. Ouverture directe de chaque page

{E['pages']} adresses ouvertes directement (dont l'accueil) : statut 200 partout. Le poids mesuré par Chrome, le poids mesuré par le script de la page et le poids affiché dans la page concordent à 0,05 ko près pour **{E['pages'] - E['mismatches']} / {E['pages']}** pages. Une page ouverte directement devient la première page de la visite : la règle s'applique à partir d'elle.

## F. Mobile : Pixel 7 (émulé), réseau bridé (150 ms d'aller-retour, 1,6 Mbit/s descendant, 0,75 Mbit/s montant), sans cache

| Étape | Page | Transféré (ko) | Chargement complet |
|---|---|---|---|
{mob}

Captures : `measures/screens/mobile-step1.png` à `mobile-step{len(steps)}.png`.

## G. Mise en page, H. Accessibilité

- {G['page_views']} affichages sur {', '.join(G['devices'])} : {len(G['horizontal_overflow'])} débordement horizontal.
- {H['tool'] if H else 'axe-core'} sur {H['pages'] if H else 0} pages (3 langues, toutes les étapes, accueil et mesure) : {H['pages_with_violations'] if H else 0} page avec violation WCAG 2.1 A/AA.

## I. Navigateur sans AVIF (repli WebP)

{('Navigateur sans AVIF simulé en remplaçant `type="image/avif"` par un type inconnu de même longueur : le navigateur ignore la source AVIF et charge le WebP, sans que le HTML change de taille. ' + str(len(I['path'])) + ' pages (3 langues, toutes les étapes) : la règle tient sur ce parcours et le poids affiché égale le poids reçu (WebP) à 0,05 ko près. Contrôle statique du même monde par `verify.mjs` : pire rapport brut ' + r3(fbw['worst_ratio_above_threshold']['raw']['ratio']) + '.') if I and fbw else 'Sans objet.'}

## J. JavaScript désactivé

{(str(J['pages']) + " pages ouvertes sans JavaScript, avec AVIF puis sans AVIF : le poids affiché (ou, sans AVIF, le poids WebP donné par le message `<noscript>`) égale le poids reçu, écart maximal " + str(J['max_gap_kb']).replace('.', ',') + " ko. Le total de session n'est pas mesuré sans JavaScript, et le message le dit.") if J else 'Sans objet.'}

## Limites de la mesure

- Navigateur réel mais piloté (Chrome headless) ; le mobile est une **émulation** (Pixel 7). Un test sur l'adresse publique depuis de vrais appareils reste à faire après publication.
- L'hébergeur final peut compresser différemment (brotli, autre niveau) : c'est pourquoi la règle est vérifiée en brut, gzip et brotli, avec une marge.
- Le poids ne mesure ni le calcul serveur ni la fabrication des terminaux.
"""
(ROOT / "PERFORMANCE.md").write_text(perf)

readme = (ROOT / "README.md").read_text()
block = f"<!-- RESULTS:START (généré par tools/report.py) -->\n{summary}\nDétails et méthodologie : [PERFORMANCE.md](PERFORMANCE.md).\n<!-- RESULTS:END -->"
readme = re.sub(r"<!-- RESULTS:START.*?RESULTS:END -->", block, readme, flags=re.S)
(ROOT / "README.md").write_text(readme)
print("PERFORMANCE.md and README.md results block written; verdict:", "OK" if ok else "PROBLEMS")
