title: La méthode, étape par étape
nav: Méthode
alt: La même galette de silicium, rendue avec moins de détails à chaque étape.
---
Le poids d'une page ne dépend pas ici de son adresse, mais du **nombre de pages déjà vues**. Chaque page existe en huit versions, une par étape. Les liens d'une page de l'étape 3 mènent toujours vers l'étape 4. Pas de cookie, pas de serveur, pas de traçage : l'étape est inscrite dans l'adresse.

## Ce qui disparaît, dans l'ordre

1. **La police dessinée** (18 ko). Les polices du système sont déjà là, gratuites.
2. **La résolution de l'image.** Elle est réencodée pour chaque page, à la qualité exacte qui fait tenir la page dans son budget.
3. **Le script de mesure en direct.** Les chiffres calculés au moment de la construction restent affichés.
4. **La couleur.** L'image devient un tramage en deux tons, à la manière des vieux journaux.
5. **La feuille de style externe.** Quelques règles intégrées dans la page suffisent.
6. **L'image elle-même.** Sa description textuelle la remplace.

Il reste du HTML sémantique, lisible par tous les navigateurs et toutes les aides techniques.

## Pourquoi l'image règle tout

Les pages n'ont pas toutes la même longueur de texte. Une page courte de l'étape 3 pourrait être plus légère qu'une page longue de l'étape 4, et la règle serait violée. Pour l'éviter, le générateur règle la taille de l'image de chaque page afin que toutes les pages d'une même étape pèsent presque exactement le même poids. Le budget de l'étape suivante est fixé à 60 % de celui-ci, ce qui laisse une marge sous la limite des deux tiers.

## Ce que cela coûte au visiteur

Rien de visible au premier clic, un style plus sobre ensuite. La lecture reste confortable du début à la fin : contraste suffisant, structure de titres, textes alternatifs. La sobriété n'est pas une punition, c'est un choix de conception.
