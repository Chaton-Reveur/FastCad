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


# --- Outils Tirer, Déplacer, Combler dans une esquisse ---
def _rectangle(doc, nom, conge=None, chanfrein=None):
    """Rectangle 40 x 20 ; coin (40, 20) arrondi (congé R) ou chanfreiné (c)."""
    sk = doc.addObject("Sketcher::SketchObject", nom)
    if conge:
        r = conge
        segs = [(V(0, 0, 0), V(40, 0, 0)), (V(40, 0, 0), V(40, 20 - r, 0)),
                (V(40 - r, 20, 0), V(0, 20, 0)), (V(0, 20, 0), V(0, 0, 0))]
    elif chanfrein:
        c = chanfrein
        segs = [(V(0, 0, 0), V(40, 0, 0)), (V(40, 0, 0), V(40, 20 - c, 0)),
                (V(40 - c, 20, 0), V(0, 20, 0)), (V(0, 20, 0), V(0, 0, 0))]
    else:
        segs = [(V(0, 0, 0), V(40, 0, 0)), (V(40, 0, 0), V(40, 20, 0)),
                (V(40, 20, 0), V(0, 20, 0)), (V(0, 20, 0), V(0, 0, 0))]
    for a_, b_ in segs:
        sk.addGeometry(Part.LineSegment(a_, b_))
    sk.addConstraint(Sketcher.Constraint("Horizontal", 0)); sk.addConstraint(Sketcher.Constraint("Horizontal", 2))
    sk.addConstraint(Sketcher.Constraint("Vertical", 1)); sk.addConstraint(Sketcher.Constraint("Vertical", 3))
    sk.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", 2, 2, 3, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", 3, 2, 0, 1))
    if conge:
        arc = Part.ArcOfCircle(Part.Circle(V(40 - r, 20 - r, 0), V(0, 0, 1), r), 0, math.pi / 2)
        k = sk.addGeometry(arc)
        sk.addConstraint(Sketcher.Constraint("Coincident", 1, 2, k, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", k, 2, 2, 1))
        sk.addConstraint(Sketcher.Constraint("Tangent", 1, 2, k, 1))
    elif chanfrein:
        k = sk.addGeometry(Part.LineSegment(V(40, 20 - c, 0), V(40 - c, 20, 0)))
        sk.addConstraint(Sketcher.Constraint("Coincident", 1, 2, k, 1))
        sk.addConstraint(Sketcher.Constraint("Coincident", k, 2, 2, 1))
    else:
        sk.addConstraint(Sketcher.Constraint("Coincident", 1, 2, 2, 1))
    doc.recompute()
    return sk

def _coins(sk):
    return sorted({(round(g.StartPoint.x, 6), round(g.StartPoint.y, 6)) for g in sk.Geometry} |
                  {(round(g.EndPoint.x, 6), round(g.EndPoint.y, 6)) for g in sk.Geometry})

def esquisse_outils():
    doc = App.newDocument("EsquisseOutils")
    # Zones fermées
    sk = _rectangle(doc, "Zones")
    sk.addGeometry(Part.Circle(V(10, 10, 0), V(0, 0, 1), 4))
    sk.addGeometry(Part.Circle(V(80, 10, 0), V(0, 0, 1), 5))
    doc.recompute()
    zones = F.regions_esquisse(sk.Shape)
    aires = sorted(round(z.Area, 3) for z in zones)
    check("zones : rectangle troué et disque séparés", len(zones) == 2
          and aires == sorted([round(800 - math.pi * 16, 3), round(math.pi * 25, 3)]), aires)
    ouverte = doc.addObject("Sketcher::SketchObject", "Ouverte")
    ouverte.addGeometry(Part.LineSegment(V(0, 0, 0), V(10, 0, 0))); doc.recompute()
    try:
        F.regions_esquisse(ouverte.Shape); check("zones : esquisse ouverte refusée", False)
    except GeomError:
        check("zones : esquisse ouverte refusée", True)
    # Combler un congé
    sk = _rectangle(doc, "Conge", conge=5)
    F.combler_esquisse(sk, 4); doc.recompute()
    check("combler congé : arc supprimé, 4 segments", sk.GeometryCount == 4
          and all(g.TypeId == "Part::GeomLineSegment" for g in sk.Geometry))
    check("combler congé : coin (40, 20) refermé", _coins(sk) == [(0, 0), (0, 20), (40, 0), (40, 20)], _coins(sk))
    check("combler congé : contour fermé, aire 800", abs(F.regions_esquisse(sk.Shape)[0].Area - 800) < 1e-6)
    check("combler congé : esquisse sans conflit", sk.solve() == 0)
    # Combler un chanfrein
    sk = _rectangle(doc, "Chanfrein", chanfrein=6)
    F.combler_esquisse(sk, 4); doc.recompute()
    check("combler chanfrein : coin refermé", sk.GeometryCount == 4 and _coins(sk) == [(0, 0), (0, 20), (40, 0), (40, 20)], _coins(sk))
    # Refus : segment entre deux courbes parallèles, segment isolé
    sk = _rectangle(doc, "Refus")
    try:
        F.plan_combler_esquisse(list(sk.Geometry), 1); check("combler : côté entre deux parallèles refusé", False)
    except GeomError:
        check("combler : côté entre deux parallèles refusé", True)
    seul = doc.addObject("Sketcher::SketchObject", "Seul")
    seul.addGeometry(Part.LineSegment(V(0, 0, 0), V(5, 5, 0))); doc.recompute()
    try:
        F.plan_combler_esquisse(list(seul.Geometry), 0); check("combler : segment isolé refusé", False)
    except GeomError:
        check("combler : segment isolé refusé", True)
    # Déplacer : un côté étire le rectangle, tout le rectangle se translate, rotation
    sk = _rectangle(doc, "Etirer")
    F.deplacer_esquisse(sk, [1], translation=V(5, 0, 0)); doc.recompute()
    check("déplacer un côté : le rectangle s'étire à 45 x 20", _coins(sk) == [(0, 0), (0, 20), (45, 0), (45, 20)], _coins(sk))
    check("déplacer : contraintes provisoires retirées", sk.ConstraintCount == 8, sk.ConstraintCount)
    sk = _rectangle(doc, "Translater")
    F.deplacer_esquisse(sk, [0, 1, 2, 3], translation=V(3, 4, 0)); doc.recompute()
    check("déplacer tout : translation (3, 4)", _coins(sk) == [(3, 4), (3, 24), (43, 4), (43, 24)], _coins(sk))
    sk = _rectangle(doc, "Tourner")
    c = F.centre_geometries(list(sk.Geometry), [0, 1, 2, 3])
    F.deplacer_esquisse(sk, [0, 1, 2, 3], angle_deg=90, centre=c); doc.recompute()
    check("tourner tout de 90° : 20 x 40 autour du centre", _coins(sk) == [(10, -10), (10, 30), (30, -10), (30, 30)], _coins(sk))
    check("tourner : horizontales et verticales retirées, esquisse sans conflit",
          sk.solve() == 0 and all(x.Type not in ("Horizontal", "Vertical") for x in sk.Constraints))
    App.closeDocument("EsquisseOutils")

t("esquisse_outils", esquisse_outils)

def references():
    # Axe : arête droite, face cylindrique (perçage), deux sommets, face plane
    arete = [e for e in top.Edges if isinstance(e.Curve, Part.Line)][0]
    p, d = F.axe_de([arete]); check("axe d'une arête droite", abs(abs(d.dot(arete.Curve.Direction)) - 1) < 1e-9)
    p, d = F.axe_de([cyl]); check("axe d'un perçage : (30, 30), suivant Z", abs(abs(d.z) - 1) < 1e-9 and abs(p.x - 30) < 1e-9 and abs(p.y - 30) < 1e-9, (p, d))
    p, d = F.axe_de([Part.Vertex(V(0, 0, 0)), Part.Vertex(V(0, 3, 4))]); check("axe par deux points", (d - V(0, 0.6, 0.8)).Length < 1e-9)
    p, d = F.axe_de([top]); check("axe normal à une face plane (percée), sur la face", abs(abs(d.z) - 1) < 1e-9
                                  and isinstance(p, App.Vector) and abs(p.z - 10) < 1e-9 and top.isInside(p, 1e-6, True))
    try: F.axe_de([Part.Vertex(V(0, 0, 0))]); check("axe : un seul point refusé", False)
    except GeomError: check("axe : un seul point refusé", True)
    e = F.axe_reference(V(1, 2, 3), V(0, 0, 2), 50)
    check("segment d'axe de 50 centré", abs(e.Length - 50) < 1e-9 and (e.CenterOfMass - V(1, 2, 3)).Length < 1e-9)
    # Point : sommet, centre de cercle, centre de face
    circ = [x for x in cyl.Edges if isinstance(x.Curve, Part.Circle)][0]
    check("point : centre d'un cercle", (F.point_de(circ) - V(30, 30, circ.Curve.Center.z)).Length < 1e-9)
    check("point : sommet", (F.point_de(Part.Vertex(V(4, 5, 6))) - V(4, 5, 6)).Length < 1e-12)
    check("point : centre de la sphère", (F.point_de(Part.makeSphere(3, V(7, 0, 0)).Faces[0]) - V(7, 0, 0)).Length < 1e-9)
    # Repère : 3 axes perpendiculaires et une origine, posé sur la face du dessus
    r = F.repere_reference(F.repere_sur_face(top, b), 20)
    dirs = [x.Vertexes[1].Point - x.Vertexes[0].Point for x in r.Edges]
    check("repère : 3 axes de 20 mm perpendiculaires", len(r.Edges) == 3 and all(abs(x.Length - 20) < 1e-9 for x in dirs)
          and abs(dirs[0].dot(dirs[1])) < 1e-9 and abs(dirs[1].dot(dirs[2])) < 1e-9)
    check("repère : Z sortant de la face du dessus", abs(dirs[2].normalize().z - 1) < 1e-9 and len(r.Vertexes) >= 4)
t("references", references)

def motif_symetrique():
    # Motif linéaire du perçage : 4 perçages espacés de 15 mm suivant X
    pl = F.placements_motif("lineaire", 4, pas=15, direction=V(1, 0, 0))
    m = F.motif_fonction(b, [cyl], pl)
    cyls = [f for f in m.Faces if isinstance(f.Surface, Part.Cylinder)]
    xs = sorted(round(f.Surface.Center.x, 6) for f in cyls)
    check("motif linéaire : 4 perçages en x = 30, 45, 60, 75", xs == [30, 45, 60, 75], xs)
    check("motif linéaire : volume réduit de 3 perçages", abs(m.Volume - (b.Volume - 3 * math.pi * 25 * 10)) < 1e-4)
    # Motif circulaire d'un bossage : 6 plots sur un disque, tour complet
    disque = Part.makeCylinder(40, 5)
    plot = disque.fuse(Part.makeCylinder(3, 4, V(30, 0, 5))).removeSplitter()
    faces_plot = [f for f in plot.Faces if f.BoundBox.ZMin > 5 - 1e-9 and f.BoundBox.XMin > 20]
    pl = F.placements_motif("circulaire", 6, centre=V(0, 0, 0), axe=V(0, 0, 1))
    m = F.motif_fonction(plot, faces_plot, pl)
    hauts = [f for f in m.Faces if isinstance(f.Surface, Part.Plane) and abs(f.CenterOfMass.z - 9) < 1e-6]
    check("motif circulaire : 6 plots à 60°", len(hauts) == 6 and abs(m.Volume - (disque.Volume + 6 * math.pi * 9 * 4)) < 1e-3, len(hauts))
    # Motif d'un corps entier, sur un arc de 90° en 3 exemplaires (extrémités comprises)
    pl = F.placements_motif("circulaire", 3, centre=V(0, 0, 0), axe=V(0, 0, 1), angle=90)
    copies = F.motif_corps(Part.makeBox(2, 2, 2, V(10, 0, 0)), pl)
    check("motif de corps : 2 copies, la dernière à 90°", len(copies) == 2 and abs(copies[-1].BoundBox.Center.y - 11) < 1e-6
          and abs(copies[-1].BoundBox.Center.x + 1) < 1e-6, [c.BoundBox.Center for c in copies])
    try: F.placements_motif("lineaire", 1, pas=5, direction=V(1, 0, 0)); check("motif : 1 exemplaire refusé", False)
    except GeomError: check("motif : 1 exemplaire refusé", True)
    # Symétrique : demi-pièce collée au plan -> pièce entière fusionnée
    demi = Part.makeBox(10, 20, 5)
    s, copie = F.symetrique_corps(demi, V(0, 0, 0), V(1, 0, 0))
    check("symétrique d'un corps collé : un seul solide de 20 x 20", copie is None and len(s.Solids) == 1
          and abs(s.Volume - 2000) < 1e-6 and abs(s.BoundBox.XMin + 10) < 1e-9)
    s, copie = F.symetrique_corps(Part.makeBox(5, 5, 5, V(10, 0, 0)), V(0, 0, 0), V(1, 0, 0))
    check("symétrique d'un corps éloigné : copie séparée", copie is not None and abs(copie.BoundBox.XMax + 10) < 1e-9)
    # Symétrique d'un perçage par le plan x = 50 : nouveau perçage en x = 70
    m = F.symetrique_fonction(b, [cyl], V(50, 0, 0), V(1, 0, 0))
    xs = sorted(round(f.Surface.Center.x, 6) for f in m.Faces if isinstance(f.Surface, Part.Cylinder))
    check("symétrique d'un perçage : x = 30 et 70", xs == [30, 70], xs)
t("motif_symetrique", motif_symetrique)

ok = sum(1 for r in R if r[1])
# Bilan écrit dans un fichier : la sortie console de FreeCAD n'est pas fiable pour un script
# (et l'affichage peut échouer si la locale n'est pas UTF-8)
_bilan = os.environ.get("FASTCAD_BILAN")
if _bilan:
    with open(_bilan, "a") as _f:
        _f.write(f"test_fastcad_geom {ok}/{len(R)}\n")
for n, c, i in R: print(("OK  " if c else "ECHEC ") + n + ("" if c else "  " + i))
print(f"{ok}/{len(R)}")
