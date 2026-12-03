# Rapport de performance EROOM

Ce rapport est **généré** par `tools/report.py` à partir d'un seul passage documenté. Aucun chiffre n'est saisi à la main.

- Passage : 2026-12-03T17:13:20+00:00 → 2026-12-03T17:15:47+00:00 (UTC), commit du site `d2b5920`
- Navigateur : Chrome 158.0.8127.88 (headless), Playwright
- Serveur : `serve.mjs` (fichiers statiques, gzip niveau 6, `Cache-Control: max-age=3600`), comme un hébergeur statique
- Verdict : **tout est conforme**

## Synthèse

| Indicateur | Résultat |
|---|---|
| Pages générées (3 langues × 5 pages × 5 étapes + accueil) | 76 |
| Liens internes vérifiés (tous) | 532 — **0 problème** |
| Première page (français, complète) | 77,0 ko, **non gonflée** (WebP 1600 px q80, police WOFF2 18 ko) |
| Seuil minimum choisi | 10 ko — étape 5 : 4,7 à 6,1 ko |
| Pire rapport entre deux pages (au-dessus du seuil), brut / gzip / brotli | 0,619 / 0,580 / 0,573 (limite 0,667) |
| Chrome réel sans cache : changements de page testés | 240 — **0 violation**, pire rapport 0,602 (décodé) / 0,545 (transféré) |
| Pages ouvertes directement, poids mesuré = poids affiché | 76 / 76 |
| Retour arrière / actualisation | 0 octet retransféré au retour ; aucun des deux n'est compté comme page vue |
| Mobile (Pixel 7, 1,6 Mbit/s, 150 ms) | 73,7 ko en 696 ms à l'étape 1 → 2,7 ko en 181 ms à l'étape 5 |
| Débordement horizontal sur 3 téléphones | 0 / 228 pages affichées |
| Accessibilité (axe-core, WCAG 2.1 A/AA) | 0 page en défaut / 30 |


## Méthodologie

**Poids d'une page** : somme des octets de toutes les ressources nécessaires à l'affichage (HTML, CSS, police, image), mesurée sans cache. Trois mesures indépendantes :

1. **Construction** (`build.py`) : taille exacte des fichiers, en brut, gzip et brotli.
2. **Vérificateur indépendant** (`verify.mjs`, Node, sans dépendance) : relit le HTML produit, retrouve chaque ressource et contrôle **chaque lien réel** du site selon la règle officielle : *poids ≤ 2/3 de la page précédente, ou ≤ seuil*. Il vérifie aussi que le compteur est présent partout et que le texte de chaque page est identique à toutes les étapes.
3. **Navigateur réel** (`tools/measure.py`, Chrome piloté par le protocole DevTools) : octets décodés et octets réellement transférés (en-têtes et gzip compris), sur des parcours tirés au hasard qui cliquent de vrais liens, y compris les changements de langue.

Le compteur affiché dans chaque page est mesuré par le navigateur du visiteur (Resource Timing API) et cumulé dans `sessionStorage`. Retour arrière et actualisation ne sont pas des changements de page : ils n'ajoutent que les octets réellement transférés.

## Échelle des étapes (construction)

| Étape | Nom | Image | Poids min – max (ko) | Pire rapport brut | gzip | brotli |
|---|---|---|---|---|---|---|
| 1 | complète | wafer-1.webp (1600 px, 51,3 ko) | 59,3 – 77,3 | — | — | — |
| 2 | sans police | wafer-2.webp (1400 px, 28,0 ko) | 35,3 – 36,7 | 0,619 | 0,580 | 0,574 |
| 3 | image allégée | wafer-3.webp (860 px, 13,1 ko) | 20,4 – 21,8 | 0,618 | 0,540 | 0,529 |
| 4 | tramage | wafer-4.png (320 px, 5,9 ko) | 11,0 – 12,4 | 0,607 | 0,542 | 0,525 |
| 5 | l'essentiel | aucune | 4,7 – 6,1 | 0,555 | 0,333 | 0,283 |

Le pire rapport compare la page **la plus lourde** de l'étape à la page **la plus légère** de l'étape précédente : la règle tient donc pour tout parcours possible. Le générateur vise 0,62 pour garder une marge après compression.

## A. Sans cache : 30 parcours aléatoires de 8 clics

Exemple (parcours n° 1) :

| # | Page | Étape | Décodé (ko) | Transféré (ko) | Requêtes | Compteur de session affiché |
|---|---|---|---|---|---|---|
| 1 | `/` | 1 | 77,0 | 73,7 | 4 | 77,0 ko / 1 |
| 2 | `/fr/1/methode.html` | 2 | 36,0 | 32,3 | 3 | 113,0 ko / 2 |
| 3 | `/fr/2/index.html` | 3 | 21,0 | 17,4 | 3 | 134,0 ko / 3 |
| 4 | `/fr/3/methode.html` | 4 | 11,7 | 9,2 | 2 | 145,7 ko / 4 |
| 5 | `/fr/4/parcours.html` | 5 | 4,8 | 2,6 | 1 | 150,5 ko / 5 |
| 6 | `/fr/4/parcours.html` | 5 | 4,8 | 2,6 | 1 | 155,3 ko / 6 |
| 7 | `/fr/4/parcours.html` | 5 | 4,8 | 2,6 | 1 | 160,1 ko / 7 |
| 8 | `/fr/4/index.html` | 5 | 5,2 | 2,8 | 1 | 165,3 ko / 8 |
| 9 | `/ar/4/index.html` | 5 | 5,7 | 2,9 | 1 | 171,0 ko / 9 |

## B. Avec cache : même parcours

| Page | Transféré sans cache (ko) | Transféré avec cache (ko) |
|---|---|---|
| `/` | 73,7 | 73,7 |
| `/fr/1/methode.html` | 32,3 | 31,0 |
| `/fr/2/index.html` | 17,4 | 16,1 |
| `/fr/3/methode.html` | 9,2 | 9,2 |
| `/fr/4/parcours.html` | 2,6 | 2,6 |
| `/fr/4/parcours.html` | 2,6 | 0,0 |
| `/fr/4/parcours.html` | 2,6 | 0,0 |
| `/fr/4/index.html` | 2,8 | 2,8 |
| `/ar/4/index.html` | 2,9 | 2,9 |
| **Total** | **146,1** | **138,2** |

Le cache réduit peu le transfert pendant un parcours, et c'est attendu : chaque étape utilise une image différente et plus légère, donc il y a peu de ressources communes à réutiliser. Le cache joue pleinement lors des retours sur une page déjà vue (0 octet).

## C. Retour arrière, D. Actualisation

- Retour arrière (2 fois) : `/fr/4/index.html` 0 octet transféré, `/fr/4/parcours.html` 0 octet transféré. Pages vues avant : 9, après : 9.
- Actualisation avec cache : 2,6 ko transférés (le serveur de test n'envoie pas d'ETag), compteur de pages inchangé : oui.
- Actualisation sans cache de `/fr/2/methode.html` : 17,4 ko, identique à un premier chargement.

## E. Ouverture directe de chaque page

76 adresses ouvertes directement (dont l'accueil) : statut 200 partout. Le poids mesuré par Chrome, le poids mesuré par le script de la page et le poids imprimé dans la page concordent à 0,1 ko près pour **76 / 76** pages. Une page ouverte directement devient la première page de la visite : la règle s'applique à partir d'elle.

## F. Mobile : Pixel 7 (émulé), réseau bridé (150 ms d'aller-retour, 1,6 Mbit/s descendant, 0,75 Mbit/s montant), sans cache

| Étape | Page | Transféré (ko) | Chargement complet |
|---|---|---|---|
| 1 | `/` | 73,7 | 696 ms |
| 2 | `/fr/1/methode.html` | 32,3 | 483 ms |
| 3 | `/fr/2/mesure.html` | 17,4 | 405 ms |
| 4 | `/fr/3/parcours.html` | 8,9 | 361 ms |
| 5 | `/fr/4/apropos.html` | 2,7 | 181 ms |

Captures : `measures/screens/mobile-step1.png` à `mobile-step5.png`.

## G. Mise en page, H. Accessibilité

- 228 affichages sur Pixel 7, iPhone 13, iPhone SE : 0 débordement horizontal.
- axe-core 4.14.1 sur 30 pages (3 langues, toutes les étapes, accueil et mesure) : 0 page avec violation WCAG 2.1 A/AA.

## Limites de la mesure

- Navigateur réel mais piloté (Chrome headless) ; le mobile est une **émulation** (Pixel 7). Un test sur l'adresse publique depuis de vrais appareils reste à faire après publication.
- L'hébergeur final peut compresser différemment (brotli, autre niveau) : c'est pourquoi la règle est vérifiée en brut, gzip et brotli, avec une marge.
- Le poids ne mesure ni le calcul serveur ni la fabrication des terminaux.
