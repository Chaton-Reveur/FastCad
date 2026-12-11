import os
import sys, math, traceback, tempfile, os
MOD = os.environ.get("FASTCAD_MOD") or os.path.join(os.getcwd(), "Mod")  # dossier Mod (lancer depuis la racine du dépôt)
sys.path.insert(0, os.path.join(MOD, "Conception"))
import FreeCAD as App
import Part, Import
import concept_geom as G

V = App.Vector
results = []

def check(name, cond, info=""):
    results.append((name, bool(cond), info))

def piece():
    # Plaque 100x60x10, 4 congés verticaux R5, trou débouchant Ø10, bossage Ø12 h8
    p = Part.makeBox(100, 60, 10)
    vert = [e for e in p.Edges if abs(e.Vertexes[0].Point.z - e.Vertexes[1].Point.z) > 1]
    p = p.makeFillet(5, vert)
    p = p.cut(Part.makeCylinder(5, 10, V(30, 30, 0)))
    p = p.fuse(Part.makeCylinder(6, 8, V(70, 30, 10))).removeSplitter()
    return p.Solids[0]

def via_step(s):
    f = os.path.join(tempfile.mkdtemp(), "p.step")
    s.exportStep(f)
    sh = Part.Shape(); sh.read(f)
    return sh.Solids[0]

def top_face(s):
    return [f for f in s.Faces if G.is_planar(f) and abs(f.CenterOfMass.z - 10) < 1e-6 and f.Area > 1000][0]

def hole_face(s):
    return [f for f in s.Faces if G.is_cylinder(f) and abs(f.Surface.Radius - 5) < 1e-6
            and abs(f.CenterOfMass.x - 30) < 1e-3][0]

def boss_face(s):
    return [f for f in s.Faces if G.is_cylinder(f) and abs(f.Surface.Radius - 6) < 1e-6][0]

def run(tag, s):
    V0 = s.Volume
    r = math.pi * 25 * 10
    def t(name, fn):
        try:
            fn()
        except Exception as e:
            check(f"{tag} {name}", False, repr(e) + traceback.format_exc()[-300:])
    # Tirer face du dessous (z=0) de -2 : enlève aire*2
    def pull():
        bot = [f for f in s.Faces if G.is_planar(f) and abs(f.CenterOfMass.z) < 1e-6][0]
        res = G.pull_faces(s, [bot], -2)
        check(f"{tag} tirer -2", abs((V0 - res.Volume) - bot.Area * 2) < 1e-3, f"{V0-res.Volume:.3f} vs {bot.Area*2:.3f}")
        res2 = G.pull_faces(s, [bot], 3)
        check(f"{tag} tirer +3", abs((res2.Volume - V0) - bot.Area * 3) < 1e-3)
        check(f"{tag} tirer bbox", abs(res2.BoundBox.ZMin + 3) < 1e-6)
    t("tirer", pull)
    def resize():
        res = G.resize_cylinder(s, hole_face(s), 16)
        exp = math.pi * (64 - 25) * 10
        check(f"{tag} trou 10->16", abs((V0 - res.Volume) - exp) < 1e-3, f"{V0-res.Volume:.3f} vs {exp:.3f}")
        res = G.resize_cylinder(s, boss_face(s), 8)
        exp = math.pi * (36 - 16) * 8
        check(f"{tag} bossage 12->8", abs((V0 - res.Volume) - exp) < 1e-3)
    t("diametre", resize)
    def fill():
        grp = G.cylinder_faces(s, hole_face(s))
        res = G.fill_faces(s, grp)
        check(f"{tag} combler trou", abs((res.Volume - V0) - r) < 1e-3)
        idx = G.fillet_faces(s, 5)
        check(f"{tag} congés trouvés=4", len(idx) == 4, str(len(idx)))
        res = G.fill_faces(s, [s.Faces[i - 1] for i in idx])
        exp = 4 * (25 - math.pi * 25 / 4) * 10
        check(f"{tag} combler congés", abs((res.Volume - V0) - exp) < 1e-3)
    t("combler", fill)
    def move():
        grp = G.cylinder_faces(s, hole_face(s))
        res = G.move_feature(s, grp, G.make_placement(-10, 5, 0))
        check(f"{tag} déplacer trou volume", abs(res.Volume - V0) < 1e-3)
        h = [f for f in res.Faces if G.is_cylinder(f) and abs(f.Surface.Radius - 5) < 1e-6]
        cs = [f.Surface.Center for f in h]
        check(f"{tag} déplacer trou position", any(abs(c.x - 20) < 1e-6 and abs(c.y - 35) < 1e-6 for c in cs), str(cs))
        res = G.move_feature(s, G.cylinder_faces(s, boss_face(s)), G.make_placement(0, 10, 0))
        check(f"{tag} déplacer bossage", abs(res.Volume - V0) < 1e-3)
    t("deplacer", move)
    def edges():
        top = top_face(s)
        e = [e for e in top.Edges if e.Curve.TypeId == "Part::GeomLine"][0]
        res = G.pull_edges(s, [e], 2, "conge")
        check(f"{tag} congé arête", res.Volume < V0)
        bx = Part.makeBox(10, 10, 10)
        res = G.pull_edges(bx, [bx.Edges[0]], 1, "chanfrein")
        check(f"{tag} chanfrein arête", abs((1000 - res.Volume) - 5) < 1e-6, str(1000-res.Volume))
        res = G.fill_faces(s, [boss_face(s)])
        check(f"{tag} combler bossage", abs((V0 - res.Volume) - math.pi*36*8) < 1e-3)
        bl = s.cut(Part.makeCylinder(3, 4, V(15, 40, 6)))
        cf = [f for f in bl.Faces if G.is_cylinder(f) and abs(f.Surface.Radius-3)<1e-6][0]
        res = G.resize_cylinder(bl, cf, 4)
        check(f"{tag} trou borgne 6->4", abs((res.Volume - bl.Volume) - math.pi*(9-4)*4) < 1e-3)
    t("aretes", edges)
    def align():
        bot = [f for f in s.Faces if G.is_planar(f) and abs(f.CenterOfMass.z) < 1e-6][0]
        cible = Part.makePlane(10, 10, V(0, 0, -4))
        res = G.align_face(s, bot, cible)
        check(f"{tag} remplacer", abs(res.BoundBox.ZMin + 4) < 1e-6)
    t("remplacer", align)
    def split():
        outil = Part.makePlane(10, 10, V(50, 0, 0), V(1, 0, 0))
        m = G.split_body(s, outil)
        check(f"{tag} diviser 2 morceaux", len(m) == 2 and abs(sum(x.Volume for x in m) - V0) < 1e-3)
        m = G.split_body(s, Part.makeBox(20, 100, 100, V(5, -10, -10)))
        check(f"{tag} diviser par corps", len(m) >= 2 and abs(sum(x.Volume for x in m) - V0) < 1e-3)
        res = G.split_faces_by_plane(s, [top_face(s)], outil)
        check(f"{tag} fractionner", len(res.Faces) > len(s.Faces) and abs(res.Volume - V0) < 1e-6)
        circ = Part.Wire(Part.makeCircle(4, V(15, 15, 30)))
        res = G.project_onto_face(s, top_face(s), circ)
        check(f"{tag} projeter", len(res.Faces) == len(s.Faces) + 1 and abs(res.Volume - V0) < 1e-6)
    t("diviser", split)
    def sel():
        idx = G.similar_faces(s, hole_face(s))
        check(f"{tag} semblables trou", len(idx) >= 1)
        idx = G.hole_faces(s, 12)
        check(f"{tag} trous<=12", len(idx) >= 1 and all(G.is_cylinder(s.Faces[i-1]) for i in idx))
        check(f"{tag} trous n'incluent pas bossage", all(abs(s.Faces[i-1].Surface.Radius - 5) < 1e-6 for i in idx))
    t("selection", sel)

s = piece()
run("brut", s)
run("STEP", via_step(s))

# Combiner / séparer
a, b = Part.makeBox(10, 10, 10), Part.makeBox(10, 10, 10, V(5, 0, 0))
check("combiner fusion", abs(G.combine(a, [b], "fusion").Volume - 1500) < 1e-6)
check("combiner soustraction", abs(G.combine(a, [b], "soustraction").Volume - 500) < 1e-6)
check("combiner intersection", abs(G.combine(a, [b], "intersection").Volume - 500) < 1e-6)
comp = Part.makeCompound([a, Part.makeBox(1, 1, 1, V(50, 0, 0))])
check("séparer", len(G.separate_solids(comp)) == 2)
try:
    G.fill_faces(a, [])
    check("erreur propre", False)
except G.GeomError:
    check("erreur propre", True)
except Exception as e:
    check("erreur propre", False, repr(e))

ok = sum(1 for r in results if r[1])
# Bilan écrit dans un fichier : la sortie console de FreeCAD n'est pas fiable pour un script
# (et l'affichage peut échouer si la locale n'est pas UTF-8)
_bilan = os.environ.get("FASTCAD_BILAN")
if _bilan:
    with open(_bilan, "a") as _f:
        _f.write(f"test_geom {ok}/{len(results)}\n")
for n, c, i in results:
    print(("OK  " if c else "ECHEC ") + n + ("" if c else "  " + i))
print(f"{ok}/{len(results)}")
