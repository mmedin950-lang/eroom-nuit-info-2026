# Conditions officielles → implémentation → preuve

Source : page du défi sur nuitdelinfo.com, relue le 3 décembre 2026 après l'ouverture de la Nuit (sections « description » et « Éléments attendus »). Les chiffres de preuve figurent dans [PERFORMANCE.md](PERFORMANCE.md), généré à partir d'un seul passage.

| # | Condition officielle | Implémentation | Test automatique | Preuve |
|---|---|---|---|---|
| R1 | « la contrainte doit s'appliquer page après page lors de la navigation d'un visiteur » | Chaque page existe en 5 étapes ; tout lien de l'étape *k* mène à l'étape *k+1* (navigation, logo, « continuer », langues) | `verify.mjs` contrôle chaque lien réel ; `measure.py` scénario A clique de vrais liens au hasard | `measures/verify.json`, `measures/run.json` (A) |
| R2 | « La première page pourra charger la totalité de ses contenus et servira de point haut de référence » | Étape 1 : image, police, feuille de style, compteur | `measure.py` E : chaque page ouverte directement fonctionne et devient la référence | PERFORMANCE.md § E |
| R3 | « La première page visitée ne doit pas être artificiellement "gonflée" » | Image source sans bruit ajouté ; AVIF 1600 px qualité 56, calibrée pour la même qualité mesurée (SSIM) que le WebP 1600 px q80 servi en repli (pratique courante pour un écran haute densité) ; police en sous-ensemble latin + français WOFF2 ; aucun remplissage ni octet factice | Revue de code : `NATURAL_AVIF` et `NATURAL_WEBP` fixés dans `build.py`, calibrage reproductible par `tools/avif_calibrate.py`, aucune recherche de remplissage pour l'étape 1 | `measures/rapport.json` (étape 1) |
| R4 | « Le poids d'une page doit être inférieur ou égal aux deux tiers de celui de la précédente, ou inférieur ou égal à votre seuil » | Le générateur choisit, à chaque étape, l'image de meilleure qualité d'affichage qui garde la page la plus lourde ≤ 0,655 × la plus légère de l'étape précédente tant qu'elle dépasse le seuil (sous le seuil, seulement ≤ 10 ko), séparément pour AVIF et pour le repli WebP | `build.py` (échoue sinon) ; `verify.mjs` sur tous les liens en brut, gzip et brotli, **dans les deux mondes** (AVIF / WebP) ; `measure.py` A en octets décodés et transférés, I pour le repli WebP | PERFORMANCE.md § Synthèse, échelle, A |
| R5 | « Choix d'un seuil de poids minimum que vos pages s'engagent à atteindre » | Seuil : **10 ko**. Étape 5 = HTML seul, nettement sous le seuil (valeurs : PERFORMANCE.md) ; une fois atteint, toutes les pages restent sous le seuil | `build.py` et `verify.mjs` échouent si une page de l'étape finale dépasse 10 ko | `measures/rapport.json` (étape 5) |
| R6 | « Une information, visible sur tout le parcours du visiteur, suit le poids total de sa session et celui de sa page courante » | Compteur EROOM en tête de chaque page, à toutes les étapes : poids de la page **réellement chargée** (mesuré par le navigateur ; sans JavaScript, valeur calculée à la construction), total de session (poids, pages vues, octets transférés), réduction garantie et économie sous forme de bornes basses vraies avec AVIF et avec WebP (à la dernière étape, dont les liens restent à la même étape : « page sous le seuil de 10 ko ») | `verify.mjs` : compteur présent partout, poids imprimé = poids réel, **chaque chiffre affiché vérifié** (réduction garantie sur chaque lien réel, économie, liste des étapes, tableau) ; `measure.py` A : compteur de pages = nombre de clics + 1 ; E et I : poids affiché = octets reçus par Chrome à 0,05 ko près ; J : sans JavaScript | PERFORMANCE.md § A, E |
| R7 | Contenu préservé (exigence de notre méthode) | Le texte de chaque page est identique à toutes les étapes ; l'image retirée est remplacée par sa description | `verify.mjs` compare le texte de chaque page à toutes ses étapes | `measures/verify.json` |
| R8 | Règles générales : site web visitable, déployé sur un site permanent | Site statique, aucune dépendance d'exécution, workflow GitHub Pages qui ne publie que si `verify.mjs` passe | `.github/workflows/pages.yml` | docs/DEPLOIEMENT.md |

## Cas limites traités

| Situation | Comportement | Preuve |
|---|---|---|
| Retour arrière | Page servie depuis le cache : 0 octet transféré ; non comptée comme page vue | run.json C |
| Actualisation | Ce n'est pas un changement de page : seuls les octets transférés sont ajoutés au total | run.json D |
| Lien ouvert directement (partage, favori) | Devient la première page de la visite ; liens suivants toujours plus légers | run.json E |
| Changement de langue | Mène aussi à l'étape suivante ; vérifié comme tout autre lien | verify.json |
| Favicon implicite | `<link rel="icon" href="data:,">` sur chaque page : aucune requête cachée | verify.mjs, run.json (aucune requête tierce) |
| JavaScript désactivé | Poids de la page affiché (calculé à la construction pour un navigateur AVIF) ; sur les pages avec image, le message `<noscript>` donne aussi le poids WebP ; le total de session n'est pas mesuré et le message le dit | verify.mjs (poids WebP du `noscript`), run.json J |
| Navigateur sans AVIF | Reçoit le WebP ; la règle tient aussi dans ce monde ; le compteur affiche le poids WebP réellement chargé | verify.json (`fallback_world`), run.json I |
| Petits écrans, arabe (RTL) | Aucun débordement horizontal sur 3 profils de téléphone | run.json G |
