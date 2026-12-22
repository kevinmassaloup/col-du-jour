"""Vignettes de partage des badges du jeu : apercus/badges/<id>.jpg, 1080 × 1350 (format portrait d'Instagram et de WhatsApp).

Les badges (nom, icône, titre et phrase) sont lus dans app.js, dans le tableau BDG écrit en JSON strict : une seule source pour le jeu et les images.
Dépendance : playwright (Chromium), comme outils/vignettes.py. À relancer après un changement de BDG :
python3 outils/badges.py
"""
import html
import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE / "instagram"))
from visuels import POLICES  # noqa: E402  (mêmes polices que les images Instagram)

sys.path.insert(0, str(RACINE))
from vignettes import LANCEMENT  # noqa: E402

RACINE = RACINE.parent
L, H = 1080, 1350
BDG = json.loads(re.search(r"const BDG = (\[.*?\n  \]);", (RACINE / "app.js").read_text(), re.S).group(1))

CSS = f"""@font-face{{font-family:Barlow;font-weight:600;src:url({POLICES}barlow-600.woff2)}}
@font-face{{font-family:"Barlow Condensed";font-weight:800;font-style:italic;src:url({POLICES}barlow-condensed-800-italic.woff2)}}
*{{box-sizing:border-box;margin:0}}
body{{position:relative;width:{L}px;height:{H}px;padding-top:150px;overflow:hidden;font-family:Barlow;color:#0f2b45;text-align:center;background:linear-gradient(#7cc4ec,#dff2fb)}}
.big{{font:italic 800 1em "Barlow Condensed";line-height:.95}}
.md{{width:340px;height:340px;margin:0 auto;border-radius:50%;display:grid;place-items:center;background:#ffd100;color:#1a1a12;border:14px solid #fff;box-shadow:0 16px 0 rgba(0,0,0,.15)}}
.md.hc{{background:#13202c;color:#ffd100}}
.md svg{{width:160px;height:160px}}.md b{{font-size:170px}}
h1.big{{font-size:104px;margin:70px 70px 0}}
p{{font-size:46px;font-weight:600;line-height:1.3;color:#1d4466;margin:34px 90px 0}}
.mt{{position:absolute;left:0;bottom:150px;width:100%;height:200px}}
.ft.big{{position:absolute;left:0;right:0;bottom:0;height:150px;background:#13202c;color:#fff;display:flex;align-items:center;justify-content:center;gap:24px;font-size:66px}}
.ft i{{width:46px;height:60px;border-radius:23px 23px 7px 7px;background:#fff;overflow:hidden;display:flex;flex-direction:column}}
.ft i::before{{content:"";height:22px;background:#ffd100}}"""
MONTAGNES = """<svg class="mt" viewBox="0 0 1080 200" preserveAspectRatio="none">
<path d="M0 120 L150 60 L260 100 L420 20 L560 95 L700 50 L860 110 L1080 70 V200 H0Z" fill="#b5d3e6"/>
<path d="M0 160 L180 100 L330 145 L500 90 L680 150 L860 105 L1080 150 V200 H0Z" fill="#7fa8c4"/>
<path d="M0 185 C220 150 380 150 540 175 S880 150 1080 172 V200 H0Z" fill="#3d6f93"/></svg>"""


def vignette(b):
    icone = (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{b["i"]}</svg>'
             if b["i"].startswith("<") else f'<b class="big">{b["i"]}</b>')
    return (f'<!doctype html><meta charset=utf-8><style>{CSS}</style>'
            f'<div class="md{" hc" if b["f"] == "h" else ""}">{icone}</div>'
            f'<h1 class="big">{html.escape(b["t"])}</h1><p>{html.escape(b["s"])}</p>'
            f'{MONTAGNES}<div class="ft big"><i></i>lecoldujour.fr</div>')


def rendre():
    from playwright.sync_api import sync_playwright
    dossier = RACINE / "apercus/badges"
    dossier.mkdir(exist_ok=True)
    with sync_playwright() as p:
        navigateur = p.chromium.launch(**LANCEMENT)
        onglet = navigateur.new_page(viewport={"width": L, "height": H})
        for b in BDG:
            chemin = dossier / f"{b['id']}.jpg"
            source = chemin.with_suffix(".html")  # fichier local : les polices de fonts/ ne se chargent pas depuis une page vide
            source.write_text(vignette(b))
            onglet.goto(source.as_uri())
            onglet.evaluate("document.fonts.ready")
            onglet.screenshot(path=str(chemin), type="jpeg", quality=82)
            source.unlink()
        navigateur.close()


if __name__ == "__main__":
    rendre()
