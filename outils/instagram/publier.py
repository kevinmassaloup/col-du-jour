"""Publication automatique du compte Instagram @lecoldujour, lancée par .github/workflows/instagram.yml.

  python3 outils/instagram/publier.py preparer matin|midi [AAAA-MM-JJ]
      matin : story vidéo « réponse » du col d'hier puis story vidéo « question » du col du jour,
              chacune avec son image fixe de secours si Instagram refuse la vidéo
      midi  : posts du fil (image ou carrousel) prévus ce jour-là dans outils/instagram/file-attente.json, et le lundi
              le carrousel « Les cols de la semaine », qui mentionne les comptes de outils/instagram/comptes.json
      Écrit les MP4 ou JPEG et media/plan.json, à mettre en ligne avant de publier.
  python3 outils/instagram/publier.py publier
      Publie media/plan.json. Variables : INSTAGRAM_TOKEN (jeton utilisateur système de l'app Meta,
      sans expiration), INSTAGRAM_USER_ID (identifiant du compte Instagram),
      MEDIA_URL (adresse publique du dossier media/, l'API va y chercher les images).
      Avec FACEBOOK_ACTIF=oui, publie aussi sur la page Facebook gérée par FACEBOOK_TOKEN : stories en vidéo (image fixe en secours),
      posts et carrousels avec une légende adaptée (liens cliquables, sans mentions ni hashtags).
"""
import datetime
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ICI = Path(__file__).resolve().parent
MEDIA = ICI.parents[1] / "media"
API = "https://graph.facebook.com"
VERSION = "v25.0"


def appel(methode, chemin, jeton=None, **params):
    params["access_token"] = jeton or os.environ["INSTAGRAM_TOKEN"]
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
        raise RuntimeError(f"Meta a refusé {chemin} : {erreur.read().decode()}") from None


def preparer(moment, jour):
    import videos
    import visuels
    if MEDIA.exists():
        shutil.rmtree(MEDIA)
    MEDIA.mkdir()
    plan = []
    attente = json.loads((ICI / "file-attente.json").read_text())
    if moment == "matin":
        histoires, images = {}, {}
        veille = jour - datetime.timedelta(days=1)
        # Pas de réponse le premier jour : la question de la veille n'a pas été publiée
        if jour.isoformat() > attente["premiere_story"]:
            histoires[f"{veille:%Y-%m-%d}-reponse"] = videos.reponse(veille)
            images[f"{veille:%Y-%m-%d}-reponse.jpg"] = visuels.story_reponse(veille)
        histoires[f"{jour:%Y-%m-%d}-question"] = videos.question(jour)
        images[f"{jour:%Y-%m-%d}-question.jpg"] = visuels.story_question(jour)
        videos.rendre({nom + ".mp4": video for nom, video in histoires.items()}, MEDIA)
        visuels.rendre(images, MEDIA)
        plan = [{"fichier": nom + ".mp4", "secours": nom + ".jpg", "story": True} for nom in histoires]
    else:
        for post in attente["posts"]:
            if post["date"] == jour.isoformat():
                # « image » : post simple ; « images » : carrousel, dans l'ordre de la liste
                images = [ICI / chemin for chemin in post.get("images", [post.get("image")])]
                for image in images:
                    shutil.copy(image, MEDIA / image.name)
                if "images" in post:
                    plan.append({"carrousel": [image.name for image in images], "legende": post["legende"]})
                else:
                    plan.append({"fichier": images[0].name, "legende": post["legende"]})
        jours = visuels.semaine(jour) if jour.weekday() == 0 else []
        if jours:
            images = {f"semaine-{jour:%Y-%m-%d}-0.jpg": visuels.recap_couverture(jours)}
            images.update({f"semaine-{jour:%Y-%m-%d}-{i}.jpg": visuels.recap_col(j) for i, j in enumerate(jours, 1)})
            visuels.rendre(images, MEDIA, 1350)
            plan.append({"carrousel": list(images), "legende": legende_semaine(jours)})
    (MEDIA / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1))
    print(f"{len(plan)} publication(s) préparée(s) pour le {jour} ({moment})")
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a") as sortie:
            sortie.write(f"nombre={len(plan)}\n")


def legende_semaine(jours):
    """Légende du carrousel du lundi : chaque col, sa page et les comptes du coin (station, office de tourisme)."""
    import visuels
    comptes = json.loads((ICI / "comptes.json").read_text())["comptes"]
    lignes = []
    for jour in jours:
        c, v = visuels.col_du_jour(jour)
        # Deux comptes par col au plus : 7 cols restent sous la limite de 20 mentions par légende
        mentions = " ".join("@" + nom for nom in comptes.get(v["id"], comptes.get(c["id"], []))[:2])
        lignes.append(f"{visuels.JOURS[jour.weekday()].capitalize()} {jour.day} : {c['nom']} depuis {v['depart']} {mentions}".rstrip())
    return ("Les cols de la semaine 🗓️\nTu en as trouvé combien ? Dis-le en commentaire 👇\n\n" + "\n".join(lignes)
            + "\n\nLeur fiche (versants, kilomètre le plus dur, trace GPX) : lecoldujour.fr/cols\n"
            + "#cyclisme #velo #tourdefrance #montagne #cols")


def conteneur(compte, fichier=None, **params):
    """Crée le conteneur d'un média (ou d'un carrousel, sans fichier) et attend qu'Instagram l'ait traité, 5 minutes au plus."""
    if fichier:
        url = f"{os.environ['MEDIA_URL'].rstrip('/')}/{fichier}"
        params["video_url" if fichier.endswith(".mp4") else "image_url"] = url
    identifiant = appel("POST", f"{VERSION}/{compte}/media", **params)["id"]
    for _ in range(20):
        etat = appel("GET", f"{VERSION}/{identifiant}", fields="status_code")["status_code"]
        if etat == "FINISHED":
            return identifiant
        if etat in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram n'a pas pu traiter {fichier or 'le carrousel'} ({etat})")
        time.sleep(15)
    raise RuntimeError(f"{fichier or 'Le carrousel'} toujours en traitement après 5 minutes")


def deja_publies(compte, stories):
    """Nombre de stories (ou de posts) déjà en ligne aujourd'hui : le lancement de secours ne publie que ce qui manque."""
    try:
        chemin = f"{VERSION}/{compte}/{'stories' if stories else 'media'}"
        publies = appel("GET", chemin, fields="timestamp", limit=10).get("data", [])
    except RuntimeError as erreur:
        print(f"Vérification impossible, on publie tout : {erreur}")
        return 0
    jour = datetime.date.today()  # TZ=Europe/Paris dans le workflow
    return sum(datetime.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone().date() == jour for m in publies)


def publier():
    compte = os.environ["INSTAGRAM_USER_ID"]
    plan = json.loads((MEDIA / "plan.json").read_text())
    # Le plan est publié dans l'ordre : s'il en manque, ce sont les derniers
    deja = deja_publies(compte, plan[0].get("story", False)) if plan else 0
    if deja:
        print(f"{deja} déjà en ligne aujourd'hui, on publie la suite.")
    for element in plan[deja:]:
        if "carrousel" in element:
            images = [conteneur(compte, image, is_carousel_item="true") for image in element["carrousel"]]
            identifiant = conteneur(compte, media_type="CAROUSEL", children=",".join(images), caption=element["legende"])
            appel("POST", f"{VERSION}/{compte}/media_publish", creation_id=identifiant)
            print(f"Publié : carrousel de {len(images)} images")
            continue
        params = {"media_type": "STORIES"} if element.get("story") else {"caption": element["legende"]}
        fichier = element["fichier"]
        try:
            identifiant = conteneur(compte, fichier, **params)
        except RuntimeError as erreur:
            if "secours" not in element:
                raise
            # Vidéo refusée : on publie l'image fixe plutôt que de sauter la story du jour
            print(f"{erreur}. Image fixe publiée à la place.")
            fichier = element["secours"]
            identifiant = conteneur(compte, fichier, **params)
        appel("POST", f"{VERSION}/{compte}/media_publish", creation_id=identifiant)
        print(f"Publié : {fichier}")


def date_meta(valeur):
    """Date locale d'un horodatage de l'API : secondes Unix (stories de page) ou texte ISO (posts)."""
    if str(valeur).isdigit():
        return datetime.datetime.fromtimestamp(int(valeur)).date()
    return datetime.datetime.strptime(valeur, "%Y-%m-%dT%H:%M:%S%z").astimezone().date()


def legende_facebook(texte):
    """Sur Facebook, les liens sont cliquables mais les @ d'Instagram ne mènent nulle part : on garde le texte et le lien."""
    texte = texte.replace(" (lien en bio)", "")
    texte = re.sub(r" ?@[\w.]+", "", texte)
    texte = re.sub(r"(?<![/.\w])lecoldujour\.fr", "https://lecoldujour.fr", texte)
    return "\n".join(ligne for ligne in texte.split("\n") if not ligne.startswith("#")).strip()


def story_video(page, jeton, adresse):
    """Story vidéo de page en trois temps : ouverture de l'envoi, Meta va chercher le MP4 à son adresse, publication."""
    envoi = appel("POST", f"{VERSION}/{page}/video_stories", jeton, upload_phase="start")
    requete = urllib.request.Request(envoi["upload_url"], method="POST",
                                     headers={"Authorization": f"OAuth {jeton}", "file_url": adresse})
    try:
        with urllib.request.urlopen(requete, timeout=120) as reponse:
            json.load(reponse)
    except urllib.error.HTTPError as erreur:
        raise RuntimeError(f"Meta a refusé l'envoi de la vidéo : {erreur.read().decode()}") from None
    appel("POST", f"{VERSION}/{page}/video_stories", jeton, upload_phase="finish", video_id=envoi["video_id"])


def facebook(plan):
    """Publie le même plan sur la page Facebook. Le jeton de la page se déduit de FACEBOOK_TOKEN (droit pages_manage_posts)."""
    pages = appel("GET", f"{VERSION}/me/accounts", os.environ["FACEBOOK_TOKEN"], fields="id,access_token").get("data", [])
    if not pages:
        raise RuntimeError("Aucune page Facebook accessible avec ce jeton (droit pages_manage_posts ?)")
    page, jeton = pages[0]["id"], pages[0]["access_token"]
    stories = plan[0].get("story", False)
    try:
        chemin = f"{VERSION}/{page}/{'stories' if stories else 'published_posts'}"
        champ = "creation_time" if stories else "created_time"
        publies = appel("GET", chemin, jeton, fields=champ, limit=10).get("data", [])
    except RuntimeError as erreur:
        # Sans vérification, un lancement de secours publierait en double : on s'abstient
        raise RuntimeError(f"Facebook : vérification impossible, rien publié ({erreur})") from None
    deja = sum(date_meta(m[champ]) == datetime.date.today() for m in publies)
    url = os.environ["MEDIA_URL"].rstrip("/")
    for element in plan[deja:]:
        if element.get("story"):
            try:
                story_video(page, jeton, f"{url}/{element['fichier']}")
                print(f"Facebook, story publiée : {element['fichier']}")
            except RuntimeError as erreur:
                # Vidéo refusée : l'image fixe, comme sur Instagram
                print(f"{erreur}. Image fixe publiée à la place sur Facebook.")
                photo = appel("POST", f"{VERSION}/{page}/photos", jeton, url=f"{url}/{element['secours']}", published="false")["id"]
                appel("POST", f"{VERSION}/{page}/photo_stories", jeton, photo_id=photo)
                print(f"Facebook, story publiée : {element['secours']}")
            continue
        images = element.get("carrousel", [element.get("fichier")])
        photos = [appel("POST", f"{VERSION}/{page}/photos", jeton, url=f"{url}/{image}", published="false")["id"] for image in images]
        jointes = {f"attached_media[{i}]": json.dumps({"media_fbid": photo}) for i, photo in enumerate(photos)}
        appel("POST", f"{VERSION}/{page}/feed", jeton, message=legende_facebook(element["legende"]), **jointes)
        print(f"Facebook, post publié : {len(photos)} image(s)")


if __name__ == "__main__":
    commande = sys.argv[1] if len(sys.argv) > 1 else ""
    if commande == "preparer" and len(sys.argv) in (3, 4) and sys.argv[2] in ("matin", "midi"):
        jour = datetime.date.fromisoformat(sys.argv[3]) if len(sys.argv) == 4 else datetime.date.today()
        preparer(sys.argv[2], jour)
    elif commande == "publier":
        try:
            publier()
        except RuntimeError as erreur:
            sys.exit(str(erreur))
        if os.environ.get("FACEBOOK_ACTIF") == "oui":
            # Après Instagram : un souci côté Facebook ne prive pas Instagram de sa publication
            try:
                facebook(json.loads((MEDIA / "plan.json").read_text()))
            except RuntimeError as erreur:
                sys.exit(str(erreur))
    else:
        sys.exit(__doc__)
