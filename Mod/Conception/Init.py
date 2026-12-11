# -*- coding: utf-8 -*-
# Atelier Conception : rien d'autre à initialiser hors interface graphique.
#
# Ce fichier est lu très tôt au démarrage (avant l'interface). Quand FastCad tourne
# depuis son application Mac, Python ne doit jamais écrire de fichiers .pyc dans le
# paquet : cela modifierait l'application signée. Tout y est précompilé à la
# construction ; le reste est compilé en mémoire.
import sys as _sys

if ".app/Contents/" in (getattr(_sys, "executable", "") or "") or \
        ".app/Contents/" in (FreeCAD.getHomePath() or ""):  # noqa: F821 (fourni par FreeCAD)
    _sys.dont_write_bytecode = True
