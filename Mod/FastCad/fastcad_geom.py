# -*- coding: utf-8 -*-
# Noyau géométrique de FastCad : mesures, primitives, plans, extrusion, révolution.
# Aucune dépendance à l'interface graphique : testable avec freecadcmd.

import math

import FreeCAD as App
import Part

from concept_geom import GeomError, check_result, outward_normal, plane_of, point_on_face

TOL = 1e-7
Z = App.Vector(0, 0, 1)


def _unit(v):
    u = App.Vector(v.x, v.y, v.z)
    if u.Length < TOL:
        raise GeomError("Direction nulle.")
    return u.normalize()


# ---------------------------------------------------------------------------
# MESURES
# ---------------------------------------------------------------------------

def mesure_distance(s1, s2):
    """Distance minimale entre deux éléments, et écart en X, Y, Z entre les points les plus proches."""
    d, paires, _ = s1.distToShape(s2)
    p1, p2 = paires[0]
    return d, p2 - p1, p1, p2


def direction(element):
    """Direction caractéristique : ligne (direction), face plane (normale),
    cylindre ou cercle (axe)."""
    if isinstance(element, Part.Edge):
        c = element.Curve
        if isinstance(c, (Part.Line, Part.LineSegment)):
            return _unit(element.Vertexes[-1].Point - element.Vertexes[0].Point)
        if isinstance(c, (Part.Circle, Part.ArcOfCircle)):
            return _unit(c.Axis)
        raise GeomError("Arête ni droite ni circulaire : pas de direction définie.")
    if isinstance(element, Part.Face):
        pl = plane_of(element)
        if pl is not None:
            return pl[1]
        if isinstance(element.Surface, (Part.Cylinder, Part.Cone)):
            return _unit(element.Surface.Axis)
        raise GeomError("Face ni plane ni cylindrique : pas de direction définie.")
    raise GeomError("Sélectionne des arêtes droites ou des faces planes.")


def mesure_angle(e1, e2):
    """Angle entre deux directions (droites, normales de faces, axes), en degrés.
    Renvoie (angle, supplément)."""
    d1, d2 = direction(e1), direction(e2)
    c = max(-1.0, min(1.0, d1.dot(d2)))
    a = math.degrees(math.acos(c))
    return a, 180.0 - a


def mesure_rayon(element):
    """Rayon d'un cercle, d'un arc, d'un cylindre, d'une sphère ou d'un congé torique."""
    if isinstance(element, Part.Edge):
        c = element.Curve
        if isinstance(c, (Part.Circle, Part.ArcOfCircle)):
            return c.Radius
        raise GeomError("L'arête n'est pas circulaire.")
    if isinstance(element, Part.Face):
        s = element.Surface
        if isinstance(s, (Part.Cylinder, Part.Sphere)):
            return s.Radius
        if isinstance(s, Part.Toroid):
            return s.MinorRadius
        raise GeomError("La face n'est ni cylindrique, ni sphérique, ni un congé.")
    raise GeomError("Sélectionne une arête circulaire ou une face cylindrique.")


# ---------------------------------------------------------------------------
# REPÈRES ET PRIMITIVES
# ---------------------------------------------------------------------------

def repere(origine, normale):
    """Placement dont l'axe Z suit `normale`."""
    rot = App.Rotation(Z, _unit(normale))
    return App.Placement(origine, rot)


def repere_sur_face(face, solide=None):
    """Repère posé sur une face plane, Z sortant de la matière."""
    pl = plane_of(face)
    if pl is None:
        raise GeomError("La face doit être plane.")
    p, n = pl
    if solide is not None:
        n = outward_normal(solide, face)
    return repere(p, n)


def boite(longueur, largeur, hauteur, placement=None, centree=True):
    b = Part.makeBox(longueur, largeur, hauteur)
    if centree:
        b.translate(App.Vector(-longueur / 2.0, -largeur / 2.0, 0))
    if placement is not None:
        b.Placement = placement.multiply(b.Placement)
    return b


def cylindre(rayon, hauteur, placement=None):
    c = Part.makeCylinder(rayon, hauteur)
    if placement is not None:
        c.Placement = placement
    return c


def sphere(rayon, placement=None):
    s = Part.makeSphere(rayon)
    if placement is not None:
        s.Placement = placement
    return s


def cone(rayon_bas, rayon_haut, hauteur, placement=None):
    c = Part.makeCone(rayon_bas, rayon_haut, hauteur)
    if placement is not None:
        c.Placement = placement
    return c


def verifier_dimensions(*valeurs):
    for v in valeurs:
        if v <= TOL:
            raise GeomError("Toutes les dimensions doivent être positives.")


# ---------------------------------------------------------------------------
# PLANS DE RÉFÉRENCE
# ---------------------------------------------------------------------------

PLANS_GLOBAUX = {
    "XY": (App.Vector(0, 0, 0), App.Vector(0, 0, 1)),
    "XZ": (App.Vector(0, 0, 0), App.Vector(0, 1, 0)),
    "YZ": (App.Vector(0, 0, 0), App.Vector(1, 0, 0)),
}


def plan_reference(point, normale, decalage=0.0, taille=100.0):
    """Face plane carrée (taille x taille), décalée le long de sa normale."""
    n = _unit(normale)
    centre = point + n * decalage
    pl = Part.Plane(centre, n)
    demi = taille / 2.0
    return pl.toShape(-demi, demi, -demi, demi)


# ---------------------------------------------------------------------------
# ESQUISSE -> SOLIDE
# ---------------------------------------------------------------------------

def face_depuis_contours(forme):
    """Face (avec trous éventuels) construite à partir des contours fermés d'une esquisse."""
    fils = [w for w in forme.Wires if w.isClosed()]
    if not fils:
        raise GeomError("L'esquisse ne contient aucun contour fermé.")
    try:
        face = Part.makeFace(fils, "Part::FaceMakerBullseye")
    except Exception as exc:
        raise GeomError(f"Impossible de créer une face depuis l'esquisse : {exc}")
    if face.isNull() or face.Area < TOL:
        raise GeomError("Face vide.")
    return face


def _appliquer_sur_cible(outil, cible, ajouter, operation):
    if cible is None:
        return check_result(outil, operation)
    res = cible.fuse(outil) if ajouter else cible.cut(outil)
    return check_result(res.removeSplitter(), operation)


def extruder(face, normale, distance, cible=None):
    """Extrusion d'une face. Avec une cible : distance > 0 ajoute, distance < 0 enlève."""
    if abs(distance) < TOL:
        raise GeomError("Distance nulle.")
    prisme = face.extrude(_unit(normale) * distance)
    return _appliquer_sur_cible(prisme, cible, distance > 0, "Extruder")


def revolution(face, centre, axe, angle_deg, cible=None, enlever=False):
    """Révolution d'une face autour d'un axe. Avec une cible : ajoute, ou enlève si `enlever`."""
    if abs(angle_deg) < TOL:
        raise GeomError("Angle nul.")
    corps = face.revolve(centre, _unit(axe), angle_deg)
    if not corps.Solids:
        try:
            corps = Part.Solid(Part.Shell(corps.Faces))
        except Exception:
            raise GeomError("La révolution ne donne pas de solide (l'axe coupe-t-il le contour ?).")
    return _appliquer_sur_cible(corps, cible, not enlever, "Révolution")
