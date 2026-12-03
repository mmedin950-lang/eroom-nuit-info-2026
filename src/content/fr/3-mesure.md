title: Comment nous mesurons
nav: Mesure
alt: La galette de silicium, dont la finesse du rendu sert de jauge visuelle du poids.
---
Le **poids d'une page** est la somme des octets de toutes les ressources nécessaires à son affichage : HTML, feuille de style, police, image. Il est mesuré **sans cache**, comme pour un premier visiteur.

## La règle, telle que nous la vérifions

Pour toute paire de pages reliées par un lien, la page d'arrivée pèse au plus deux tiers de la page de départ, ou au plus {{SEUIL}} ko. Nous vérifions la page la plus lourde de chaque étape contre la page la plus légère de l'étape précédente, en octets bruts, en gzip et en brotli.

## Résultats de cette version du site

{{RAPPORT}}

## Cache, retour et actualisation

Avec le cache, la police et la feuille de style déjà téléchargées ne sont pas retransférées : le transfert réel est encore plus faible. Le bouton Retour réaffiche une page déjà téléchargée sans rien retransférer. Une actualisation recharge la même page : ce n'est pas un changement de page.

## Vérifier vous-même

Ouvrez les outils de développement, onglet Réseau, cochez « Désactiver le cache », puis naviguez. Le total doit baisser d'au moins un tiers à chaque clic, jusqu'au seuil.
