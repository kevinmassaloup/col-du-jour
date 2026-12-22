"""Vignettes d'aperçu des liens partagés (WhatsApp, Messages, Facebook…) : une par col et par parcours, plus une pour le jeu et les listes.

Format 1200 × 630 (og:image), en JPEG : la borne du col, le profil de son premier versant (celui affiché à l'ouverture de la fiche) et la marque.
Écrites dans apercus/<col>.jpg (adresse de la page du col) et apercus/jeu.jpg, hors de cols/ que outils/pages.py vide à chaque lancement ;
outils/pages.py les déclare dans les pages.
Dépendance : playwright (Chromium), comme les visuels Instagram. À relancer après un ajout de col ou un changement de versant :
python3 outils/vignettes.py            toutes les vignettes
python3 outils/vignettes.py tourmalet  seulement ces cols (adresse de leur page)
"""
import html
import json
import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE / "instagram"))
from visuels import POLICES, milliers, profil, virgule  # noqa: E402  (mêmes polices et même profil que les images Instagram)

sys.path.insert(0, str(RACINE))
from pages import url  # noqa: E402

RACINE = RACINE.parent
COLS = json.loads((RACINE / "data/cols.json").read_text())["cols"]
PARCOURS = json.loads((RACINE / "data/parcours.json").read_text())
L, H = 1200, 630
# Chromium déjà installé ailleurs (variable CHROMIUM), sinon celui de playwright
LANCEMENT = {"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}

CSS = f"""@font-face{{font-family:Barlow;font-weight:600;src:url({POLICES}barlow-600.woff2)}}
@font-face{{font-family:Barlow;font-weight:700;src:url({POLICES}barlow-700.woff2)}}
@font-face{{font-family:"Barlow Condensed";font-weight:700;src:url({POLICES}barlow-condensed-700.woff2)}}
@font-face{{font-family:"Barlow Condensed";font-weight:800;font-style:italic;src:url({POLICES}barlow-condensed-800-italic.woff2)}}
*{{box-sizing:border-box;margin:0}}
body{{position:relative;width:{L}px;height:{H}px;overflow:hidden;font-family:Barlow;color:#13202c;background:linear-gradient(#7cc4ec,#dff2fb)}}
.big{{font:italic 800 1em "Barlow Condensed";line-height:.95}}
.mt{{position:absolute;left:0;bottom:0;width:100%;height:230px}}
.marque{{position:absolute;left:48px;top:34px;display:flex;align-items:center;gap:14px;font-size:40px}}
.marque i{{width:32px;height:41px;border-radius:16px 16px 5px 5px;background:#fff;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 3px 0 rgba(0,0,0,.15)}}
.marque i::before{{content:"";height:15px;background:#ffd100}}
.borne{{position:absolute;left:60px;top:118px;width:370px;text-align:center;background:#fff;border-radius:185px 185px 26px 26px;overflow:hidden;box-shadow:0 9px 0 rgba(0,0,0,.18),0 26px 50px -20px rgba(0,0,0,.45)}}
.borne h1{{background:#ffd100;color:#1a1a12;padding:64px 26px 18px;font-size:var(--t)}}
.borne p{{padding:14px 16px 0;font-size:84px;line-height:1}}.borne small{{display:block;padding:6px 16px 22px;font:600 26px Barlow;color:#3f4d59}}
.carte{{position:absolute;left:480px;right:48px;top:118px;padding:28px 32px 26px;background:#fff;border-radius:28px;box-shadow:0 20px 50px -20px rgba(19,32,44,.45)}}
.carte h2{{font-size:44px}}.carte .s{{font:600 26px Barlow;color:#5a6874;margin:8px 0 20px}}"""
MONTAGNES = """<svg class="mt" viewBox="0 0 1200 170" preserveAspectRatio="none">
<path d="M0 110 L120 60 L210 95 L330 30 L430 85 L540 45 L650 100 L790 25 L900 80 L1010 50 L1200 95 V170 H0Z" fill="#b5d3e6"/>
<path d="M0 140 L160 85 L280 125 L420 70 L560 130 L700 80 L860 135 L1000 90 L1200 130 V170 H0Z" fill="#7fa8c4"/>
<path d="M0 160 C200 120 330 118 480 145 S820 120 1000 140 S1150 150 1200 145 V170 H0Z" fill="#3d6f93"/></svg>"""
MARQUE = '<div class="marque big"><i></i>Le Col du jour</div>'


def _page(corps):
    return f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{MONTAGNES}{MARQUE}{corps}"


def taille_nom(nom):
    """Corps du nom dans la borne : il doit tenir sur trois lignes au plus."""
    n = len(nom)
    return 64 if n <= 18 else 56 if n <= 26 else 48


def vignette_col(c):
    v = c["versants"][0]
    n = len(c["versants"])
    autres = f" · {n} versants sur la fiche" if n > 1 else ""
    return _page(f'''<div class="borne"><h1 class="big" style="--t:{taille_nom(c["nom"])}px">{html.escape(c["nom"])}</h1>
<p class="big">{milliers(c["altitude"])} m</p><small>{html.escape(c["departement"])}</small></div>
<div class="carte"><h2 class="big">Depuis {html.escape(v["depart"])}</h2>
<div class="s">{virgule(v["longueur"])} km à {virgule(v["pente"])} % · {milliers(v["denivele"])} m D+{autres}</div>
{profil(v, 608, 250)}</div>''')


def vignette_parcours(p):
    """Page d'un parcours (data/parcours.json) : le profil de sa montée phare."""
    c, v = next((c, v) for c in COLS for v in c["versants"] if v["id"] == p["cle"]["versants"][-1])
    nom = p["h1"].removesuffix(f" {p['annee']}")
    return _page(f'''<div class="borne"><h1 class="big" style="--t:{taille_nom(nom)}px">{html.escape(nom)}</h1>
<p class="big">{p["annee"]}</p><small>Profil par profil</small></div>
<div class="carte"><h2 class="big">{html.escape(c["nom"])}</h2>
<div class="s">{virgule(v["longueur"])} km à {virgule(v["pente"])} % · {milliers(v["denivele"])} m D+</div>
{profil(v, 608, 250)}</div>''')


def vignette_jeu():
    """Jeu et listes : sans profil, pour ne jamais dévoiler le col du jour."""
    return _page('''<div class="borne"><h1 class="big" style="--t:64px">Quel est ce col ?</h1><p class="big">? m</p><small>Un col de France chaque jour</small></div>
<div class="carte" style="top:150px"><h2 class="big" style="font-size:60px">Trouve le col d'après son profil, avec ou sans oreillette</h2>
<div class="s" style="margin:18px 0 0;font-size:30px">Et toutes les fiches des cols : profils, pentes, météo et trace GPX</div></div>''')


def rendre(pages):
    """pages : {chemin du JPEG : html}"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        navigateur = p.chromium.launch(**LANCEMENT)
        onglet = navigateur.new_page(viewport={"width": L, "height": H})
        for chemin, contenu in pages.items():
            source = chemin.with_suffix(".html")  # fichier local : les polices de fonts/ ne se chargent pas depuis une page vide
            source.write_text(contenu)
            onglet.goto(source.as_uri())
            onglet.evaluate("document.fonts.ready")
            onglet.screenshot(path=str(chemin), type="jpeg", quality=82)
            source.unlink()
        navigateur.close()


if __name__ == "__main__":
    choix = set(sys.argv[1:])
    pages = {RACINE / "apercus" / f"{url(c)}.jpg": vignette_col(c) for c in COLS if not choix or url(c) in choix}
    pages |= {RACINE / "apercus" / f"{cle}.jpg": vignette_parcours(p) for cle, p in PARCOURS.items() if not choix or cle in choix}
    if not choix:
        pages[RACINE / "apercus/jeu.jpg"] = vignette_jeu()
    (RACINE / "apercus").mkdir(exist_ok=True)
    rendre(pages)
    print(f"{len(pages)} vignettes écrites")
