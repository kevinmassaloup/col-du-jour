"""Icônes de l'appli installée (écran d'accueil iPhone et Android) : la borne au mini profil, même dessin que la photo du compte Instagram.

Une seule image pour toutes les tailles, la borne tenant dans la zone sûre des icônes « maskable » d'Android (cercle de 80 %).
Dépendance : Pillow. À relancer seulement si le dessin change : python3 outils/icones.py
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

RACINE = Path(__file__).resolve().parent.parent
TAILLES = {"apple-touch-icon.png": 180, "icone-192.png": 192, "icone-512.png": 512}

# Dessin dans un carré de 1080, comme la photo Instagram ; K réduit la borne autour de son centre (CX, CY) pour la zone sûre
GRAND, K, CX, CY = 2160, 0.84, 540, 527
CIEL_HAUT, CIEL_BAS = (95, 179, 230), (191, 228, 247)
JAUNE, ENCRE, OMBRE = (255, 209, 0), (19, 32, 44), (19, 32, 44, 64)
# Pentes du mini profil, même code couleur que le jeu (bleu < 4 %, jaune, orange, rouge)
PENTES = [5, 8, 3, 5, 7, 7, 9, 7, 9, 9]
COULEURS = ["#f2c200", "#d8261c", "#4aa3e0", "#f2c200", "#f07a1a", "#f07a1a", "#d8261c", "#f07a1a", "#d8261c", "#d8261c"]


def pt(x, y):
    s = GRAND / 1080
    return ((CX + (x - CX) * K) * s, (CY + (y - CY) * K) * s)


def boite(x0, y0, x1, y1):
    return [*pt(x0, y0), *pt(x1, y1)]


def borne(dy=0):
    """Masque de la borne : demi-cercle de 250 en haut, coins de 34 en bas (gauche 290, haut 120, 500 × 800)"""
    m = Image.new("L", (GRAND, GRAND), 0)
    d = ImageDraw.Draw(m)
    r = 34 * K * GRAND / 1080
    d.ellipse(boite(290, 120 + dy, 790, 620 + dy), fill=255)
    d.rounded_rectangle(boite(290, 370 + dy, 790, 920 + dy), radius=r, fill=255)
    d.rectangle(boite(290, 370 + dy, 790, 500 + dy), fill=255)
    return m


def dessin():
    img = Image.new("RGB", (GRAND, GRAND))
    d = ImageDraw.Draw(img)
    for y in range(GRAND):
        t = y / (GRAND - 1)
        d.line([(0, y), (GRAND, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(CIEL_HAUT, CIEL_BAS)))
    img = img.convert("RGBA")
    ombre = Image.new("RGBA", img.size, OMBRE)
    img = Image.composite(Image.alpha_composite(img, ombre), img, borne(14))
    corps = borne()
    img.paste((255, 255, 255, 255), (0, 0), corps)
    bandeau = Image.new("L", img.size, 0)
    ImageDraw.Draw(bandeau).rectangle(boite(0, 0, 1080, 420), fill=255)
    img.paste(JAUNE + (255,), (0, 0), ImageChops.multiply(corps, bandeau))
    # Mini profil : 380 × 300, posé en (350, 540)
    d = ImageDraw.Draw(img)
    alt = [0]
    for p in PENTES:
        alt.append(alt[-1] + p)
    larg, haut, x0, y0 = 380, 300, 350, 540
    bw = larg / len(PENTES)
    y = lambda a: y0 + haut - 30 - a / alt[-1] * (haut - 50)
    for i, c in enumerate(COULEURS):
        d.polygon([pt(x0 + i * bw + 3, y0 + haut - 3), pt(x0 + i * bw + 3, y(alt[i])), pt(x0 + (i + 1) * bw - 3, y(alt[i + 1])), pt(x0 + (i + 1) * bw - 3, y0 + haut - 3)], fill=c)
    trait = [pt(x0 + i * bw, y(a)) for i, a in enumerate(alt)]
    ep = round(12 * K * GRAND / 1080)
    d.line(trait, fill=ENCRE, width=ep, joint="curve")
    for p in (trait[0], trait[-1]):
        d.ellipse([p[0] - ep / 2, p[1] - ep / 2, p[0] + ep / 2, p[1] + ep / 2], fill=ENCRE)
    return img.convert("RGB")


if __name__ == "__main__":
    grand = dessin()
    for nom, t in TAILLES.items():
        grand.resize((t, t), Image.LANCZOS).save(RACINE / nom, optimize=True)
        print(nom, t)
