# Tests du choix du numéro de version (packaging/prochaine_version.py).
# Lancement : python3 tests/prochaine_version_test.py (sans FreeCAD).
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packaging"))
from prochaine_version import prochaine  # noqa: E402

CAS = [
    ("première version", [], [], "1.0.0"),
    ("première version, même avec un label", [], ["version majeure"], "1.0.0"),
    ("correctif par défaut", ["v1.0.0"], [], "1.0.1"),
    ("labels sans rapport ignorés", ["v1.0.0"], ["documentation"], "1.0.1"),
    ("version mineure", ["v1.0.3"], ["version mineure"], "1.1.0"),
    ("version majeure", ["v1.4.2"], ["version majeure"], "2.0.0"),
    ("la majeure l'emporte", ["v1.4.2"], ["version mineure", "version majeure"], "2.0.0"),
    ("sans publication", ["v1.0.0"], ["sans publication"], None),
    ("sans publication l'emporte", ["v1.0.0"], ["version majeure", "sans publication"], None),
    ("casse et espaces", ["v1.0.0"], [" Version Mineure "], "1.1.0"),
    ("tri numérique", ["v1.9.0", "v1.10.0", "v1.2.0"], [], "1.10.1"),
    ("préversions et autres étiquettes ignorées", ["v1.2.0", "v1.3.0-essai.1", "serveur-v9.0.0", "x"], [], "1.2.1"),
]
echecs = 0
for nom, etiquettes, labels, attendu in CAS:
    obtenu = prochaine(etiquettes, labels)
    ok = obtenu == attendu
    echecs += not ok
    print(("OK    " if ok else "ECHEC ") + nom + ("" if ok else f"  (obtenu {obtenu}, attendu {attendu})"))
print(f"{len(CAS) - echecs}/{len(CAS)}")
sys.exit(1 if echecs else 0)
