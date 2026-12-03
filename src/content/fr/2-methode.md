title: La méthode, étape par étape
nav: Méthode
alt: La même galette de silicium, rendue avec moins de détails à chaque étape.
---
Le poids d'une page ne dépend pas de son adresse, mais du **nombre de pages déjà vues**. Chaque page existe en {{N}} versions, une par étape. Les liens d'une page de l'étape 2 mènent toujours vers l'étape 3. Pas de cookie, pas de serveur, pas de traçage : l'étape est inscrite dans l'adresse.

## Ce qui disparaît, dans l'ordre

1. **La police dessinée.** Les polices du système sont déjà installées.
2. **La résolution de l'image.** Elle est réencodée à la meilleure qualité qui respecte encore la règle.
3. **La couleur.** L'image devient un tramage en deux tons, à la manière des vieux journaux.
4. **La feuille de style externe** et **l'image elle-même.** Quelques règles intégrées suffisent, et la description de l'image la remplace.

Le compteur, lui, reste jusqu'au bout : c'est l'information que le défi demande.

## Dégrader le moins possible

Pour chaque étape, le générateur cherche la meilleure image possible sous une contrainte : tant que la page dépasse le seuil de {{SEUIL}} ko, la page la plus lourde de l'étape doit peser au plus {{MARGE}} % de la page la plus légère de l'étape précédente ; sous le seuil, la règle officielle est déjà tenue. Cette marge sous les deux tiers est vérifiée sur le poids brut et après compression (gzip, brotli).

Le générateur ne remplit jamais un budget. Il réduit jusqu'à ce que la règle soit tenue, puis s'arrête. Ainsi, la règle tient pour **tous les parcours possibles**, pas seulement pour un parcours de démonstration.

## Ce que cela coûte au visiteur

Rien au premier clic, un style plus sobre ensuite. La lecture reste confortable jusqu'au bout : contraste suffisant, titres structurés, textes alternatifs.
