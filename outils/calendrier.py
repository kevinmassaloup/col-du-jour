"""Tient à jour le calendrier du col du jour : data/calendrier.json, un versant par jour depuis « debut » (col n°1).

Un col ne revient pas avant ECART jours, même par un autre versant.
Les jours passés et aujourd'hui ne changent jamais, les FIGE jours suivants seulement pour remplacer un versant sorti du jeu
ou un col revenu trop tôt. Au-delà, le calendrier est refait si la liste des versants du jeu a changé (un nouveau versant y passe
avec ceux qui n'ont pas encore été tirés) ou si un col y revient trop tôt. Il est ensuite prolongé pour couvrir AVANCE jours.
Lancé par outils/pages.py ; seul : python3 outils/calendrier.py (depuis la racine du dépôt).
"""
import json
import random
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
FICHIER = ROOT / "data/calendrier.json"
FIGE = 30
AVANCE = 365
ECART = 45


def jeu():
    """Versants tirables, chacun avec l'identifiant de son col (même filtre que toGame dans app.js)."""
    cols = json.loads((ROOT / "data/cols.json").read_text())["cols"]
    return {v["id"]: c["id"] for c in cols if c.get("jeu") is not False for v in c["versants"] if v.get("jeu") is not False}


def recents(cal, k, V):
    """Cols des ECART - 1 jours qui précèdent le jour k."""
    return {V.get(v) for v in cal[max(0, k + 1 - ECART):k]}


def suite(cal, V, n, r):
    """n versants à ajouter après cal : chaque jour, un de ceux vus il y a le plus longtemps (ou jamais), avec du hasard."""
    vu = {v: k for k, v in enumerate(cal)}
    out = list(cal)
    for k in range(len(cal), len(cal) + n):
        vus = recents(out, k, V)
        v = min((v for v in V if V[v] not in vus), key=lambda v: vu.get(v, -len(V)) + r.random() * len(V) / 2)
        vu[v] = k
        out.append(v)
    return out[len(cal):]


def main():
    V = jeu()
    data = json.loads(FICHIER.read_text())
    cal = data["versants"]
    t = (datetime.now(ZoneInfo("Europe/Paris")).date() - date.fromisoformat(data["debut"])).days
    r = random.Random()
    fige, reste = cal[:t + 1 + FIGE], cal[t + 1 + FIGE:]
    for k in range(max(t, 0), len(fige)):
        if fige[k] not in V or k > t and V[fige[k]] in recents(fige, k, V):
            vu = {v: j for j, v in enumerate(fige)}
            proches = recents(fige, k, V) | {V.get(v) for v in (fige + reste)[k + 1:k + ECART]}
            fige[k] = min((v for v in V if V[v] not in proches), key=lambda v: (vu.get(v, -1), r.random()))
            print(f"Jour n°{k + 1} : versant remplacé")
    if set(reste) != set(V) or any(V[v] in recents(fige + reste, k, V) for k, v in enumerate(fige + reste) if k >= len(fige)):
        reste = []
    cal = fige + reste
    cal += suite(cal, V, max(0, t + 1 + AVANCE - len(cal)), r)
    if cal != data["versants"]:
        data["versants"] = cal
        FICHIER.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
        print(f"Calendrier mis à jour : {len(cal)} jours, jusqu'au n°{len(cal)}")


if __name__ == "__main__":
    main()
