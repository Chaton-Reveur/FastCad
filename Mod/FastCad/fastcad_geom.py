# -*- coding: utf-8 -*-
# Noyau géométrique de FastCad : mesures, primitives, références (plan, axe, point, repère),
# motif, symétrique, extrusion, révolution.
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
# AXES, POINTS, REPÈRES DE RÉFÉRENCE (groupe Créer de l'onglet Conception)
# ---------------------------------------------------------------------------

AXES_GLOBAUX = {"X": App.Vector(1, 0, 0), "Y": App.Vector(0, 1, 0), "Z": Z}


def axe_de(elements):
    """(point, direction) d'un axe défini par : une arête droite, une arête circulaire ou une
    face de révolution (son axe), ou deux sommets."""
    sommets = [e for e in elements if isinstance(e, Part.Vertex)]
    if len(sommets) >= 2:
        a, b = sommets[0].Point, sommets[1].Point
        if (b - a).Length < TOL:
            raise GeomError("Les deux points sont confondus.")
        return a, _unit(b - a)
    for e in elements:
        if isinstance(e, Part.Edge):
            c = e.Curve
            if isinstance(c, (Part.Line, Part.LineSegment)):
                a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
                return a, _unit(b - a)
            if isinstance(c, (Part.Circle, Part.ArcOfCircle)):
                return App.Vector(c.Center), _unit(App.Vector(c.Axis))
        if isinstance(e, Part.Face):
            s = e.Surface
            if isinstance(s, (Part.Cylinder, Part.Cone)):
                return App.Vector(s.Center), _unit(App.Vector(s.Axis))
            pl = plane_of(e)
            if pl is not None:
                return point_on_face(e)[0], _unit(pl[1])
    raise GeomError("Axe : sélectionne une arête droite ou circulaire, une face cylindrique, "
                    "une face plane (normale) ou deux points.")


def axe_reference(point, direction, longueur=100.0):
    """Segment de longueur donnée, centré sur `point`, le long de `direction`."""
    d = _unit(direction) * (longueur / 2.0)
    return Part.LineSegment(point - d, point + d).toShape()


def point_de(element):
    """Point caractéristique d'un élément : sommet, centre d'un cercle, milieu d'une arête,
    centre d'une face (ou de la sphère)."""
    if isinstance(element, Part.Vertex):
        return element.Point
    if isinstance(element, Part.Edge):
        c = element.Curve
        if isinstance(c, (Part.Circle, Part.ArcOfCircle)):
            return App.Vector(c.Center)
        return element.valueAt((element.FirstParameter + element.LastParameter) / 2.0)
    if isinstance(element, Part.Face):
        if isinstance(element.Surface, Part.Sphere):
            return App.Vector(element.Surface.Center)
        return element.CenterOfMass
    if hasattr(element, "BoundBox"):
        return element.BoundBox.Center
    raise GeomError("Point : élément non reconnu.")


def repere_reference(placement, taille=30.0):
    """Trois axes X, Y, Z de longueur `taille` et l'origine d'un repère."""
    o = placement.Base
    axes = [Part.LineSegment(o, o + placement.Rotation.multVec(a) * taille).toShape()
            for a in AXES_GLOBAUX.values()]
    return Part.makeCompound(axes + [Part.Vertex(o)])


# ---------------------------------------------------------------------------
# MOTIF ET SYMÉTRIQUE
# ---------------------------------------------------------------------------

def placements_motif(type_motif, nombre, pas=0.0, direction=None, centre=None, axe=None, angle=360.0):
    """Placements des copies 1 à nombre-1 : linéaire (pas le long de direction) ou
    circulaire (réparties sur `angle` degrés autour de l'axe ; 360 = tour complet)."""
    if nombre < 2:
        raise GeomError("Motif : il faut au moins 2 exemplaires.")
    resultat = []
    if type_motif == "lineaire":
        if abs(pas) < TOL:
            raise GeomError("Motif : le pas doit être non nul.")
        d = _unit(direction)
        for k in range(1, nombre):
            resultat.append(App.Placement(d * (pas * k), App.Rotation()))
    else:
        a = _unit(axe)
        if abs(angle) < TOL:
            raise GeomError("Motif : l'angle doit être non nul.")
        ecart = angle / nombre if abs(abs(angle) - 360.0) < 1e-9 else angle / (nombre - 1)
        for k in range(1, nombre):
            resultat.append(App.Placement(App.Vector(), App.Rotation(a, ecart * k), centre))
    return resultat


def motif_fonction(solide, faces, placements):
    """Répète dans le corps la fonction portée par les faces (perçage, poche, bossage)."""
    from concept_geom import feature_volumes
    comble, enleve, ajoute = feature_volumes(solide, faces)
    res = solide
    for pl in placements:
        m = pl.toMatrix()
        if enleve.Solids and enleve.Volume > TOL:
            e = enleve.copy()
            e.transformShape(m)
            res = res.cut(e)
        if ajoute.Solids and ajoute.Volume > TOL:
            a = ajoute.copy()
            a.transformShape(m)
            res = res.fuse(a)
    return check_result(res.removeSplitter(), "Motif")


def motif_corps(forme, placements):
    """Copies d'un corps entier, une par placement."""
    copies = []
    for pl in placements:
        c = forme.copy()
        c.transformShape(pl.toMatrix())
        copies.append(c)
    return copies


def _miroir(forme, point, normale):
    return forme.mirror(point, _unit(normale))


def symetrique_corps(forme, point, normale, fusionner=True):
    """Image du corps par le plan. Fusionnée avec l'original si elles se touchent (et si
    `fusionner`), sinon rendue à part : renvoie (corps modifié, copie séparée ou None)."""
    image = _miroir(forme, point, normale)
    if fusionner and forme.Solids and image.Solids and forme.distToShape(image)[0] < 1e-6:
        return check_result(forme.fuse(image).removeSplitter(), "Symétrique"), None
    return forme, image


def symetrique_fonction(solide, faces, point, normale):
    """Ajoute dans le corps l'image de la fonction portée par les faces."""
    from concept_geom import feature_volumes
    comble, enleve, ajoute = feature_volumes(solide, faces)
    res = solide
    if enleve.Solids and enleve.Volume > TOL:
        res = res.cut(_miroir(enleve, point, normale))
    if ajoute.Solids and ajoute.Volume > TOL:
        res = res.fuse(_miroir(ajoute, point, normale))
    return check_result(res.removeSplitter(), "Symétrique")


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


# ---------------------------------------------------------------------------
# ESQUISSE : zones fermées, déplacement de courbes, suppression d'un congé
# (outils Tirer, Déplacer et Combler utilisés dans une esquisse ouverte)
# ---------------------------------------------------------------------------

def regions_esquisse(forme):
    """Zones fermées d'une esquisse (faces planes, trous compris), en coordonnées globales."""
    fils = [w for w in forme.Wires if w.isClosed()]
    if not fils:
        raise GeomError("L'esquisse ne contient aucun contour fermé.")
    try:
        faces = Part.makeFace(fils, "Part::FaceMakerBullseye").Faces
    except Exception as exc:
        raise GeomError(f"Impossible de former les zones de l'esquisse : {exc}")
    faces = [f for f in faces if f.Area > TOL]
    if not faces:
        raise GeomError("Les contours de l'esquisse ne forment aucune zone.")
    return faces


def _extremites(geo):
    """(1, début), (2, fin) d'une géométrie d'esquisse ouverte, sinon liste vide."""
    try:
        return [(1, App.Vector(geo.StartPoint)), (2, App.Vector(geo.EndPoint))]
    except Exception:
        return []


def _est_segment(geo):
    return geo.TypeId == "Part::GeomLineSegment"


def plan_combler_esquisse(geometries, indice, tol=1e-6):
    """Prépare la suppression d'un congé (arc) ou d'un chanfrein (segment) d'esquisse :
    les deux segments voisins sont prolongés jusqu'à leur coin.
    Renvoie {"coin": Vector, "voisins": [(indice, extrémité), (indice, extrémité)]}."""
    cible = geometries[indice]
    bouts = _extremites(cible)
    if not bouts:
        raise GeomError("Combler : choisis un arc de congé ou un segment de chanfrein.")
    voisins = []
    for _, p in bouts:
        trouves = []
        for j, g in enumerate(geometries):
            if j == indice:
                continue
            for pos, q in _extremites(g):
                if (q - p).Length < tol:
                    trouves.append((j, pos))
        if len(trouves) != 1:
            raise GeomError("Combler : ce congé ou chanfrein doit relier exactement deux courbes.")
        voisins.append(trouves[0])
    (ia, pa), (ib, pb) = voisins
    if ia == ib:
        raise GeomError("Combler : les deux bouts touchent la même courbe.")
    ga, gb = geometries[ia], geometries[ib]
    if not (_est_segment(ga) and _est_segment(gb)):
        raise GeomError("Combler : les deux courbes voisines doivent être des segments de droite.")
    # Intersection des deux droites (dans le plan de l'esquisse, z = 0)
    a0, a1 = App.Vector(ga.StartPoint), App.Vector(ga.EndPoint)
    b0, b1 = App.Vector(gb.StartPoint), App.Vector(gb.EndPoint)
    da, db = a1 - a0, b1 - b0
    den = da.x * db.y - da.y * db.x
    if abs(den) < 1e-12 * max(1.0, da.Length * db.Length):
        raise GeomError("Combler : les deux segments voisins sont parallèles, pas de coin.")
    w = b0 - a0
    s = (w.x * db.y - w.y * db.x) / den
    coin = a0 + da * s
    # Le coin doit prolonger chaque segment du côté du congé, pas le retourner
    for (j, pos) in voisins:
        g = geometries[j]
        fixe = App.Vector(g.StartPoint if pos == 2 else g.EndPoint)
        bout = App.Vector(g.EndPoint if pos == 2 else g.StartPoint)
        if (coin - fixe).dot(bout - fixe) <= 0:
            raise GeomError("Combler : le coin tomberait de l'autre côté d'un segment.")
    return {"coin": App.Vector(coin.x, coin.y, 0), "voisins": voisins}


def combler_esquisse(sk, indice):
    """Supprime le congé ou le chanfrein `indice` d'une esquisse et prolonge les deux
    segments voisins jusqu'à leur coin, reliés par une coïncidence."""
    import Sketcher
    plan = plan_combler_esquisse(list(sk.Geometry), indice)
    sk.delGeometry(indice)
    voisins = [(j - 1 if j > indice else j, pos) for j, pos in plan["voisins"]]
    geos = [g.copy() for g in sk.Geometry]
    for j, pos in voisins:
        if pos == 1:
            geos[j].StartPoint = plan["coin"]
        else:
            geos[j].EndPoint = plan["coin"]
    sk.Geometry = geos
    (ja, pa), (jb, pb) = voisins
    sk.addConstraint(Sketcher.Constraint("Coincident", ja, pa, jb, pb))
    if sk.solve() != 0:
        raise GeomError("Combler : les contraintes de l'esquisse empêchent de refermer le coin.")
    return plan["coin"]


def centre_geometries(geometries, indices):
    """Centre de la boîte englobante des géométries choisies (repère de l'esquisse)."""
    bb = None
    for i in indices:
        b = geometries[i].toShape().BoundBox
        bb = b if bb is None else bb.united(b)
    if bb is None:
        raise GeomError("Aucune courbe choisie.")
    return App.Vector(bb.Center.x, bb.Center.y, 0)


def geometries_deplacees(geometries, indices, translation=None, angle_deg=0.0, centre=None):
    """Copies des géométries, celles de `indices` tournées autour de `centre` puis
    translatées (repère de l'esquisse)."""
    translation = translation or App.Vector()
    centre = centre or App.Vector()
    # Matrice : ramener le centre à l'origine, tourner autour de Z, revenir, translater
    m = App.Matrix()
    m.move(-centre)
    r = App.Matrix()
    r.rotateZ(math.radians(angle_deg))
    m = r.multiply(m)
    t = App.Matrix()
    t.move(centre + translation)
    m = t.multiply(m)
    nouvelles = [g.copy() for g in geometries]
    for i in indices:
        nouvelles[i].transform(m)
    return nouvelles


def deplacer_esquisse(sk, indices, translation=None, angle_deg=0.0, centre=None):
    """Déplace des courbes d'esquisse ; les courbes reliées suivent (comme SpaceClaim).
    Les courbes déplacées sont bloquées le temps de résoudre l'esquisse, puis libérées.
    Une rotation retire leurs contraintes horizontale et verticale, devenues fausses."""
    import Sketcher
    indices = sorted(set(indices))
    if not indices:
        raise GeomError("Aucune courbe choisie.")
    if abs(angle_deg) > 1e-12:
        for k in range(sk.ConstraintCount - 1, -1, -1):
            c = sk.Constraints[k]
            if c.Type in ("Horizontal", "Vertical") and c.First in indices and c.Second < 0:
                sk.delConstraint(k)
    sk.Geometry = geometries_deplacees(list(sk.Geometry), indices, translation, angle_deg, centre)
    debut = sk.ConstraintCount
    for i in indices:
        sk.addConstraint(Sketcher.Constraint("Block", i))
    resultat = sk.solve()
    for k in range(sk.ConstraintCount - 1, debut - 1, -1):
        sk.delConstraint(k)
    if resultat != 0:
        raise GeomError("Déplacer : les contraintes de l'esquisse empêchent ce déplacement.")
    return resultat
