#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Trouve l'image disque FreeCAD pour Mac Apple Silicon à embarquer dans FastCad.

Parcourt les publications du dépôt FreeCAD/FreeCAD et garde la plus récente version
stable dont le numéro commence par le préfixe demandé (fichier packaging/FREECAD_VERSION,
par exemple « 1.1 » : toutes les 1.1.x, jamais une 1.2 qui n'aurait pas été testée).

Sortie (format GITHUB_OUTPUT) :
    version=1.1.3
    nom=FreeCAD_1.1.3-macOS-arm64-py311.dmg
    url=https://github.com/.../FreeCAD_1.1.3-macOS-arm64-py311.dmg
    sha256=...            (vide si GitHub ne publie pas d'empreinte)
"""
import argparse
import json
import os
import re
import sys
import urllib.request

MOTIF = re.compile(r"macOS-(arm64|apple-silicon).*\.dmg$", re.IGNORECASE)


def lire(url):
    entetes = {"Accept": "application/vnd.github+json", "User-Agent": "FastCad-construction"}
    jeton = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if jeton:
        entetes["Authorization"] = f"Bearer {jeton}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=entetes), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def choisir(publications, prefixe):
    """Première publication stable (liste triée de la plus récente à la plus ancienne)
    dont le numéro correspond au préfixe et qui a une image arm64."""
    for pub in publications:
        if pub.get("draft") or pub.get("prerelease"):
            continue
        version = (pub.get("tag_name") or "").lstrip("vV")
        if not re.match(r"^\d+(\.\d+)*$", version):
            continue                     # « weekly-2026.12.01 » et autres : ignorés
        if prefixe and not (version == prefixe or version.startswith(prefixe + ".")):
            continue
        for a in pub.get("assets") or []:
            if MOTIF.search(a.get("name") or ""):
                empreinte = a.get("digest") or ""
                return {"version": version, "nom": a["name"], "url": a["browser_download_url"],
                        "sha256": empreinte[7:] if empreinte.startswith("sha256:") else ""}
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--prefixe", default="", help="ex. 1.1 ; vide = dernière stable")
    p.add_argument("--depot", default="FreeCAD/FreeCAD")
    p.add_argument("--fichier-json", help="réponse de l'API déjà téléchargée (essais)")
    a = p.parse_args()
    if a.fichier_json:
        with open(a.fichier_json, encoding="utf-8") as f:
            pubs = json.load(f)
    else:
        # Les versions de développement hebdomadaires sont publiées dans le même dépôt :
        # on parcourt plusieurs pages jusqu'à trouver une version stable qui convient.
        pubs, choix = [], None
        for page in range(1, 9):
            lot = lire(f"https://api.github.com/repos/{a.depot}/releases?per_page=100&page={page}")
            pubs += lot
            choix = choisir(pubs, a.prefixe.strip())
            if choix is not None or len(lot) < 100:
                break
    if a.fichier_json:
        choix = choisir(pubs, a.prefixe.strip())
    if choix is None:
        print(f"Aucune image FreeCAD macOS arm64 trouvée (préfixe « {a.prefixe} »).", file=sys.stderr)
        return 1
    for cle, valeur in choix.items():
        print(f"{cle}={valeur}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
