<p align="center"><img src="docs/logo/eroom-logo.svg" alt="EROOM : cinq barres, chacune aux deux tiers de la précédente, et la ligne du seuil de 10 ko" height="80"></p>

# EROOM — la loi de Moore à l'envers

**Site publié : https://mmedin950-lang.github.io/eroom-nuit-info-2026/**

**Nuit de l'Info 2026 · défi « Vous connaissez la loi de Moore ? découvrez EROOM !! »** (pôle Université d'Angers, thème éco-conception).

Un site en français, anglais et arabe où **chaque changement de page pèse au plus deux tiers de la page précédente**, jusqu'au **seuil de 10 ko** que nous avons choisi. La première page est complète et construite normalement, sans octet ajouté. Un compteur visible sur tout le parcours affiche le poids de la page courante et le poids total de la session, mesurés par le navigateur du visiteur.

## Résultats (dernier passage documenté)

<!-- RESULTS:START (généré par tools/report.py) -->
| Indicateur | Résultat |
|---|---|
| Pages générées (3 langues × 5 pages × 5 étapes + accueil) | 76 |
| Liens internes vérifiés (tous) | 532 — **0 problème** |
| Première page (français, complète) | 50,6 ko, **non gonflée** (AVIF 1600 px q56, repli WebP 1600 px q80, police WOFF2 13,2 ko) |
| Seuil minimum choisi | 10 ko — étape 5 : 4,8 à 6,3 ko |
| Pire rapport entre deux pages (au-dessus du seuil), brut / gzip / brotli | 0,647 / 0,581 / 0,569 (limite 0,667) |
| Chrome réel sans cache : changements de page testés | 240 — **0 violation**, pire rapport 0,625 (décodé) / 0,526 (transféré) |
| Pages ouvertes directement, poids mesuré = poids affiché (à 0,05 ko) | 76 / 76 |
| Navigateur sans AVIF (repli WebP) | pire rapport brut 0,654 ; poids affiché = poids reçu sur 15 pages |
| JavaScript désactivé (avec et sans AVIF) | 30 pages, écart maximal 0,049 ko |
| Retour arrière / actualisation | 0 octet retransféré au retour ; aucun des deux n'est compté comme page vue |
| Mobile (Pixel 7, 1,6 Mbit/s, 150 ms) | 47,1 ko en 563 ms à l'étape 1 → 2,8 ko en 169 ms à l'étape 5 |
| Débordement horizontal sur 3 téléphones | 0 / 228 pages affichées |
| Accessibilité (axe-core, WCAG 2.1 A/AA) | 0 page en défaut / 30 |

Détails et méthodologie : [PERFORMANCE.md](PERFORMANCE.md).
<!-- RESULTS:END -->

## Comment ça marche

Le poids d'une page dépend du **nombre de pages déjà vues**, pas de son adresse. Chaque page existe en 5 versions (`/fr/0/` … `/fr/4/`). Les liens de l'étape *k* mènent toujours à l'étape *k+1*, changement de langue compris. Pas de cookie, pas de serveur applicatif : l'étape est dans l'adresse.

| Étape | Ce qui change |
|---|---|
| 1 · complète | police Fraunces (FR/EN, sous-ensemble latin + français), image AVIF 1600 px (repli WebP 1600 px q80 pour les navigateurs sans AVIF), feuille de style |
| 2 · sans police | polices du système, image réencodée (AVIF, ou WebP selon le navigateur) |
| 3 · image allégée | image plus légère (AVIF, ou WebP selon le navigateur) |
| 4 · tramage | image 1 bit en deux tons, styles intégrés à la page |
| 5 · l'essentiel | HTML structuré sans image, sous 10 ko |

À chaque étape, le générateur **dégrade le moins possible** : il cherche l'image AVIF de meilleure qualité d'affichage (SSIM) qui garde la page la plus lourde de l'étape sous 65,5 % de la page la plus légère de l'étape précédente (tant que la page dépasse le seuil de 10 ko ; en dessous, la règle est déjà tenue), et fait de même pour le repli WebP. La règle est vérifiée dans les deux cas (navigateur avec ou sans AVIF). Il ne remplit jamais un budget. Le compteur affiche le poids de ce que le navigateur a réellement chargé. Le texte de chaque page est identique à toutes les étapes ; seul le décor disparaît.

## Arborescence

```
build.py                 générateur (Python 3.13 ; dépendances exactes : requirements.txt)
requirements.txt         Pillow (AVIF), numpy, brotli, zlib-ng, pyoxipng, versions figées
verify.mjs               vérificateur indépendant (Node 18+, aucune dépendance)
serve.mjs                petit serveur statique avec gzip, pour les tests
src/content/{fr,en,ar}/  contenu en Markdown (5 pages par langue)
src/assets/              feuille de style, police (OFL) et son sous-ensemble, image source
tools/make_wafer.py      génère l'image source (déterministe)
tools/subset_font.py     produit le sous-ensemble latin + français de la police
tools/avif_calibrate.py  calibre la qualité AVIF de l'étape 1 sur celle du WebP q80
tools/measure.py         passage de mesure documenté dans Chrome (lance lui-même le serveur local)
tools/report.py          génère PERFORMANCE.md et le bloc de résultats ci-dessus
tools/check-project.mjs  vérifie que chaque commande et chaque document pointe vers un fichier existant
package.json             commandes npm (build, verify, check, test:browser, report, test)
measures/                résultats du passage de référence (JSON + captures mobiles)
docs/                    guides d'exécution locale et de déploiement
REQUIREMENTS.md          conditions officielles → implémentation → preuve
PERFORMANCE.md           rapport de performance unifié
```

## Démarrage rapide

```
pip install -r requirements.txt playwright
npm install                   # axe-core, pour l'audit d'accessibilité
npm run check                 # intégrité du projet + construction + vérification
npm run serve                 # puis http://localhost:8080/
npm test                      # check + passage complet dans Chrome + régénération des rapports
```

Détails : [docs/LOCAL.md](docs/LOCAL.md) · Déploiement : [docs/DEPLOIEMENT.md](docs/DEPLOIEMENT.md).

## Identité visuelle

Le logo (`docs/logo/`) montre la règle du défi : cinq barres, chacune aux deux tiers de la précédente, et la ligne
pointillée du seuil de 10 ko, sous laquelle seule la dernière descend. Il est en SVG, dessiné en tracés, sans police
ni image (icône : 538 octets).

**Il n'est volontairement pas intégré au site.** Dans un projet dont le sujet est le poids, le logo le plus léger est
celui qu'on ne charge pas : la marque y reste le mot « EROOM » en texte, qui n'ajoute aucun octet. La page 4 est
d'ailleurs à 132 octets du seuil de 10 ko, moins que l'icône elle-même.

## Crédits

Méthode EROOM : [Boavizta](https://boavizta.org/eroom), CC BY-SA 4.0. Police Fraunces : SIL OFL 1.1 (`src/assets/FRAUNCES-OFL.txt`). Image : générée par `tools/make_wafer.py`.
