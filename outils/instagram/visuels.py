"""Images fixes du Col du jour : story « question » du jour, story « réponse » de la veille
et carrousel « Les cols de la semaine » publié le lundi.

Les stories fixes servent de secours si Instagram refuse les stories vidéo (videos.py), qui reprennent ces gabarits.

Tout vient des données du site (data/cols.json, data/calendrier.json, data/textes.json) et des polices de fonts/.
Le rendu en JPEG (seul format d'image accepté par l'API Instagram) passe par Chromium (paquet playwright).
"""
import datetime
import html
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "outils"))
from pages import url as adresse  # noqa: E402  (même adresse de page col que le site)

COLS = json.loads((RACINE / "data/cols.json").read_text())["cols"]
CAL = json.loads((RACINE / "data/calendrier.json").read_text())
TEXTES = json.loads((RACINE / "data/textes.json").read_text())
VERSANTS = {v["id"]: (c, v) for c in COLS for v in c["versants"]}
DEBUT = datetime.date.fromisoformat(CAL["debut"])
JOURS = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()


def numero(jour):
    """Numéro du col du jour, comme sur le site (n°1 = jour de « debut »)."""
    return (jour - DEBUT).days + 1


def col_du_jour(jour):
    return VERSANTS[CAL["versants"][(numero(jour) - 1) % len(CAL["versants"])]]


def virgule(x):
    return f"{x:.1f}".replace(".", ",")


def milliers(x):
    return f"{x:,}".replace(",", "\u00a0")


def date_fr(jour):
    return f"{JOURS[jour.weekday()]} {jour.day}{'er' if jour.day == 1 else ''} {MOIS[jour.month - 1]}"


def teinte(g, sombre=False):
    """Mêmes couleurs de pente que le profil du site."""
    if g >= 10:
        return "#6b0f0a" if sombre else "#222"
    return "#4aa3e0" if g < 4 else "#f2c200" if g < 6 else "#f07a1a" if g < 8 else "#d8261c"


def profil(v, larg, haut, sombre=False, etiquettes=True):
    """Profil en SVG : une bande par kilomètre, colorée selon sa pente."""
    pentes = v["pentesKm"]
    alt = [v["altitudeDepart"]]
    for i, g in enumerate(pentes):
        alt.append(alt[-1] + g * 10 * min(1, v["longueur"] - i))
    bas = min(alt) - (max(alt) - min(alt)) * .12
    y = lambda a: haut - (a - bas) / (max(alt) - bas) * (haut - 10)
    pas = larg / len(pentes)
    bord = "#13202c" if sombre else "#fff"
    svg = ""
    for i, g in enumerate(pentes):
        x0, x1 = i * pas, (i + 1) * pas
        svg += (f'<path d="M{x0:.1f} {haut} L{x0:.1f} {y(alt[i]):.1f} L{x1:.1f} {y(alt[i + 1]):.1f} L{x1:.1f} {haut}Z" '
                f'fill="{teinte(g, sombre)}" stroke="{bord}" stroke-width="2"/>')
        if etiquettes and haut - y(alt[i]) > 50 and pas > 26:
            svg += (f'<text x="{(x0 + x1) / 2:.1f}" y="{haut - 14}" text-anchor="middle" font-family="Barlow Condensed" '
                    f'font-weight="700" font-size="{min(30, pas * .55):.0f}" fill="#fff">{round(g)}</text>')
    points = " ".join(f"{i * pas:.1f},{y(a):.1f}" for i, a in enumerate(alt))
    svg += f'<polyline points="{points}" fill="none" stroke="{"#eef3f7" if sombre else "#13202c"}" stroke-width="5" stroke-linejoin="round"/>'
    return f'<svg width="{larg}" height="{haut}" viewBox="0 0 {larg} {haut}">{svg}</svg>'


POLICES = RACINE.as_uri() + "/fonts/"
CSS = f"""@font-face{{font-family:Barlow;font-weight:400;src:url({POLICES}barlow-400.woff2)}}
@font-face{{font-family:Barlow;font-weight:600;src:url({POLICES}barlow-600.woff2)}}
@font-face{{font-family:Barlow;font-weight:700;src:url({POLICES}barlow-700.woff2)}}
@font-face{{font-family:"Barlow Condensed";font-weight:700;src:url({POLICES}barlow-condensed-700.woff2)}}
@font-face{{font-family:"Barlow Condensed";font-weight:800;font-style:italic;src:url({POLICES}barlow-condensed-800-italic.woff2)}}
*{{box-sizing:border-box;margin:0}}body{{width:1080px;height:1920px;overflow:hidden;font-family:Barlow;color:#13202c}}
.big{{font:italic 800 1em "Barlow Condensed";letter-spacing:-.01em;line-height:.95}}
.borne{{width:96px;height:126px;background:#fff;border-radius:999px 999px 26px 26px;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 8px 0 rgba(0,0,0,.18);flex:none}}
.borne i{{height:46px;background:#ffd100}}.borne b{{flex:1;display:grid;place-items:center;font:700 30px "Barlow Condensed"}}
.ciel{{position:relative;height:1920px;padding:260px 64px 0;background:linear-gradient(#7cc4ec,#dff2fb)}}
.carte{{position:relative;z-index:1;margin-top:60px;padding:54px 46px 44px;background:#fff;border-radius:36px;box-shadow:0 20px 50px -20px rgba(19,32,44,.45)}}
.appel{{position:relative;z-index:1;margin:56px auto 0;width:max-content;padding:16px 36px;background:#ffd100;border-radius:20px;box-shadow:0 8px 0 rgba(0,0,0,.15)}}
.nuit{{position:relative;height:1920px;padding:250px 64px 0;background:#13202c;color:#eef3f7}}
.gris{{font:600 38px Barlow;color:#9fb0bf}}"""
MONTAGNES = """<svg viewBox="0 0 1200 170" preserveAspectRatio="none" style="position:absolute;left:0;bottom:0;width:100%;height:300px">
<path d="M0 140 L160 85 L280 125 L420 70 L560 130 L700 80 L860 135 L1000 90 L1200 130 V170 H0Z" fill="#7fa8c4"/>
<path d="M420 70 L452 92 L430 95 L405 82Z M1000 90 L1030 108 L1008 110 L988 100Z" fill="#fff" opacity=".85"/>
<path d="M0 160 C200 120 330 118 480 145 S820 120 1000 140 S1150 150 1200 145 V170 H0Z" fill="#3d6f93"/></svg>"""
LEGENDE = "".join(
    f'<span style="display:flex;align-items:center;gap:8px"><i style="width:24px;height:24px;border-radius:6px;background:{c}"></i>{t}</span>'
    for c, t in [("#4aa3e0", "&lt; 4 %"), ("#f2c200", "4-6"), ("#f07a1a", "6-8"), ("#d8261c", "8-10"), ("#222", "&gt; 10")])


def _page(corps):
    return f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{corps}"


def story_question(jour):
    """Profil du col du jour, sans son nom ni son altitude."""
    _, v = col_du_jour(jour)
    return _page(f'''<div class="ciel">{MONTAGNES}
<div style="display:flex;align-items:center;gap:28px"><div class="borne"><i></i><b>n°{numero(jour)}</b></div>
<div><div class="big" style="font-size:84px">Le Col du jour</div><div style="font:600 34px Barlow;color:#3d5568;margin-top:8px">{date_fr(jour).capitalize()}</div></div></div>
<div class="carte"><div class="big" style="font-size:96px">Quel est ce col ?</div>
<div style="font:600 34px Barlow;color:#5a6874;margin:16px 0 40px">{virgule(v["longueur"])} km · {virgule(v["pente"])} % de moyenne</div>
{profil(v, 860, 600)}
<div style="display:flex;gap:20px;margin-top:24px;font:700 26px Barlow;color:#5a6874">{LEGENDE}</div></div>
<div class="appel"><div class="big" style="font-size:56px">À toi de jouer sur lecoldujour.fr</div></div></div>''')


def story_reponse(jour):
    """Réponse du col de « jour », à publier le lendemain matin."""
    c, v = col_du_jour(jour)
    n = numero(jour)
    texte = c["anecdote"] if len(c["anecdote"]) <= 230 else c["resume"]
    nom = html.escape(c["nom"])
    taille = 104 if len(nom) <= 18 else 84 if len(nom) <= 24 else 68
    chiffres = "".join(
        f'<div><div class="big" style="font-size:84px;color:#fff">{a}</div><div style="font:600 28px Barlow;color:#9fb0bf;margin-top:6px">{b}</div></div>'
        for a, b in [(f'{virgule(v["longueur"])} km', "longueur"), (f'{virgule(v["pente"])} %', "moyenne"), (f'{milliers(v["denivele"])} m', "D+")])
    return _page(f'''<div class="nuit">
<div style="font:700 36px Barlow;color:#ffd100;letter-spacing:.08em;text-transform:uppercase">Réponse du col n°{n} · {date_fr(jour)}</div>
<div class="big" style="font-size:{taille}px;margin-top:40px">{nom}</div>
<div class="gris" style="margin-top:18px">{milliers(c["altitude"])} m · depuis {html.escape(v["depart"])} · {html.escape(c["departement"])}</div>
<div style="display:flex;gap:48px;margin-top:50px">{chiffres}</div>
<div style="margin-top:60px">{profil(v, 952, 420, sombre=True, etiquettes=False)}</div>
<div style="margin-top:56px;font:400 38px/1.4 Barlow"><b style="color:#ffd100">Le saviez-vous ?</b> {html.escape(texte)}</div>
<div class="big" style="position:absolute;left:64px;right:64px;bottom:330px;font-size:52px;color:#ffd100">Maillot jaune ou voiture-balai ?<br>Le n°{n + 1} t'attend sur lecoldujour.fr</div></div>''')


def semaine(lundi):
    """Jours de la semaine qui précède « lundi » dont la réponse est sortie (rien avant le n°1)."""
    return [j for j in (lundi - datetime.timedelta(days=7 - i) for i in range(7)) if j >= DEBUT]


def _post(corps):
    return _page(f'<style>body,.ciel{{height:1350px}}.ciel{{padding:80px 64px 0}}</style>{corps}')


def recap_couverture(jours):
    """1re image du carrousel : la liste des cols de la semaine."""
    lignes = ""
    for jour in jours:
        c, v = col_du_jour(jour)
        lignes += f'''<div class="ligne" style="display:flex;align-items:center;gap:26px;padding:16px 0">
<div style="width:120px;font:700 28px Barlow;color:#5a6874">{JOURS[jour.weekday()][:3]}. {jour.day}</div>
<div style="flex:1"><div class="big" style="font-size:46px">{html.escape(c["nom"])}</div>
<div style="font:600 26px Barlow;color:#5a6874;margin-top:2px">depuis {html.escape(v["depart"])}</div></div>
{profil(v, 190, 70, etiquettes=False)}</div>'''
    debut, fin = jours[0], jours[-1]
    periode = f"du {debut.day}{'er' if debut.day == 1 else ''}{'' if debut.month == fin.month else ' ' + MOIS[debut.month - 1]} au {fin.day} {MOIS[fin.month - 1]}"
    return _post(f'''<div class="ciel">{MONTAGNES}
<div style="display:flex;align-items:center;gap:28px"><div class="borne"><i></i><b>{len(jours)}</b></div>
<div><div class="big" style="font-size:92px">Les cols de la semaine</div><div style="font:600 34px Barlow;color:#3d5568;margin-top:8px">{periode.capitalize()}</div></div></div>
<style>.ligne+.ligne{{border-top:2px solid #e3ebf1}}</style>
<div class="carte" style="margin-top:44px;padding:20px 40px 8px">{lignes}</div>
<div class="appel" style="margin-top:40px"><div class="big" style="font-size:50px">Tu en as trouvé combien ?</div></div></div>''')


def accroche(c):
    """Accroche du col : le titre de sa page sans le nom (« Le Galibier, le toit des Alpes du Tour » → « Le toit des Alpes du Tour »)."""
    titre = TEXTES[c["id"]]["titre"].split(", ", 1)[-1]
    return titre[0].upper() + titre[1:]


def recap_col(jour):
    """Une image du carrousel par col de la semaine, avec l'adresse de sa page."""
    c, v = col_du_jour(jour)
    nom = html.escape(c["nom"])
    taille = 110 if len(nom) <= 18 else 88 if len(nom) <= 24 else 70
    lien = f"lecoldujour.fr/cols/{adresse(c)}"
    texte = accroche(c)
    chiffres = "".join(
        f'<div><div class="big" style="font-size:72px">{a}</div><div style="font:600 26px Barlow;color:#5a6874;margin-top:4px">{b}</div></div>'
        for a, b in [(f'{virgule(v["longueur"])} km', "longueur"), (f'{virgule(v["pente"])} %', "moyenne"), (f'{milliers(v["denivele"])} m', "D+"),
                     (f'{virgule(max(v["pentesKm"]))} %', "pire km")])
    return _post(f'''<div class="ciel">{MONTAGNES}
<div style="display:inline-block;padding:10px 22px;background:#13202c;color:#ffd100;border-radius:14px;font:700 30px Barlow;letter-spacing:.06em;text-transform:uppercase">{date_fr(jour)} · col n°{numero(jour)}</div>
<div class="big" style="font-size:{taille}px;margin-top:30px">{nom}</div>
<div class="big" style="font-size:{44 if len(texte) <= 36 else 36}px;margin-top:6px">« {html.escape(texte)} »</div>
<div style="font:600 36px Barlow;color:#3d5568;margin-top:14px">{milliers(c["altitude"])} m · depuis {html.escape(v["depart"])} · {html.escape(c["departement"])}</div>
<div class="carte" style="margin-top:40px;padding:44px 46px 36px">
<div style="display:flex;justify-content:space-between">{chiffres}</div>
<div style="margin-top:36px">{profil(v, 860, 360)}</div></div>
<div class="appel" style="margin-top:44px;text-align:center"><div style="font:700 26px Barlow;letter-spacing:.06em;text-transform:uppercase">Sa fiche</div>
<div class="big" style="font-size:{48 if len(lien) <= 36 else 40}px;margin-top:4px">{lien}</div></div></div>''')


def rendre(pages, dossier, hauteur=1920):
    """Écrit chaque page HTML en JPEG 1080 × hauteur dans « dossier ». pages : {nom de fichier: html}."""
    from playwright.sync_api import sync_playwright
    dossier.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        navigateur = p.chromium.launch()
        onglet = navigateur.new_page(viewport={"width": 1080, "height": hauteur})
        for nom, contenu in pages.items():
            source = dossier / (nom + ".html")
            source.write_text(contenu)
            onglet.goto(source.as_uri())
            onglet.evaluate("document.fonts.ready")
            onglet.screenshot(path=str(dossier / nom), type="jpeg", quality=90)
            source.unlink()
        navigateur.close()
