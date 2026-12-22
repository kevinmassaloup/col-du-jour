# Le Col du jour

Chaque jour, trouve le col de France caché derrière un profil altimétrique, avec ou sans oreillette : six cols proposés pour débuter, ou le nom à trouver seul en Hors catégorie.

Site statique sans dépendance ni étape de build, publié avec GitHub Pages sur https://lecoldujour.fr/.

- `index.html` (styles intégrés) et `app.js` : le jeu
- `data/cols.json` : les cols et leurs versants (`massifPrecis` : nom court du massif, « Arves / Cerces » entre deux massifs, absent quand les sources ne donnent que le grand massif ; indice « Massif » du jeu, à défaut le secteur) ; `data/versants/` : tracé et carte de chaque versant ; un col avec `"jeu": false` a sa page mais reste hors du tirage du jeu
- `cols/` : l'onglet « Les cols » (liste, pages massif et département, une page par col), en HTML écrit d'avance pour Google ; `cols/col.js` et `cols/liste.js` pour la carte, le profil, le GPX, le partage et les filtres
- `outils/pratique.py` : relève l'eau, les toilettes, les parkings et les commerces près de chaque versant (Overture Maps, dépendance pyarrow ; eau complétée avec refuges.info) dans `data/pratique.json`. Pour un nouveau col, le script signale les points de refuges.info à lire et à classer dans `REFUGES`
- `data/textes.json` : texte de présentation de chaque col (rédigé à partir de Wikipédia, source en lien) et période de fermeture hivernale de la route quand Wikipédia la donne ; un col sans texte bloque la génération des pages
- `outils/proximite.py` : vérifie qu'aucun texte de présentation ne reprend 12 mots de suite de son article Wikipédia ; à lancer après chaque nouveau texte
- `outils/fond.py` : contours simplifiés des départements (IGN Admin Express, Géoplateforme) dans `data/france.json`, fond de la carte des listes ; à relancer seulement si le découpage change
- `outils/badges.py` : vignettes de partage des 12 badges du jeu (1080 × 1350), `apercus/badges/<id>.jpg`, dessinées à partir du tableau `BDG` d'`app.js` (écrit en JSON strict pour ce script). À relancer après un changement de badge : `python3 outils/badges.py`
- `outils/vignettes.py` : vignettes d'aperçu des liens partagés (1200 × 630), `apercus/<col>.jpg` pour chaque fiche et `apercus/jeu.jpg` pour le jeu et les listes (hors de `cols/`, que `outils/pages.py` vide à chaque lancement ; une fiche sans vignette bloque la génération des pages) (Chromium via playwright ; `CHROMIUM=<chemin>` pour un Chromium déjà installé). À relancer après un ajout de col ou un changement de versant : `python3 outils/vignettes.py`
- `defi/<jour>/` et `apercus/defi/<jour>.jpg` : page d'arrivée du score partagé, une par jour, avec le profil du jour en aperçu ; elle renvoie vers le jeu avec le score à battre (`?defi=6o2`), ou vers la fiche du col depuis la réponse à un défi (`?fiche`). Générées par `outils/defis.py` pour les 30 prochains jours, chaque lundi par `.github/workflows/defis.yml` ; un jour déjà prêt n'est refait que si son versant a changé
- `outils/pages.py` : génère `cols/` et `sitemap.xml` à partir des données et met à jour le calendrier. À relancer après chaque changement de `data/` : `python3 outils/pages.py`
- `data/calendrier.json` et `outils/calendrier.py` : le versant de chaque jour depuis le col n°1 (17 décembre 2026, lancement public). Les jours passés et les 30 prochains ne bougent plus ; un versant ajouté au jeu entre au-delà, un versant retiré est remplacé
- `outils/instagram/` et `.github/workflows/instagram.yml` : publication automatique du compte Instagram @lecoldujour. Chaque matin, la réponse d'hier et la question du jour en story, générées depuis `data/` ; à midi, les posts prévus dans `outils/instagram/file-attente.json` (images dans `outils/instagram/posts/`, en JPEG). Les images publiées transitent par la branche `instagram-media`, écrasée à chaque lancement. Avec la variable `FACEBOOK_ACTIF` = `oui`, tout est aussi publié sur la page Facebook (secret `FACEBOOK_TOKEN` ; stories en vidéo, image fixe en secours, légendes sans mentions ni hashtags, liens complets). Pas de story réponse le jour de `premiere_story` (file-attente.json)
- `manifest.webmanifest`, `sw.js` et les icônes `apple-touch-icon.png`, `icone-192.png`, `icone-512.png` : le site s'installe sur l'écran d'accueil comme une appli. Le service worker passe toujours par le réseau d'abord (jamais de col périmé) et ne sert sa copie qu'hors connexion. Icônes générées par `outils/icones.py` (Pillow), même dessin que la photo du compte Instagram
- `mentions-legales.html` : éditeur, hébergeur, données et sources
- `fonts/` : Barlow et Barlow Condensed (SIL Open Font License 1.1)

Données : tracés © contributeurs OpenStreetMap (ODbL), altitudes IGN RGE ALTI (Licence Ouverte 2.0), anecdotes Wikipédia (CC BY-SA), massifs précis Wikipédia puis refuges.info (CC BY-SA 2.0).
