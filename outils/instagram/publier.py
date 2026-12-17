"""Publication automatique du compte Instagram @lecoldujour, lancée par .github/workflows/instagram.yml.

  python3 outils/instagram/publier.py preparer matin|midi [AAAA-MM-JJ]
      matin : story « réponse » du col d'hier puis story « question » du col du jour
      midi  : posts du fil prévus ce jour-là dans outils/instagram/file-attente.json
      Écrit les JPEG et media/plan.json, à mettre en ligne avant de publier.
  python3 outils/instagram/publier.py publier
      Publie media/plan.json. Variables : INSTAGRAM_TOKEN, INSTAGRAM_USER_ID,
      MEDIA_URL (adresse publique du dossier media/, l'API va y chercher les images).
  python3 outils/instagram/publier.py jeton
      Prolonge le jeton de 60 jours et écrit le nouveau sur la sortie standard.
"""
import datetime
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ICI = Path(__file__).resolve().parent
MEDIA = ICI.parents[1] / "media"
API = "https://graph.instagram.com"
VERSION = "v25.0"


def appel(methode, chemin, **params):
    params["access_token"] = os.environ["INSTAGRAM_TOKEN"]
    donnees = urllib.parse.urlencode(params)
    url = f"{API}/{chemin}"
    if methode == "GET":
        requete = urllib.request.Request(f"{url}?{donnees}")
    else:
        requete = urllib.request.Request(url, data=donnees.encode(), method="POST")
    try:
        with urllib.request.urlopen(requete, timeout=60) as reponse:
            return json.load(reponse)
    except urllib.error.HTTPError as erreur:
        # Le message de l'API dit ce qui ne va pas (jeton expiré, image refusée…) ; le jeton n'y figure pas
        sys.exit(f"Instagram a refusé {chemin} : {erreur.read().decode()}")


def preparer(moment, jour):
    import visuels
    if MEDIA.exists():
        shutil.rmtree(MEDIA)
    MEDIA.mkdir()
    plan = []
    if moment == "matin":
        pages = {}
        veille = jour - datetime.timedelta(days=1)
        if visuels.numero(veille) >= 1:
            pages[f"{veille:%Y-%m-%d}-reponse.jpg"] = visuels.story_reponse(veille)
        pages[f"{jour:%Y-%m-%d}-question.jpg"] = visuels.story_question(jour)
        visuels.rendre(pages, MEDIA)
        plan = [{"fichier": nom, "story": True} for nom in pages]
    else:
        for post in json.loads((ICI / "file-attente.json").read_text())["posts"]:
            if post["date"] == jour.isoformat():
                image = ICI / post["image"]
                shutil.copy(image, MEDIA / image.name)
                plan.append({"fichier": image.name, "legende": post["legende"]})
    (MEDIA / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1))
    print(f"{len(plan)} publication(s) préparée(s) pour le {jour} ({moment})")
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a") as sortie:
            sortie.write(f"nombre={len(plan)}\n")


def publier():
    compte, base = os.environ["INSTAGRAM_USER_ID"], os.environ["MEDIA_URL"].rstrip("/")
    for element in json.loads((MEDIA / "plan.json").read_text()):
        params = {"image_url": f"{base}/{element['fichier']}"}
        if element.get("story"):
            params["media_type"] = "STORIES"
        else:
            params["caption"] = element["legende"]
        conteneur = appel("POST", f"{VERSION}/{compte}/media", **params)["id"]
        # Instagram télécharge l'image puis la traite : on attend la fin, 5 minutes au plus
        for _ in range(20):
            etat = appel("GET", f"{VERSION}/{conteneur}", fields="status_code")["status_code"]
            if etat == "FINISHED":
                break
            if etat in ("ERROR", "EXPIRED"):
                sys.exit(f"Instagram n'a pas pu traiter {element['fichier']} ({etat})")
            time.sleep(15)
        else:
            sys.exit(f"{element['fichier']} toujours en traitement après 5 minutes")
        appel("POST", f"{VERSION}/{compte}/media_publish", creation_id=conteneur)
        print(f"Publié : {element['fichier']}")


def jeton():
    print(appel("GET", "refresh_access_token", grant_type="ig_refresh_token")["access_token"])


if __name__ == "__main__":
    commande = sys.argv[1] if len(sys.argv) > 1 else ""
    if commande == "preparer" and len(sys.argv) in (3, 4) and sys.argv[2] in ("matin", "midi"):
        jour = datetime.date.fromisoformat(sys.argv[3]) if len(sys.argv) == 4 else datetime.date.today()
        preparer(sys.argv[2], jour)
    elif commande == "publier":
        publier()
    elif commande == "jeton":
        jeton()
    else:
        sys.exit(__doc__)
