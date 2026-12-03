# EROOM — la loi de Moore à l'envers

Nuit de l'Info 2026 · défi « Vous connaissez la loi de Moore ? Découvrez EROOM ! » (Université d'Angers, éco-conception).

**Règle du défi :** la première page charge tout ; à chaque changement de page, le poids baisse d'au moins un tiers, jusqu'à un seuil minimum que nous fixons. **Notre seuil : 10 ko.**

## Résultat mesuré (Chrome réel, cache désactivé, octets transférés)

| Étape | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Poids (ko) | 206 | 116 | 64 | 36 | 20 | 11 | 5,8 | 1,9 |

Pire rapport entre deux pages consécutives, **sur tous les liens du site** : 0,58 (brut), 0,59 (gzip), 0,59 (brotli) ; 0,595 mesuré dans Chrome. Limite : 0,667.

## Principe

Le poids dépend du **nombre de pages vues**, pas de l'adresse. Chaque page existe en 8 versions (`/0/` … `/7/`) ; les liens de l'étape *k* mènent toujours à l'étape *k+1*. Sans cookie, sans serveur, sans JavaScript obligatoire.

Le générateur mesure d'abord l'étape plancher (HTML pur), puis fixe chaque budget au-dessus : `W(k) = W(k+1) / 0,57`. L'image source unique est réencodée **pour chaque page** afin que toutes les pages d'une étape pèsent presque le même poids : la règle est garantie pour **n'importe quel parcours**, pas seulement pour une démo.

Ordre de suppression : police dessinée → résolution de l'image → script de mesure → couleur (tramage 1 bit) → feuille de style externe → image (remplacée par sa description).

## Preuves

- `build.py` — générateur ; échoue si la règle n'est pas tenue.
- `verify.mjs` — vérificateur **indépendant** (Node, zéro dépendance) : parse le HTML produit, additionne toutes les ressources, teste chaque lien interne réel en brut, gzip et brotli.
- `tools/browser_test.py` — Chrome réel, cache désactivé, 20 parcours aléatoires de 11 clics ; échoue sur toute requête tierce, toute erreur HTTP ou tout rapport > 2/3.
- Compteur EROOM affiché sur chaque page + mesure en direct dans le navigateur (Resource Timing API) aux étapes 1 à 4.
- `dist/rapport.json` — tous les poids, page par page.

## Utilisation

```
pip install pillow brotli
python3 build.py dist && node verify.mjs dist
node serve.mjs dist 8080 &  python3 tools/browser_test.py http://localhost:8080/
```

Le contenu est dans `src/content/*.md` : remplacez-le par celui de votre sujet, le moteur s'occupe du reste. Le workflow `.github/workflows/pages.yml` ne publie que si `verify.mjs` passe.

## Crédits

Méthode EROOM : [Boavizta](https://boavizta.org/eroom), CC BY-SA 4.0. Police Fraunces : SIL OFL 1.1 (`dist/a/FRAUNCES-OFL.txt`). Image : générée par `tools/make_wafer.py`.
