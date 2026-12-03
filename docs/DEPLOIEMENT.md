# Déploiement

Le site est statique (`dist/`) : tout hébergeur de fichiers convient. Deux contraintes pour que la règle reste vraie en ligne :

1. Ne rien injecter dans les pages (bannière, script de statistiques, barre d'outils) : cela ajouterait du poids.
2. Vérifier après publication avec les outils de développement, cache désactivé.

## Option recommandée : GitHub Pages (gratuit, adresse permanente)

1. Créer un dépôt GitHub (public, ou privé si votre offre permet Pages sur un dépôt privé) et y pousser ce dossier.
2. Dans *Settings → Pages*, choisir **Source : GitHub Actions**.
3. Pousser sur `main` : le workflow `.github/workflows/pages.yml` installe les versions exactes de `requirements.txt`, construit le site, lance `verify.mjs` et **ne publie que si la vérification passe**.
4. L'adresse est `https://<compte>.github.io/<dépôt>/`. Tous les liens sont relatifs : le site fonctionne dans un sous-dossier.

GitHub Pages compresse le HTML et le CSS en gzip et envoie des ETag : le transfert réel sera égal ou inférieur aux mesures de `PERFORMANCE.md`.

## Vérifier la version en ligne

```
python3 tools/measure.py https://<compte>.github.io/<dépôt>/
npm run report
```

Puis ouvrez l'adresse sur un téléphone et un ordinateur : le compteur doit afficher un poids qui baisse à chaque clic et un total de session qui augmente.

## Autres hébergeurs gratuits

Netlify, Cloudflare Pages ou l'hébergement de l'établissement : publier le contenu de `dist/` tel quel, sans option d'injection de scripts.
