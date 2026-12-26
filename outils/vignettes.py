"""Images du site : vignettes d'aperçu des liens partagés (WhatsApp, Messages, Facebook…) et image du profil affichée sur chaque fiche.

Vignettes : une par col, par parcours et par liste, plus une pour le jeu. Format 1200 × 630 (og:image), en JPEG : la borne du col, le profil de son premier versant (celui affiché à l'ouverture de la fiche) et la marque.
Écrites dans apercus/<col>.jpg (adresse de la page du col), apercus/cols-<liste>.jpg et apercus/jeu.jpg, hors de cols/ que outils/pages.py vide à chaque lancement ;
outils/pages.py les déclare dans les pages.
Image du profil : 1200 × 1000, même versant, dans profils/profil-<nom du col>.jpg.
Dépendance : playwright (Chromium), comme les visuels Instagram. À relancer après un ajout de col ou un changement de versant :
python3 outils/vignettes.py            toutes les images
python3 outils/vignettes.py tourmalet  seulement ces cols (adresse de leur page)
"""
import html
import json
import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE / "instagram"))
from visuels import LEGENDE, POLICES, milliers, profil, virgule  # noqa: E402  (mêmes polices et même profil que les images Instagram)

sys.path.insert(0, str(RACINE))
from pages import DE, DEP, departements, deps, image_liste, image_profil, slug, url  # noqa: E402

RACINE = RACINE.parent
COLS = json.loads((RACINE / "data/cols.json").read_text())["cols"]
PARCOURS = json.loads((RACINE / "data/parcours.json").read_text())
L, H = 1200, 630
H_PROFIL = 1000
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
.carte h2{{font-size:44px}}.carte .s{{font:600 26px Barlow;color:#5a6874;margin:8px 0 20px}}
.ligne{{display:flex;align-items:end;justify-content:space-between;padding:12px 0}}.ligne+.ligne{{border-top:2px solid #e2e8ee}}
.ligne h2{{font-size:36px;max-width:300px}}.ligne .s{{margin:4px 0 0}}"""
CSS_PROFIL = f"""body{{height:{H_PROFIL}px;padding:44px 52px;background:linear-gradient(#a9d9f3,#fff 62%);font:600 38px/1.3 Barlow}}
h1.big{{font-size:92px;margin-bottom:12px}}p{{color:#3f4d59}}
.dessin{{position:absolute;left:52px;top:300px}}.km{{position:relative;margin-top:10px;font-size:34px;color:#53616d}}
.km span{{position:absolute;transform:translateX(-50%)}}.km span:first-child{{transform:none}}
.bas{{position:absolute;left:52px;right:52px;bottom:40px;display:flex;align-items:center;gap:26px;font-size:32px}}.bas b.big{{margin-left:auto;font-size:42px}}"""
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
    """Jeu : sans profil, pour ne jamais dévoiler le col du jour."""
    return _page('''<div class="borne"><h1 class="big" style="--t:64px">Quel est ce col ?</h1><p class="big">? m</p><small>Un col de France chaque jour</small></div>
<div class="carte" style="top:150px"><h2 class="big" style="font-size:60px">Trouve le col d'après son profil, avec ou sans oreillette</h2>
<div class="s" style="margin:18px 0 0;font-size:30px">Et toutes les fiches des cols : profils, pentes, météo et trace GPX</div></div>''')


def listes():
    """Pages de listes, mêmes adresses et mêmes titres que dans outils/pages.py : {adresse : (titre, cols)}"""
    pages = {"/cols/": ("Les cols de France", COLS)}
    for m in {c["massif"]: None for c in COLS}:
        pages[f"/cols/{slug(m)}/"] = (f"Les cols {DE[m]}", [c for c in COLS if c["massif"] == m])
    for m, d in departements(COLS):
        pages[f"/cols/{slug(m)}/{slug(d)}/"] = (f"Les cols {DEP[d]}{d}", [c for c in COLS if c["massif"] == m and d in deps(c)])
    return pages


def vignette_liste(titre, cols):
    """Page de liste : les trois cols les plus hauts."""
    hauts = sorted(cols, key=lambda c: -c["altitude"])[:3]
    lignes = "".join(f'''<div class="ligne"><div><h2 class="big">{html.escape(c["nom"])}</h2><div class="s">{milliers(c["altitude"])} m</div></div>
{profil(c["versants"][0], 280, 96, etiquettes=False)}</div>''' for c in hauts)
    return _page(f'''<div class="borne"><h1 class="big" style="--t:{taille_nom(titre)}px;padding-bottom:30px;text-wrap:balance">{html.escape(titre)}</h1><small style="padding-top:22px">Profils, pentes et GPX</small></div>
<div class="carte" style="padding-block:14px">{lignes}</div>''')


def image_du_profil(c):
    """Profil complet du premier versant, lisible seul une fois enregistré ou envoyé."""
    v = c["versants"][0]
    n = len(v["pentesKm"])
    larg = L - 104
    pas = 5 if n > 10 else 2 if n > 4 else 1
    km = "".join(f'<span style="left:{k / n:.2%}">{k or "km 0"}</span>' for k in range(0, n, pas))
    return f'''<!doctype html><meta charset=utf-8><style>{CSS}{CSS_PROFIL}</style><h1 class="big">{html.escape(c["nom"])}</h1>
<p>Depuis {html.escape(v["depart"])}</p><p>{virgule(v["longueur"])} km à {virgule(v["pente"])} % · {milliers(v["denivele"])} m D+ · de {milliers(v["altitudeDepart"])} à {milliers(c["altitude"])} m</p>
<div class="dessin">{profil(v, larg, 520)}<div class="km">{km}</div></div>
<div class="bas">{LEGENDE}<b class="big">lecoldujour.fr</b></div>'''


def rendre(pages, haut=H):
    """pages : {chemin du JPEG : html}"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        navigateur = p.chromium.launch(**LANCEMENT)
        onglet = navigateur.new_page(viewport={"width": L, "height": haut})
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
    cols = [c for c in COLS if not choix or url(c) in choix]
    pages = {RACINE / "apercus" / f"{url(c)}.jpg": vignette_col(c) for c in cols}
    profils = {RACINE / image_profil(c)[1:]: image_du_profil(c) for c in cols}
    pages |= {RACINE / "apercus" / f"{cle}.jpg": vignette_parcours(p) for cle, p in PARCOURS.items() if not choix or cle in choix}
    if not choix:
        pages[RACINE / "apercus/jeu.jpg"] = vignette_jeu()
        pages |= {RACINE / image_liste(adresse)[1:]: vignette_liste(*x) for adresse, x in listes().items()}
    for dossier in ("apercus", "profils"):
        (RACINE / dossier).mkdir(exist_ok=True)
    rendre(pages)
    rendre(profils, H_PROFIL)
    print(f"{len(pages)} vignettes et {len(profils)} profils écrits")
