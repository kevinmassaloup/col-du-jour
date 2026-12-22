"""Pages d'arrivée des scores partagés : defi/<jour>/index.html, avec le profil du jour en aperçu (apercus/defi/<jour>.jpg).

Un site statique ne peut pas changer l'aperçu d'une même adresse selon le jour : chaque col du jour a donc sa page, qui renvoie
aussitôt vers le jeu avec le score de l'ami (defi/6/?o2 → /?defi=6o2), ou vers la fiche du col depuis la réponse à un défi
(defi/6/?fiche). Le nom du col n'est affiché ni dans la page ni dans l'image.
Couvre aujourd'hui et les jours figés du calendrier (outils/calendrier.py). Un jour déjà prêt n'est refait que si son versant a changé.
Dépendance : playwright (Chromium), comme outils/vignettes.py. Lancé chaque lundi par .github/workflows/defis.yml ;
à la main : python3 outils/defis.py
"""
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from calendrier import FICHIER, FIGE
from vignettes import COLS, RACINE, _page, profil, rendre, url

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
VERSANTS = {v["id"]: v for c in COLS for v in c["versants"]}
FICHES = {v["id"]: f"/cols/{url(c)}/#{v['id'][len(c['id']) + 1:]}" for c in COLS for v in c["versants"]}


def vignette(v, jour):
    quand = f"{JOURS[jour.weekday()]} {'1er' if jour.day == 1 else jour.day} {MOIS[jour.month - 1]}"
    return _page(f'''<div class="borne"><h1 class="big" style="--t:64px">Quel est ce col ?</h1><p class="big">? m</p><small>Un col de France chaque jour</small></div>
<div class="carte"><h2 class="big" style="font-size:52px">Tu le reconnais ?</h2><div class="s">Le profil du {quand}</div>{profil(v, 608, 250)}</div>''')


def page(n, versant):
    return f"""<!DOCTYPE html>
<html lang="fr" data-versant="{versant}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Le Col du jour n°{n}</title>
<meta property="og:type" content="website"><meta property="og:url" content="https://lecoldujour.fr/defi/{n}/"><meta property="og:title" content="Le Col du jour n°{n}"><meta property="og:description" content="Trouve le col d'après son profil, avec ou sans oreillette."><meta property="og:locale" content="fr_FR"><meta property="og:site_name" content="Le Col du jour">
<meta property="og:image" content="https://lecoldujour.fr/apercus/defi/{n}.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="Le profil du col du jour n°{n}, à reconnaître"><meta name="twitter:card" content="summary_large_image">
<script>location.replace(location.search.startsWith("?fiche") ? "{FICHES[versant]}" : "/?defi={n}" + location.search.slice(1))</script>
</head>
<body><p><a href="/">Jouer au Col du jour</a></p></body>
</html>
"""


def main():
    data = json.loads(FICHIER.read_text())
    debut = date.fromisoformat(data["debut"])
    t = (datetime.now(ZoneInfo("Europe/Paris")).date() - debut).days
    images, pages = {}, {}
    for k in range(max(t, 0), t + 1 + FIGE):
        versant = data["versants"][k]
        fichier, image = RACINE / f"defi/{k + 1}/index.html", RACINE / f"apercus/defi/{k + 1}.jpg"
        contenu = page(k + 1, versant)
        ancien = fichier.read_text() if fichier.exists() else ""
        if not image.exists() or f'data-versant="{versant}"' not in ancien:
            images[image] = vignette(VERSANTS[versant], debut + timedelta(days=k))
        if contenu != ancien:
            pages[fichier] = contenu
    (RACINE / "apercus/defi").mkdir(parents=True, exist_ok=True)
    rendre(images)
    for fichier, contenu in pages.items():
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_text(contenu)
    print(f"{len(images)} aperçus et {len(pages)} pages écrits")


if __name__ == "__main__":
    main()
