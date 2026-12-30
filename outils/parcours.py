"""Parcours joués dans un navigateur avant une fusion, sur un écran de téléphone : le jeu aux deux niveaux, le défi, l'Échauffement,
la liste des cols, les cols grimpés et leur sauvegarde, et quelques fiches. Échoue sur une étape bloquée, une erreur JavaScript ou un texte qui dépasse de l'écran.

Rien ne sort vers Internet (ni Umami ni météo) : les statistiques ne bougent pas. Aucun nom de col à venir n'est affiché.
Dépendance : playwright (Chromium ; CHROMIUM=<chemin> pour un Chromium déjà installé), comme outils/vignettes.py.
Lancé sur chaque pull request par .github/workflows/controle.yml ; à la main : python3 outils/parcours.py
"""
import json
import sys
import threading
from datetime import date, datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

from playwright.sync_api import expect, sync_playwright

from calendrier import FICHIER, jeu
from pages import url
from vignettes import LANCEMENT, RACINE

FICHES = ["tourmalet", "mont-ventoux", "burdincurutcheta", "saint-nizier-du-moucherotte", "alpe-d-huez"]  # versants multiples, noms longs, apostrophe
PAGES = ["tour-de-france", "tour-de-france-femmes", "etape-du-tour"]  # pages de data/parcours.json
DEPASSE = """() => { const W = document.documentElement.clientWidth;
  return document.documentElement.scrollWidth > W ? [...document.querySelectorAll("body *")].filter(e => !e.closest("svg") && e.getBoundingClientRect().right > W + 1)
    .slice(0, 3).map(e => e.tagName + "." + e.className) : []; }"""


class Serveur(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Visite:
    """Un visiteur neuf : stockage vide, téléphone en français, réseau extérieur coupé, partage système simulé."""

    def __init__(self, navigateur, base, theme="light"):
        self.base, self.erreurs = base, []
        self.contexte = navigateur.new_context(viewport={"width": 390, "height": 664}, is_mobile=True, has_touch=True, locale="fr-FR",
                                               timezone_id="Europe/Paris", color_scheme=theme, service_workers="block", reduced_motion="reduce")
        self.contexte.route(lambda u: not u.startswith(base), lambda r: r.abort())
        self.contexte.add_init_script("window.partages = []; navigator.share = async d => { partages.push(d.text); };")
        self.page = self.contexte.new_page()
        self.page.set_default_timeout(5000)
        self.page.on("pageerror", lambda e: self.erreurs.append(f"erreur JavaScript : {e}"))
        self.page.on("response", lambda r: r.status >= 400 and self.erreurs.append(f"{r.status} {r.url}"))

    def ouvrir(self, chemin):
        self.page.goto(self.base + chemin)
        self.page.evaluate("document.fonts.ready")

    def bilan(self):
        self.erreurs += [f"dépasse de l'écran : {x}" for x in self.page.evaluate(DEPASSE)]
        assert not self.erreurs, " ; ".join(self.erreurs)


def oreillette(v, col, gagne):
    """Première visite : six noms proposés, partie gagnée ou perdue, score partagé."""
    v.ouvrir("/")
    expect(v.page.locator("#qOpts button")).to_have_count(6)
    expect(v.page.locator("#qOpts button").nth(3)).to_be_in_viewport(ratio=1)
    expect(v.page.locator("#qOpts small")).to_have_count(0)
    for essai in range(1 if gagne else 3):
        v.page.locator(f'#qOpts button[data-g="{col}"]' if gagne else f'#qOpts button:enabled:not([data-g="{col}"])').first.click()
        if not gagne and essai < 2:
            expect(v.page.locator("#qOpts small")).to_have_count(6 * essai)
    expect(v.page.locator("#verdict")).to_have_text("Maillot jaune !" if gagne else "Voiture-balai")
    expect(v.page.locator("#unl")).to_be_visible()
    v.page.click("#share")
    texte = v.page.evaluate("partages[0]")
    assert f"/?o{int(gagne)}" in texte and texte.count("❌") == (0 if gagne else 3), "score partagé inattendu"
    v.page.reload()
    expect(v.page.locator("#verdict")).to_be_visible()


def hors_categorie(v, col, nom):
    """Changement de niveau, suggestions, col hors jeu, col trouvé au troisième essai, puis sa fiche."""
    v.ouvrir("/")
    v.page.click("#lvl")
    v.page.click('.lv[data-l="hc"]')
    v.page.fill("#q", "alpe dhuez" if col != "alpe-d-huez" else "croix fer")
    v.page.locator("#sug li").first.click()
    for saisie in (None, "Col de la Cou", nom):
        if saisie:
            v.page.fill("#q", saisie)
        v.page.click("#f button")
    expect(v.page.locator("#verdict")).to_have_text("Grimpeur !")
    expect(v.page.locator(".try h3").nth(1)).to_have_text("Col de la Cou essai 2 · hors jeu")
    v.bilan()
    v.page.click("#fOpen")
    expect(v.page.locator(".v.on .fprof polyline")).to_be_visible()


def defi(v, col, jour):
    """Lien d'un ami : page du défi, annonce, comparaison."""
    v.ouvrir(f"/defi/{jour}/?o2")
    expect(v.page.locator("#sub")).to_have_text("Quel col se cache derrière ce profil ?")
    expect(v.page.locator("#defi")).to_have_text("On te défie ! Ton ami a mis 2 essais, fais mieux !")
    expect(v.page.locator("#tInf")).to_be_hidden()
    v.page.click(f'#qOpts button[data-g="{col}"]')
    expect(v.page.locator("#duelT")).to_have_text("Défi gagné !")
    expect(v.page.locator("#tInf")).to_be_visible()


def echauffement(v):
    v.ouvrir("/")
    v.page.click("#tInf")
    for _ in range(5):
        v.page.locator(".card").first.click()
        v.page.click("#iN")
    v.page.click("#tDaily")
    expect(v.page.locator("#qOpts")).to_be_visible()


def liste(v):
    v.ouvrir("/cols/")
    for saisie in ("alpe d’huez", "petit st bernard", "croix fer"):
        v.page.fill("#q", saisie)
        expect(v.page.locator("#nb")).to_contain_text("1 col,")
    v.page.fill("#q", "")
    v.page.click('[data-v="carte"]')
    expect(v.page.locator(".cl g").first).to_be_visible()
    # Les filtres se cumulent et suivent d'un massif à l'autre, puis une nouvelle visite repart sans filtre
    v.page.select_option("#dif", "2")
    v.page.click('[data-f="tour"]')
    v.page.click('.fil a[href="/cols/pyrenees/"]')
    v.page.wait_for_url("**/cols/pyrenees/")
    expect(v.page.locator("#dif")).to_have_value("2")
    expect(v.page.locator('[data-f="tour"]')).to_have_attribute("aria-pressed", "true")
    expect(v.page.locator('[data-v="carte"]')).to_have_attribute("aria-pressed", "true")
    v.ouvrir("/cols/")
    expect(v.page.locator("#dif")).to_have_value("")
    # En plein défilement, les filtres restent à l'écran et un filtre touché ramène au début des résultats
    v.page.evaluate("scrollTo(0, 6000)")
    expect(v.page.locator("#dif")).to_be_in_viewport()
    v.page.click('[data-f="tour"]')
    expect(v.page.locator("#plus")).to_be_hidden()
    expect(v.page.locator("#nb")).to_be_in_viewport()


def saison(v, cle):
    """Page d'un parcours : un profil du haut de page mène à sa montée."""
    v.ouvrir(f"/cols/{cle}/")
    lien = v.page.locator(".vue a").last
    lien.click()
    expect(v.page.locator(lien.get_attribute("href"))).to_be_in_viewport()


def fiche(v, col):
    v.ouvrir(f"/cols/{col}/")
    for k in range(max(1, v.page.locator(".tabs a").count())):
        if k:
            v.page.locator(".tabs a").nth(k).click()
        expect(v.page.locator(".v.on .fprof polyline")).to_be_visible()


def invitation(v, col):
    """D'une fiche au jeu : le profil du jour s'affiche, mène au jeu, puis l'invitation disparaît une fois la partie finie."""
    fiche = "/cols/tourmalet/" if col != "tourmalet" else "/cols/mont-ventoux/"
    v.ouvrir(fiche)
    v.page.locator(".v.on .jeu").scroll_into_view_if_needed()
    expect(v.page.locator(".v.on .jeu polyline")).to_be_visible()
    v.page.click(".v.on .jeu")
    v.page.click(f'#qOpts button[data-g="{col}"]')
    v.ouvrir(fiche)
    v.page.locator(".v.on .prat").scroll_into_view_if_needed()
    expect(v.page.locator(".jeu")).to_have_count(0)


def fiche_du_jour(v, page):
    """Fiche du col du jour, partie non jouée : pas d'invitation, la réponse est sous les yeux."""
    v.ouvrir(f"/cols/{page}/")
    v.page.locator(".v.on .prat").scroll_into_view_if_needed()
    expect(v.page.locator(".jeu")).to_have_count(0)


def cols_grimpes(v, col):
    """Cols cochés sur une fiche, dans la page dédiée et en fin de partie, titre, image, sauvegarde, puis restauration chez un visiteur neuf."""
    p = v.page
    v.ouvrir("/cols/faucille/")
    p.click(".gr")
    expect(p.locator(".toast")).to_contain_text("Ton premier col est coché.")
    p.click(".toast a")
    expect(p.locator("#k")).to_have_text("1")
    p.click('#plein a[href="#cocher"]')
    p.fill("#q", "zzz")
    expect(p.locator("#manque")).to_be_visible()
    p.fill("#q", "")
    p.locator('#fm button[data-m="Jura"]').click()
    for c in ("colombier", "biche"):
        p.check(f'#cocher input[value="{c}"]')
    expect(p.locator(".toast")).to_contain_text("Te voilà Baroudeur du Jura !")
    p.uncheck('#cocher input[value="biche"]')
    p.click(".toast button")
    expect(p.locator('#cocher input[value="biche"]')).to_be_checked()
    expect(p.locator("#cN")).to_have_text("3 cols")
    v.bilan()
    p.click(".dn a")
    expect(p.locator("#tt")).to_contain_text("Baroudeur du Jura")
    expect(p.locator("#tt")).to_contain_text("dans ")
    p.click("#partager")
    expect(p.locator("#hImg"), "un bouton est entouré à l'ouverture de l'image").to_be_focused()
    p.click("#envImg")
    assert "3 cols de France" in p.evaluate("partages[0]"), "partage des cols inattendu"
    v.ouvrir("/")
    p.click(f'#qOpts button[data-g="{col}"]')
    if col not in ("faucille", "colombier", "biche"):
        p.click("#eGr")
    expect(p.locator("#eGr")).to_have_text("Grimpé")
    total = str(len({"faucille", "colombier", "biche", col}))
    v.bilan()
    v.ouvrir("/cols/")
    expect(p.locator("#nbg")).to_contain_text(f"{total} sur ")
    p.click('[data-f="ag"]')
    expect(p.locator('#cols li[data-i="biche"]')).to_be_hidden()
    v.ouvrir("/cols/grimpes/")
    p.click("#sauver")
    p.click("#envoyer")
    expect(p.locator(".toast")).to_contain_text("C'est sauvegardé")
    lien = p.evaluate("partages[0]").split("\n")[-1]
    jeu = p.evaluate("localStorage.getItem('cdj-v5')")
    # Même navigateur, stockage vidé : d'abord un texte coupé, puis le lien ouvert
    p.evaluate("localStorage.clear()")
    v.ouvrir("/cols/grimpes/#restaurer")
    p.fill("#rl", lien[:-6])
    p.click("#lireLien")
    expect(p.locator("#re")).to_be_visible()
    p.goto("about:blank")
    v.ouvrir(lien.removeprefix("https://lecoldujour.fr"))
    assert "#" not in p.url, "la sauvegarde est restée dans l'adresse"
    p.click("#ici")
    expect(p.locator("#k")).to_have_text(total)
    avant, apres = json.loads(jeu)["days"], json.loads(p.evaluate("localStorage.getItem('cdj-v5')"))["days"]
    k = max(avant, key=int)
    assert all(avant[k][x] == apres[k][x] for x in ("g", "win", "done", "lv")), "partie du jour mal restaurée"
    v.ouvrir("/")
    expect(p.locator("#verdict")).to_have_text("Maillot jaune !")
    expect(p.locator("#eGr")).to_have_text("Grimpé")


def main():
    cal = json.loads(FICHIER.read_text())
    k = (datetime.now(ZoneInfo("Europe/Paris")).date() - date.fromisoformat(cal["debut"])).days
    col = jeu()[cal["versants"][k]]
    nom = next(c["nom"] for c in json.loads((RACINE / "data/cols.json").read_text())["cols"] if c["id"] == col)
    parcours = [("Oreillette, gagné", oreillette, col, True), ("Oreillette, perdu", oreillette, col, False), ("Hors catégorie", hors_categorie, col, nom),
                ("Défi", defi, col, k + 1), ("Échauffement", echauffement), ("Liste des cols", liste),
                ("Cols grimpés", cols_grimpes, col), ("D'une fiche au jeu", invitation, col), ("Fiche du col du jour", fiche_du_jour, url({"nom": nom}))] + [(f"Fiche {c}", fiche, c) for c in FICHES] + [(f"Page {c}", saison, c) for c in PAGES]
    serveur = ThreadingHTTPServer(("127.0.0.1", 0), partial(Serveur, directory=RACINE))
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    rates = 0
    with sync_playwright() as p:
        navigateur = p.chromium.launch(**LANCEMENT)
        for n, (titre, etapes, *args) in enumerate(parcours):
            v = Visite(navigateur, f"http://127.0.0.1:{serveur.server_port}", "dark" if n % 2 else "light")
            try:
                etapes(v, *args)
                v.bilan()
                print(f"✓ {titre}")
            except Exception as e:  # un parcours bloqué n'empêche pas de jouer les suivants
                rates += 1
                print(f"✗ {titre} : {str(e).splitlines()[0]}")
            v.contexte.close()
        navigateur.close()
    sys.exit(bool(rates))


if __name__ == "__main__":
    main()
