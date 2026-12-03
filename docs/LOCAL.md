# Exécution locale

## Prérequis

- Python 3.10+ avec `pillow` et `brotli` : `pip install pillow brotli`
- Node.js 18+ (aucun paquet npm nécessaire pour le site)
- Pour la mesure dans un navigateur : `pip install playwright` et un Chrome installé (`/usr/bin/google-chrome` par défaut dans `tools/measure.py`), et `npm i axe-core` dans un dossier de votre choix pour l'audit d'accessibilité.

## Construire et vérifier

```
python3 build.py dist        # génère dist/, échoue si la règle n'est pas tenue
node verify.mjs dist         # vérification indépendante, code de sortie 1 en cas de problème
```

## Servir et naviguer

```
node serve.mjs dist 8080
```

Ouvrez http://localhost:8080/ puis les outils de développement, onglet Réseau, « Désactiver le cache ». Chaque clic doit faire baisser le total d'au moins un tiers, jusqu'au seuil de 10 ko.

## Refaire le passage de mesure documenté

```
node serve.mjs dist 8080 &
python3 tools/measure.py http://localhost:8080/ chemin/vers/node_modules/axe-core/axe.min.js
python3 tools/report.py      # régénère PERFORMANCE.md et le bloc de résultats du README
```

`measures/run.json` contient toutes les mesures brutes. Le passage dure environ 3 minutes.

## Remplacer le contenu

Modifiez `src/content/{fr,en,ar}/*.md` (les trois langues doivent avoir les mêmes pages). Les marqueurs `{{SEUIL}}`, `{{N}}`, `{{ETAPES}}` et `{{RAPPORT}}` sont remplacés à la construction par les vraies valeurs.
