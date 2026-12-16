"""Contrôle des textes de présentation (data/textes.json) : aucun passage repris mot pour mot de Wikipédia.

Lit l'article source de chaque col (texte brut de fr.wikipedia.org) et signale les suites de MAX mots ou plus
reprises telles quelles. À lancer après avoir écrit ou modifié des textes : python3 outils/proximite.py [id ...]
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX = 12  # au-delà de 11 mots identiques à la suite, le passage est à réécrire


def mots(t):
    t = re.sub(r"<ref.*?</ref>|<ref[^>]*/>", "", t, flags=re.S)
    t = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", t)
    return re.findall(r"\w+", t.lower())


def source(url):
    titre = urllib.parse.unquote(url.split("/wiki/")[1])
    q = urllib.parse.urlencode({"action": "raw", "title": titre})
    req = urllib.request.Request(f"https://fr.wikipedia.org/w/index.php?{q}", headers={"User-Agent": "LeColDuJour/1.0"})
    return urllib.request.urlopen(req, timeout=60).read().decode()


def reprises(texte, ref):
    a, b = mots(texte), " " + " ".join(mots(ref)) + " "
    out, i = [], 0
    while i <= len(a) - MAX:
        if f" {' '.join(a[i:i + MAX])} " in b:
            j = i + MAX
            while j < len(a) and f" {' '.join(a[i:j + 1])} " in b:
                j += 1
            out.append(" ".join(a[i:j]))
            i = j
        else:
            i += 1
    return out


def main():
    X = json.loads((ROOT / "data/textes.json").read_text())
    ids = sys.argv[1:] or [k for k in X if k != "_"]
    bad = 0
    for k in ids:
        r = reprises(" ".join(X[k]["p"]), source(X[k]["source"]))
        for x in r:
            print(f"{k} : « {x} »")
        bad += bool(r)
        time.sleep(.5)
    print(f"{len(ids)} textes contrôlés, {bad} à réécrire")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
