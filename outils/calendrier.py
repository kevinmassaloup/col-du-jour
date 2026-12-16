"""Tient à jour le calendrier du col du jour : data/calendrier.json, un versant par jour depuis « debut » (col n°1).

Les jours passés, aujourd'hui et les FIGE jours suivants ne changent jamais, sauf pour remplacer un versant sorti du jeu.
Au-delà, le calendrier est refait seulement si la liste des versants du jeu a changé : un nouveau versant y passe
avec ceux qui n'ont pas encore été tirés. Il est ensuite prolongé pour couvrir AVANCE jours.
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


def jeu():
    """Versants tirables, chacun avec l'identifiant de son col (même filtre que toGame dans app.js)."""
    cols = json.loads((ROOT / "data/cols.json").read_text())["cols"]
    return {v["id"]: c["id"] for c in cols if c.get("jeu") is not False for v in c["versants"] if v.get("jeu") is not False}


def suite(cal, V, n, r):
    """n versants à ajouter après cal : d'abord ceux vus il y a le plus longtemps (ou jamais), avec du hasard,
    puis sans le même col deux jours de suite."""
    vu = {v: k for k, v in enumerate(cal)}
    out = []
    while len(out) < n:
        fin = cal + out
        lot = sorted(V, key=lambda v: vu.get(v, -len(V)) + r.random() * len(V) / 2)
        for k, v in enumerate(lot):
            if V[v] == V.get((fin + lot[:k] or [None])[-1]):
                j = next((j for j in range(k + 1, len(lot)) if V[lot[j]] != V[v]), None)
                if j is not None:
                    lot[k], lot[j] = lot[j], lot[k]
        vu.update((v, len(fin) + k) for k, v in enumerate(lot))
        out += lot
    return out[:n]


def main():
    V = jeu()
    data = json.loads(FICHIER.read_text())
    cal = data["versants"]
    t = (datetime.now(ZoneInfo("Europe/Paris")).date() - date.fromisoformat(data["debut"])).days
    r = random.Random()
    fige, reste = cal[:t + 1 + FIGE], cal[t + 1 + FIGE:]
    for k in range(max(t, 0), len(fige)):
        if fige[k] not in V:
            vu = {v: j for j, v in enumerate(fige)}
            voisins = {V.get(v) for v in fige[k - 1:k] + fige[k + 1:k + 2]}
            nv = min((v for v in V if V[v] not in voisins), key=lambda v: (vu.get(v, -1), r.random()))
            print(f"Jour n°{k + 1} : {fige[k]} n'est plus dans le jeu, remplacé par {nv}")
            fige[k] = nv
    if not set(reste) <= set(V) or not set(V) <= set(reste):
        reste = []
    cal = fige + reste
    cal += suite(cal, V, max(0, t + 1 + AVANCE - len(cal)), r)
    if cal != data["versants"]:
        data["versants"] = cal
        FICHIER.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
        print(f"Calendrier mis à jour : {len(cal)} jours, jusqu'au n°{len(cal)}")


if __name__ == "__main__":
    main()
