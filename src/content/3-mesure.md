title: Comment nous mesurons
nav: Mesure
alt: La galette de silicium, dont la finesse du rendu sert de jauge visuelle du poids.
---
Le **poids d'une page** est la somme des octets de toutes les ressources nécessaires à son affichage : HTML, feuille de style, script, police, image. Nous le mesurons **sans cache**, comme pour un premier visiteur. Le cache du navigateur ne fait qu'améliorer le résultat.

## Trois mesures, une seule règle

Un jury qui ouvre les outils de développement voit le poids *transféré*, souvent compressé. Nous vérifions donc la règle sur trois mesures : le poids brut, le poids compressé en gzip et le poids compressé en brotli. Elle doit tenir pour les trois.

La vérification est stricte : pour chaque étape, la page **la plus lourde** de l'étape suivante doit peser au plus deux tiers de la page **la plus légère** de l'étape en cours. Ainsi, aucun parcours possible ne peut échouer, et pas seulement le parcours de démonstration.

## Résultats de la dernière construction

{{RAPPORT}}

Une icône vide est déclarée dans chaque page pour empêcher le navigateur de demander un favicon, qui ajouterait des octets cachés au compteur.

## Vérifier vous-même

Ouvrez les outils de développement, onglet Réseau, cochez « Désactiver le cache », puis naviguez. Le total en bas de l'onglet doit baisser d'au moins un tiers à chaque clic, jusqu'au seuil de 10 ko.
