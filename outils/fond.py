"""Fond de carte des listes de cols : contours simplifiés des départements de métropole.

Source : IGN, ADMIN EXPRESS COG CARTO (Licence Ouverte 2.0), lu sur la Géoplateforme (data.geopf.fr).
Écrit data/france.json : {code: {"nom": ..., "bb": [lon0, lat0, lon1, lat1], "p": [[[lon, lat], ...], ...]}}.
À relancer seulement si le découpage change (rare).
"""
import json
import math
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WFS = ("https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=ADMINEXPRESS-COG-CARTO.LATEST:departement"
       "&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=200")
TOL = 0.004  # tolérance de simplification, en degrés (environ 300 m)
MIN_AREA = 0.0004  # îlots plus petits ignorés, en degrés carrés


def dp(pts, tol):
    """Douglas-Peucker sur une ligne, en coordonnées corrigées de la latitude."""
    if len(pts) < 3:
        return pts
    k = math.cos(math.radians(pts[0][1]))
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    dx, dy = (x1 - x0) * k, y1 - y0
    n = math.hypot(dx, dy) or 1e-12
    i, best = 0, -1
    for j in range(1, len(pts) - 1):
        px, py = (pts[j][0] - x0) * k, pts[j][1] - y0
        d = abs(px * dy - py * dx) / n if n > 1e-12 else math.hypot(px, py)
        if d > best:
            i, best = j, d
    if best <= tol:
        return [pts[0], pts[-1]]
    return dp(pts[:i + 1], tol)[:-1] + dp(pts[i:], tol)


def area(r):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1]))) / 2


def main():
    req = urllib.request.Request(WFS, headers={"User-Agent": "LeColDuJour/1.0"})
    feats = json.load(urllib.request.urlopen(req, timeout=300))["features"]
    out = {}
    for f in feats:
        p = f["properties"]
        code = p["code_insee"]
        if code.startswith("97"):
            continue
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        rings = []
        for poly in polys:
            r = poly[0]
            if area(r) < MIN_AREA:
                continue
            s = dp(r, TOL)
            if len(s) >= 4:
                rings.append([[round(x, 3), round(y, 3)] for x, y in s])
        xs = [x for r in rings for x, _ in r]
        ys = [y for r in rings for _, y in r]
        out[code] = {"nom": p["nom_officiel"], "bb": [min(xs), min(ys), max(xs), max(ys)], "p": rings}
    (ROOT / "data/france.json").write_text(json.dumps(dict(sorted(out.items())), ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{len(out)} départements, {sum(len(r) for d in out.values() for r in d['p'])} points")


if __name__ == "__main__":
    main()
