"""Relève les infos pratiques de chaque versant : points d'eau, toilettes, parkings et commerces à moins de 150 m de la route.

Sources : Overture Maps (release ci-dessous). Eau, toilettes et parkings viennent d'OpenStreetMap (ODbL), via le thème base ;
les points d'eau sont complétés et contrôlés avec refuges.info (CC BY-SA 2.0), dont chaque remarque a été lue (REFUGES) ;
les commerces viennent du thème places (CDLA Permissive 2.0), filtrés par catégorie et par indice de confiance ; les noms
de lieux viennent du thème divisions. Sortie : data/pratique.json, lue par outils/pages.py.
Dépendance : pyarrow. Lancement : python3 outils/pratique.py (accès S3 anonyme et API refuges.info ; passe par HTTPS_PROXY s'il est défini).
"""
import json
import math
import os
import urllib.request
from datetime import date
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.fs as pfs

ROOT = Path(__file__).resolve().parent.parent
RELEASE = "2026-11-18.0"
NEAR = 150  # m : distance maximale à la route
FS = pfs.S3FileSystem(anonymous=True, region="us-west-2", **({"proxy_options": os.environ["HTTPS_PROXY"]} if os.environ.get("HTTPS_PROXY") else {}))
# Catégories Overture retenues pour le ravito, rangées par type affiché
RAVITO = {"boulangerie": {"bakery"},
          "épicerie": {"grocery_store", "convenience_store", "supermarket"},
          "café": {"coffee_shop", "cafe", "bar", "pub"},
          "restaurant": {"restaurant"}}
# Points d'eau de refuges.info à moins de 150 m d'un versant, classés d'après leur état et leur remarque (lus le 22 décembre 2026)
API_REFUGES = "https://www.refuges.info/api/bbox?bbox=-5.5,41,10,51.5&type_points=pt_eau&nb_points=all&format=geojson"
REFUGES = {
    # Potable d'après la remarque ou l'office de tourisme (Groseau, la Grave)
    "potable": {4026, 6305, 9766, 9908, 11617},
    # Coule, mais potabilité non précisée ou débit irrégulier : affiché à part
    "douteux": {1657, 3575, 3672, 3673, 4550, 6265, 6271, 6338, 7077, 7665, 7728, 7748, 8182, 8183, 8184, 8185, 8635, 8950, 9127, 9128,
                9162, 9211, 9361, 9913, 9955, 10114, 10801, 11113, 11604, 12128, 12129, 12160},
    # À sec, eau déconseillée sans traitement ou accès à pied hors de la route
    "ecarte": {2679, 6186, 6770, 7663, 7664, 7673, 7690, 7691, 7730, 7731, 9649, 9953, 10024, 10032, 10740, 10741, 10871, 11624},
}
CONF = 0.5  # indice de confiance minimal d'Overture pour un commerce
RANG = {"city": 0, "town": 0, "village": 0, "hamlet": 1}


def theme(t):
    return ds.dataset(f"overturemaps-us-west-2/release/{RELEASE}/theme={t}/", filesystem=FS, format="parquet")


def inside(b):
    return (pc.field("bbox", "xmin") > b[0]) & (pc.field("bbox", "xmax") < b[2]) & (pc.field("bbox", "ymin") > b[1]) & (pc.field("bbox", "ymax") < b[3])


def mid(b):
    return (b["xmin"] + b["xmax"]) / 2, (b["ymin"] + b["ymax"]) / 2


def metres(a, b):
    k = math.cos(math.radians(a[1]))
    return math.hypot((a[0] - b[0]) * k, a[1] - b[1]) * 111320


def snap(p, trace, d):
    """Kilomètre et distance (m) du point de la route le plus proche de p."""
    j = min(range(len(trace)), key=lambda i: metres(p, trace[i]))
    return d[j] / 1000, metres(p, trace[j]), trace[j][2]


def potable(r):
    """Vrai si OpenStreetMap donne le lieu (point d'eau, fontaine, toilettes) comme source d'eau potable."""
    t = dict(r["source_tags"] or [])
    if t.get("drinking_water") in ("no", "conditional") or t.get("drinking_water:legal") == "no":
        return False
    return r["class"] in ("drinking_water", "water_point") or t.get("drinking_water") == "yes"


def refuges():
    """Points d'eau de refuges.info : (identifiant, nom, position)."""
    with urllib.request.urlopen(API_REFUGES, timeout=60) as f:
        return [(x["id"], x["properties"]["nom"].strip(), x["geometry"]["coordinates"]) for x in json.load(f)["features"]]


def merge(marks, gap=0.3):
    """Fusionne les repères d'un même type à moins de 300 m l'un de l'autre."""
    out = []
    for km, z in sorted(marks):
        if out and km - out[-1][0] < gap:
            continue
        out.append([round(km, 1), round(z)])
    return out


def main():
    data = json.loads((ROOT / "data/cols.json").read_text())
    infra, places, divs = theme("base/type=infrastructure"), theme("places/type=place"), theme("divisions/type=division")
    sources = refuges()
    lus = set().union(*REFUGES.values())
    out = {"_": {"releve": date.today().isoformat(), "source": f"Overture Maps {RELEASE} : OpenStreetMap (ODbL) pour l'eau, les toilettes et les parkings ; refuges.info (CC BY-SA 2.0) pour l'eau ; places (CDLA Permissive 2.0) pour les commerces", "rayon_m": NEAR}}
    for c in data["cols"]:
        vs = {v["id"]: json.loads((ROOT / "data/versants" / f"{v['id']}.json").read_text())["trace"] for v in c["versants"]}
        pts = [p for t in vs.values() for p in t]
        m = 0.003
        bb = [min(p[0] for p in pts) - m, min(p[1] for p in pts) - m, max(p[0] for p in pts) + m, max(p[1] for p in pts) + m]
        inf = infra.to_table(filter=inside(bb) & pc.field("class").isin(["drinking_water", "water_point", "fountain", "toilets", "parking"]), columns=["class", "names", "source_tags", "bbox"]).to_pylist()
        pl = places.to_table(filter=inside(bb) & (pc.field("confidence") >= CONF), columns=["taxonomy", "basic_category", "operating_status", "bbox"]).to_pylist()
        loc = [(r["names"]["primary"], RANG[r["class"]], mid(r["bbox"])) for r in divs.to_table(
            filter=inside([bb[0] - .02, bb[1] - .02, bb[2] + .02, bb[3] + .02]) & (pc.field("subtype") == "locality"), columns=["names", "class", "bbox"]).to_pylist()
            if r["names"] and r["class"] in RANG]
        proches = [x for x in sources if bb[0] < x[2][0] < bb[2] and bb[1] < x[2][1] < bb[3]]
        # Un point d'OpenStreetMap que refuges.info donne à sec ou douteux n'est pas annoncé comme potable
        contredits = [x[2] for x in proches if x[0] in REFUGES["douteux"] | REFUGES["ecarte"]]
        for v in c["versants"]:
            trace = vs[v["id"]]
            d = [0.0]
            for i in range(1, len(trace)):
                d.append(d[-1] + metres(trace[i - 1], trace[i]))
            f = v["longueur"] * 1000 / d[-1]
            d = [x * f for x in d]
            eau, douteux, wc, park = [], [], [], []
            for r in inf:
                km, dm, z = snap(mid(r["bbox"]), trace, d)
                if dm > NEAR:
                    continue
                if r["class"] == "parking":
                    if km <= 1:
                        park.append((dm, (r["names"] or {}).get("primary")))
                    continue
                if r["class"] == "toilets":
                    wc.append((km, z))
                if potable(r) and all(metres(mid(r["bbox"]), p) > 20 for p in contredits):
                    eau.append((km, z))
            for i, nom, p in proches:
                km, dm, z = snap(p, trace, d)
                if dm > NEAR:
                    continue
                if i in REFUGES["potable"]:
                    eau.append((km, z))
                elif i in REFUGES["douteux"]:
                    douteux.append((km, nom))
                elif i not in lus and all(abs(km - k) >= .3 for k, _ in eau):
                    print(f"  À lire et classer dans REFUGES : https://www.refuges.info/point/{i} ({nom}, {v['id']}, km {km:.1f})")
            # Commerces regroupés par lieu traversé (écart de plus de 1,5 km = nouveau lieu)
            shops = []
            for r in pl:
                cat = (r["taxonomy"] or {}).get("primary") or r["basic_category"]
                kind = next((k for k, s in RAVITO.items() if cat in s), None)
                if not kind or r["operating_status"] in ("permanently_closed", "temporarily_closed"):
                    continue
                p = mid(r["bbox"])
                km, dm, _ = snap(p, trace, d)
                if dm <= NEAR:
                    shops.append((km, kind, p))
            groups = []
            for km, kind, p in sorted(shops):
                if groups and km - groups[-1]["fin"] <= 1.5:
                    g = groups[-1]
                else:
                    g = {"debut": km, "fin": km, "types": set(), "pts": []}
                    groups.append(g)
                g["fin"] = km
                g["types"].add(kind)
                g["pts"].append(p)
            ravito = []
            for g in groups:
                cx, cy = sum(p[0] for p in g["pts"]) / len(g["pts"]), sum(p[1] for p in g["pts"]) / len(g["pts"])
                best = min(loc, key=lambda x: metres((cx, cy), x[2]) * (1.6 if x[1] else 1), default=None)
                name = best[0] if best and metres((cx, cy), best[2]) < 2500 else None
                ravito.append([math.floor(g["debut"]), name, [k for k in RAVITO if k in g["types"]]])
            named = list(dict.fromkeys(n for _, n in sorted(park, key=lambda x: x[0]) if n))
            out[v["id"]] = {"eau": merge(eau), "eauDouteuse": [[round(km, 1), nom] for km, nom in sorted(douteux) if all(abs(km - k) >= .3 for k, _ in eau)], "wc": merge(wc), "parking": {"noms": named[:2], "n": len(park)}, "ravito": ravito}
        print(c["nom"], {v["id"].split("-", 1)[1]: (len(out[v["id"]]["eau"]), len(out[v["id"]]["wc"]), out[v["id"]]["parking"]["n"], len(out[v["id"]]["ravito"])) for v in c["versants"]})
    (ROOT / "data/pratique.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
