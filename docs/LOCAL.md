# Exécution locale

## Prérequis

- Python 3.13 (version testée) : `pip install -r requirements.txt` pour la construction (versions exactes : Pillow avec AVIF, numpy, brotli, zlib-ng, pyoxipng), plus `pip install playwright` pour les tests navigateur. Le build s'arrête avec un message clair si une dépendance ou le support AVIF manque.
- Node.js 18+ : `npm install` (installe seulement `axe-core`, utilisé pour l'audit d'accessibilité ; le site lui-même n'a aucune dépendance)
- Un Chrome installé (`/usr/bin/google-chrome` par défaut, ou la variable `CHROME=chemin`). Sans Chrome : `python3 -m playwright install chromium`.

## Commandes

| Commande | Effet |
|---|---|
| `npm run build` | génère `dist/` (environ 2 min 30 : recherche de la meilleure image AVIF) ; échoue si la règle n'est pas tenue, dans le monde AVIF comme dans le monde WebP |
| `npm run verify` | vérification indépendante de `dist/` ; code de sortie 1 en cas de problème |
| `npm run check` | intégrité du projet (`tools/check-project.mjs`) + build + verify |
| `npm run serve` | sert `dist/` sur http://localhost:8080/ avec gzip |
| `npm run test:browser` | passage de mesure complet dans Chrome ; lance et arrête lui-même un serveur local ; écrit `measures/run.json` |
| `npm run report` | régénère `PERFORMANCE.md` et le bloc de résultats du README à partir de `measures/` |
| `npm test` | tout enchaîner : check, test:browser, report |

`npm run test:browser` dure environ 3 minutes. Pour mesurer un site déjà publié : `python3 tools/measure.py https://adresse-du-site/`.

## Naviguer à la main

`npm run serve`, puis ouvrez http://localhost:8080/ et les outils de développement, onglet Réseau, « Désactiver le cache ». Chaque clic doit faire baisser le total d'au moins un tiers, jusqu'au seuil de 10 ko.

## Remplacer le contenu

Modifiez `src/content/{fr,en,ar}/*.md` (les trois langues doivent avoir les mêmes pages). Les marqueurs `{{SEUIL}}`, `{{N}}`, `{{ETAPES}}` et `{{RAPPORT}}` sont remplacés à la construction par les vraies valeurs.
