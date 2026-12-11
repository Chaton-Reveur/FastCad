#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Numéro de la version à publier après la fusion d'une Pull Request.

Règle (README, « Publier une version ») :
  - par défaut, un correctif : 1.4.2 -> 1.4.3 ;
  - label « version mineure » : 1.4.2 -> 1.5.0 ;
  - label « version majeure » : 1.4.2 -> 2.0.0 ;
  - label « sans publication » : rien n'est publié.
La première version publiée est 1.0.0. Les préversions (v1.5.0-essai.1) sont ignorées
pour le calcul.

Entrées : les étiquettes git existantes (une par ligne, sur l'entrée standard) et les
labels de la PR (--labels, au format JSON). Sortie : « version=X.Y.Z », ou « version= »
si rien n'est à publier.
"""
import argparse
import json
import re
import sys

MINEURE = "version mineure"
MAJEURE = "version majeure"
SANS = "sans publication"


def derniere(etiquettes):
    versions = []
    for e in etiquettes:
        m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", e.strip())
        if m:
            versions.append(tuple(int(x) for x in m.groups()))
    return max(versions) if versions else None


def prochaine(etiquettes, labels):
    labels = {l.strip().lower() for l in labels}
    if SANS in labels:
        return None
    d = derniere(etiquettes)
    if d is None:
        return "1.0.0"
    majeure, mineure, correctif = d
    if MAJEURE in labels:
        return f"{majeure + 1}.0.0"
    if MINEURE in labels:
        return f"{majeure}.{mineure + 1}.0"
    return f"{majeure}.{mineure}.{correctif + 1}"


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--labels", default="[]", help='ex. ["version mineure"]')
    a = p.parse_args()
    v = prochaine(sys.stdin.read().split(), json.loads(a.labels or "[]") or [])
    print(f"version={v or ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
