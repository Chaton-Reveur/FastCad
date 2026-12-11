# -*- coding: utf-8 -*-
# Noyau géométrique de l'atelier Conception.
# Aucune dépendance à l'interface graphique : testable avec freecadcmd.

import math

import FreeCAD as App
import Part

TOL = 1e-6          # tolérance de longueur (mm)
ANG_TOL = 1e-6      # tolérance angulaire (produit scalaire)


class GeomError(Exception):
    """Erreur géométrique affichable telle quelle à l'utilisateur."""


# ---------------------------------------------------------------------------
# Outils de base
# ---------------------------------------------------------------------------

def _vec(v):
    """Copie d'un vecteur (les méthodes FreeCAD modifient souvent sur place)."""
    return App.Vector(v.x, v.y, v.z)


def _unit(v):
    u = _vec(v)
    if u.Length < TOL:
        raise GeomError("Vecteur nul.")
    return u.normalize()


def check_result(shape, operation):
    """Vérifie un résultat, tente une réparation, lève GeomError si invalide."""
    if shape is None or shape.isNull():
        raise GeomError(f"{operation} : le résultat est vide.")
    if not shape.Solids:
        raise GeomError(f"{operation} : le résultat ne contient aucun solide.")
    if not shape.isValid():
        reparee = shape.copy()
        reparee.fix(1e-7, 1e-7, 1e-7)
        if not reparee.isValid():
            raise GeomError(f"{operation} : géométrie invalide.")
        shape = reparee
    return _pack(shape)


def _pack(shape):
    """Un solide unique si possible, sinon un composé de solides."""
    solides = shape.Solids
    if len(solides) == 1:
        return solides[0]
    return Part.makeCompound(solides)


def owner_solid(shape, sub):
    """Renvoie le solide de `shape` qui contient la face ou l'arête `sub`."""
    for solide in shape.Solids:
        elements = solide.Faces if isinstance(sub, Part.Face) else solide.Edges
        for e in elements:
            if e.isSame(sub):
                return solide
    if shape.Solids:
        return shape.Solids[0]
    raise GeomError("L'objet ne contient aucun solide.")


def face_index(shape, face):
    """Indice (base 1) de `face` dans `shape`, pour reconstruire « FaceN »."""
    for i, f in enumerate(shape.Faces):
        if f.isSame(face):
            return i + 1
    return None


def point_on_face(face):
    """Un point situé réellement sur la face (le centre peut tomber dans un trou)."""
    candidats = [face.CenterOfMass]
    u0, u1, v0, v1 = face.ParameterRange
    for a in (0.5, 0.25, 0.75, 0.1, 0.9):
        for b in (0.5, 0.25, 0.75, 0.1, 0.9):
            candidats.append(face.valueAt(u0 + a * (u1 - u0), v0 + b * (v1 - v0)))
    for p in candidats:
        u, v = face.Surface.parameter(p)
        q = face.valueAt(u, v)
        if face.isInside(q, 1e-5, True):
            return q, u, v
    # Repli : un sommet de la face
    p = face.Vertexes[0].Point
    u, v = face.Surface.parameter(p)
    return p, u, v


def outward_normal(solid, face, at_point=None):
    """Normale de la face orientée vers l'extérieur de la matière."""
    if at_point is None:
        p, u, v = point_on_face(face)
    else:
        p = at_point
        u, v = face.Surface.parameter(p)
    n = _unit(face.normalAt(u, v))
    eps = max(solid.BoundBox.DiagonalLength * 1e-4, 1e-3)
    dehors = not solid.isInside(p + n * eps, TOL, True)
    dedans = solid.isInside(p - n * eps, TOL, True)
    if not (dehors and dedans):
        n = n * -1.0
    return n


def plane_of(face):
    """(point, normale) si la face est plane, sinon None."""
    surf = face.Surface
    if isinstance(surf, Part.Plane):
        p, _, _ = point_on_face(face)
        return p, _unit(surf.Axis)
    try:
        plan = face.findPlane(1e-6)
    except Exception:
        plan = None
    if plan is not None:
        p, _, _ = point_on_face(face)
        return p, _unit(plan.Axis)
    return None


def is_planar(face):
    return plane_of(face) is not None


def big_plane(point, normal, size):
    """Face plane carrée centrée sur `point`, assez grande pour couper un corps."""
    pl = Part.Plane(point, normal)
    return pl.toShape(-size, size, -size, size)


def expand_caps(shape, faces):
    """Ajoute les faces « chapeaux » : faces dont toutes les arêtes sont partagées
    avec la sélection (dessus d'un bossage, fond d'un trou borgne). Sans elles,
    le défeaturing ne sait pas reboucher."""
    selection = list(faces)
    ajout = True
    while ajout:
        ajout = False
        aretes = [e for f in selection for e in f.Edges]
        for f in shape.Faces:
            if any(f.isSame(g) for g in selection):
                continue
            if all(any(e.isSame(a) for a in aretes) for e in f.Edges):
                selection.append(f)
                ajout = True
    return selection


# ---------------------------------------------------------------------------
# Cylindres (perçages et bossages)
# ---------------------------------------------------------------------------

def is_cylinder(face):
    return isinstance(face.Surface, Part.Cylinder)


def same_cylinder(c1, c2):
    a1, a2 = _unit(c1.Axis), _unit(c2.Axis)
    if abs(abs(a1.dot(a2)) - 1.0) > 1e-6:
        return False
    if abs(c1.Radius - c2.Radius) > 1e-5:
        return False
    d = c2.Center - c1.Center
    perp = d - a1 * d.dot(a1)
    return perp.Length < 1e-5


def cylinder_faces(shape, face):
    """Toutes les faces portées par le même cylindre (un STEP coupe souvent un trou en deux)."""
    c = face.Surface
    return [f for f in shape.Faces if is_cylinder(f) and same_cylinder(c, f.Surface)]


def is_hole(solid, face):
    """Vrai si la face cylindrique est un perçage (matière à l'extérieur du cylindre)."""
    c = face.Surface
    p, u, v = point_on_face(face)
    axe = _unit(c.Axis)
    d = p - c.Center
    radial = d - axe * d.dot(axe)
    n = outward_normal(solid, face, p)
    return n.dot(radial) < 0


def angular_span(faces):
    """Ouverture angulaire cumulée (rad) d'un ensemble de faces cylindriques."""
    total = 0.0
    for f in faces:
        u0, u1, _, _ = f.ParameterRange
        total += abs(u1 - u0)
    return total


# ---------------------------------------------------------------------------
# TIRER
# ---------------------------------------------------------------------------

def pull_faces(solid, faces, distance):
    """Déplace des faces planes le long de leur normale.
    distance > 0 : ajoute de la matière ; distance < 0 : en enlève."""
    if abs(distance) < TOL:
        raise GeomError("Distance nulle.")
    outils = []
    for f in faces:
        if not is_planar(f):
            raise GeomError("Tirer une face : toutes les faces doivent être planes.")
        n = outward_normal(solid, f)
        outils.append(f.extrude(n * distance))
    if distance > 0:
        res = solid.fuse(outils)
    else:
        res = solid.cut(outils)
    return check_result(res.removeSplitter(), "Tirer")


def pull_edges(solid, edges, value, mode="conge"):
    """Tirer sur des arêtes : congé (rayon) ou chanfrein (distance)."""
    if value <= TOL:
        raise GeomError("La valeur doit être positive.")
    try:
        if mode == "conge":
            res = solid.makeFillet(value, edges)
        else:
            res = solid.makeChamfer(value, edges)
    except Exception as exc:
        raise GeomError(f"Congé ou chanfrein impossible : {exc}")
    return check_result(res, "Tirer une arête")


def resize_cylinder(solid, face, new_diameter):
    """Change le diamètre d'un perçage ou d'un bossage cylindrique."""
    if new_diameter <= TOL:
        raise GeomError("Le diamètre doit être positif.")
    groupe = cylinder_faces(solid, face)
    c = face.Surface
    axe, centre = _unit(c.Axis), _vec(c.Center)
    ts = [(v.Point - centre).dot(axe) for f in groupe for v in f.Vertexes]
    t0, t1 = min(ts), max(ts)
    if t1 - t0 < TOL:
        raise GeomError("Hauteur du cylindre nulle.")
    trou = is_hole(solid, face)
    comble = solid.defeaturing(expand_caps(solid, groupe))
    if abs(comble.Volume - solid.Volume) < TOL:
        raise GeomError("Impossible de reboucher le cylindre d'origine.")
    cyl = Part.makeCylinder(new_diameter / 2.0, t1 - t0, centre + axe * t0, axe)
    res = comble.cut(cyl) if trou else comble.fuse(cyl)
    return check_result(res.removeSplitter(), "Changer le diamètre")


# ---------------------------------------------------------------------------
# COMBLER
# ---------------------------------------------------------------------------

def fill_faces(solid, faces):
    """Supprime des faces (congés, trous, chanfreins, logos) et rebouche."""
    try:
        res = solid.defeaturing(expand_caps(solid, faces))
    except Exception as exc:
        raise GeomError(f"Combler impossible : {exc}")
    if len(res.Faces) == len(solid.Faces) and abs(res.Volume - solid.Volume) < TOL:
        raise GeomError("Combler impossible : OpenCascade n'a pas pu supprimer ces faces. "
                        "Essaie avec moins de faces à la fois.")
    return check_result(res, "Combler")


# ---------------------------------------------------------------------------
# DÉPLACER
# ---------------------------------------------------------------------------

def feature_volumes(solid, faces):
    """Isole la « fonction » portée par des faces : (corps rebouché, matière enlevée, matière ajoutée)."""
    comble = solid.defeaturing(expand_caps(solid, faces))
    if abs(comble.Volume - solid.Volume) < TOL:
        raise GeomError("Ces faces ne forment pas une fonction déplaçable (perçage, poche, bossage). "
                        "Pour déplacer tout le corps, sélectionne-le dans l'arbre.")
    enleve = comble.cut(solid)   # perçage, poche
    ajoute = solid.cut(comble)   # bossage, nervure
    return comble, enleve, ajoute


def move_feature(solid, faces, placement):
    """Déplace un perçage, une poche ou un bossage à l'intérieur du corps."""
    comble, enleve, ajoute = feature_volumes(solid, faces)
    m = placement.toMatrix()
    res = comble
    if enleve.Solids and enleve.Volume > TOL:
        e = enleve.copy()
        e.transformShape(m)
        res = res.cut(e)
    if ajoute.Solids and ajoute.Volume > TOL:
        a = ajoute.copy()
        a.transformShape(m)
        res = res.fuse(a)
    return check_result(res.removeSplitter(), "Déplacer")


def make_placement(dx, dy, dz, axis_name="Z", angle_deg=0.0, center=None):
    """Translation + rotation autour d'un axe global passant par `center`."""
    axes = {"X": App.Vector(1, 0, 0), "Y": App.Vector(0, 1, 0), "Z": App.Vector(0, 0, 1)}
    rot = App.Rotation(axes[axis_name], angle_deg)
    if center is None:
        center = App.Vector(0, 0, 0)
    return App.Placement(App.Vector(dx, dy, dz), rot, center)


# ---------------------------------------------------------------------------
# REMPLACER (aligner une face plane sur une autre)
# ---------------------------------------------------------------------------

def align_face(solid, face, target):
    a = plane_of(face)
    b = plane_of(target)
    if a is None or b is None:
        raise GeomError("Remplacer : les deux faces doivent être planes.")
    n = outward_normal(solid, face)
    if abs(abs(n.dot(b[1])) - 1.0) > 1e-6:
        raise GeomError("Remplacer : les deux faces doivent être parallèles.")
    d = (b[0] - a[0]).dot(n)
    if abs(d) < TOL:
        raise GeomError("Les faces sont déjà dans le même plan.")
    return pull_faces(solid, [face], d)


# ---------------------------------------------------------------------------
# COMBINER
# ---------------------------------------------------------------------------

def combine(target, tools, mode="fusion"):
    """mode : 'fusion', 'soustraction' ou 'intersection'."""
    if not tools:
        raise GeomError("Combiner : sélectionne au moins deux corps.")
    if mode == "fusion":
        res = target.multiFuse(tools)
    elif mode == "soustraction":
        res = target.cut(tools)
    elif mode == "intersection":
        res = target
        for t in tools:
            res = res.common(t)
    else:
        raise GeomError(f"Mode inconnu : {mode}")
    return check_result(res.removeSplitter(), "Combiner")


# ---------------------------------------------------------------------------
# DIVISER UN CORPS / FRACTIONNER / PROJETER / SÉPARER
# ---------------------------------------------------------------------------

def split_body(body, tool):
    """Coupe un corps par une face plane (prolongée à l'infini) ou par un autre corps."""
    from BOPTools import SplitAPI
    taille = body.BoundBox.DiagonalLength * 2 + 10
    outils = []
    if isinstance(tool, Part.Face) and is_planar(tool):
        p, n = plane_of(tool)
        outils.append(big_plane(p, n, taille))
    elif tool.Solids:
        outils.extend(tool.Solids)
    elif tool.Faces:
        outils.extend(tool.Faces)
    else:
        raise GeomError("Diviser : l'outil doit être une face plane ou un corps.")
    res = SplitAPI.slice(body, outils, "Split")
    morceaux = [s for s in res.Solids if s.Volume > TOL]
    if len(morceaux) < 2:
        raise GeomError("Diviser : l'outil ne traverse pas le corps.")
    return morceaux


def imprint_edges(solid, edges):
    """Incruste des arêtes dans les faces d'un solide (les faces sont fractionnées)."""
    from BOPTools import SplitAPI
    if not edges:
        raise GeomError("Aucune arête à incruster.")
    comp = Part.makeCompound(edges)
    res = SplitAPI.booleanFragments([solid, comp], "Split")
    solides = res.Solids
    if not solides:
        raise GeomError("Incrustation impossible.")
    out = solides[0] if len(solides) == 1 else Part.makeCompound(solides)
    if len(out.Faces) <= len(solid.Faces):
        raise GeomError("Les arêtes ne fractionnent aucune face (elles ne la traversent pas).")
    return check_result(out, "Fractionner")


def split_faces_by_plane(solid, faces, plane_face):
    """Fractionner : coupe des faces par un plan (sans couper le corps)."""
    pl = plane_of(plane_face)
    if pl is None:
        raise GeomError("Fractionner : l'outil doit être une face plane.")
    grand = big_plane(pl[0], pl[1], solid.BoundBox.DiagonalLength * 2 + 10)
    aretes = []
    for f in faces:
        aretes.extend(f.section(grand).Edges)
    if not aretes:
        raise GeomError("Fractionner : le plan ne coupe pas les faces sélectionnées.")
    return imprint_edges(solid, aretes)


def project_onto_face(solid, face, edges_shape, direction=None):
    """Projeter : projette des arêtes (esquisse, contour) sur une face et l'incruste."""
    if direction is None:
        pl = plane_of(face)
        if pl is None:
            raise GeomError("Projeter sur une face courbe : il faut une direction (vue).")
        direction = pl[1]
    proj = face.makeParallelProjection(edges_shape, _unit(direction))
    aretes = proj.Edges
    if not aretes:
        raise GeomError("Projeter : la projection ne tombe pas sur la face.")
    return imprint_edges(solid, aretes)


def separate_solids(shape):
    """Sépare un objet composé de plusieurs solides."""
    solides = shape.Solids
    if len(solides) < 2:
        raise GeomError("L'objet ne contient qu'un seul solide.")
    return solides


# ---------------------------------------------------------------------------
# SÉLECTIONS INTELLIGENTES (renvoient des indices de faces, base 1)
# ---------------------------------------------------------------------------

def similar_faces(shape, face):
    """Faces semblables : même diamètre (cylindres), même rayon (tores), coplanaires (plans)."""
    res = []
    if is_cylinder(face):
        r = face.Surface.Radius
        solide = owner_solid(shape, face)
        trou = is_hole(solide, face)
        for i, f in enumerate(shape.Faces):
            if is_cylinder(f) and abs(f.Surface.Radius - r) < 1e-5:
                if is_hole(owner_solid(shape, f), f) == trou:
                    res.append(i + 1)
    elif isinstance(face.Surface, Part.Toroid):
        r = face.Surface.MinorRadius
        for i, f in enumerate(shape.Faces):
            if isinstance(f.Surface, Part.Toroid) and abs(f.Surface.MinorRadius - r) < 1e-5:
                res.append(i + 1)
    else:
        ref = plane_of(face)
        if ref is None:
            raise GeomError("Type de face non géré pour la sélection de faces semblables.")
        p0, n0 = ref
        for i, f in enumerate(shape.Faces):
            pl = plane_of(f)
            if pl and abs(abs(pl[1].dot(n0)) - 1) < 1e-6 and abs((pl[0] - p0).dot(n0)) < 1e-5:
                res.append(i + 1)
    return res


def fillet_faces(shape, r_max):
    """Congés de rayon <= r_max : portions de cylindre (< 180°) et portions de tore."""
    res = []
    for i, f in enumerate(shape.Faces):
        s = f.Surface
        if isinstance(s, Part.Cylinder) and s.Radius <= r_max + 1e-6:
            if angular_span([f]) < math.pi * 0.99:
                res.append(i + 1)
        elif isinstance(s, Part.Toroid) and s.MinorRadius <= r_max + 1e-6:
            res.append(i + 1)
        elif isinstance(s, Part.Sphere) and s.Radius <= r_max + 1e-6:
            res.append(i + 1)
    return res


def hole_faces(shape, d_max):
    """Perçages complets (360°) de diamètre <= d_max."""
    res, vus = [], []
    for f in shape.Faces:
        if not is_cylinder(f) or 2 * f.Surface.Radius > d_max + 1e-6:
            continue
        if any(f.isSame(g) for g in vus):
            continue
        groupe = cylinder_faces(shape, f)
        vus.extend(groupe)
        if angular_span(groupe) < 2 * math.pi * 0.99:
            continue
        if not is_hole(owner_solid(shape, f), f):
            continue
        for g in groupe:
            idx = face_index(shape, g)
            if idx:
                res.append(idx)
    return res
