"""Génère les pages de l'onglet « Les cols » (HTML statique, pour le référencement).

Entrées : data/cols.json et data/versants/<id>.json. Sorties : cols/index.html (liste), cols/<massif>/index.html,
cols/<massif>/<département>/index.html (dès 3 cols), cols/<col>/index.html, cols/<parcours>/index.html
(data/parcours.json) et sitemap.xml ; met aussi à jour
data/calendrier.json (outils/calendrier.py).
À relancer après chaque changement de données : python3 outils/pages.py (depuis la racine du dépôt).
"""
import json
import math
import re
import shutil
import sys
import unicodedata
from datetime import date
from html import escape
from pathlib import Path

import calendrier

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://lecoldujour.fr"
DE = {"Pyrénées": "des Pyrénées", "Alpes du Nord": "des Alpes du Nord", "Alpes du Sud": "des Alpes du Sud",
      "Massif central": "du Massif central", "Vosges": "des Vosges", "Jura": "du Jura", "Provence": "de Provence", "Corse": "de Corse",
      "Massif armoricain": "du Massif armoricain"}
MASSIFS = list(DE)
# Préposition des départements qui ont leur page (« les cols de la Savoie »)
DEP = {"Savoie": "de la ", "Haute-Savoie": "de la ", "Hautes-Alpes": "des ", "Hautes-Pyrénées": "des ", "Haute-Garonne": "de la ", "Ariège": "de l'", "Isère": "de l'",
       "Alpes-de-Haute-Provence": "des ", "Pyrénées-Atlantiques": "des ", "Ain": "de l'", "Puy-de-Dôme": "du ", "Cantal": "du ", "Aude": "de l'",
       "Gard": "du ", "Lozère": "de la ", "Allier": "de l'", "Vosges": "des ", "Haut-Rhin": "du ", "Corrèze": "de la ", "Pyrénées-Orientales": "des ", "Haute-Corse": "de la ", "Corse-du-Sud": "de la ",
       "Alpes-Maritimes": "des ", "Vaucluse": "du "}
LVL = ["Accessible", "Costaud", "Très dur"]
EXTERNE = re.compile(r'<a (href="https?://(?!lecoldujour\.fr)[^"]*")(?![^>]*target=)')  # liens sortants : nouvel onglet
VUES = 5  # montées comparées en tête d'une page découpée par étapes
MIN_DEP = 3  # une page département à partir de 3 cols dans le massif
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def slug(s):
    s = unicodedata.normalize("NFD", s.replace("Œ", "Oe").replace("œ", "oe")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def url(c):
    """Adresse d'une page col, tirée du nom (« Col du Tourmalet » → tourmalet). Même règle dans app.js (colUrl)."""
    return slug(re.sub(r"^(col (de la |de l'|du |des |de |d')?|la )", "", norm(c["nom"]).replace("’", "'")))


def taille(nom):
    """Corps du nom sur la grande borne : plus petit pour un mot très long ou un nom long, pour tenir sous l'arrondi."""
    return " xl" if max(map(len, nom.split())) >= 13 else " l" if len(nom) >= 20 else ""


def norm(s):
    return unicodedata.normalize("NFD", s.replace("Œ", "Oe").replace("œ", "oe")).encode("ascii", "ignore").decode().lower()


def fr(v, n=1):
    return f"{v:.{n}f}".replace(".", ",")


def sp(n):
    return f"{round(n):,}".replace(",", "\u00a0")


def e(s):
    return escape(str(s), quote=True)


def color(g):
    return "#4aa3e0" if g < 4 else "#f2c200" if g < 6 else "#f07a1a" if g < 8 else "#d8261c" if g < 10 else "var(--g10)"


def fiets(c, v):
    """Indice FIETS (revue néerlandaise Fiets) : D+² / (longueur × 10) + (altitude du sommet − 1 000) / 1 000, en mètres."""
    return v["denivele"] ** 2 / (v["longueur"] * 1e4) + max(0, (c["altitude"] - 1000) / 1000)


def lvl(c, v):
    f = fiets(c, v)
    return 0 if f < 5 else 1 if f < 9 else 2  # seuils choisis par Le Col du jour


def dist(a, b):
    r = math.pi / 180
    h = math.sin((b["lat"] - a["lat"]) * r / 2) ** 2 + math.cos(a["lat"] * r) * math.cos(b["lat"] * r) * math.sin((b["lon"] - a["lon"]) * r / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def deps(c):
    return c["departement"].split(" et ")


def departements(cols):
    """Départements qui ont leur page : {(massif, département) : nombre de cols}."""
    d = {}
    for m in MASSIFS:
        for x in sorted({x for c in cols if c["massif"] == m for x in deps(c)}):
            n = sum(c["massif"] == m and x in deps(c) for c in cols)
            if n >= MIN_DEP:
                d[(m, x)] = n
    return d


def image_liste(path):
    """Vignette de partage d'une page de liste : /cols/corse/ donne /apercus/cols-corse.jpg."""
    return f"/apercus/{path.strip('/').replace('/', '-')}.jpg"


def image_profil(c):
    """Image du profil affichée sur la fiche ; son nom reprend celui du col, pour la recherche d'images."""
    return f"/profils/profil-{slug(c['nom'])}.jpg"


def nth(n):
    return "1er" if n == 1 else f"{n}e"


def jour(d):
    y, m, j = map(int, d.split("-"))
    return f"{JOURS[date(y, m, j).weekday()]} {j if j > 1 else '1er'} {MOIS[m - 1]} {y}"


CSS = """@font-face{font-family:Barlow;font-weight:400;font-display:swap;src:url(/fonts/barlow-400.woff2) format("woff2")}
@font-face{font-family:Barlow;font-weight:600;font-display:swap;src:url(/fonts/barlow-600.woff2) format("woff2")}
@font-face{font-family:Barlow;font-weight:700;font-display:swap;src:url(/fonts/barlow-700.woff2) format("woff2")}
@font-face{font-family:"Barlow Condensed";font-weight:700;font-display:swap;src:url(/fonts/barlow-condensed-700.woff2) format("woff2")}
@font-face{font-family:"Barlow Condensed";font-weight:800;font-style:italic;font-display:swap;src:url(/fonts/barlow-condensed-800-italic.woff2) format("woff2")}
/* Polices du téléphone mises aux dimensions de Barlow : la page ne bouge pas quand Barlow arrive */
@font-face{font-family:"Barlow repli";font-weight:400;size-adjust:95%;ascent-override:105.3%;descent-override:21.1%;line-gap-override:0%;src:local("Arial"),local("Liberation Sans"),local("Roboto")}
@font-face{font-family:"Barlow repli";font-weight:600 700;size-adjust:91%;ascent-override:109.9%;descent-override:22.0%;line-gap-override:0%;src:local("Arial Bold"),local("Liberation Sans Bold"),local("Roboto Bold")}
@font-face{font-family:"Condensed repli";font-weight:700 800;size-adjust:73%;ascent-override:137.0%;descent-override:27.4%;line-gap-override:0%;src:local("Arial Bold"),local("Liberation Sans Bold"),local("Roboto Bold")}
:root{color-scheme:light dark;--bg:light-dark(#fff,#0e1822);--ink:light-dark(#13202c,#eef3f7);--soft:light-dark(#53616d,#9fb0bf);--wc:light-dark(#7a4fb5,#b794f0);--line:light-dark(#e2e8ee,#24384a);--panel:light-dark(#f4f7fa,#142332);--card:light-dark(#fff,#172838);--sky1:light-dark(#7cc4ec,#0a1420);--sky2:light-dark(#dff2fb,#1c3348);--m1:light-dark(#b5d3e6,#2f4c68);--m2:light-dark(#7fa8c4,#243d56);--m3:light-dark(#3d6f93,#182d42);--sign:#ffd100;--signink:#1a1a12;--g10:light-dark(#222,#6b0f0a);--r0:light-dark(#8693a0,#8193a5);--r1:light-dark(#a6b1bc,#5f7387);--r2:light-dark(#c3ccd4,#45596d);--r3:light-dark(#dce2e8,#2d3f51);--deep:light-dark(#0f2b45,#eef3f7);--shadow:0 1px 0 light-dark(#dfe6ec,#0a121a),0 8px 24px -12px light-dark(rgba(19,32,44,.25),rgba(0,0,0,.6))}
:root[data-cdj=light]{color-scheme:light}:root[data-cdj=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}[hidden]{display:none!important}
html,body{margin:0}body{background:var(--bg);color:var(--ink);font:16px/1.5 Barlow,"Barlow repli",system-ui,sans-serif;overflow-x:clip}
a{color:inherit}h1,h2,h3{margin:0;line-height:1.05}
a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,svg:focus-visible,summary:focus-visible{outline:3px solid var(--sign);outline-offset:2px}
.big{font-family:"Barlow Condensed","Condensed repli",sans-serif;font-style:italic;font-weight:800}
.w{max-width:1120px;margin-inline:auto;padding-inline:16px}
/* Appli iPhone : iOS floute le haut de l'écran, sauf sous un élément collé en haut, opaque et de plus de 10 px */
.haut{display:none}@supports(-webkit-touch-callout:none){@media(display-mode:standalone){.haut{display:block;position:sticky;top:0;z-index:10;height:12px;background:light-dark(#13202c,#1f384f)}}}
.nav{background:light-dark(#13202c,#1f384f);color:#fff}.nav .w{display:flex;align-items:center;gap:12px;padding-block:8px}
.logo{display:flex;align-items:center;gap:10px;text-decoration:none;font-size:23px;line-height:1}
.logo i{width:26px;height:33px;border-radius:13px 13px 4px 4px;background:#fff;overflow:hidden;display:flex;flex-direction:column}.logo i::before{content:"";height:12px;background:var(--sign)}
.nav nav{margin-left:auto;display:flex;gap:4px}.nav nav a{padding:8px 10px;border-radius:10px;text-decoration:none;font-size:19px;font-weight:600;white-space:nowrap}
.nav nav a[aria-current=page]{font-weight:700;text-decoration:underline 3px var(--sign);text-underline-offset:7px;text-decoration-skip-ink:none}
/* Bas en --bg, et montagnes arrêtées un peu avant (V166) : sinon un trait apparaît quand la hauteur tombe sur une fraction de pixel */
.hero{position:relative;background:linear-gradient(var(--sky1),var(--sky2) calc(100% - 2px),var(--bg) 0);overflow:hidden}
.hero>svg{position:absolute;inset:auto 0 0;width:100%;height:150px;display:block}
.hero .w{position:relative;padding-top:14px;padding-bottom:56px}
.crumb{margin:0 0 18px;font-size:14px;font-weight:600;color:light-dark(#1d4466,#b9cbda)}.crumb a{text-underline-offset:2px}
.lede{margin:0;font-size:19px;font-weight:600;line-height:1.35;color:light-dark(#1d4466,#b9cbda)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:0;padding:0;list-style:none}
.tag{padding:4px 11px;border-radius:99px;background:light-dark(rgba(255,255,255,.75),rgba(255,255,255,.1));font-size:14px;font-weight:600}
main.w{padding-top:4px;padding-bottom:40px;display:grid;gap:28px}
.lab{font:600 13px/1 Barlow,"Barlow repli",sans-serif;text-transform:uppercase;letter-spacing:.08em;color:var(--soft);margin:0 0 10px}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow)}
h2.big{font-size:28px}
.src{font-size:13px;color:var(--soft);margin:0}
.row{display:flex;gap:6px;overflow-x:auto;padding-bottom:2px;scrollbar-width:none}
.row>a,.row>button{flex:none;min-height:40px;padding:0 14px;border-radius:99px;font:600 15px Barlow,"Barlow repli",sans-serif;white-space:nowrap;border:1.5px solid var(--line);background:var(--card);color:var(--ink);text-decoration:none;display:inline-flex;align-items:center;gap:6px;cursor:pointer}
.row>a span{opacity:.65}.row>[aria-current=page],.row>[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.yel{background:var(--sign);color:var(--signink);border-radius:18px;padding:18px;display:flex;flex-wrap:wrap;gap:12px 20px;align-items:center;justify-content:space-between}
.yel h2{font-size:28px}.yel p{margin:4px 0 0;font-weight:600}
.yel a{background:var(--ink);color:var(--bg);text-decoration:none;font-weight:700;padding:13px 18px;border-radius:12px}
.mb{width:52px;height:66px;flex:none;border-radius:26px 26px 7px 7px;background:#fff;border:1px solid var(--line);overflow:hidden;display:flex;flex-direction:column}
.mb::before{content:"";height:22px;background:var(--sign)}.mb b{flex:1;display:grid;place-items:center;color:#13202c;font:700 15px/1 "Barlow Condensed","Condensed repli",sans-serif}
footer{border-top:1px solid var(--line);color:var(--soft);font-size:13px}footer .w{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;padding-block:22px 30px}
footer .big{font-size:16px;color:var(--ink)}footer .big a{text-underline-offset:3px}
.toast{position:fixed;left:50%;bottom:max(14px,env(safe-area-inset-bottom));transform:translateX(-50%);z-index:20;width:min(440px,100% - 24px);display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 14px;border-radius:14px;background:#13202c;color:#fff;border:1px solid #3b5063;box-shadow:0 10px 30px -8px rgba(0,0,0,.6);line-height:1.3}
.toast p{margin:0}.toast p b{display:block;color:var(--sign);font-size:22px;line-height:1.1}.toast a,.toast button{flex:none;min-height:44px;display:flex;align-items:center;padding:0;border:0;background:none;color:#fff;font:600 16px Barlow,"Barlow repli",sans-serif;text-decoration:underline;text-underline-offset:3px;cursor:pointer}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}"""

# Invitation au jeu, sous les infos pratiques de chaque versant ; col.js y dessine le profil du jour
JEU = """<a class="jeu" href="/"><b class="big">Et le col du jour, tu le reconnais ?</b><span>Un profil par jour, trois essais.</span><span class="go">Jouer</span></a>"""

COCHE = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.5l3.5 3.5L13 4.5"/></svg>'
SHARE = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 1.5v8M5 4.5l3-3 3 3M5.5 7H4a1 1 0 0 0-1 1v5.5a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1V8a1 1 0 0 0-1-1h-1.5"/></svg>'

CSS_COL = """.hero-in{display:flex;flex-direction:column;align-items:center;gap:22px;text-align:center}.hero-in .chips{justify-content:center}
.borne{width:min(236px,66vw);text-align:center;flex:none;background:#fff;color:#13202c;border-radius:120px 120px 18px 18px;overflow:hidden;box-shadow:0 6px 0 rgba(0,0,0,.18),0 20px 40px -16px rgba(0,0,0,.4)}
.borne h1{background:var(--sign);color:var(--signink);padding:40px 22px 12px;font-size:36px;line-height:.95}.borne h1.l{font-size:31px}.borne h1.xl{font-size:26px}
.borne p{margin:0;padding:10px 16px 0;font-size:46px;line-height:1}.borne small{display:block;padding:4px 16px 16px;font-weight:600;color:#3f4d59}
.intro{display:grid;gap:12px;max-width:560px;padding-bottom:10px}
.share{display:none;align-items:center;gap:8px;min-height:44px;padding:0 18px;border:0;border-radius:99px;cursor:pointer;background:var(--ink);color:var(--bg);font:700 16px Barlow,"Barlow repli",sans-serif}.share svg{width:17px;height:17px}.js .share{display:inline-flex}
.act{display:flex;flex-wrap:wrap;gap:8px;justify-content:center}.gr{display:none;align-items:center;justify-content:center;gap:8px;min-height:44px;padding:0 18px;border-radius:99px;border:2px solid var(--ink);background:var(--card);color:var(--ink);font:700 16px Barlow,"Barlow repli",sans-serif;cursor:pointer}.js .gr{display:inline-flex}
.gr i{width:20px;height:20px;border-radius:6px;border:2px solid;display:grid;place-items:center}.gr svg{width:14px;height:14px;opacity:0}.gr[aria-pressed=true]{background:var(--sign);color:var(--signink);border-color:var(--sign)}.gr[aria-pressed=true] svg{opacity:1}
.tabs{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}
.tabs a{display:block;text-decoration:none;padding:12px 14px;border-radius:14px;border:1.5px solid var(--line);background:var(--card)}
.tabs a[aria-current=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.tabs b{display:block;font-size:21px;line-height:1.05}.tabs span{display:block;font-size:14px;font-weight:600;opacity:.8;margin-top:3px}
.lay{display:grid;gap:20px}.side{display:grid;gap:18px;align-content:start}
.v{overflow:hidden;scroll-margin-top:12px}.js .v:not(.on){display:none}
.vh{padding:16px 16px 6px;display:grid;gap:12px}.vh h2{font-size:30px;line-height:1}.vh p{margin:0}
.figs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;text-align:center}
.figs div{background:var(--panel);border-radius:12px;padding:8px 4px}.figs b{display:block;font-size:23px;line-height:1.05;white-space:nowrap}.figs span{font-size:13px;color:var(--soft)}
.vb{padding:6px 16px 16px;display:grid;gap:8px}
.map{display:block;width:100%;height:auto;max-height:520px;background:var(--panel);border-radius:12px}
.read{margin:0;min-height:26px;text-align:center;font:700 18px "Barlow Condensed","Condensed repli",sans-serif}.read span{color:var(--soft);font:600 13px Barlow,"Barlow repli",sans-serif}
.fprof{display:block;width:100%;height:170px;touch-action:pan-y;cursor:crosshair}
.leg{margin:0;display:flex;flex-wrap:wrap;gap:4px 12px;font-size:13px;color:var(--soft)}.leg i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px}@media(max-width:480px){.leg{column-gap:5px;font-size:12px}.leg i{margin-right:4px}}
.nojs{margin:0;font-size:14px;color:var(--soft)}.js .nojs{display:none}
details{border-top:1px solid var(--line)}summary{cursor:pointer;list-style:none;padding:14px 16px;display:flex;justify-content:space-between;align-items:center;font-weight:700;min-height:48px}
summary::-webkit-details-marker{display:none}summary svg{transition:transform .2s}details[open] summary svg{transform:rotate(180deg)}
.kms{list-style:none;margin:0;padding:0 16px 14px;display:grid;gap:4px}
.kms li{display:grid;grid-template-columns:54px minmax(0,1fr) 62px;gap:8px;align-items:center;font-size:14px}
.kms li>span:first-child{color:var(--soft)}.kms i{display:block;height:14px;border-radius:4px;background:var(--panel);overflow:hidden}.kms i i{border-radius:0}
.kms li>span:last-child{text-align:right}.kms small{color:var(--soft);font-size:12px}
.dl{border-top:1px solid var(--line);padding:16px;display:grid;gap:8px}
.gpx{font:700 17px Barlow,"Barlow repli",sans-serif;min-height:52px;border:0;border-radius:12px;cursor:pointer;background:var(--ink);color:var(--bg)}
.js .gpx{display:block}.gpx{display:none}
.tw{overflow-x:auto}.t{border-collapse:collapse;width:100%;font-size:15px}.t th,.t td{white-space:nowrap;padding:9px 6px;border-bottom:1px solid var(--line);text-align:right}
.t th:first-child,.t td:first-child{text-align:left}.t thead th{font-size:13px;color:var(--soft);font-weight:600}.t tbody tr:last-child>*{border-bottom:0}
.box{padding:16px}.box h2{font-size:24px;margin-bottom:8px}.box p{margin:0}
.tour{border-top:5px solid var(--sign)}.tour h3{font:700 22px/1.1 "Barlow Condensed","Condensed repli",sans-serif;margin:14px 0 4px}.tour h2+h3{margin-top:4px}
.tour dl{margin:0}.tour dl div{display:flex;justify-content:space-between;gap:10px;padding:8px 0;border-top:1px solid var(--line)}
.tour dt{color:var(--soft)}.tour dd{margin:0;font-weight:700;text-align:right}.tour dd span{font-weight:400}
.tour .anec{padding-top:8px;border-top:1px solid var(--line)}
.prog{background:var(--sign);color:var(--signink);border-radius:12px;padding:10px 12px;margin:6px 0!important}.prog b,.prog small{display:block}.prog small{font-size:13px}.box .parc{margin-top:10px;font-size:15px;font-weight:600}
.box .src{margin-top:8px}
.garder img{display:block;width:100%;height:auto;margin-top:12px;border-radius:12px}
.main{display:grid;gap:18px}
.jeu{display:grid;gap:4px;margin:4px 16px 18px;padding:14px 16px 16px;border:2px solid var(--sign);border-radius:16px;text-decoration:none}.jeu .big{font-size:26px;line-height:1.05}
.jeu svg{display:block;width:100%;height:130px;margin-top:6px}.jeu .go{margin-top:10px;padding:12px;border-radius:12px;background:var(--sign);color:var(--signink);text-align:center;font-weight:700}
.prat{border-top:1px solid var(--line);padding:16px;display:grid;gap:8px}.prat h3{font-size:24px}
.prat dl{margin:0;font-size:15px}.prat dl div{display:grid;grid-template-columns:84px minmax(0,1fr);gap:8px;padding:8px 0;border-top:1px solid var(--line)}.prat dl div:first-child{border-top:0}
.prat dt{color:var(--soft)}.prat dd{margin:0}
.fh{margin:8px 0 0;display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}.fh span{font-size:13px;color:var(--soft)}
.frise{position:relative;height:62px;margin:0 12px}.fb{position:absolute;inset:22px 0 auto;height:6px;border-radius:3px;overflow:hidden;display:flex}
.frise ol{list-style:none;margin:0;padding:0}.frise li{position:absolute;top:0;transform:translateX(-50%);text-align:center}
.frise svg{display:block;margin:0 auto;overflow:visible}.frise li>span{display:block;font-size:12px;white-space:nowrap;margin-top:10px}
.sr{position:absolute!important;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.leg2{margin:0;display:flex;gap:14px;font-size:12px;color:var(--soft)}.leg2 span{display:flex;align-items:center;gap:4px}
.last{margin:0;padding:10px 12px;border-radius:12px;background:var(--panel);font-size:14px}
.rav{list-style:none;margin:0;padding:0}.rav li{display:grid;grid-template-columns:52px minmax(0,1fr);gap:8px;padding:8px 0;border-top:1px solid var(--line);font-size:15px}.rav li:first-child{border-top:0}.rav small{display:block;margin-top:2px;font-size:13px;color:var(--soft)}
.hs{margin:0;padding:10px 12px;border-radius:12px;background:var(--sign);color:var(--signink);font-size:14px}
.txt{display:grid;gap:10px;max-width:760px}.txt h2{font-size:28px}.txt p{margin:0}
.sources summary{padding:14px 0}.sources summary small{display:block;margin-top:2px;font-size:13px;font-weight:400;color:var(--soft)}.sources ul{list-style:none;margin:0;padding:0 0 14px;display:grid;gap:8px}
.met{display:grid;gap:12px}.met h2{margin:0}.met .sub{margin:-12px 0 0;font-size:14px;color:var(--soft)}.met .src{margin:0}
.mbody{display:grid;gap:12px;min-height:520px}.mbody.err{min-height:0}
.now{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.now div{background:var(--panel);border-radius:14px;padding:12px;display:grid;gap:4px}.now small{font-size:13px;color:var(--soft)}
.now span{display:flex;align-items:center;gap:8px}.now b{font-size:38px;line-height:1}.now em{font-style:normal;font-size:14px;font-weight:600}
.feel{margin:0;font-size:15px}.feel span{color:var(--soft);font-size:13px}
.fc{list-style:none;margin:0;padding:0;display:grid}
.fc li{display:grid;grid-template-columns:52px 26px minmax(0,1fr) auto;gap:10px;align-items:center;padding:9px 4px;border-top:1px solid var(--line);font-size:14px;line-height:1.3}
.fc li:first-child{background:var(--panel);border-radius:10px;border-top:0}.fc li>span{display:grid}.fc li>span:last-child{text-align:right;font-size:13px}
.fc i{font-style:normal;color:var(--soft)}
.near{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px;list-style:none;margin:0;padding:0}
.near a{display:flex;gap:12px;align-items:center;padding:12px 34px 12px 12px;text-decoration:none;height:100%;position:relative}.near a::after{content:"›";position:absolute;right:12px;top:50%;transform:translateY(-50%);font:700 34px/1 Barlow,"Barlow repli",sans-serif;color:var(--soft)}
.near li{transition:transform .15s,border-color .15s}.near li:hover,.near li:focus-within{border-color:var(--sign);transform:translateY(-2px)}.near li:hover .big,.near li:focus-within .big{text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:3px}.near li:hover a::after,.near li:focus-within a::after{color:var(--ink)}.near a{-webkit-tap-highlight-color:transparent}.near li:active{border-color:var(--sign);box-shadow:0 0 0 2px var(--sign);transform:scale(.98)}.near .big{display:block;font-size:20px;line-height:1.05}.near .big+span{font-size:14px;color:var(--soft)}
.all{display:flex;align-items:center;justify-content:center;min-height:48px;margin-top:14px;padding:0 24px;border:2px solid var(--ink);border-radius:12px;font-weight:700;text-decoration:none}.all:hover{background:var(--ink);color:var(--bg)}
@media(min-width:600px){.all{width:fit-content}}
/* Mobile : tout tient sans défilement, sans la difficulté (déjà dans le choix du versant) et avec les noms longs sur deux lignes */
@media(max-width:599px){.t th:last-child,.t td:last-child{display:none}.t tbody th{white-space:normal}}
@media(min-width:960px){.lay{grid-template-columns:minmax(0,1fr) 330px;align-items:start}.hero-in{flex-direction:row;text-align:left;align-items:flex-end}.hero-in .chips{justify-content:flex-start}.act{justify-content:flex-start}}"""

CSS_LIST = """.hero h1{font-size:clamp(40px,9vw,58px)}@media(max-width:480px){.lede{font-size:17px}}.intro{display:grid;gap:14px;max-width:640px;margin-top:6px}
.search{display:flex;align-items:center;gap:10px;background:var(--card);border:1.5px solid var(--line);border-radius:14px;padding:0 14px;box-shadow:var(--shadow)}
.search input{flex:1;border:0;outline:0;background:transparent;color:var(--ink);font:400 17px Barlow,"Barlow repli",sans-serif;min-height:50px}
.search svg{flex:none;color:var(--soft)}
html:not(.cg) .cg-only,.cg.js .inv0,.app-only{display:none}@media(display-mode:standalone){.li.app-only{display:flex}}
.ok{flex:none;font-size:12px;font-weight:700;padding:1px 8px;border-radius:99px;background:var(--fait);color:#fff}.pins a.fait .pin{fill:var(--fait)}.cl .fait circle{stroke:var(--fait);stroke-width:4}
.liste{display:flex;flex-direction:column;gap:10px}.liste>.res{margin-top:4px}.fil{display:grid;gap:10px}
#plus{display:grid;gap:12px;margin-block:8px}#plus[hidden]{display:none}#plus .inv0>.li{padding-block:8px}
.saison{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px 8px;align-items:center}.saison b{grid-column:1/-1;font-size:22px;line-height:1.1}#plus .tc h2,#plus .tc summary b,#plus .li b{font-size:22px}.saison a{min-height:44px;padding:0 4px;display:grid;place-items:center;white-space:nowrap;border:1.5px solid var(--line);border-radius:12px;background:var(--card);color:var(--ink);font-size:clamp(13px,3.85vw,15px);font-weight:600;text-decoration:none}@media(max-width:350px){.saison a{white-space:normal;line-height:1.1;text-align:center}}.saison a:hover{background:var(--sign);color:var(--signink)}@media(min-width:700px){.saison{grid-template-columns:1fr repeat(3,auto)}.saison b{grid-column:auto}.saison a{padding:0 18px}}
.bar{justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}#nb{margin:0;font-weight:700}
.bar label{font-size:14px;color:var(--soft);display:flex;gap:8px;align-items:center}
.liste select{appearance:none;font:600 15px Barlow,"Barlow repli",sans-serif;min-height:40px;padding:0 28px 0 12px;border-radius:10px;border:1.5px solid var(--line);color:var(--ink);cursor:pointer;background:linear-gradient(45deg,transparent 50%,currentColor 50%) right 16px top 52%/6px 6px no-repeat,linear-gradient(-45deg,transparent 50%,currentColor 50%) right 11px top 52%/6px 6px no-repeat,var(--card)}
.liste #dif{flex:none;padding-left:14px;border-radius:99px}.liste #dif:has(option:checked:not([value=""])){background-color:var(--ink);color:var(--bg);border-color:var(--ink)}.liste option{background:var(--card);color:var(--ink)}
/* Les filtres restent en haut de l'écran pendant le défilement (avec le tri sur ordinateur) ; le dégradé ne se voit que sur les cartes qui passent dessous */
.outils,.outils>.row{position:sticky;top:0;z-index:4;background:linear-gradient(var(--bg) calc(100% - 8px),transparent)}
#nb{scroll-margin-top:56px}
@media(max-width:959px){.liste .row{margin-inline:-16px;padding-inline:16px;scroll-padding-inline:16px}.outils{display:contents}.outils>.row{margin-block:-8px;padding-block:8px}.liste:has([data-v=carte][aria-pressed=true]) .bar label{visibility:hidden}@media(display-mode:standalone){.outils>.row{top:12px}#nb{scroll-margin-top:68px}}}
@media(min-width:960px){.outils{display:flex;justify-content:space-between;margin-block:-8px;padding-block:8px}.outils>.row{position:static;background:none}.fil nav{flex-wrap:wrap}.fil nav>a{padding:0 10px;font-size:14px}}
.js-only{display:none}.js .js-only{display:revert}.js .row.js-only,.js .search.js-only,.js .bar.js-only{display:flex}
#cols{list-style:none;margin:0;padding:0;display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(min(100%,330px),1fr))}
#cols>li>a,#pop>li>a{display:flex;gap:14px;padding:14px 34px 14px 14px;text-decoration:none;height:100%}
#cols>li,#pop>li{position:relative;transition:transform .15s,border-color .15s}#cols>li>a::after,#pop>li>a::after{content:"›";position:absolute;right:12px;top:50%;transform:translateY(-50%);font:700 34px/1 Barlow,"Barlow repli",sans-serif;color:var(--soft);transition:color .15s,right .15s}
#cols>li:hover,#cols>li:focus-within,#pop>li:hover{border-color:var(--sign);transform:translateY(-2px)}#cols>li:hover>a::after,#cols>li:focus-within>a::after,#pop>li:hover>a::after{color:var(--ink);right:9px}#cols>li:hover .big,#cols>li:focus-within .big,#pop>li:hover .big{text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:3px}#cols>li>a:focus-visible{outline:0}
#cols>li>a,#pop>li>a{-webkit-tap-highlight-color:transparent}#cols>li:active,#pop>li:active{border-color:var(--sign);box-shadow:0 0 0 2px var(--sign);transform:scale(.98)}
.cb{flex:1;display:grid;gap:4px;align-content:start}.cb>span:first-child{display:flex;justify-content:space-between;gap:8px;align-items:baseline}
.cb b.big{font-size:22px;line-height:1.05}.where{font-size:14px;color:var(--soft)}
.badge{flex:none;font-size:12px;font-weight:700;padding:1px 8px;border-radius:99px;background:var(--sign);color:var(--signink)}
.vl{display:grid;grid-template-columns:minmax(0,1fr) 64px;gap:8px;align-items:center;font-size:14px;padding-top:4px;border-top:1px solid var(--line)}
.vl span{color:var(--soft)}.vl>i{height:22px;display:flex;align-items:flex-end;gap:1px}.vl>i>i{flex:1;min-width:1px;border-radius:1px}
#vide{text-align:center;padding:30px 16px}#vide p{margin:6px 0 14px;color:var(--soft)}
#vide button{font:700 16px Barlow,"Barlow repli",sans-serif;min-height:46px;padding:0 18px;border-radius:12px;border:2px solid var(--ink);background:transparent;color:var(--ink);cursor:pointer}
.bar .seg{display:flex;border:1.5px solid var(--line);border-radius:10px;overflow:hidden}.seg button{font:600 15px Barlow,"Barlow repli",sans-serif;min-height:40px;padding:0 14px;border:0;background:var(--card);color:var(--ink);cursor:pointer}.seg [aria-pressed=true]{background:var(--ink);color:var(--bg)}
.res{display:grid;gap:12px}#carte{padding:10px;display:grid;gap:8px;align-content:start}.js #carte{display:none}.js .res.vc #carte{display:grid}.js .res.vc .lst{display:none}
.mw{position:relative}.fr{--k:2.5;display:block;width:100%;height:auto;max-height:72vh;user-select:none}.fr.zoom{touch-action:none;cursor:grab}
.deps path{fill:var(--panel);stroke:var(--line);stroke-width:1;stroke-linejoin:round;vector-effect:non-scaling-stroke}.deps path.on{fill:var(--m1)}
.hit{fill:transparent;r:calc(22px*var(--k))}.pin{fill:var(--sign);stroke:var(--ink);stroke-width:1.5;vector-effect:non-scaling-stroke;r:calc(7px*var(--k))}
.pins a:hover .pin,.pins a:focus-visible .pin,.pins a.sel .pin{fill:#d8261c;r:calc(9px*var(--k))}.pins a[hidden],.pins a.in{display:none}.pins a:focus,.cl g:focus{outline:0}
.cl g{cursor:pointer}.cl circle{fill:var(--ink);stroke:var(--sign);stroke-width:2.5;vector-effect:non-scaling-stroke}.cl text{fill:var(--bg);font:700 calc(13px*var(--k)) Barlow,"Barlow repli",sans-serif;text-anchor:middle;dominant-baseline:central;pointer-events:none}
.cl g:hover circle,.cl g:focus-visible circle{fill:#d8261c}
.js .zc.js-only{display:flex}.zc{position:absolute;top:8px;right:8px;flex-direction:column;gap:6px}.zc button{width:40px;height:40px;border-radius:10px;border:1.5px solid var(--line);background:var(--card);color:var(--ink);font:700 22px/1 Barlow,"Barlow repli",sans-serif;cursor:pointer;box-shadow:var(--shadow)}.zc button:disabled{opacity:.4;cursor:default}
#pop{list-style:none;margin:0;padding:0}
#zone{margin:0 0 10px;font-weight:600}#zone button{font:inherit;color:inherit;background:none;border:0;padding:0;text-decoration:underline;cursor:pointer}#cols>.hl{outline:3px solid var(--sign);outline-offset:2px}
@media(min-width:960px){.js .bar .seg{display:none}.res{grid-template-columns:minmax(0,1fr) minmax(0,420px);align-items:start}.js #carte,.js .res.vc .lst{display:grid}#carte{position:sticky;top:66px}#cols{grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr))}}"""

CSS_CARNET = """:root{--fait:light-dark(#1a8a4e,#1f9a59)}
/* Encart « Tes cols grimpés » : une ligne, qui se déplie ; sans col coché, une ligne d'invitation */
.tc{border-top:6px solid var(--sign);padding:0 16px}.tc summary{display:flex;align-items:center;gap:10px;min-height:58px;cursor:pointer;list-style:none}.tc summary::-webkit-details-marker{display:none}
.tc h2{flex:1;font-size:26px}.tc summary span{font-size:14px;color:var(--soft)}.tc summary span b{font-size:28px;color:var(--ink)}.tc summary svg{flex:none;transition:transform .2s}.tc[open] summary svg{transform:rotate(180deg)}.tc[open]{padding-bottom:16px}
.tt{margin:0;border-top:1px solid var(--line)}.tt div{padding:9px 0;border-bottom:1px solid var(--line)}.tt dt{font-size:13px;line-height:1.3;color:var(--soft)}.tt dd{margin:0;display:flex;justify-content:space-between;align-items:baseline;gap:10px}.tt dd b{font-size:21px;line-height:1.1}.tt div:first-child b{font-size:25px}.tt dd span{flex:none;font-size:14px;font-weight:600}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:14px}
.b1,.b2{min-height:48px;border-radius:12px;font:700 16px Barlow,"Barlow repli",sans-serif;padding:0 10px;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:8px;text-align:center;text-decoration:none;border:2px solid var(--ink);background:none;color:var(--ink)}.b1{background:var(--ink);color:var(--bg)}.b1 svg{width:17px;height:17px}
/* Ligne à toucher en entier : icône, texte, chevron, comme les cartes de col */
.li{width:100%;display:flex;align-items:center;gap:12px;min-height:54px;padding:12px 14px;border:0;background:none;color:var(--ink);font:15px/1.35 Barlow,"Barlow repli",sans-serif;text-align:left;text-decoration:none;cursor:pointer;-webkit-tap-highlight-color:transparent}
.li>span{flex:1}.li b{display:block}.li b.big{font-size:21px;line-height:1.1;margin-bottom:2px}.li::after{content:"›";font:700 30px/1 Barlow,"Barlow repli",sans-serif;color:var(--soft)}.li:active{background:var(--panel)}.inv0{overflow:hidden}
.li>i{flex:none;width:40px;height:40px;border-radius:11px;background:var(--sign);color:var(--signink);display:grid;place-items:center}.li>i svg{width:22px;height:22px}.li.res1>i{background:var(--panel);color:var(--ink)}.li.res1{border-top:1px solid var(--line)}.tc>.li{width:calc(100% + 32px);margin:14px -16px -16px}
"""

RESTAURER = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12a8 8 0 1 0 2.6-5.9M4 4v5h5"/></svg>'

CSS_GRIMPES = """main.w{padding-top:14px;gap:16px;min-height:70vh;align-content:start}.js .nojs{display:none}main h1{font-size:36px}main .crumb{margin:0}main p{margin:0}
.search{display:flex;align-items:center;gap:10px;background:var(--card);border:1.5px solid var(--line);border-radius:14px;padding:0 14px}.search input{flex:1;border:0;outline:0;background:transparent;color:var(--ink);font:400 17px Barlow,"Barlow repli",sans-serif;min-height:46px}.search svg{flex:none;color:var(--soft)}
#moi{display:grid;gap:18px}.cap{background:var(--sign);color:var(--signink);padding:18px 16px 16px;text-align:center;font-weight:600}.cap b{display:block;font-size:72px;line-height:.85}.bil{overflow:hidden;border-radius:28px 28px 16px 16px}.bil>.in{padding:6px 16px 16px;display:grid;gap:14px}.bil .tt{border-top:0}.bil .two{margin:0}
.mp{display:block;width:100%;height:auto}.mp path{fill:var(--panel);stroke:var(--line);stroke-width:1.5}.mp circle{fill:var(--r2)}.mp .on{fill:var(--sign);stroke:var(--ink);stroke-width:3.5}
.fg{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:6px;text-align:center}.fg div{background:var(--panel);border-radius:12px;padding:9px 4px}.fg b{display:block;font-size:24px;line-height:1.05;white-space:nowrap}.fg span{display:block;font-size:13px;line-height:1.2;color:var(--soft)}
#ms{padding:4px 16px}#ms details+details{border-top:1px solid var(--line)}#ms summary{display:grid;gap:6px;padding:12px 0;cursor:pointer;list-style:none}#ms summary::-webkit-details-marker{display:none}#ms summary>span{display:flex;justify-content:space-between;gap:8px;align-items:baseline}#ms b.big{font-size:21px;line-height:1.05}#ms small{font-size:14px;color:var(--soft)}
.pb{display:block;height:9px;border-radius:5px;background:var(--panel);overflow:hidden;border:1px solid var(--line)}.pb i{display:block;height:100%;background:var(--sign)}
#ms ul{list-style:none;margin:0;padding:0 0 12px;font-size:15px}#ms li{display:flex;justify-content:space-between;gap:10px;padding:5px 0}#ms li a{font-weight:600;text-underline-offset:3px}#ms li span{color:var(--soft)}#reste{margin:10px 2px 0;font-size:14px;color:var(--soft)}
.sv{padding:16px;display:grid;gap:12px;align-content:start}.sv h2,dialog h2{font-size:26px}.sv .two{margin:0}.sv small,.sm{font-size:14px;color:var(--soft)}#rap{background:light-dark(#fff7cc,#3a3310);border-radius:12px;padding:10px 12px;font-weight:600}#sauvegarde{scroll-margin-top:14px}
.ck{position:sticky;top:0;z-index:4;margin-inline:-16px;padding:8px 16px 12px;background:var(--bg);border-bottom:1px solid var(--line);display:grid;gap:10px}@media(display-mode:standalone){.ck{top:12px}}
#cocher h2{font-size:22px;display:flex;justify-content:space-between;align-items:baseline;padding:18px 0 6px}#cocher h2 span{font:600 14px Barlow,"Barlow repli",sans-serif;color:var(--soft)}
#cocher section div{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));column-gap:24px}#cocher section label{display:flex;align-items:center;gap:12px;min-height:54px;margin-inline:-16px;padding:6px 16px;border-top:1px solid var(--line);cursor:pointer;-webkit-tap-highlight-color:transparent}#cocher section label:has(:checked){background:light-dark(#fffbe6,#2a2610)}#cocher label>span{flex:1;line-height:1.25}#cocher label b{font-weight:600}#cocher label small{display:block;font-size:14px;color:var(--soft)}
#cocher section input{appearance:none;flex:none;width:28px;height:28px;margin:0;border:2px solid var(--soft);border-radius:8px;display:grid;place-items:center;cursor:pointer}#cocher section input:checked{background:var(--sign);border-color:var(--sign)}#cocher section input:checked::after{content:"";width:7px;height:13px;border:solid var(--signink);border-width:0 3px 3px 0;transform:translateY(-2px) rotate(45deg)}
.dn{position:sticky;bottom:0;z-index:4;margin:0 -16px;padding:10px 16px max(10px,env(safe-area-inset-bottom));display:flex;align-items:center;justify-content:space-between;gap:12px;background:var(--card);border-top:1px solid var(--line)}.dn b{display:block;font-size:22px;line-height:1}.dn span{font-size:14px;color:var(--soft)}.dn .b1{padding:0 18px}#cocher:not([hidden])~*{display:none}
/* Avant le choix de la vue par cols/grimpes.js, la suite de la page reste masquée pour ne pas sauter */
.js main:has(#cocher[hidden]~#lien[hidden]~#moi[hidden]) .yel,.js main:has(#cocher[hidden]~#lien[hidden]~#moi[hidden])~footer{display:none}
body:has(#cocher:not([hidden])) .toast{bottom:86px}
#rien{text-align:center;padding:24px 16px;margin-top:16px;display:grid;gap:12px;justify-items:center}#rien .big{font-size:26px;line-height:1.1}#rien .b2{padding:0 18px}.li+.li{border-top:1px solid var(--line)}
#lien{display:grid;gap:16px}#lC{display:grid;gap:12px}
.ste{list-style:none;counter-reset:n;margin:0;padding:0;display:grid;gap:12px}.ste li{counter-increment:n;display:grid;grid-template-columns:36px minmax(0,1fr);column-gap:12px;line-height:1.3}.ste li::before{content:counter(n);grid-row:span 3;width:36px;height:36px;border-radius:50%;background:var(--sign);color:var(--signink);display:grid;place-items:center;font:italic 800 20px/1 "Barlow Condensed","Condensed repli",sans-serif}.ste span{font-size:15px;color:var(--soft)}.ste .b2{justify-self:start;margin-top:8px;padding:0 18px}
.app{display:flex;gap:12px;align-items:center;background:var(--panel);border-radius:14px;padding:12px 14px;font-size:14px;line-height:1.4}.app>i{flex:none;width:40px;height:40px;border-radius:11px;background:var(--sign);color:var(--signink);display:grid;place-items:center}.app b{display:block;font-size:19px;line-height:1.1;margin-bottom:2px}.app p svg{width:14px;height:14px;vertical-align:-2px}
dialog{width:min(440px,100%);max-width:none;max-height:94dvh;margin:auto auto 0;padding:0;border:0;border-radius:22px 22px 0 0;background:var(--card);color:var(--ink)}dialog::backdrop{background:rgba(5,12,18,.6)}dialog>div{padding:18px 16px 20px;display:grid;gap:12px}dialog p{margin:0}dialog h2{outline:0}dialog .two{margin:0}
#im{display:block;width:min(100%,300px);height:auto;aspect-ratio:4/5;margin:auto;border-radius:14px}.fer{min-height:44px;border:0;background:none;color:inherit;font:600 16px Barlow,"Barlow repli",sans-serif;text-decoration:underline;text-underline-offset:3px;cursor:pointer}
#rForm,#rOk,#rC{display:grid;gap:12px}#rl{width:100%;font:16px/1.4 Barlow,"Barlow repli",sans-serif;border:2px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--bg);color:var(--ink);resize:none}#re{color:light-dark(#c2271d,#ff7b70);font-weight:600}
@media(min-width:700px){dialog{margin:auto;border-radius:22px}#lien{grid-template-columns:repeat(2,minmax(0,1fr))}#lC{grid-column:1/-1}}
@media(min-width:960px){#moi:not(:has(#plein[hidden])){grid-template-columns:minmax(0,1fr) minmax(0,400px);grid-template-rows:auto 1fr;align-items:start}#plein{grid-row:span 2}}"""

CSS_PARCOURS = """.hero h1{font-size:clamp(40px,9vw,58px);color:var(--deep)}.lede{color:var(--deep)}.intro{display:grid;gap:14px;max-width:680px;margin-top:6px}@media(max-width:480px){.lede{font-size:17px}}
.vue{padding:16px}.vue h2{font-size:24px}.vue>p{margin:4px 0 14px;font-size:14px;color:var(--soft)}
.vue ol{list-style:none;margin:0;padding:0;display:flex;gap:clamp(4px,1.2vw,14px)}
.vue li>a{display:block;text-align:center;text-decoration:none;font-size:13px;line-height:1.2}.vue svg{display:block;width:100%;height:clamp(130px,22vw,220px)}
.vue b{display:block;margin-top:6px;font-size:22px;line-height:1}.vue a>span{display:none;font-weight:600}.vue a:hover b,.vue a:hover span{text-decoration:underline;text-underline-offset:3px}
.vue .leg{margin-top:12px}.leg{margin:0;display:flex;flex-wrap:wrap;gap:4px 12px;font-size:13px;color:var(--soft)}.leg i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px}@media(max-width:480px){.leg{column-gap:5px;font-size:12px}.leg i{margin-right:4px}}
.txt{max-width:760px}.txt p{margin:8px 0 0}
.mts{list-style:none;margin:0;padding:0;display:grid;gap:16px}.mt{padding:16px;display:grid;gap:14px;scroll-margin-top:16px}
.mt header{display:flex;gap:14px;align-items:center}.mt h2{font-size:28px;line-height:1}.mt header p{margin:4px 0 0;font-size:15px;color:var(--soft)}
.mt .g{display:grid;gap:12px;align-content:start}.mt .g p{margin:0;font-size:15px}
.figs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;text-align:center}
.figs div{background:var(--panel);border-radius:12px;padding:8px 4px}.figs b{display:block;font-size:23px;line-height:1.05;white-space:nowrap}.figs span{font-size:13px;color:var(--soft)}
.pf{margin:0}.pf svg{display:block;width:100%;height:150px}.pf figcaption{display:flex;justify-content:space-between;gap:10px;margin-top:6px;font-size:13px;color:var(--soft)}
.go{display:flex;align-items:center;justify-content:center;min-height:48px;padding:0 20px;border:2px solid var(--ink);border-radius:12px;font-weight:700;text-align:center;text-decoration:none}.go:hover{background:var(--ink);color:var(--bg)}
.et{padding:16px;scroll-margin-top:16px}.et header p{margin:4px 0 0}.et header p:first-child{margin:0;font-weight:600;color:var(--soft)}.et h2{font-size:28px;margin-top:2px}
.et ol{list-style:none;margin:12px 0 0;padding:0}.et li{border-top:1px solid var(--line);scroll-margin-top:16px}.et li>a,.sf{display:grid;grid-template-columns:84px minmax(0,1fr);gap:14px;align-items:center;padding:12px 0;text-decoration:none}.sf i{background:var(--panel);border-radius:10px;padding:9px 4px;text-align:center;font-size:18px;line-height:1.05}
.et li>a>svg{width:84px;height:56px}.et li b{font-size:22px;line-height:1.05}.et li>a:hover b{text-decoration:underline;text-underline-offset:3px}.et li span span,.et small{display:block;font-size:15px}.et small{font-size:13px;color:var(--soft)}.et em{font-style:normal;font-size:13px;font-weight:600;color:var(--soft)}
@media(max-width:799px){.row{margin-inline:-16px;padding-inline:16px}.onglets{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}.onglets>a{padding:0 4px;justify-content:center;font-size:14px}}.aussi{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))}.aussi .box{padding:18px;display:flex;flex-direction:column;gap:12px;scroll-margin-top:16px}.aussi h2{font-size:24px}.aussi p{margin:0}.aussi p+.go{margin-top:auto}
@media(min-width:800px){.row{flex-wrap:wrap}.et{padding:22px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.6fr);gap:28px}.et ol{margin:0}.et li:first-child{border-top:0}.et li:first-child>a,.sf:first-child{padding-top:0}.et li>a,.sf{grid-template-columns:132px minmax(0,1fr)}.et li>a>svg{width:132px;height:72px}.vue a>span{display:block;margin-top:2px}.mt{grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:14px 28px;padding:22px}.mt header{grid-column:1/-1}.mt .pf{order:1}.mt .pf svg{height:210px}.go{justify-self:start}}"""

MNT = '<svg aria-hidden="true" viewBox="0 0 1200 170" preserveAspectRatio="none"><path d="M0 110 L120 60 L210 95 L330 30 L430 85 L540 45 L650 100 L790 25 L900 80 L1010 50 L1200 95 V166 H0Z" fill="var(--m1)"/><path d="M0 140 L160 85 L280 125 L420 70 L560 130 L700 80 L860 135 L1000 90 L1200 130 V166 H0Z" fill="var(--m2)"/><path d="M0 160 C200 120 330 118 480 145 S820 120 1000 140 S1150 150 1200 145 V166 H0Z" fill="var(--m3)"/><path d="M0 170 V164 C300 150 900 150 1200 164 V170Z" fill="var(--bg)"/></svg>'
CHEV = '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>'
LEG = '<p class="leg" aria-hidden="true">' + "".join(f'<span><i style="background:{c}"></i>{t}</span>' for c, t in [("#4aa3e0", "&lt;\u00a04\u00a0%"), ("#f2c200", "4 à 6 %"), ("#f07a1a", "6 à 8 %"), ("#d8261c", "8 à 10 %"), ("var(--g10)", "&gt;\u00a010\u00a0%")]) + "</p>"


def page(path, title, desc, css, body, crumbs, scripts=(), tete="", image=("/apercus/jeu.jpg", "Le Col du jour : trouve le col d'après son profil, avec ou sans oreillette")):
    """Gabarit commun : en-tête « Jouer | Les cols », pied de page, fil d'Ariane en JSON-LD.
    tete : balises propres à la page, placées avant la mesure d'audience.
    image : vignette des liens partagés (outils/vignettes.py) et son texte de remplacement."""
    url = SITE + path
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + p} for i, (n, p) in enumerate(crumbs)]}
    js = "".join(f'\n<script defer src="{x}"></script>' for x in scripts)
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<script>document.documentElement.classList.add("js");try{{const t=localStorage.getItem("cdj-theme");if(t)document.documentElement.dataset.cdj=t;if(JSON.parse(localStorage.getItem("cdj-cols"))?.c.length)document.documentElement.classList.add("cg")}}catch(e){{}}</script>{tete}
<link rel="canonical" href="{url}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="apple-mobile-web-app-title" content="Col du jour">
<meta property="og:type" content="website"><meta property="og:url" content="{url}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:locale" content="fr_FR"><meta property="og:site_name" content="Le Col du jour">
<meta property="og:image" content="{SITE}{image[0]}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="{e(image[1])}"><meta name="twitter:card" content="summary_large_image">
<script defer src="https://cloud.umami.is/script.js" data-website-id="a54d19ba-81b2-4ab1-9a2e-e906a200ed41" data-domains="lecoldujour.fr" data-do-not-track="true" data-exclude-search="true"></script>{js}
<link rel="preload" href="/fonts/barlow-condensed-800-italic.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/barlow-600.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/barlow-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/barlow-700.woff2" as="font" type="font/woff2" crossorigin>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>
{CSS}
{css}
</style>
</head>
<body>
<div class="haut"></div>
<header class="nav"><div class="w">
  <a class="logo big" href="/"><i aria-hidden="true"></i>Le Col du jour</a>
  <nav aria-label="Navigation principale"><a href="/">Jouer</a><a href="/cols/" aria-current="page">Les cols</a></nav>
</div></header>
{body}
<footer><div class="w">
  <span class="big">Directeur de course : <a href="https://kevinmassaloup.fr" target="_blank" rel="author noopener">Kevin Massaloup</a></span>
  <a href="mailto:bonjour@kevinmassaloup.fr?subject=Le%20Col%20du%20jour">Contact</a><a href="https://www.instagram.com/lecoldujour/" target="_blank" rel="me noopener">Instagram</a><a href="https://www.facebook.com/lecoldujour/" target="_blank" rel="me noopener">Facebook</a><a href="/mentions-legales.html">Mentions légales</a>
</div></footer>
</body>
</html>
"""


def crumb_html(crumbs):
    *up, last = crumbs
    return '<nav aria-label="Fil d\'Ariane"><p class="crumb">' + " › ".join(f'<a href="{p}">{e(n)}</a>' for n, p in up) + f' › <span aria-current="page">{e(last[0])}</span></p></nav>'


def kms_html(c, v):
    out, z = [], v["altitudeDepart"]
    for i, g in enumerate(v["pentesKm"]):
        last = i == len(v["pentesKm"]) - 1
        z = c["altitude"] if last else z + g * 10
        w = max(6, min(100, g / 12 * 100))
        out.append(f'<li><span>km {i + 1}</span><i><i style="width:{w:.0f}%;height:100%;background:{color(g)}"></i></i><span><b>{fr(g)} %</b> <small>{sp(z)} m</small></span></li>')
    return "".join(out)


DROP = "M12 2C9 7 6 10.5 6 14a6 6 0 0 0 12 0c0-3.5-3-7-6-12z"


def prat_html(c, v, P, start, route, sommet):
    """Infos pratiques du versant : relevé de outils/pratique.py (eau, toilettes, parkings, commerces près de la route)."""
    p, L = P[v["id"]], v["longueur"]
    rows = [("Départ", f"{e(v['depart'])}, {sp(v['altitudeDepart'])} m")]
    if p["parking"]["noms"]:
        rows.append(("Se garer", e(", ".join(nom + (f" ({prix})" if prix else "") for nom, prix in p["parking"]["noms"]))))
    elif p["parking"]["n"]:
        rows.append(("Se garer", f"Parking {'gratuit ' if p['parking']['gratuit'] else ''}à moins de 1 km"))
    if p["velo"]:
        nom, km = p["velo"]
        rows.append(("Vélociste", f"{e(nom)}, {f'à {fr(km)} km' if km >= .5 else 'au départ'}"))
    if sommet:
        rows.append(("Au sommet", e(", ".join(sommet["noms"]) or "Plusieurs restaurants et bars sur place")))
    if route:
        rows.append(("Info route", e(route["texte"])))
    rows.append(("Carte", f'<a href="https://www.openstreetmap.org/?mlat={start[1]:.5f}&amp;mlon={start[0]:.5f}#map=15/{start[1]:.5f}/{start[0]:.5f}">Ouvrir dans OpenStreetMap</a>'))
    h = '<section class="prat" aria-label="Infos pratiques"><h3 class="big">Infos pratiques</h3><dl>' + "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in rows) + "</dl>"
    # Repères eau et toilettes, fusionnés à moins de 300 m
    marks = []
    for kind in ("eau", "wc"):
        for km, z in p[kind]:
            m = next((m for m in marks if abs(m[0] - km) < .3), None)
            if m:
                m[1].add(kind)
            else:
                marks.append([km, {kind}, z])
    marks.sort(key=lambda m: m[0])
    h += '<p class="fh"><b>Eau et toilettes sur la montée</b><span>à moins de 150 m de la route</span></p>'
    if marks:
        bar = "".join(f'<i style="flex:{min(1, L - n):.2f} 0 0;background:{color(g)}"></i>' for n, g in enumerate(v["pentesKm"]))
        last, out = -100, []
        for km, kinds, z in marks:
            x = min(100, km / L * 100)
            lab = x - last >= 14
            if lab:
                last = x
            icon = (f'<path d="{DROP}" fill="#2f8fd8" stroke="var(--card)" stroke-width="2"/>' if "eau" in kinds else "") + (
                f'<path d="{"M13 13h10v10H13z" if "eau" in kinds else "M5 5h14v14H5z"}" fill="var(--wc)" stroke="var(--card)" stroke-width="1.5"/>' if "wc" in kinds else "")
            what = " et ".join(x for x in ("point d'eau" if "eau" in kinds else "", "toilettes" if "wc" in kinds else "") if x)
            out.append(f'<li style="left:{x:.1f}%"><svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24">{icon}</svg><span{"" if lab else " class=sr"}>{"Départ" if km < .3 else "km " + fr(km)}</span><span class="sr"> : {what}, {sp(z)} m</span></li>')
        h += f'<div class="frise"><span class="fb" aria-hidden="true">{bar}</span><ol>{"".join(out)}</ol></div>'
        h += '<p class="leg2" aria-hidden="true"><span><svg width="12" height="12" viewBox="0 0 24 24"><path d="' + DROP + '" fill="#2f8fd8"/></svg>point d\'eau</span><span><svg width="12" height="12" viewBox="0 0 24 24"><path d="M5 5h14v14H5z" fill="var(--wc)"/></svg>toilettes</span></p>'
    eau = p["eau"]
    if not eau:
        note = "Aucun point d'eau potable connu sur la montée : remplis tes bidons avant de partir."
    elif L - eau[-1][0] < 1:
        note = f"De l'eau jusqu'au sommet ou presque : dernier point d'eau connu au km {fr(eau[-1][0])}."
    else:
        note = f"Dernier point d'eau connu au km {fr(eau[-1][0])} ({sp(eau[-1][1])} m), à {fr(L - eau[-1][0])} km du sommet."
    h += f'<p class="last">{note}</p>'
    if p["eauDouteuse"]:
        h += f'<p class="last">À vérifier sur place, eau peut-être non potable ou coupée : {", ".join(f"{e(nom)} (km {fr(km)})" for km, nom in p["eauDouteuse"])}.</p>'
    h += '<p class="fh"><b>Ravito sur la route</b></p>'
    if p["ravito"]:
        h += '<ul class="rav">'
        for km, lieu, types, noms in p["ravito"]:
            if sommet and km >= L - 1.5:
                noms = {k: n for k, n in noms.items() if k != "restaurant"}  # déjà dans la ligne « Au sommet »
            titre = f"<b>{e(lieu)}</b>" if lieu else "<b>Au sommet</b>" if km >= L - 1.5 else ""
            if not titre and "restaurant" in noms:  # adresse isolée : son nom sert de titre
                titre = f"<b>{e(', '.join(noms['restaurant']))}</b>"
                noms, types = {k: n for k, n in noms.items() if k != "restaurant"}, ["restaurant"] + [t for t in types if t != "restaurant"]
            reste = ", ".join("café, bar" if t == "café" else t for t in types if t not in noms)
            detail = "".join(f"<small>{'Café, bar' if k == 'café' else k.capitalize()} : {e(', '.join(n))}</small>" for k, n in noms.items())
            h += f'<li><b class="big">km {km}</b><span>{" · ".join(x for x in (titre, reste) if x)}{detail}</span></li>'
        h += "</ul>"
    else:
        h += '<p class="last">Aucun commerce repéré à moins de 150 m de la route : prévois ta musette.</p>'
    return h + f'<p class="src">Relevé le {jour(P["_"]["releve"]).split(" ", 1)[1]} à moins de 150 m de la route, vélociste à vol d\'oiseau du départ{sommet and ", restaurants à moins de 500 m du sommet" or ""}. Non vérifié sur place : une fontaine peut être coupée l\'hiver, un commerce fermé hors saison.</p></section>'


def tour_html(t, y, liens):
    """Encart Tour de France et Tour Femmes, relevé sur Wikipédia, et liens vers les parcours ; une donnée absente n'est pas affichée."""
    if not t:
        return ""

    def prog(p, nom):
        if not p or p["date"] < y:
            return ""
        return (f'<p class="prog" data-fin="{p["date"]}"><b>Au programme du {nom} {p["annee"]} : {p["etape"]}<sup>e</sup> étape, {jour(p["date"])}</b>'
                f'<small>{e(p["parcours"])}{" · arrivée au sommet" if p["arrivee"] else ""} · <a href="{e(p["source"])}">Source</a></small></p>')

    def who(w):
        return f'{e(w[1])} <span>({w[0]})</span>'

    rows = [("Premier passage", t.get("premier")), ("Passages", t.get("passages")),
            ("Dernier en tête au sommet", t.get("dernier") and who(t["dernier"])),
            ("Dernier Français en tête", "aucun à ce jour" if t.get("francais") is False else t.get("francais") and who(t["francais"]))]
    # Un col peut n'avoir que le Tour Femmes (Loge des Gardes), ou qu'un passage annoncé sans historique sur Wikipédia
    men = t.get("source") or t.get("programme")
    h = '<section class="card box tour" aria-labelledby="tdf"><h2 id="tdf" class="big">' + ("Dans le Tour de France" if men else "Au Tour de France Femmes") + "</h2>"
    if men:
        h += prog(t.get("programme"), "Tour")
        rows = [r for r in rows if r[1]]
        if rows:
            h += "<dl>" + "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in rows) + "</dl>"
    f = t.get("femmes")
    if f:
        ps = f.get("passages") or []
        h += ("<h3>Au Tour de France Femmes</h3>" if men else "") + prog(f.get("programme"), "Tour Femmes")
        if ps:
            h += "<dl>" + "".join(f'<div><dt>{"Victoire au sommet" if p[2] else "En tête au sommet"} en {p[0]}</dt><dd>{e(p[1])}</dd></div>' for p in ps) + "</dl>"
            if f.get("anecdote"):
                h += f'<p class="anec">{e(f["anecdote"])}</p>'
    return h + liens + "</section>"


def sources_html(c, t, x, consulte, route, sommet):
    """Sources de toute la fiche, réunies en bas de page ; seuls la carte et la météo gardent leur crédit sur place, exigé par leur licence."""
    t = t or {}
    passages = (t.get("femmes") or {}).get("passages")
    liens = [("présentation", x["source"]), ("anecdote", c["source"]), ("Tour de France", t.get("source")), ("Tour Femmes", passages and passages[-1][3])]
    wiki = ", ".join(f'<a href="{e(u)}">{nom}</a>' for nom, u in liens if u)
    ausommet = f', restaurant au sommet d\'après <a href="{e(sommet["source"])}">cette page</a>' if sommet and "source" in sommet else ""
    return (f'<section class="sources"><details><summary><span>Sources<small>© OpenStreetMap, IGN, Wikipédia, refuges.info, Overture Maps</small></span>{CHEV}</summary><ul class="src">'
            f'<li><b>Textes et Tour de France</b> : rédigés par Le Col du jour d\'après Wikipédia (CC BY-SA), consulté en {consulte} : {wiki}{", ouverture de la route" if route else ""}, altitude du col.</li>'
            '<li><b>Profils</b> : calculés par Le Col du jour, routes © contributeurs <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> (ODbL), altitudes RGE ALTI de l\'IGN (Licence Ouverte 2.0). Difficulté : indice FIETS de chaque versant.</li>'
            '<li><b>Eau, toilettes, parkings</b> : © contributeurs OpenStreetMap (ODbL), eau complétée avec <a href="https://www.refuges.info/">refuges.info</a> (CC BY-SA 2.0).</li>'
            f'<li><b>Commerces et vélocistes</b> : Overture Maps{ausommet}.</li></ul></details>'
            f'<p class="src">Une erreur ? <a href="mailto:bonjour@kevinmassaloup.fr?subject=Le%20Col%20du%20jour%20%3A%20{e(c["nom"])}">Signale-la</a>.</p></section>')


def col_page(c, cols, tours, depmap, today, P, X, H, parcours):
    mid, vs = slug(c["massif"]), c["versants"]
    d0 = deps(c)[0]
    crumbs = [("Les cols", "/cols/"), (c["massif"], f"/cols/{mid}/")]
    if (c["massif"], d0) in depmap:
        crumbs.append((d0, f"/cols/{mid}/{slug(d0)}/"))
    crumbs.append((c["nom"], f"/cols/{url(c)}/"))
    t, x = tours[c["id"]], X[c["id"]]
    route = x.get("route")
    n = len(vs)
    tags = ([f"Massif : {c['massifPrecis']}"] if c.get("massifPrecis") else []) + [c["secteur"], f"{n} versant{'s' if n > 1 else ''}"] + ([f"Au Tour depuis {t['premier']}"] if t and t.get("premier") else [])
    body = [f'<section class="hero">{MNT}<div class="w">{crumb_html(crumbs)}<div class="hero-in">',
            f'<div class="borne"><h1 class="big{taille(c["nom"])}">{e(c["nom"])}</h1><p class="big">{sp(c["altitude"])} m</p><small>{e(c["departement"])}</small></div>',
            f'<div class="intro"><p class="lede">{e(c["resume"])}</p><ul class="chips">' + "".join(f'<li class="tag">{e(x)}</li>' for x in tags) + f"</ul><div class=\"act\"><button class=\"gr\" type=\"button\" aria-pressed=\"false\"><i aria-hidden=\"true\">{COCHE}</i><span>Je l'ai grimpé</span></button><button class=\"share\" type=\"button\">{SHARE}<span>Partager ce col</span></button></div></div></div></div></section>"]
    body.append(f'<main class="w" data-id="{url(c)}" data-n="{e(c["nom"])}" data-a="{c["altitude"]}">')
    vid = lambda v: v["id"][len(c["id"]) + 1:] if v["id"].startswith(c["id"] + "-") else v["id"]
    if n > 1:
        body.append('<section aria-labelledby="choix"><h2 id="choix" class="lab">Choisis ton versant</h2><nav class="tabs" aria-label="Versants">' + "".join(
            f'<a href="#{vid(v)}" aria-current="{'true' if v is vs[0] else 'false'}"><b class="big">Depuis {e(v["depart"])}</b><span>{fr(v["longueur"])} km · {fr(v["pente"])} % · {LVL[lvl(c, v)]}</span></a>' for v in vs) + "</nav></section>")
    body.append('<div class="lay"><div class="main">')
    starts = []
    for v in vs:
        k = v["pentesKm"]
        hard = max(k)
        steep = sum(g >= 8 for g in k)
        figs = [(f"{fr(v['longueur'])} km", "longueur"), (f"{fr(v['pente'])} %", "pente moy."), (f"{sp(v['denivele'])} m", "D+"), (f"{fr(hard)} %", "pire km")]
        phrase = (f"Départ de {e(v['depart'])} à {sp(v['altitudeDepart'])} m, arrivée au sommet à {sp(c['altitude'])} m. "
                  f"Le kilomètre le plus dur est le {nth(k.index(hard) + 1)}, à {fr(hard)} %"
                  + (f", et {steep} kilomètre{'s' if steep > 1 else ''} sur {len(k)} {'sont' if steep > 1 else 'est'} à 8 % ou plus." if steep else ", et aucun n'atteint 8 %.")
                  + f" Difficulté : {LVL[lvl(c, v)].lower()}.")
        fv = json.loads((ROOT / "data/versants" / f"{v['id']}.json").read_text())
        bb, a0, a1 = fv["carte"]["bb"], fv["trace"][0], fv["trace"][-1]
        starts.append([round(a0[1], 4), round(a0[0], 4), v["altitudeDepart"]])
        r = math.pi / 180
        cap = (math.atan2(math.sin((a1[0] - a0[0]) * r) * math.cos(a1[1] * r), math.cos(a0[1] * r) * math.sin(a1[1] * r) - math.sin(a0[1] * r) * math.cos(a1[1] * r) * math.cos((a1[0] - a0[0]) * r)) / r + 360) % 360
        kx = math.cos((bb[1] + bb[3]) / 2 * math.pi / 180)
        sc = 1000 / max((bb[2] - bb[0]) * kx, bb[3] - bb[1])
        vb = f"0 0 {(bb[2] - bb[0]) * kx * sc:.0f} {(bb[3] - bb[1]) * sc:.0f}"
        resume = f"{fr(v['longueur'])} km à {fr(v['pente'])} %, {sp(v['denivele'])} m D+"
        body.append(f"""<article class="card v{' on' if v is vs[0] else ''}" id="{vid(v)}" data-id="{v['id']}" data-s="{e(v['depart'])}" data-l="{v['longueur']}" data-k="{json.dumps(k)}" data-f="{resume}" data-z0="{v['altitudeDepart']}" data-cap="{cap:.0f}">
<div class="vh"><h2 class="big">{e(c['nom'])} depuis {e(v['depart'])}</h2><div class="figs">""" + "".join(f'<div><b class="big">{a}</b><span>{b}</span></div>' for a, b in figs) + f"""</div><p>{phrase}</p></div>
<div class="vb"><svg class="map" viewBox="{vb}" role="img" aria-label="Carte de la montée : {e(c['nom'])} depuis {e(v['depart'])}, tracé coloré selon la pente"></svg>
<p class="read" aria-hidden="true"><span>Fais glisser ton doigt ou ta souris sur le profil pour suivre la montée sur la carte.</span></p>
<svg class="fprof" tabindex="0" role="slider" aria-label="Profil : {e(c['nom'])} depuis {e(v['depart'])}, position sur la montée" aria-valuemin="0" aria-valuemax="{v['longueur']}" aria-valuenow="0"></svg>
{LEG}<p class="nojs">La carte et le profil s'affichent avec JavaScript.</p></div>
<details><summary>Kilomètre par kilomètre {CHEV}</summary><ol class="kms">{kms_html(c, v)}</ol></details>
<div class="dl"><button class="gpx" type="button">Télécharger la trace GPX</button>
<p class="src">À importer dans Garmin Connect ou Strava. Tracé © contributeurs <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> (ODbL), altitudes IGN. Vérifie l'itinéraire et la circulation avant de partir.</p></div>
{prat_html(c, v, P, a0, route, H.get(c["id"]))}
{JEU}
</article>""")
    if n > 1:
        body.append('<section aria-labelledby="ff"><h2 id="ff" class="big">' + ("Les deux versants face à face" if n == 2 else f"Les {n} versants face à face") + '</h2><div class="card tw" style="margin-top:12px;padding:4px 12px"><table class="t"><thead><tr><th scope="col">Départ</th><th scope="col">Longueur</th><th scope="col">Pente</th><th scope="col">D+</th><th scope="col">Difficulté</th></tr></thead><tbody>'
                    + "".join(f'<tr><th scope="row"><a href="#{vid(v)}">{e(v["depart"])}</a></th><td>{fr(v["longueur"])} km</td><td>{fr(v["pente"])} %</td><td>{sp(v["denivele"])} m</td><td>{LVL[lvl(c, v)]}</td></tr>' for v in vs) + "</tbody></table></div></section>")
    pts = [[c["lat"], c["lon"], c["altitude"]]] + starts
    body.append(f"""<section class="card box met" id="meteo" aria-labelledby="mt" data-pts="{json.dumps(pts)}">
<h2 id="mt" class="big">Radio Tour : la météo</h2><p class="sub">Du pied au sommet, sur 7 jours</p>
{f'<p class="hs" data-mois="{route["ferme"][0]},{route["ferme"][1]}" hidden><b>Hors saison.</b> La route est en général fermée de {route["texte"].split("(")[1].rstrip(")")}. Vérifie son ouverture avant de partir.</p>' if route and "ferme" in route else ""}
<div class="mbody"><p class="nojs">La météo s'affiche avec JavaScript.</p></div>
<p class="src">Prévisions <a href="https://open-meteo.com/">Open-Meteo.com</a> (CC BY 4.0), calculées pour l'altitude du pied et du sommet. Ciel, pluie et vent du tableau : au sommet, rafales entre parenthèses.</p>
</section>""")
    body.append(f'<section class="txt" aria-labelledby="hi"><h2 id="hi" class="big">{e(x["titre"])}</h2>' + "".join(f"<p>{e(q)}</p>" for q in x["p"]) + "</section>")
    body.append('</div><div class="side">' + tour_html(t, today, parcours_liens(c, parcours)))
    body.append(f'<section class="card box" aria-labelledby="sv"><h2 id="sv" class="big">Le saviez-vous ?</h2><p>{e(c["anecdote"])}</p></section>')
    v = vs[0]
    montee = f"profil de la montée depuis {v['depart']}, {fr(v['longueur'])} km à {fr(v['pente'])} %"
    body.append(f"""<section class="card box garder" aria-labelledby="im"><h2 id="im" class="big">Le profil à garder</h2><p>Enregistre l'image pour l'avoir sous la main, même sans réseau.</p>
<img src="{image_profil(c)}" width="1200" height="1000" loading="lazy" alt="{e(c['nom'])} : {montee}, de {sp(v['altitudeDepart'])} à {sp(c['altitude'])} m"></section></div></div>""")
    near = sorted((y for y in cols if y is not c), key=lambda x: dist(c, x))[:4]
    body.append('<section aria-labelledby="dc"><h2 id="dc" class="big">À deux coups de pédale</h2><ul class="near" style="margin-top:12px">' + "".join(
        f'<li class="card"><a href="/cols/{url(x)}/"><span class="mb" aria-hidden="true"><b>{sp(x["altitude"])} m</b></span><span><b class="big">{e(x["nom"])}</b><span>à {round(dist(c, x))} km · {len(x["versants"])} versant{"s" if len(x["versants"]) > 1 else ""}</span></span></a></li>' for x in near)
                + '</ul><p class="src" style="margin-top:8px">Distances à vol d\'oiseau entre les sommets.</p><a class="all" href="/cols/">Voir tous les cols</a></section>')
    body.append(sources_html(c, t, x, X["_"]["consulte"], route, H.get(c["id"])) + "</main>")
    title = f"{c['nom']} ({sp(c['altitude'])} m) : profil{'s' if n > 1 else ''}, pentes et GPX" + (f" des {n} versants" if n > 1 else "")
    desc = f"{c['resume']} " + " ; ".join(f"{'Depuis' if v is vs[0] else 'depuis'} {v['depart']} : {fr(v['longueur'])} km à {fr(v['pente'])} %" for v in vs) + "."
    if len(desc) > 160:
        desc = f"{c['resume']} {n} versants mesurés kilomètre par kilomètre, avec carte, profil et trace GPX."
    if not all((ROOT / f).exists() for f in (f"apercus/{url(c)}.jpg", image_profil(c)[1:])):
        sys.exit(f"Image manquante pour {c['nom']} : lancer python3 outils/vignettes.py {url(c)}")
    alt = f"{c['nom']}, {sp(c['altitude'])} m : {montee}"
    return page(f"/cols/{url(c)}/", title, desc, CSS_COL, "\n".join(body), crumbs, ["/carnet.js", "/cols/col.js"], image=(f"/apercus/{url(c)}.jpg", alt))


def dp(pts, tol):
    """Simplification de Douglas-Peucker d'une ligne en coordonnées planes."""
    if len(pts) < 3:
        return pts
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    n = math.hypot(x1 - x0, y1 - y0)
    d = [abs((x - x0) * (y1 - y0) - (y - y0) * (x1 - x0)) / n if n else math.hypot(x - x0, y - y0) for x, y in pts[1:-1]]
    i = max(range(len(d)), key=d.__getitem__) + 1
    if d[i - 1] <= tol:
        return [pts[0], pts[-1]]
    return dp(pts[:i + 1], tol)[:-1] + dp(pts[i:], tol)


def fond(cols, FR, dep=None):
    """Fond des départements cadré sur les cols (toute la France pour la liste générale) : projection, chemins SVG et hauteur pour 1000 de large."""
    if len(cols) > 30:
        bb = [-4.9, 42.3, 8.3, 51.1]
    else:
        lo, la = [c["lon"] for c in cols], [c["lat"] for c in cols]
        bb = [min(lo), min(la), max(lo), max(la)]
    k = math.cos(math.radians((bb[1] + bb[3]) / 2))
    w, h = max((bb[2] - bb[0]) * k, .6), max(bb[3] - bb[1], .6)
    w, h = max(w, h * .8), max(h, w * .55)  # ni trop étirée ni trop haute
    cx, cy = (bb[0] + bb[2]) / 2 * k, (bb[1] + bb[3]) / 2
    w, h = w * 1.25, h * 1.25
    sc = 1000 / w
    P = lambda lon, lat: ((lon * k - cx + w / 2) * sc, (cy + h / 2 - lat) * sc)
    view = (cx - w / 2) / k, cy - h / 2, (cx + w / 2) / k, cy + h / 2
    paths = []
    for code, d in FR.items():
        b = d["bb"]
        if b[2] < view[0] or b[0] > view[2] or b[3] < view[1] or b[1] > view[3]:
            continue
        dd = ""
        for r in d["p"]:
            pts = dp([P(x, y) for x, y in r], 1.2)
            if len(pts) < 4:
                continue
            q = [(round(x), round(y)) for x, y in pts]
            dd += f"M{q[0][0]} {q[0][1]}" + "".join(f"l{x - a} {y - b}" for (a, b), (x, y) in zip(q, q[1:]) if (x, y) != (a, b)) + "z"
        if dd:
            paths.append(f'<path{" class=on" if d["nom"] == dep else ""} d="{dd}"><title>{e(d["nom"])}</title></path>')
    return P, "".join(paths), round(h * sc)


def carte(cols, FR, dep=None):
    """Carte SVG des cols d'une liste."""
    P, deps_svg, haut = fond(cols, FR, dep)
    pins = []
    for c in sorted(cols, key=lambda c: -c["lat"]):
        x, y = P(c["lon"], c["lat"])
        pins.append(f'<a href="/cols/{url(c)}/" data-i="{c["id"]}" aria-label="{e(c["nom"])}, {sp(c["altitude"])} m"><circle class="hit" cx="{x:.0f}" cy="{y:.0f}" r="26"/><circle class="pin" cx="{x:.0f}" cy="{y:.0f}" r="13"/></a>')
    return (f'<div class="mw"><svg class="fr" viewBox="0 0 1000 {haut}" role="group" aria-label="Carte des cols"><g class="deps" aria-hidden="true">{deps_svg}</g><g class="pins">{"".join(pins)}</g><g class="cl"></g></svg>'
            '<div class="zc js-only" role="group" aria-label="Zoom de la carte"><button type="button" data-z="1" aria-label="Zoomer">+</button><button type="button" data-z="-1" aria-label="Dézoomer" disabled>−</button></div></div>'
            '<p class="src">Fond : départements © IGN, Admin Express (Licence Ouverte 2.0). Choisis un point pour voir le col, une pastille pour zoomer.<span class="cg-only"> En vert, tes cols grimpés.</span></p>')


def list_page(path, title, h1, intro, crumbs, cols, all_cols, tours, depmap, FR, massif=None, dep=None, liens="", carnet=""):
    year = min((p["annee"] for t in tours.values() if t for p in [t.get("programme"), (t.get("femmes") or {}).get("programme")] if p), default=None)
    rows = []
    for c in sorted(cols, key=lambda c: -c["altitude"]):
        t = tours[c["id"]] or {}
        hommes = (t.get("programme") or {}).get("annee") == year
        femmes = ((t.get("femmes") or {}).get("programme") or {}).get("annee") == year
        badge = "Tour" if hommes else "Tour Femmes" if femmes else ""
        fl = sorted({str(lvl(c, v)) for v in c["versants"]}) + (["tour"] if badge else [])
        q = norm(" ".join([c["nom"], c["departement"], c["massif"]] + [v["depart"] for v in c["versants"]]))
        vl = "".join(
            f'<span class="vl"><span><b style="color:var(--ink)">{e(v["depart"])}</b> {fr(v["longueur"])}\u00a0km à {fr(v["pente"])}\u00a0% · {LVL[lvl(c, v)].replace(" ", "\u00a0")}</span><i aria-hidden="true">'
            + "".join(f'<i style="height:{max(12, min(100, g / 12 * 100)):.0f}%;background:{color(g)}"></i>' for g in v["pentesKm"]) + "</i></span>" for v in c["versants"])
        rows.append(f'<li class="card" data-i="{c["id"]}" data-m="{e(c["massif"])}" data-q="{e(q)}" data-f="{" ".join(fl)}" data-nv="{len(c["versants"])}" data-nom="{e(c["nom"])}" data-alt="{c["altitude"]}" '
                    f'data-dur="{max(fiets(c, v) for v in c["versants"]):.2f}" data-pente="{max(v["pente"] for v in c["versants"])}" data-long="{max(v["longueur"] for v in c["versants"])}">'
                    f'<a href="/cols/{url(c)}/"><span class="mb" aria-hidden="true"><b>{sp(c["altitude"])} m</b></span><span class="cb"><span><b class="big">{e(c["nom"])}</b>'
                    + (f'<span class="badge">{badge} {year}</span>' if badge else "") + f'</span><span class="where">{e(c["massif"])} · {e(c["departement"])}</span>{vl}</span></a></li>')
    nv = sum(len(c["versants"]) for c in cols)
    # Navigation : massifs, puis départements du massif choisi
    if massif:
        subs = [(d, f"/cols/{slug(massif)}/{slug(d)}/", n) for (m, d), n in depmap.items() if m == massif]
        nav = [("Tout le massif", f"/cols/{slug(massif)}/", sum(c["massif"] == massif for c in all_cols), dep is None)] + [(d, u, n, d == dep) for d, u, n in subs] if subs else []
        top = [("Tous", "/cols/", len(all_cols), False)] + [(m, f"/cols/{slug(m)}/", sum(c["massif"] == m for c in all_cols), m == massif) for m in MASSIFS]
    else:
        nav = []
        top = [("Tous", "/cols/", len(all_cols), True)] + [(m, f"/cols/{slug(m)}/", sum(c["massif"] == m for c in all_cols), False) for m in MASSIFS]
    link = lambda x: f'<a href="{x[1]}"{" aria-current=page" if x[3] else ""}>{e(x[0])} <span>{x[2]}</span></a>'
    fil = f'<nav class="row" aria-label="Massifs">{"".join(map(link, top))}</nav>'
    if nav:
        fil += f'<nav class="row" aria-label="Départements">{"".join(map(link, nav))}</nav>'
    filtres = ('<div class="row js-only" role="group" aria-label="Filtres"><select id="dif" aria-label="Difficulté" autocomplete="off"><option value="">Difficulté</option>'
            + "".join(f'<option value="{i}">{x}</option>' for i, x in enumerate(LVL)) + "</select>")
    filtres += (f'<button type="button" data-f="tour" aria-pressed="false">Tours {year}</button>' if year else "") + '<button type="button" class="cg-only" data-f="ag" aria-pressed="false">À grimper</button></div>'
    plus = f'<div id="plus">{carnet}{liens}</div>\n' if carnet or liens else ""
    body = f"""<section class="hero">{MNT}<div class="w">{crumb_html(crumbs) if len(crumbs) > 1 else ""}<h1 class="big" style="color:var(--deep)">{e(h1)}</h1>
<div class="intro"><p class="lede">{intro}</p>
<label class="search js-only"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input id="q" type="search" placeholder="Col, ville ou département" aria-label="Chercher un col" autocomplete="off"></label></div></div></section>
<main class="w"><div class="liste"><div class="fil">{fil}</div>
<div class="outils">{filtres}
<div class="bar js-only"><label>Trier par <select id="tri" autocomplete="off"><option value="alt">Altitude</option><option value="dur">Difficulté</option><option value="pente">Pente</option><option value="long">Longueur</option><option value="nom">Nom</option></select></label>
<div class="seg" role="group" aria-label="Affichage"><button type="button" data-v="liste" aria-pressed="true">Liste</button><button type="button" data-v="carte" aria-pressed="false">Carte</button></div></div></div>
{plus}<p id="nb" aria-live="polite">{len(cols)} col{"s" if len(cols) > 1 else ""}, {nv} versants</p>
<div class="res"><div class="lst"><p id="zone" hidden><span></span> · <button type="button">Voir tous les cols</button></p><ul id="cols">{"".join(rows)}</ul>
<div id="vide" class="card" hidden><b class="big" style="font-size:26px">Aucun col dans le peloton</b><p>Essaie un autre nom, ou retire un filtre.</p><button id="raz" type="button">Tout effacer</button></div></div>
<div id="carte" class="card">{carte(cols, FR, dep)}<ul id="pop" hidden></ul></div></div></div>
<p class="src">Altitudes : Wikipédia. Profils calculés par Le Col du jour (routes © contributeurs <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, altitudes IGN). Le petit profil montre la pente kilomètre par kilomètre. Difficulté : indice FIETS de chaque versant (moins de 5 : accessible ; de 5 à 9 : costaud ; 9 et plus : très dur). « Tour {year} » : parcours annoncé par ASO, l'organisateur.</p>
<section class="yel"><div><h2 class="big">Et de profil, tu les reconnaîtrais ?</h2><p>Chaque jour, un col de France à deviner d'après son profil.</p></div><a href="/">Jouer au Col du jour</a></section></main>"""
    desc = re.sub("<[^>]+>", "", intro)
    return page(path, title, desc[:160], CSS_CARNET + CSS_LIST, body, crumbs, ["/carnet.js", "/cols/liste.js"], image=(image_liste(path), f"{h1} : profils, pentes et GPX"))


ENCART = f"""<details class="card tc cg-only" id="tc"><summary><h2 class="big">Tes cols grimpés</h2><span><b class="big" id="tcN"></b> <span id="tcT"></span></span>{CHEV}</summary><div id="tcC"></div><div class="two"><a class="b1" href="/cols/grimpes/">Voir mes cols</a><a class="b2" href="/cols/grimpes/#cocher">En cocher d'autres</a></div><a class="li res1 app-only" href="/cols/grimpes/#restaurer"><i aria-hidden="true">{RESTAURER}</i><span><b>Restaurer une sauvegarde</b></span></a></details>
<div class="card inv0 js-only"><a class="li" href="/cols/grimpes/#cocher"><i aria-hidden="true">{COCHE}</i><span><b class="big">Tu grimpes aussi en vrai ?</b>Coche les cols déjà à ton palmarès.</span></a><a class="li res1 app-only" href="/cols/grimpes/#restaurer"><i aria-hidden="true">{RESTAURER}</i><span><b>Restaurer une sauvegarde</b></span></a></div>"""


def grimpes_page(cols, FR):
    """Page « Tes cols grimpés » (cols/grimpes.js), hors des moteurs : tout y vient du stockage du visiteur.
    Une sauvegarde ouverte par son lien (#s=…) est rangée et retirée de l'adresse avant le chargement de la mesure d'audience."""
    P, deps_svg, haut = fond(cols, FR)
    points = "".join(f'<circle data-i="{c["id"]}" cx="{x:.0f}" cy="{y:.0f}" r="6"/>' for c in cols for x, y in [P(c["lon"], c["lat"])])
    lignes = lambda m: "".join(
        f'<label data-u="/cols/{url(c)}/" data-q="{e(norm(" ".join([c["nom"], c["departement"]] + [v["depart"] for v in c["versants"]])))}"><input type="checkbox" value="{c["id"]}" data-num="{c["num"]}" data-a="{c["altitude"]}" data-dp="{min(v["denivele"] for v in c["versants"])}">'
        f'<span><b>{e(c["nom"])}</b><small>{sp(c["altitude"])} m · {e(c["departement"])}</small></span></label>' for c in sorted(cols, key=lambda c: -c["altitude"]) if c["massif"] == m)
    body = f"""<main class="w">{crumb_html([("Les cols", "/cols/"), ("Tes cols grimpés", "/cols/grimpes/")])}
<h1 class="big" id="titre">Tes cols grimpés</h1><p class="nojs">Cette page a besoin de JavaScript pour retrouver tes cols.</p>
<div id="cocher" hidden><div class="ck"><label class="search"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input id="q" type="search" placeholder="Col, ville ou département" aria-label="Chercher un col à cocher" autocomplete="off"></label>
<div class="row" id="fm" role="group" aria-label="Massifs"><button type="button" data-m="" aria-pressed="true">Tous</button>{"".join(f'<button type="button" data-m="{m}" aria-pressed="false">{m}</button>' for m in MASSIFS)}</div></div>
{"".join(f'<section data-m="{m}"><h2 class="big">{m}<span></span></h2><div>{lignes(m)}</div></section>' for m in MASSIFS)}
<div class="card" id="rien" hidden><b class="big">Ce col n'est pas encore dans la base</b><p>Dis-nous lequel, on l'ajoutera peut-être à la prochaine étape.</p><a class="b2" id="manque" href="mailto:bonjour@kevinmassaloup.fr?subject=Il%20manque%20un%20col">Il manque un col ? Dis-le-nous</a></div>
<div class="dn"><div aria-live="polite"><b class="big" id="cN"></b><span id="cT"></span></div><a class="b1" href="#moi">Terminé</a></div></div>
<div id="lien" hidden><div id="lC"></div><section class="card sv"><h2 class="big" id="lIci" hidden>Ici, dans Safari</h2><button type="button" class="b1" id="ici">Restaurer ici</button><small>Rien ne s'efface : tes cols s'ajoutent à ceux déjà cochés.</small></section>
<section class="card sv" id="lApp" hidden><h2 class="big">Dans l'appli</h2><ol class="ste"><li><b>Copie ta sauvegarde</b><button type="button" class="b2" id="copier">Copier</button></li><li><b>Ouvre l'appli</b><span>Onglet « Les cols ».</span></li><li><b>Appuie sur « Restaurer une sauvegarde »</b><span>En haut de la page, puis colle.</span></li></ol>
<div class="app"><i aria-hidden="true"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="2.5" width="12" height="19" rx="3"/><path d="M12 7.5v6M9.2 11l2.8 2.8 2.8-2.8M10.5 18h3"/></svg></i><p><b class="big">Pas encore l'appli ?</b>Dans le menu de Safari, choisis Partager {SHARE}, puis « Sur l'écran d'accueil ».</p></div></section></div>
<div id="moi" hidden><section class="card bil" id="plein"><div class="cap"><b class="big" id="k"></b><span id="u"></span></div><div class="in"><div id="tt"></div><svg class="mp" viewBox="60 40 940 {haut - 62}" role="img" aria-label="Carte de France de tes cols grimpés">{deps_svg}<g>{points}</g></svg><div class="fg" id="fg"></div><div class="two"><button type="button" class="b1" id="partager">{SHARE}Partager</button><a class="b2" href="#cocher">En cocher d'autres</a></div></div></section>
<section class="card inv0" id="vide"><a class="li" href="#cocher"><i aria-hidden="true">{COCHE}</i><span><b class="big">Et toi, combien de cols ?</b>Coche les cols déjà à ton palmarès.</span></a><button type="button" class="li res1" data-restaurer><i aria-hidden="true">{RESTAURER}</i><span><b>Restaurer une sauvegarde</b></span></button></section>
<section id="parMassif"><h2 class="lab">Massif par massif</h2><div class="card" id="ms"></div><p id="reste"></p></section>
<section class="card sv" id="sauvegarde"><h2 class="big">Ta sauvegarde</h2><p id="rap" hidden></p><p>Un lien pour retrouver tes cols, tes stats et tes badges sur un autre appareil ou dans l'appli.</p><div class="two"><button type="button" class="b1" id="sauver">Sauvegarder</button><button type="button" class="b2" data-restaurer>Restaurer</button></div><small id="saf">Si tu ne passes pas pendant une semaine, Safari peut effacer tes cols, tes stats et tes badges.</small></section></div>
<span id="restaurer"></span>
<section class="yel"><div><h2 class="big">Et de profil, tu les reconnaîtrais&nbsp;?</h2><p>Chaque jour, un col de France à deviner d'après son profil.</p></div><a href="/">Jouer au Col du jour</a></section></main>
<dialog id="dImg" aria-labelledby="hImg"><div><h2 class="big" id="hImg" tabindex="-1" autofocus>Ton image à partager</h2><img id="im" alt="Carte de France de tes cols grimpés, avec leur nombre et ton meilleur titre"><button type="button" class="b1" id="envImg">{SHARE}<span>Partager</span></button><button type="button" class="fer" data-fermer>Fermer</button></div></dialog>
<dialog id="dSauv" aria-labelledby="hSauv"><div><h2 class="big" id="hSauv" tabindex="-1" autofocus>Sauvegarde tes cols</h2><p>Tes cols, tes stats et tes badges sont conservés sur cet appareil, sans compte à créer. Avec un simple lien, tu les retrouves sur un autre appareil ou dans l'appli.</p><ol class="ste"><li><b>Envoie-toi le lien</b><span>Par message, par mail ou dans tes notes.</span></li><li><b>Ouvre-le quand tu en as besoin</b><span>Cherche « Col du jour » dans tes messages.</span></li><li><b>Tout est de retour</b><span id="dT"></span></li></ol><button type="button" class="b1" id="envoyer">{SHARE}<span id="envLab"></span></button><p class="sm">Refais une sauvegarde quand tu ajoutes des cols.</p><button type="button" class="fer" data-fermer>Fermer</button></div></dialog>
<dialog id="dRes" aria-labelledby="hRes"><div><h2 class="big" id="hRes" tabindex="-1" autofocus>Restaurer une sauvegarde</h2><div id="rForm"><p>Retrouve le message « Ma sauvegarde Le Col du jour », copie-le et colle-le ici.</p><textarea id="rl" rows="3" aria-label="Message ou lien de sauvegarde" placeholder="https://lecoldujour.fr/cols/grimpes/#s=…"></textarea><p id="re" role="alert" hidden>Ce texte ne contient pas de sauvegarde complète. Copie le message entier et réessaie.</p><div class="two"><button type="button" class="b2" id="coller">Coller</button><button type="button" class="b1" id="lireLien">Continuer</button></div></div><div id="rOk" hidden><div id="rC"></div><button type="button" class="b1" id="rGo">Tout restaurer</button><p class="sm">Rien ne s'efface : tes cols s'ajoutent à ceux déjà cochés.</p></div><button type="button" class="fer" data-fermer>Fermer</button></div></dialog>"""
    tete = """<script>if(location.hash.startsWith("#s=")){try{sessionStorage.setItem("cdj-lien",location.hash)}catch(e){}history.replaceState(null,"",location.pathname)}</script>
<meta name="robots" content="noindex">"""
    return page("/cols/grimpes/", "Tes cols grimpés | Le Col du jour", "Coche les cols de France que tu as grimpés, gagne des titres par massif et partage ta carte.", CSS_CARNET + CSS_GRIMPES, body,
                [("Les cols", "/cols/"), ("Tes cols grimpés", "/cols/grimpes/")], ["/carnet.js", "/cols/grimpes.js"], "\n" + tete, ("/apercus/cols.jpg", "Les cols de France : profils, pentes et GPX"))


def profil_svg(c, v, bas, haut):
    """Profil statique d'une montée, une bande de couleur par kilomètre, entre les altitudes bas et haut."""
    L, z, bandes = v["longueur"], v["altitudeDepart"], ""
    for i, g in enumerate(v["pentesKm"]):
        x1 = min(i + 1, L)
        z1 = c["altitude"] if i == len(v["pentesKm"]) - 1 else z + g * 10
        bandes += f'<path style="fill:{color(g)}" d="M{i * 100} {haut - bas}V{haut - z:.0f}L{x1 * 100:.0f} {haut - z1:.0f}V{haut - bas}Z"/>'
        z = z1
    return f'<svg viewBox="0 0 {L * 100:.0f} {haut - bas}" preserveAspectRatio="none" aria-hidden="true">{bandes}</svg>'


def montees_de(p):
    """Montées d'un parcours, dans l'ordre : toutes à la suite, ou réparties par étape."""
    return p["montees"] if "montees" in p else [m for s in p["etapes"] for m in s["montees"]]


def parcours_liens(c, parcours):
    """Liens de la fiche d'un col vers les parcours qui l'empruntent."""
    ids = {v["id"] for v in c["versants"]}
    liens = [f'<a href="/cols/{cle}/">{e(p["nom"])} {p["annee"]}</a>' for cle, p in parcours.items()
             if any(m.get("versant") in ids for m in montees_de(p)) or any(s.get("arrivee") == c["id"] for s in p.get("etapes", []))]
    return f'<p class="parc">Voir tous les cols : {", ".join(liens)}</p>' if liens else ""


def annonce(m):
    """Chiffres de la course : « 15,9 km à 7 % »."""
    return " km à ".join(fr(x).removesuffix(",0") for x in m["annonce"]) + "\u00a0%"


def montee_carte(i, c, v, m, P):
    """Grande carte d'une montée : profil, chiffres, point d'eau et lien vers la fiche."""
    k, eau = v["pentesKm"], P[v["id"]]["eau"]
    figs = [(f"{fr(v['longueur'])} km", "longueur"), (f"{fr(v['pente'])} %", "pente moy."), (f"{sp(v['denivele'])} m", "D+"), (f"{fr(max(k))} %", "pire km")]
    dernier = f"Dernier point d'eau repéré : {'au départ' if eau[-1][0] < .3 else 'km ' + fr(eau[-1][0])}." if eau else "Aucun point d'eau repéré sur la montée : pars avec les bidons pleins."
    return f"""<li class="card mt" id="{url(c)}"><header><span class="mb" aria-hidden="true"><b>{sp(c["altitude"])} m</b></span><div><h2 class="big">{i}. {e(c["nom"])}</h2><p>Depuis {e(v["depart"])} · {LVL[lvl(c, v)]}</p></div></header>
<figure class="pf">{profil_svg(c, v, v["altitudeDepart"] - 80, c["altitude"])}<figcaption><span>{e(v["depart"])}, {sp(v["altitudeDepart"])} m</span><span>Sommet, {sp(c["altitude"])} m</span></figcaption></figure>
<div class="g"><div class="figs">{"".join(f'<div><b class="big">{a}</b><span>{b}</span></div>' for a, b in figs)}</div>
<p>Le kilomètre le plus dur est le {nth(k.index(max(k)) + 1)}. {dernier}</p>
<p class="src">Annoncé pour la course : {annonce(m)}.{" " + e(m["note"]) if "note" in m else ""}</p>
<a class="go" href="{fiche(c, v)}">Carte, GPX et météo de la montée</a></div></li>"""


def fiche(c, v):
    """Adresse d'un versant sur la fiche de son col."""
    return f'/cols/{url(c)}/#{v["id"][len(c["id"]) + 1:]}'


def etape_carte(s, trouve):
    """Carte d'une étape : ses montées dans l'ordre, avec leur profil et leur fiche quand le col est dans la base."""
    lignes = []
    for m in s["montees"]:
        sommet = (f', sommet au km\u00a0{fr(m["km"]).removesuffix(",0")}' if "km" in m else "") + (f'. {e(m["note"])}' if "note" in m else "")
        if "versant" in m:
            c, v = trouve[m["versant"]]
            lignes.append(f'<li id="{url(c)}"><a href="{fiche(c, v)}">{profil_svg(c, v, v["altitudeDepart"] - 80, c["altitude"])}<span><b class="big">{e(c["nom"])}</b>{" <em>deux passages</em>" if m.get("fois") == 2 else ""}'
                          f'<span>Depuis {e(v["depart"])} : {fr(v["longueur"])}\u00a0km à {fr(v["pente"])}\u00a0% · {LVL[lvl(c, v)].replace(" ", "\u00a0")}</span><small>Course : {annonce(m)}{sommet}</small></span></a></li>')
        else:
            km, pente = annonce(m).split(" à ")
            voir = f' <a href="{fiche(*trouve[m["fiche"]])}">Voir la fiche</a>' if "fiche" in m else ""
            lignes.append(f'<li class="sf"><i class="big">{km}<br>à {pente}</i><span><b class="big">{e(m["nom"])}</b><small>Chiffres de la course{sommet}{voir}</small></span></li>')
    lien = f' <a href="{s["lien"][1]}">{e(s["lien"][0])}</a>' if "lien" in s else ""
    return f"""<section class="card et" id="etape-{s["n"]}" aria-labelledby="e{s["n"]}"><header><p>{nth(s["n"])} étape · {jour(s["date"]).rsplit(" ", 1)[0]} · {s["distance"]} km</p><h2 id="e{s["n"]}" class="big">{e(s["trajet"])}</h2><p>{e(s["texte"])}{lien}</p></header>
<ol>{"".join(lignes)}</ol></section>"""


def parcours_page(cle, parcours, cols, P):
    """Page d'un parcours (data/parcours.json) : ses montées dans l'ordre, du côté où passe la course."""
    p, path = parcours[cle], f"/cols/{cle}/"
    trouve = {v["id"]: (c, v) for c in cols for v in c["versants"]}
    crumbs = [("Les cols", "/cols/"), (p["nom"], path)]
    if "montees" in p:
        vues = [(i, *trouve[m["versant"]]) for i, m in enumerate(p["montees"], 1)]
        titre, aide = f"Les {len(vues)} montées à la même échelle", "Dans l'ordre du parcours, sans les descentes ni les vallées. Choisis un profil pour voir la montée."
        detail = f'<ol class="mts">{"".join(montee_carte(i, c, v, m, P) for (i, c, v), m in zip(vues, p["montees"]))}</ol>'
    else:
        vues = [(nth(s["n"]), *trouve[m["versant"]]) for s in p["etapes"] for m in s["montees"] if "versant" in m]
        n = len(vues)
        dures = sorted(vues, key=lambda x: -fiets(*x[1:]))[:VUES]
        vues = [x for x in vues if x in dures]
        titre, aide = f"Les {VUES} montées les plus dures" if len(vues) < n else f"{n} montées à la même échelle", "Du pied au sommet, avec le numéro de l'étape. Choisis un profil pour voir la montée."
        detail = '<nav class="row" aria-label="Étapes">' + "".join(f'<a href="#etape-{s["n"]}">{nth(s["n"])} étape <span>{jour(s["date"]).split(" ", 1)[1].rsplit(" ", 1)[0]}</span></a>' for s in p["etapes"]) + "</nav>"
        detail += "".join(etape_carte(s, trouve) for s in p["etapes"])
    bas, haut = min(v["altitudeDepart"] for _, _, v in vues) - 150, max(c["altitude"] for _, c, _ in vues)
    vue = "".join(f'<li style="flex:{v["longueur"]} 1 0"><a href="#{url(c)}" aria-label="{n}{" étape" if "etapes" in p else "."} {e(c["nom"])}">{profil_svg(c, v, bas, haut)}<b class="big">{n}</b><span>{e(c["nom"])}</span></a></li>' for n, c, v in vues)
    fin = [trouve[i][1] for i in p["cle"]["versants"]]
    texte = p["cle"]["texte"].format(km=fr(sum(v["longueur"] for v in fin)), d=sp(sum(v["denivele"] for v in fin)))
    reperes = '<ul class="chips">' + "".join(f'<li class="tag">{e(x)}</li>' for x in p["reperes"]) + "</ul>" if "reperes" in p else ""
    onglets = "".join(f'<a href="/cols/{k}/"{" aria-current=page" if k == cle else ""}>{e(x["court"])}</a>' for k, x in parcours.items())
    aussi = "".join(f'<section class="card box"{f' id="{x["id"]}"' if "id" in x else ""}><h2 class="big">{e(x["titre"])}</h2><p>{e(x["texte"])}</p>'
                    + "".join(f'<a class="go" href="{u}">{e(t)}</a>' for t, u in x["liens"]) + "</section>" for x in p["aussi"])
    body = f"""<section class="hero">{MNT}<div class="w">{crumb_html(crumbs)}<h1 class="big">{e(p["h1"])}</h1>
<div class="intro"><p class="lede">{e(p["intro"])}</p>{reperes}</div></div></section>
<main class="w"><nav class="row onglets" aria-label="Parcours {p["annee"]}">{onglets}</nav>
<section class="card vue" aria-labelledby="vue"><h2 id="vue" class="big">{titre}</h2><p>{aide}</p><ol>{vue}</ol>{LEG}</section>
<section class="yel"><div><h2 class="big">Et sans le nom, tu les reconnaîtrais&nbsp;?</h2><p>Chaque jour, un col de France à deviner d'après son profil.</p></div><a href="/">Jouer au Col du jour</a></section>
<section class="txt" aria-labelledby="fin"><h2 id="fin" class="big">{e(p["cle"]["titre"])}</h2><p>{e(texte)}</p></section>
{detail}
<div class="aussi">{aussi}</div>
<p class="src">Page indépendante, sans lien avec l'organisateur. {e(p["infos"])} : <a href="{e(p["officiel"])}">site officiel</a>.</p>
<p class="src">{", ".join(f'<a href="{e(u)}">{e(n)}</a>' for n, u in p["sources"])}. {e(p["reste"]) + " " if "reste" in p else ""}Profils calculés par Le Col du jour : routes © contributeurs <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, altitudes IGN. {"Eau relevée à moins de 150 m de la route, non vérifiée sur place. " if "montees" in p else ""}Nos chiffres diffèrent de ceux de la course quand le point de départ n'est pas le même.</p></main>"""
    return page(path, p["titre"], p["intro"] + " Le profil de chaque col, kilomètre par kilomètre.", CSS_PARCOURS, body, crumbs, image=(f"/apercus/{cle}.jpg", p["h1"]))


def main():
    calendrier.main()
    data = json.loads((ROOT / "data/cols.json").read_text())
    cols, today = data["cols"], date.today().isoformat()
    P = json.loads((ROOT / "data/pratique.json").read_text())
    H = json.loads((ROOT / "data/sommets.json").read_text())
    X = json.loads((ROOT / "data/textes.json").read_text())
    FR = json.loads((ROOT / "data/france.json").read_text())
    parcours = json.loads((ROOT / "data/parcours.json").read_text())
    assert all(c["id"] in X for c in cols), "texte de présentation manquant dans data/textes.json"
    tours = {c["id"]: json.loads((ROOT / "data/versants" / f"{c['versants'][0]['id']}.json").read_text()).get("tour") for c in cols}
    urls = [url(c) for c in cols]
    assert len(set(urls)) == len(urls) and not set(urls) & ({slug(m) for m in MASSIFS} | {"grimpes"}), "adresse de col en double ou en conflit avec un massif"
    assert {c["massif"] for c in cols} <= set(MASSIFS), "massif inconnu : l'ajouter à DE"
    depmap = departements(cols)
    out = ROOT / "cols"
    for p in out.iterdir():
        if p.is_dir():
            shutil.rmtree(p)
    pages = {}
    nv = sum(len(c["versants"]) for c in cols)
    pages["/cols/"] = list_page("/cols/", "Les cols de France : profils, pentes et GPX | Le Col du jour", "Les cols de France",
                                f"{len(cols)} montées et leurs {nv} versants, mesurés kilomètre par kilomètre. Choisis ton massif ou cherche ta prochaine sortie.",
                                [("Les cols", "/cols/")], cols, cols, tours, depmap, FR,
                                liens=f'<nav class="saison" aria-label="Les parcours de la saison"><b class="big">Au programme en {max(p["annee"] for p in parcours.values())}</b>' + "".join(
                                    f'<a href="/cols/{cle}/">{e(p["court"])}</a>' for cle, p in parcours.items()) + "</nav>", carnet=ENCART)
    for m in MASSIFS:
        mc = [c for c in cols if c["massif"] == m]
        if not mc:
            continue
        alts = [c["altitude"] for c in mc]
        intro = f"{len(mc)} col{'s' if len(mc) > 1 else ''} {DE[m]} mesuré{'s' if len(mc) > 1 else ''} kilomètre par kilomètre" + (f", de {sp(min(alts))} à {sp(max(alts))} m d'altitude." if len(mc) > 1 else f", à {sp(alts[0])} m d'altitude.")
        pages[f"/cols/{slug(m)}/"] = list_page(f"/cols/{slug(m)}/", f"Les cols {DE[m]} : profils, pentes et GPX | Le Col du jour", f"Les cols {DE[m]}", intro,
                                               [("Les cols", "/cols/"), (m, f"/cols/{slug(m)}/")], mc, cols, tours, depmap, FR, massif=m)
        for (mm, d), n in depmap.items():
            if mm != m:
                continue
            dc = [c for c in mc if d in deps(c)]
            alts = [c["altitude"] for c in dc]
            assert d in DEP, f"préposition du département {d} à ajouter à DEP"
            label = DEP[d] + d
            pages[f"/cols/{slug(m)}/{slug(d)}/"] = list_page(f"/cols/{slug(m)}/{slug(d)}/", f"Les cols {label} : profils, pentes et GPX | Le Col du jour", f"Les cols {label}",
                                                             f"{len(dc)} cols {label} mesurés kilomètre par kilomètre, de {sp(min(alts))} à {sp(max(alts))} m d'altitude.",
                                                             [("Les cols", "/cols/"), (m, f"/cols/{slug(m)}/"), (d, f"/cols/{slug(m)}/{slug(d)}/")], dc, cols, tours, depmap, FR, massif=m, dep=d)
    for c in cols:
        pages[f"/cols/{url(c)}/"] = col_page(c, cols, tours, depmap, today, P, X, H, parcours)
    for cle in parcours:
        pages[f"/cols/{cle}/"] = parcours_page(cle, parcours, cols, P)
    urls = ["/"] + list(pages) + ["/mentions-legales.html"]
    pages["/cols/grimpes/"] = grimpes_page(cols, FR)  # hors du plan du site
    for p, html in pages.items():
        f = ROOT / p.strip("/") / "index.html"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(EXTERNE.sub(r'<a target="_blank" rel="noopener" \1', html))
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{data['miseAJour']}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    print(f"{len(pages)} pages générées")


if __name__ == "__main__":
    main()
