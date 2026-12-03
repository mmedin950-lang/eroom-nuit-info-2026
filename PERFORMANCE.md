# Rapport de performance EROOM

Ce rapport est **généré** par `tools/report.py` à partir d'un seul passage documenté. Aucun chiffre n'est saisi à la main.

- Passage : 2026-12-03T22:10:10+00:00 → 2026-12-03T22:12:53+00:00 (UTC)
- Code testé : commit `f25449009c2b6d40d2b103172f1c4c3a15d37ab1` (branche `exp-a-marge-p4`), arbre de travail propre ; empreinte SHA-256 du site testé : `583f634effbc9b741fbbe1f4fdc56a44557fe2bfb604f452ebc0fe7cbe033aa9`
- Navigateur : Chrome 158.0.8127.88 (headless), Playwright
- Serveur : `serve.mjs` (fichiers statiques, gzip niveau 6, `Cache-Control: max-age=3600`), comme un hébergeur statique
- Verdict : **tout est conforme**

## Synthèse

| Indicateur | Résultat |
|---|---|
| Pages générées (3 langues × 5 pages × 5 étapes + accueil) | 76 |
| Liens internes vérifiés (tous) | 532 — **0 problème** |
| Première page (français, complète) | 50,6 ko, **non gonflée** (AVIF 1600 px q56, repli WebP 1600 px q80, police WOFF2 13,2 ko) |
| Seuil minimum choisi | 10 ko — étape 5 : 4,8 à 6,3 ko |
| Pire rapport entre deux pages (au-dessus du seuil), brut / gzip / brotli | 0,647 / 0,581 / 0,570 (limite 0,667) |
| Chrome réel sans cache : changements de page testés | 240 — **0 violation**, pire rapport 0,625 (décodé) / 0,526 (transféré) |
| Pages ouvertes directement, poids mesuré = poids affiché (à 0,05 ko) | 76 / 76 |
| Navigateur sans AVIF (repli WebP) | pire rapport brut 0,654 ; poids affiché = poids reçu sur 15 pages |
| JavaScript désactivé (avec et sans AVIF) | 30 pages, écart maximal 0,049 ko |
| Retour arrière / actualisation | 0 octet retransféré au retour ; aucun des deux n'est compté comme page vue |
| Mobile (Pixel 7, 1,6 Mbit/s, 150 ms) | 47,1 ko en 563 ms à l'étape 1 → 2,8 ko en 179 ms à l'étape 5 |
| Débordement horizontal sur 3 téléphones | 0 / 228 pages affichées |
| Accessibilité (axe-core, WCAG 2.1 A/AA) | 0 page en défaut / 30 |


## Méthodologie

**Poids d'une page** : somme des octets de toutes les ressources nécessaires à l'affichage (HTML, CSS, police, image), mesurée sans cache. L'image est servie en AVIF, avec un repli WebP (`<picture>`) pour les navigateurs qui ne lisent pas AVIF : la règle est vérifiée dans ces **deux mondes**, et le compteur affiche toujours le poids de ce que le navigateur a réellement chargé. Trois mesures indépendantes :

1. **Construction** (`build.py`) : taille exacte des fichiers, en brut, gzip et brotli.
2. **Vérificateur indépendant** (`verify.mjs`, Node, sans dépendance) : relit le HTML produit, retrouve chaque ressource et contrôle **chaque lien réel** du site selon la règle officielle : *poids ≤ 2/3 de la page précédente, ou ≤ seuil*. Il vérifie aussi que le compteur est présent partout, que le texte de chaque page est identique à toutes les étapes, et que **chaque chiffre affiché est vrai** : poids de la page, poids WebP du message sans JavaScript, « réduction garantie » sur chaque lien réel, « économie », maxima de la liste des étapes et tableau de mesure, dans les deux mondes (AVIF et WebP).
3. **Navigateur réel** (`tools/measure.py`, Chrome piloté par le protocole DevTools) : octets décodés et octets réellement transférés (en-têtes et gzip compris), sur des parcours tirés au hasard qui cliquent de vrais liens, y compris les changements de langue.

Le compteur affiché dans chaque page est mesuré par le navigateur du visiteur (Resource Timing API) et cumulé dans `sessionStorage` ; le poids calculé à la construction n'est que la valeur affichée sans JavaScript (le message `<noscript>` donne alors aussi le poids WebP). Les garanties affichées (« réduction garantie », « économie ») sont des bornes basses valables avec AVIF et avec WebP. Retour arrière et actualisation ne sont pas des changements de page : ils n'ajoutent que les octets réellement transférés.

## Échelle des étapes (construction)

| Étape | Nom | Image | Poids min – max (ko) | Pire rapport brut | gzip | brotli |
|---|---|---|---|---|---|---|
| 1 | complète | wafer-1.avif (1600 px, 29,2 ko) ; repli wafer-1.webp (1600 px, 51,3 ko) | 37,5 – 51,0 | — | — | — |
| 2 | sans police | wafer-2.avif (1600 px, 15,1 ko) ; repli wafer-2.webp (1400 px, 29,9 ko) | 22,7 – 24,3 | 0,647 | 0,581 | 0,571 |
| 3 | image allégée | wafer-3.avif (1600 px, 5,7 ko) ; repli wafer-3.webp (860 px, 15,3 ko) | 13,3 – 14,8 | 0,652 | 0,519 | 0,498 |
| 4 | tramage | wafer-4.png (448 px, 3,2 ko) | 8,4 – 9,9 | 0,742 | 0,682 | 0,662 |
| 5 | l'essentiel | aucune | 4,8 – 6,3 | 0,755 | 0,503 | 0,443 |

Le pire rapport compare la page **la plus lourde** de l'étape à la page **la plus légère** de l'étape précédente : la règle tient donc pour tout parcours possible. Tant qu'une page dépasse le seuil de 10 ko, le générateur vise 0,655, sous la limite de 0,667 ; sous le seuil, il garde seulement la page sous 10 ko, ce que la règle officielle autorise. La règle est revérifiée en brut, gzip et brotli à chaque construction.

## A. Sans cache : 30 parcours aléatoires de 8 clics

Exemple (parcours n° 1) :

| # | Page | Étape | Décodé (ko) | Transféré (ko) | Requêtes | Compteur de session affiché |
|---|---|---|---|---|---|---|
| 1 | `/` | 1 | 50,5 | 47,1 | 4 | 50,5 ko / 1 |
| 2 | `/fr/1/methode.html` | 2 | 23,5 | 19,6 | 3 | 74,0 ko / 2 |
| 3 | `/fr/2/index.html` | 3 | 13,8 | 10,1 | 3 | 87,8 ko / 3 |
| 4 | `/fr/3/methode.html` | 4 | 9,1 | 6,5 | 2 | 96,9 ko / 4 |
| 5 | `/fr/4/parcours.html` | 5 | 5,1 | 2,7 | 1 | 101,9 ko / 5 |
| 6 | `/fr/4/parcours.html` | 5 | 5,1 | 2,7 | 1 | 107,0 ko / 6 |
| 7 | `/fr/4/parcours.html` | 5 | 5,1 | 2,7 | 1 | 112,1 ko / 7 |
| 8 | `/fr/4/index.html` | 5 | 5,3 | 2,9 | 1 | 117,4 ko / 8 |
| 9 | `/ar/4/index.html` | 5 | 5,8 | 3,0 | 1 | 123,2 ko / 9 |

## B. Avec cache : même parcours

| Page | Transféré sans cache (ko) | Transféré avec cache (ko) |
|---|---|---|
| `/` | 47,1 | 47,1 |
| `/fr/1/methode.html` | 19,6 | 18,3 |
| `/fr/2/index.html` | 10,1 | 8,7 |
| `/fr/3/methode.html` | 6,5 | 6,5 |
| `/fr/4/parcours.html` | 2,7 | 2,7 |
| `/fr/4/parcours.html` | 2,7 | 0,0 |
| `/fr/4/parcours.html` | 2,7 | 0,0 |
| `/fr/4/index.html` | 2,9 | 2,9 |
| `/ar/4/index.html` | 3,0 | 3,0 |
| **Total** | **97,0** | **89,0** |

Le cache réduit peu le transfert pendant un parcours, et c'est attendu : chaque étape utilise une image différente et plus légère, donc il y a peu de ressources communes à réutiliser. Le cache joue pleinement lors des retours sur une page déjà vue (0 octet).

## C. Retour arrière, D. Actualisation

- Retour arrière (2 fois) : `/fr/4/index.html` 0 octet transféré, `/fr/4/parcours.html` 0 octet transféré. Pages vues avant : 9, après : 9.
- Actualisation avec cache : 2,7 ko transférés (le serveur de test n'envoie pas d'ETag), compteur de pages inchangé : oui.
- Actualisation sans cache de `/fr/2/methode.html` : 10,1 ko, identique à un premier chargement.

## E. Ouverture directe de chaque page

76 adresses ouvertes directement (dont l'accueil) : statut 200 partout. Le poids mesuré par Chrome, le poids mesuré par le script de la page et le poids affiché dans la page concordent à 0,05 ko près pour **76 / 76** pages. Une page ouverte directement devient la première page de la visite : la règle s'applique à partir d'elle.

## F. Mobile : Pixel 7 (émulé), réseau bridé (150 ms d'aller-retour, 1,6 Mbit/s descendant, 0,75 Mbit/s montant), sans cache

| Étape | Page | Transféré (ko) | Chargement complet |
|---|---|---|---|
| 1 | `/` | 47,1 | 563 ms |
| 2 | `/fr/1/methode.html` | 19,6 | 410 ms |
| 3 | `/fr/2/mesure.html` | 10,1 | 382 ms |
| 4 | `/fr/3/parcours.html` | 6,2 | 349 ms |
| 5 | `/fr/4/apropos.html` | 2,8 | 179 ms |

Captures : `measures/screens/mobile-step1.png` à `mobile-step5.png`.

## G. Mise en page, H. Accessibilité

- 228 affichages sur Pixel 7, iPhone 13, iPhone SE : 0 débordement horizontal.
- axe-core 4.14.1 sur 30 pages (3 langues, toutes les étapes, accueil et mesure) : 0 page avec violation WCAG 2.1 A/AA.

## I. Navigateur sans AVIF (repli WebP)

Navigateur sans AVIF simulé en remplaçant `type="image/avif"` par un type inconnu de même longueur : le navigateur ignore la source AVIF et charge le WebP, sans que le HTML change de taille. 15 pages (3 langues, toutes les étapes) : la règle tient sur ce parcours et le poids affiché égale le poids reçu (WebP) à 0,05 ko près. Contrôle statique du même monde par `verify.mjs` : pire rapport brut 0,654.

## J. JavaScript désactivé

30 pages ouvertes sans JavaScript, avec AVIF puis sans AVIF : le poids affiché (ou, sans AVIF, le poids WebP donné par le message `<noscript>`) égale le poids reçu, écart maximal 0,049 ko. Le total de session n'est pas mesuré sans JavaScript, et le message le dit.

## Limites de la mesure

- Navigateur réel mais piloté (Chrome headless) ; le mobile est une **émulation** (Pixel 7). Un test sur l'adresse publique depuis de vrais appareils reste à faire après publication.
- L'hébergeur final peut compresser différemment (brotli, autre niveau) : c'est pourquoi la règle est vérifiée en brut, gzip et brotli, avec une marge.
- Le poids ne mesure ni le calcul serveur ni la fabrication des terminaux.
