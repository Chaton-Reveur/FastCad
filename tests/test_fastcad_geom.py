import os
import sys, math, traceback
MOD = os.environ.get("FASTCAD_MOD") or os.path.join(os.getcwd(), "Mod")  # dossier Mod (lancer depuis la racine du dépôt)
sys.path.insert(0, os.path.join(MOD, "Conception"))
sys.path.insert(0, os.path.join(MOD, "FastCad"))
import FreeCAD as App, Part, Sketcher
import fastcad_geom as F
from concept_geom import GeomError

V = App.Vector
R = []
def check(n, c, i=""): R.append((n, bool(c), i))
def t(n, fn):
    try: fn()
    except Exception as e: check(n, False, repr(e) + traceback.format_exc()[-400:])

b = Part.makeBox(100, 60, 10).cut(Part.makeCylinder(5, 10, V(30, 30, 0)))
top = [f for f in b.Faces if F.plane_of(f) and abs(f.CenterOfMass.z - 10) < 1e-6][0]
bot = [f for f in b.Faces if F.plane_of(f) and abs(f.CenterOfMass.z) < 1e-6][0]
cyl = [f for f in b.Faces if isinstance(f.Surface, Part.Cylinder)][0]

def mesures():
    d, dv, p1, p2 = F.mesure_distance(top, bot); check("distance faces", abs(d - 10) < 1e-9)
    d, dv, _, _ = F.mesure_distance(Part.Vertex(V(0,0,0)), Part.Vertex(V(3,4,0))); check("distance points", abs(d-5)<1e-9 and abs(dv.x-3)<1e-9)
    a, s = F.mesure_angle(top, [f for f in b.Faces if F.plane_of(f) and abs(f.CenterOfMass.x) < 1e-6][0]); check("angle faces 90", abs(a-90)<1e-9)
    e1 = Part.makeLine(V(0,0,0), V(1,0,0)); e2 = Part.makeLine(V(0,0,0), V(1,1,0))
    a, s = F.mesure_angle(e1, e2); check("angle lignes 45", abs(a-45)<1e-9 and abs(s-135)<1e-9)
    check("rayon cylindre", abs(F.mesure_rayon(cyl) - 5) < 1e-9)
    circ = [e for e in cyl.Edges if isinstance(e.Curve, Part.Circle)][0]; check("rayon arête", abs(F.mesure_rayon(circ) - 5) < 1e-9)
    try: F.mesure_rayon(top); check("rayon face plane -> erreur", False)
    except GeomError: check("rayon face plane -> erreur", True)
t("mesures", mesures)

def primitives():
    pl = F.repere_sur_face(top, b)
    bx = F.boite(20, 10, 5, pl); bb = bx.BoundBox
    check("boîte posée sur face", abs(bb.ZMin - 10) < 1e-9 and abs(bb.ZMax - 15) < 1e-9 and abs(bx.Volume - 1000) < 1e-6)
    pl2 = F.repere_sur_face(bot, b); c = F.cylindre(3, 4, pl2)
    check("cylindre sous face du dessous", abs(c.BoundBox.ZMin + 4) < 1e-9 and abs(c.BoundBox.ZMax) < 1e-9)
    check("sphère", abs(F.sphere(2).Volume - 4/3*math.pi*8) < 1e-6)
    check("cône", abs(F.cone(2, 1, 3).Volume - math.pi*3/3*(4+2+1)) < 1e-6)
t("primitives", primitives)

def plans():
    p = F.plan_reference(*F.PLANS_GLOBAUX["XZ"], decalage=15, taille=50)
    check("plan XZ décalé", abs(p.BoundBox.YMin - 15) < 1e-9 and abs(p.Area - 2500) < 1e-6)
    p = F.plan_reference(top.CenterOfMass, V(0,0,1), 5)
    check("plan sur face décalé", abs(p.BoundBox.ZMin - 15) < 1e-9)
t("plans", plans)

def esquisse():
    doc = App.newDocument("E")
    sk = doc.addObject("Sketcher::SketchObject", "Sk")
    sk.Placement = F.repere_sur_face(top, b)
    pts = [V(-5,-5,0), V(5,-5,0), V(5,5,0), V(-5,5,0)]
    for i in range(4): sk.addGeometry(Part.LineSegment(pts[i], pts[(i+1)%4]))
    sk.addGeometry(Part.Circle(V(0,0,0), V(0,0,1), 2))
    doc.recompute()
    face = F.face_depuis_contours(sk.Shape)
    check("face esquisse avec trou", abs(face.Area - (100 - math.pi*4)) < 1e-6)
    n = sk.Placement.Rotation.multVec(V(0,0,1))
    r = F.extruder(face, n, 5, b); check("extrusion ajoutée", abs(r.Volume - b.Volume - face.Area*5) < 1e-6 and len(r.Solids)==1)
    r = F.extruder(face, n, -3, b); check("extrusion enlevée", abs(b.Volume - r.Volume - face.Area*3) < 1e-6)
    r = F.extruder(face, n, 5); check("extrusion corps seul", abs(r.Volume - face.Area*5) < 1e-6)
    # révolution : rectangle décalé autour de l'axe Y de l'esquisse
    doc2 = App.newDocument("R"); s2 = doc2.addObject("Sketcher::SketchObject", "S2")
    q = [V(10,0,0), V(12,0,0), V(12,5,0), V(10,5,0)]
    for i in range(4): s2.addGeometry(Part.LineSegment(q[i], q[(i+1)%4]))
    doc2.recompute()
    f2 = F.face_depuis_contours(s2.Shape)
    r = F.revolution(f2, V(0,0,0), V(0,1,0), 360)
    check("révolution tube", abs(r.Volume - math.pi*(144-100)*5) < 1e-6, str(r.Volume))
    o = doc2.addObject("Sketcher::SketchObject", "S3")
    o.addGeometry(Part.LineSegment(V(0,0,0), V(1,0,0)))
    doc2.recompute()
    try: F.face_depuis_contours(o.Shape); check("esquisse ouverte -> erreur", False)
    except GeomError: check("esquisse ouverte -> erreur", True)
t("esquisse", esquisse)

ok = sum(1 for r in R if r[1])
# Bilan écrit dans un fichier : la sortie console de FreeCAD n'est pas fiable pour un script
# (et l'affichage peut échouer si la locale n'est pas UTF-8)
_bilan = os.environ.get("FASTCAD_BILAN")
if _bilan:
    with open(_bilan, "a") as _f:
        _f.write(f"test_fastcad_geom {ok}/{len(R)}\n")
for n, c, i in R: print(("OK  " if c else "ECHEC ") + n + ("" if c else "  " + i))
print(f"{ok}/{len(R)}")
