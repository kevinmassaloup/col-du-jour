"""Contrôle du site avant une fusion : pages, liens, menu, calendrier, numéros des cols, pages générées. Sans dépendance, quelques secondes.

Lancé sur chaque pull request par .github/workflows/controle.yml ; à la main : python3 outils/controle.py
Sort en erreur avec la liste des défauts. Les parcours joués dans un navigateur sont dans outils/parcours.py.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse
from zoneinfo import ZoneInfo

from calendrier import jeu, recents

RACINE = Path(__file__).resolve().parent.parent
SITE = "https://lecoldujour.fr"
MENU = {"/", "/cols/"}
defauts = []


class Page(HTMLParser):
    """Ce que le contrôle lit d'une page : identifiants, liens, menu, titres, métadonnées."""

    def __init__(self, texte):
        super().__init__()
        self.ids, self.liens, self.menu, self.metas = [], [], set(), {}
        self.titre, self.canonique, self.h1 = "", None, 0
        self._menu = self._titre = False
        self.feed(texte)

    def handle_starttag(self, balise, attributs):
        a = dict(attributs)
        self.ids += [a["id"]] if "id" in a else []
        self.liens += [a[k] for k in ("href", "src") if a.get(k)]
        self.h1 += balise == "h1"
        if balise == "nav" and a.get("aria-label") == "Navigation principale":
            self._menu = True
        elif balise == "a" and self._menu:
            self.menu.add(a.get("href"))
        elif balise == "title" and not self.titre:
            self._titre = True
        elif balise == "meta":
            self.metas[a.get("name") or a.get("property")] = a.get("content")
        elif balise == "link" and a.get("rel") == "canonical":
            self.canonique = a["href"]

    def handle_endtag(self, balise):
        self._menu = self._menu and balise != "nav"
        self._titre = False

    def handle_data(self, texte):
        self.titre += texte if self._titre else ""


def controle_pages():
    """Liens et ancres internes, menu, titres, descriptions, adresses canoniques, aperçus et plan du site."""
    pages = {"/" + f.relative_to(RACINE).as_posix().removesuffix("index.html"): Page(f.read_text())
             for f in RACINE.rglob("*.html") if ".git" not in f.parts}
    indexees = {u for u, p in pages.items() if "noindex" not in p.metas.get("robots", "")}
    doubles = defaultdict(list)
    for u, p in pages.items():
        defauts.extend(f"{u} : identifiant « {i} » en double" for i, n in Counter(p.ids).items() if n > 1)
        for lien in p.liens:
            x = urlparse(urljoin(SITE + u, lien))
            if x.scheme not in ("http", "https") or x.netloc != urlparse(SITE).netloc:
                continue
            cible = unquote(x.path)
            if cible in pages:
                if x.fragment and x.fragment not in pages[cible].ids:
                    defauts.append(f"{u} : ancre absente {lien}")
            elif not (RACINE / cible.strip("/")).is_file():
                defauts.append(f"{u} : lien mort {lien}")
        image = p.metas.get("og:image")
        if image and not (RACINE / urlparse(image).path.strip("/")).is_file():
            defauts.append(f"{u} : aperçu absent {image}")
        if u not in indexees:
            continue
        if u != "/mentions-legales.html" and not MENU <= p.menu:
            defauts.append(f"{u} : menu absent ou incomplet")
        if p.h1 != 1:
            defauts.append(f"{u} : {p.h1} titre(s) h1 au lieu d'un")
        if p.canonique != SITE + u:
            defauts.append(f"{u} : adresse canonique {p.canonique}")
        doubles["titre", p.titre].append(u)
        doubles["description", p.metas.get("description")].append(u)
    defauts.extend(f"{quoi} absent ou en double : {', '.join(us)}" for (quoi, texte), us in doubles.items() if len(us) > 1 or not texte)
    plan = set(re.findall(rf"<loc>{SITE}(.*?)</loc>", (RACINE / "sitemap.xml").read_text()))
    defauts.extend(f"{u} : absente du sitemap ou en trop" for u in plan ^ indexees)
    return len(pages)


def controle_calendrier():
    """À partir d'aujourd'hui : versants du jeu seulement, pas de col revenu trop tôt, aperçus de défi du bon versant.
    Les messages donnent le numéro du jour, jamais le nom du col."""
    cal = json.loads((RACINE / "data/calendrier.json").read_text())
    V, jours = jeu(), cal["versants"]
    t = (datetime.now(ZoneInfo("Europe/Paris")).date() - date.fromisoformat(cal["debut"])).days
    for k in range(max(t, 0), len(jours)):
        if jours[k] not in V:
            defauts.append(f"calendrier : le versant du jour n°{k + 1} n'est pas dans le jeu")
        elif k > t and V[jours[k]] in recents(jours, k, V):
            defauts.append(f"calendrier : le col du jour n°{k + 1} revient trop tôt")
        defi = RACINE / f"defi/{k + 1}/index.html"
        if defi.exists() and f'data-versant="{jours[k]}"' not in defi.read_text():
            defauts.append(f"defi/{k + 1} : aperçu d'un autre versant, relancer outils/defis.py")
    if not (RACINE / f"defi/{t + 1}/index.html").exists():
        defauts.append("defi : la page du jour n'existe pas, relancer outils/defis.py")
    if f'new Date("{cal["debut"]}T00:00")' not in (RACINE / "index.html").read_text():
        defauts.append("index.html : le début du calendrier n'est pas celui de data/calendrier.json")


def controle_numeros():
    """Chaque col a son propre numéro (num), qui le désigne dans les liens de sauvegarde."""
    cols = json.loads((RACINE / "data/cols.json").read_text())["cols"]
    defauts.extend(f"data/cols.json : num absent pour {c['id']}" for c in cols if not isinstance(c.get("num"), int))
    defauts.extend(f"data/cols.json : num {n} en double" for n, k in Counter(c.get("num") for c in cols).items() if n is not None and k > 1)


def controle_generation():
    """Les pages publiées sont celles que donne outils/pages.py avec les données et le modèle actuels."""
    with tempfile.TemporaryDirectory() as d:
        copie = Path(d) / "site"
        shutil.copytree(RACINE, copie, ignore=shutil.ignore_patterns(".git", "posts", "defi", "fonts"))
        subprocess.run([sys.executable, "outils/pages.py"], cwd=copie, check=True, stdout=subprocess.DEVNULL)

        def lire(racine):
            return {f.relative_to(racine).as_posix(): f.read_bytes() for f in [*(racine / "cols").rglob("*.html"), racine / "sitemap.xml"]}
        ici, neuf = lire(RACINE), lire(copie)
    ecarts = sorted(f for f in ici.keys() | neuf.keys() if ici.get(f) != neuf.get(f))
    if ecarts:
        defauts.append(f"{len(ecarts)} page(s) pas à jour, relancer outils/pages.py : {', '.join(ecarts[:3])}…")


if __name__ == "__main__":
    n = controle_pages()
    controle_calendrier()
    controle_numeros()
    controle_generation()
    print("\n".join(defauts) or f"{n} pages contrôlées, aucun défaut")
    sys.exit(bool(defauts))
