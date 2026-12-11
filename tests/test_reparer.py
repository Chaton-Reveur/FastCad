# Tests du noyau de l'onglet Réparer (Mod/FastCad/fastcad_reparer.py) sur des pièces abîmées
# exprès, dont une passée par un fichier STEP. Lancement depuis la racine du dépôt :
#   FASTCAD_BILAN=/tmp/bilan freecadcmd tests/test_reparer.py
import os
import sys
import math
import tempfile
import traceback
MOD = os.environ.get("FASTCAD_MOD") or os.path.join(os.getcwd(), "Mod")
sys.path.insert(0, os.path.join(MOD, "Conception"))
sys.path.insert(0, os.path.join(MOD, "FastCad"))
import FreeCAD as App, Part
import fastcad_reparer as R
from concept_geom import GeomError

V = App.Vector
RES = []
def check(n, c, i=""): RES.append((n, bool(c), str(i)))
def t(n, fn):
    try:
        fn()
    except Exception as e:
        check(n, False, repr(e) + traceback.format_exc()[-500:])

boite = Part.makeBox(10, 10, 10)

def solide_ok(s, volume, tol=1e-3):
    return len(s.Solids) == 1 and s.isValid() and abs(s.Solids[0].Volume - volume) < tol

# ---------------- Solidifier ----------------
def coudre():
    faces = Part.makeCompound([f.copy() for f in boite.Faces])
    check("coudre : faces séparées détectées", R.analyser_coudre(faces))
    s = R.coudre(faces)
    check("coudre : un solide valide de 1000 mm³", solide_ok(s, 1000), R.bilan(s))
    f2 = [f.copy() for f in boite.Faces]; f2[0].translate(V(0, 0.005, 0))
    s = R.coudre(Part.makeCompound(f2), 0.01)
    check("coudre : bords décalés de 0,005 mm, tolérance 0,01", len(s.Solids) == 1 and s.isValid(), R.bilan(s))
    check("coudre : solide déjà bon -> rien à coudre", not R.analyser_coudre(boite))
    try:
        R.coudre(boite); check("coudre : solide seul refusé proprement", False)
    except GeomError:
        check("coudre : solide seul refusé proprement", True)

def espaces():
    f2 = [f.copy() for f in boite.Faces]; f2[0].translate(V(-0.05, 0, 0))
    c = Part.makeCompound(f2)
    s = R.coudre(c, 0.01)
    check("espaces : la couture à 0,01 mm ne les referme pas", not s.Solids, R.bilan(s))
    p = R.analyser_espaces(c)
    check("espaces : écarts d'environ 0,05 mm trouvés", p and all(0.04 < x["ecart"] < 0.06 for x in p), [x["ecart"] for x in p])
    s = R.refermer_espaces(c, p)
    check("espaces : refermés en un solide valide", len(s.Solids) == 1 and s.isValid(), R.bilan(s))
    check("espaces : trop grands (2 mm) ignorés", not R.analyser_espaces(
        Part.makeCompound([f.translated(V(-2, 0, 0)) if i == 0 else f.copy() for i, f in enumerate(boite.Faces)])))

def faces_manquantes():
    coque = Part.Shell([f.copy() for f in boite.Faces[1:]])
    p = R.analyser_faces_manquantes(coque)
    check("faces manquantes : un trou à 4 bords", len(p) == 1 and len(p[0]["formes"]) == 4)
    s = R.recreer_faces_manquantes(coque)
    check("faces manquantes : face plane recréée, solide de 1000 mm³", solide_ok(s, 1000), R.bilan(s))
    check("faces manquantes : la face recréée est un plan", any(isinstance(f.Surface, Part.Plane) for f in s.Faces))
    cyl = Part.makeCylinder(5, 10)
    sans_dessus = Part.Shell([f.copy() for f in cyl.Faces if not (isinstance(f.Surface, Part.Plane) and f.CenterOfMass.z > 9)])
    s = R.recreer_faces_manquantes(sans_dessus)
    check("faces manquantes : disque du cylindre recréé", solide_ok(s, math.pi * 250, 1e-2), R.bilan(s))
    check("faces manquantes : arête de couture du cylindre pas prise pour un bord libre", not R.bords_libres(cyl))

# ---------------- Arêtes et faces en trop ----------------
deux = Part.makeBox(10, 10, 10).fuse(Part.makeBox(10, 10, 10, V(10, 0, 0)))

def aretes_surnumeraires():
    p = R.analyser_aretes_surnumeraires(deux)
    check("arêtes en trop : 4 trouvées entre faces coplanaires", len(p) == 4, len(p))
    s = R.retirer_aretes_surnumeraires(deux)
    check("arêtes en trop : 6 faces, 12 arêtes, 2000 mm³", len(s.Faces) == 6 and len(s.Edges) == 12 and abs(s.Volume - 2000) < 1e-6,
          (len(s.Faces), len(s.Edges)))
    check("arêtes en trop : rien sur une boîte simple", not R.analyser_aretes_surnumeraires(boite))

def aretes_divisees():
    faces_fusionnees = R.unifier(deux, aretes=False, faces=True)
    p = R.analyser_aretes_divisees(faces_fusionnees)
    check("arêtes divisées : 4 sommets au milieu des grandes arêtes", len(p) == 4, len(p))
    s = R.fusionner_aretes_divisees(faces_fusionnees)
    check("arêtes divisées : 12 arêtes après fusion", len(s.Edges) == 12 and s.isValid(), len(s.Edges))
    check("arêtes divisées : rien sur une boîte simple", not R.analyser_aretes_divisees(boite))

def faces_dupliquees():
    c = Part.makeCompound([f.copy() for f in boite.Faces] + [boite.Faces[2].copy()])
    p = R.analyser_faces_dupliquees(c)
    check("faces en double : une trouvée", len(p) == 1, len(p))
    s = R.retirer_faces_dupliquees(c, p)
    check("faces en double : retirée, solide de 1000 mm³", solide_ok(s, 1000), R.bilan(s))

# ---------------- Courbes ----------------
def courbes():
    l = lambda a, b: Part.LineSegment(V(*a), V(*b)).toShape()
    # espace de 0,05 mm entre deux segments
    c = Part.makeCompound([l((0, 0, 0), (10, 0, 0)), l((10.05, 0, 0), (10, 10, 0)), l((10, 10, 0), (0, 0, 0))])
    p = R.analyser_espaces_courbes(c, 0.1)
    check("courbes : un espace de 0,05 mm", len(p) == 1 and abs(p[0]["ecart"] - 0.05) < 1e-9, p)
    s = R.refermer_espaces_courbes(c, 0.1)
    fil = Part.Wire(Part.sortEdges(s.Edges)[0])
    check("courbes : contour refermé", len(Part.sortEdges(s.Edges)) == 1 and fil.isClosed())
    # petite courbe
    c = Part.makeCompound([l((0, 0, 0), (10, 0, 0)), l((10, 0, 0), (10.02, 0, 0)), l((10.02, 0, 0), (10, 10, 0))])
    p = R.analyser_petites_courbes(c)
    check("courbes : une petite courbe de 0,02 mm", len(p) == 1)
    s = R.retirer_petites_courbes(c)
    check("courbes : retirée, les voisines se rejoignent", len(s.Edges) == 2 and len(Part.sortEdges(s.Edges)) == 1)
    # courbe en double
    c = Part.makeCompound([l((0, 0, 0), (10, 0, 0)), l((10, 0, 0), (0, 0, 0)), l((0, 0, 0), (0, 5, 0))])
    check("courbes : une courbe en double (sens inverse)", len(R.analyser_courbes_dupliquees(c)) == 1)
    check("courbes : doublon retiré", len(R.retirer_courbes_dupliquees(c).Edges) == 2)
    # ajuster : arc approché par 20 segments, droite en 6 segments, sinusoïde
    arc = [V(10 * math.cos(a), 10 * math.sin(a), 0) for a in [math.pi / 2 * k / 20 for k in range(21)]]
    seg = lambda pts: [Part.LineSegment(pts[k], pts[k + 1]).toShape() for k in range(len(pts) - 1)]
    droite = [V(30 + k, 0, 0) for k in range(7)]
    sinus = [V(50 + k * 0.5, math.sin(k * 0.5), 0) for k in range(25)]
    c = Part.makeCompound(seg(arc) + seg(droite) + seg(sinus))
    p = R.analyser_ajuster_courbes(c, 0.05)
    check("ajuster : 3 chaînes de segments trouvées", len(p) == 3, [x["texte"] for x in p])
    s = R.ajuster_courbes(c, 0.05)
    types = sorted(type(e.Curve).__name__ for e in s.Edges)
    check("ajuster : un arc, une ligne, une spline", types == ["BSplineCurve", "Circle", "Line"], types)
    cercle = [e for e in s.Edges if isinstance(e.Curve, Part.Circle)][0]
    check("ajuster : arc de rayon 10", abs(cercle.Curve.Radius - 10) < 0.05, cercle.Curve.Radius)

# ---------------- Fusionner et nettoyer ----------------
def fusionner():
    dessus = [f for f in deux.Faces if abs(f.CenterOfMass.z - 10) < 1e-6]
    s = R.fusionner_faces(deux, dessus)
    check("fusionner : les 2 faces du dessus n'en font qu'une", len(s.Faces) == len(deux.Faces) - 1 and len(s.Solids) == 1
          and s.isValid() and abs(s.Volume - 2000) < 1e-6, R.bilan(s))
    try:
        R.fusionner_faces(deux, dessus[:1]); check("fusionner : une seule face refusée", False)
    except GeomError:
        check("fusionner : une seule face refusée", True)

def petites_faces():
    chanfrein = boite.makeChamfer(0.02, [boite.Edges[0]])
    p = R.analyser_petites_faces(chanfrein)
    check("petites faces : le chanfrein de 0,02 mm est trouvé", len(p) == 1, len(p))
    s = R.retirer_petites_faces(chanfrein, p)
    check("petites faces : retiré, 6 faces, boîte refermée", len(s.Faces) == 6 and s.isValid()
          and abs(s.Volume - 1000) < 1e-3, (len(s.Faces), s.Volume))
    check("petites faces : rien sur une boîte simple", not R.analyser_petites_faces(boite))

def aretes_inexactes():
    b = boite.copy()
    b.fixTolerance(0.5, Part.Edge)
    p = R.analyser_aretes_inexactes(b)
    check("arêtes inexactes : 12 arêtes à 0,5 mm", len(p) == 12, len(p))
    s = R.corriger_aretes_inexactes(b)
    check("arêtes inexactes : tolérances ramenées sous 0,01 mm", max(e.Tolerance for e in s.Edges) <= 0.01
          and s.isValid(), max(e.Tolerance for e in s.Edges))

# ---------------- Simplifier ----------------
def simplifier():
    libre = boite.toNurbs()
    check("simplifier : la boîte en surfaces libres a 6 surfaces à remplacer", len(R.analyser_simplifier(libre)) == 6)
    s, n = R.simplifier(libre)
    check("simplifier : 6 plans, solide de 1000 mm³", n == 6 and all(isinstance(f.Surface, Part.Plane) for f in s.Faces)
          and solide_ok(s, 1000, 1e-2), R.bilan(s))
    cyl = Part.makeCylinder(5, 10).toNurbs()
    p = R.analyser_simplifier(cyl)
    check("simplifier : cylindre libre reconnu (côté et 2 fonds)", len(p) == 3, [x["texte"] for x in p])
    s, n = R.simplifier(cyl)
    cotes = [f for f in s.Faces if isinstance(f.Surface, Part.Cylinder)]
    check("simplifier : un vrai cylindre de rayon 5", cotes and abs(cotes[0].Surface.Radius - 5) < 0.01, R.bilan(s))
    check("simplifier : volume du cylindre conservé", s.Solids and abs(s.Solids[0].Volume - math.pi * 250) < 1.0,
          s.Volume if s.Solids else None)
    check("simplifier : rien sur une boîte exacte", not R.analyser_simplifier(boite))
    conge = boite.makeFillet(2, [boite.Edges[0], boite.Edges[2]])
    s, n = R.simplifier(conge.toNurbs())
    quarts = [f for f in s.Faces if isinstance(f.Surface, Part.Cylinder)]
    check("simplifier : boîte congée, 2 quarts de cylindre de rayon 2", len(quarts) == 2
          and all(abs(f.Surface.Radius - 2) < 0.01 for f in quarts), R.bilan(s))
    check("simplifier : boîte congée, solide valide de même volume", len(s.Solids) == 1 and s.isValid()
          and abs(s.Volume - conge.Volume) < 0.05, (s.Volume, conge.Volume))

# ---------------- Fichier STEP abîmé ----------------
def step():
    plaque = Part.makeBox(40, 20, 5).cut(Part.makeCylinder(4, 5, V(20, 10, 0)))
    faces = [f.copy() for f in plaque.Faces]
    faces[0].translate(V(0, 0, 0.003))              # une face un peu décalée
    abime = Part.makeCompound(faces)
    chemin = os.path.join(tempfile.mkdtemp(), "plaque_abimee.step")
    abime.exportStep(chemin)
    lu = Part.read(chemin)
    check("STEP : relu comme des faces séparées", not lu.Solids and len(lu.Faces) == len(plaque.Faces), R.bilan(lu))
    s = R.coudre(lu, 0.01)
    check("STEP : cousu en un solide valide, volume conservé", len(s.Solids) == 1 and s.isValid()
          and abs(s.Solids[0].Volume - plaque.Volume) < 1.0, R.bilan(s))

for nom, fn in [("coudre", coudre), ("espaces", espaces), ("faces_manquantes", faces_manquantes),
                ("aretes_surnumeraires", aretes_surnumeraires), ("aretes_divisees", aretes_divisees),
                ("faces_dupliquees", faces_dupliquees), ("courbes", courbes), ("fusionner", fusionner),
                ("petites_faces", petites_faces), ("aretes_inexactes", aretes_inexactes),
                ("simplifier", simplifier), ("step", step)]:
    t(nom, fn)

ok = sum(1 for r in RES if r[1])
_bilan = os.environ.get("FASTCAD_BILAN")
if _bilan:
    with open(_bilan, "a") as _f:
        _f.write(f"test_reparer {ok}/{len(RES)}\n")
_sortie = os.environ.get("FASTCAD_DETAIL")
if _sortie:
    with open(_sortie, "w", encoding="utf-8") as _f:
        for n, c, i in RES:
            _f.write(("OK    " if c else "ECHEC ") + n + ("" if c else "  " + i) + "\n")
