# -*- coding: utf-8 -*-
# Noyau de l'onglet Réparer : chaque outil « analyse » une forme (liste de problèmes à
# montrer) puis la « corrige » (nouvelle forme). Aucune dépendance à l'interface :
# testable avec freecadcmd (tests/test_reparer.py).
#
# Un problème est un dict : {"type": str, "formes": [sous-formes à montrer], "texte": str,
# éventuellement "ecart": float}.
#
# Note : la tolérance de Shape.sewShape() est ignorée par FreeCAD 1.1 ; la couture tolérante
# passe par generalFuse avec une valeur floue (les bords presque confondus sont fusionnés),
# suivie d'une couture exacte.

import math

import FreeCAD as App
import Part

from concept_geom import GeomError

# Réglages par défaut (modifiables dans l'outil en tapant une valeur)
TOL_COUTURE = 0.01        # mm : bords considérés comme à coudre
ECART_MAX = 1.0           # mm : plus grand espace que l'outil Espaces referme
LONGUEUR_PETITE = 0.1     # mm : courbes plus courtes = petites courbes
LARGEUR_PETITE = 0.05     # mm : faces plus étroites = petites faces
AIRE_PETITE = 0.05        # mm² : faces plus petites = petites faces
TOL_INEXACTE = 0.01       # mm : arêtes de tolérance plus grande = inexactes
TOL_SIMPLIFIER = 0.01     # mm : écart admis pour remplacer une surface libre
ANGLE_LISSE = 30.0        # degrés : courbes enchaînées sans cassure (Ajuster les courbes)

V = App.Vector


def _probleme(type_, formes, texte, **plus):
    p = {"type": type_, "formes": list(formes), "texte": texte}
    p.update(plus)
    return p


def _compound(formes):
    formes = [f for f in formes if f is not None and not f.isNull()]
    if len(formes) == 1:
        return formes[0]
    return Part.makeCompound(formes)


# =============================================================================
# Outils communs
# =============================================================================

def est_couture(arete, face):
    """Arête de couture d'une surface fermée (cylindre, sphère…) : bordée deux fois par la
    même face, ce n'est pas un bord libre."""
    try:
        return arete.isSeam(face)
    except Exception:
        return False


def bords_libres(forme):
    """Arêtes bordées par une seule face (hors arêtes de couture)."""
    libres = []
    for e in forme.Edges:
        faces = forme.ancestorsOfType(e, Part.Face)
        if len(faces) == 1 and not est_couture(e, faces[0]):
            libres.append(e)
    return libres


def solidifier(forme):
    """Chaque coque fermée devient un solide (orientation corrigée) ; le reste est gardé."""
    resultat = []
    coques = forme.Shells
    deja = []
    for coque in coques:
        deja.extend(coque.Faces)
        if coque.isClosed():
            try:
                solide = Part.Solid(coque)
                fix = Part.ShapeFix.Solid(solide)
                fix.perform()
                solide = fix.solid() if hasattr(fix, "solid") else fix.shape()
                if solide.Volume < 0:
                    solide.reverse()
                resultat.append(solide)
                continue
            except Exception:
                pass
        resultat.append(coque)
    for f in forme.Faces:
        if not any(f.isSame(g) for g in deja):
            resultat.append(f)
    for e in forme.Edges:
        if not forme.ancestorsOfType(e, Part.Face):
            resultat.append(e)
    return _compound(resultat)


def _separer_solides(forme):
    """(solides valides et fermés, autres faces) : les outils de couture ne touchent pas
    aux solides déjà bons."""
    bons = [s for s in forme.Solids if s.isValid() and all(c.isClosed() for c in s.Shells)]
    autres = [f for f in forme.Faces if not any(any(f.isSame(g) for g in s.Faces) for s in bons)]
    return bons, autres


def _arete_proche(e1, e2, tol):
    """Vrai si e1 longe e2 à moins de tol (début, milieu et fin de e1)."""
    b1, b2 = e1.BoundBox, e2.BoundBox
    b1.enlarge(tol)
    if not b1.intersect(b2):
        return False
    p = [e1.valueAt(e1.FirstParameter), e1.valueAt((e1.FirstParameter + e1.LastParameter) / 2),
         e1.valueAt(e1.LastParameter)]
    try:
        return all(Part.Vertex(q).distToShape(e2)[0] <= tol for q in p)
    except Exception:
        return False


def _ecart(e1, e2):
    try:
        return e1.distToShape(e2)[0]
    except Exception:
        return float("inf")


# =============================================================================
# SOLIDIFIER : coudre, espaces, faces manquantes
# =============================================================================

def _paires_libres(forme, tol_min, tol_max):
    """Paires de bords libres séparés de plus de tol_min et de tol_max au plus."""
    libres = bords_libres(forme)
    paires = []
    vus = set()
    for i, e1 in enumerate(libres):
        for j in range(i + 1, len(libres)):
            e2 = libres[j]
            if j in vus:
                continue
            if _arete_proche(e1, e2, tol_max) or _arete_proche(e2, e1, tol_max):
                d = max(_ecart(e1, e2), 0.0)
                # écart réel : le plus grand des écarts aux extrémités
                d = max(d, max(Part.Vertex(v.Point).distToShape(e2)[0] for v in e1.Vertexes))
                if d > tol_min:
                    paires.append((e1, e2, d))
                    vus.add(j)
                    break
    return paires


def analyser_coudre(forme, tol=TOL_COUTURE):
    """Bords libres qui longent un autre bord libre à moins de tol : faces à coudre."""
    return [_probleme("coudre", [a, b], "bord à coudre", ecart=d)
            for a, b, d in _paires_libres(forme, -1.0, tol)]


def coudre(forme, tol=TOL_COUTURE):
    """Coud les faces dont les bords sont à moins de tol, puis forme des solides."""
    bons, faces = _separer_solides(forme)
    if len(faces) < 2:
        raise GeomError("Rien à coudre : pas de faces libres.")
    try:
        fusion = faces[0].generalFuse(faces[1:], tol)[0]
    except Exception as exc:
        raise GeomError(f"Couture impossible : {exc}")
    coque = Part.makeCompound(fusion.Faces)
    coque.sewShape()
    resultat = solidifier(coque)
    return _compound(bons + [resultat])


def analyser_espaces(forme, tol_min=TOL_COUTURE, ecart_max=ECART_MAX):
    """Espaces entre faces : bords libres face à face, séparés de tol_min à ecart_max."""
    return [_probleme("espace", [a, b], f"espace de {d:.3f} mm", ecart=d)
            for a, b, d in _paires_libres(forme, tol_min, ecart_max)]


def refermer_espaces(forme, problemes):
    """Referme les espaces trouvés (couture avec une tolérance juste au-dessus du plus grand)."""
    if not problemes:
        raise GeomError("Aucun espace à refermer.")
    plus_grand = max(p["ecart"] for p in problemes)
    return coudre(forme, plus_grand * 1.05 + 1e-6)


def _boucles_libres(forme):
    """Contours fermés formés par les bords libres (trous laissés par des faces absentes)."""
    libres = bords_libres(forme)
    if not libres:
        return []
    boucles = []
    for groupe in Part.sortEdges(libres):
        try:
            fil = Part.Wire(groupe)
        except Exception:
            continue
        if fil.isClosed():
            boucles.append(fil)
    return boucles


def analyser_faces_manquantes(forme):
    return [_probleme("face_manquante", b.Edges, f"face manquante ({len(b.Edges)} bords)")
            for b in _boucles_libres(forme)]


def face_sur_contour(fil):
    """Face plane si le contour est plan, sinon surface de remplissage."""
    try:
        f = Part.Face(fil)
        if f.isValid() and f.Area > 1e-9:
            return f
    except Exception:
        pass
    try:
        return Part.makeFilledFace(fil.Edges)
    except Exception as exc:
        raise GeomError(f"Impossible de recréer une face sur ce contour : {exc}")


def recreer_faces_manquantes(forme):
    boucles = _boucles_libres(forme)
    if not boucles:
        raise GeomError("Aucune face manquante.")
    bons, faces = _separer_solides(forme)
    nouvelles = [face_sur_contour(b) for b in boucles]
    coque = Part.makeCompound(faces + nouvelles)
    coque.sewShape()
    return _compound(bons + [solidifier(coque)])


# =============================================================================
# ARÊTES ET FACES EN TROP
# =============================================================================

def _meme_courbe(e1, e2, tol=1e-6):
    c1, c2 = e1.Curve, e2.Curve
    if isinstance(c1, Part.Line) and isinstance(c2, Part.Line):
        d1 = App.Vector(c1.Direction).normalize()
        d2 = App.Vector(c2.Direction).normalize()
        if abs(abs(d1.dot(d2)) - 1) > 1e-9:
            return False
        w = e2.Vertexes[0].Point - App.Vector(c1.Location)
        return w.cross(d1).Length < tol
    if isinstance(c1, Part.Circle) and isinstance(c2, Part.Circle):
        return ((c1.Center - c2.Center).Length < tol and abs(c1.Radius - c2.Radius) < tol
                and abs(abs(App.Vector(c1.Axis).dot(App.Vector(c2.Axis))) - 1) < 1e-9)
    return False


def analyser_aretes_divisees(forme):
    """Sommets où une arête est coupée en deux morceaux de la même courbe, entre les mêmes faces."""
    problemes = []
    for v in forme.Vertexes:
        aretes = forme.ancestorsOfType(v, Part.Edge)
        if len(aretes) != 2:
            continue
        a, b = aretes
        if not _meme_courbe(a, b):
            continue
        fa = forme.ancestorsOfType(a, Part.Face)
        fb = forme.ancestorsOfType(b, Part.Face)
        if len(fa) != len(fb) or not all(any(f.isSame(g) for g in fb) for f in fa):
            continue
        problemes.append(_probleme("arete_divisee", [v], "arête divisée"))
    return problemes


def _meme_support(f1, f2, tol=1e-6):
    s1, s2 = f1.Surface, f2.Surface
    if isinstance(s1, Part.Plane) and isinstance(s2, Part.Plane):
        n1, n2 = App.Vector(s1.Axis), App.Vector(s2.Axis)
        if abs(abs(n1.dot(n2)) - 1) > 1e-9:
            return False
        return abs((App.Vector(s2.Position) - App.Vector(s1.Position)).dot(n1)) < tol
    if isinstance(s1, Part.Cylinder) and isinstance(s2, Part.Cylinder):
        a1, a2 = App.Vector(s1.Axis), App.Vector(s2.Axis)
        if abs(s1.Radius - s2.Radius) > tol or abs(abs(a1.dot(a2)) - 1) > 1e-9:
            return False
        w = App.Vector(s2.Center) - App.Vector(s1.Center)
        return (w - a1 * w.dot(a1)).Length < tol
    if isinstance(s1, Part.Sphere) and isinstance(s2, Part.Sphere):
        return (App.Vector(s1.Center) - App.Vector(s2.Center)).Length < tol and abs(s1.Radius - s2.Radius) < tol
    return False


def analyser_aretes_surnumeraires(forme):
    """Arêtes entre deux faces du même support (plan, cylindre, sphère) : inutiles."""
    problemes = []
    for e in forme.Edges:
        faces = forme.ancestorsOfType(e, Part.Face)
        if len(faces) == 2 and not faces[0].isSame(faces[1]) and _meme_support(faces[0], faces[1]):
            problemes.append(_probleme("arete_surnumeraire", [e], "arête en trop"))
    return problemes


def unifier(forme, aretes=True, faces=True):
    """Fusionne les faces et/ou arêtes qui reposent sur la même géométrie."""
    try:
        u = Part.ShapeUpgrade.UnifySameDomain(forme, aretes, faces, False)
        u.build()
        r = u.shape()
    except Exception as exc:
        raise GeomError(f"Fusion impossible : {exc}")
    if r.isNull():
        raise GeomError("Fusion impossible.")
    return r


def fusionner_aretes_divisees(forme):
    return unifier(forme, aretes=True, faces=False)


def retirer_aretes_surnumeraires(forme):
    return unifier(forme, aretes=True, faces=True)


def analyser_faces_dupliquees(forme, tol=TOL_COUTURE):
    """Faces en double : même support, même aire, même centre."""
    faces = forme.Faces
    problemes = []
    doublons = set()
    for i, f1 in enumerate(faces):
        if i in doublons:
            continue
        for j in range(i + 1, len(faces)):
            if j in doublons:
                continue
            f2 = faces[j]
            if abs(f1.Area - f2.Area) > tol * max(1.0, f1.Area) ** 0.5:
                continue
            if (f1.CenterOfMass - f2.CenterOfMass).Length > tol:
                continue
            if type(f1.Surface) is not type(f2.Surface):
                continue
            try:
                if f1.distToShape(f2)[0] > tol:
                    continue
            except Exception:
                continue
            doublons.add(j)
            problemes.append(_probleme("face_dupliquee", [f2], "face en double", indice=j))
    return problemes


def retirer_faces_dupliquees(forme, problemes):
    if not problemes:
        raise GeomError("Aucune face en double.")
    a_retirer = [p["formes"][0] for p in problemes]
    gardees = [f for f in forme.Faces if not any(f.isSame(g) for g in a_retirer)]
    # Une seule face par groupe de doublons (faces géométriquement identiques mais distinctes)
    retenues = []
    for f in gardees:
        if any(abs(f.Area - g.Area) < 1e-9 and (f.CenterOfMass - g.CenterOfMass).Length < 1e-9
               and type(f.Surface) is type(g.Surface) for g in retenues):
            continue
        retenues.append(f)
    coque = Part.makeCompound(retenues)
    coque.sewShape()
    return solidifier(coque)


# =============================================================================
# RÉPARER LES COURBES (arêtes isolées : contours importés, filaires)
# =============================================================================

def courbes_isolees(forme):
    """Arêtes qui ne bordent aucune face."""
    if not forme.Faces:
        return list(forme.Edges)
    return [e for e in forme.Edges if not forme.ancestorsOfType(e, Part.Face)]


def _reste_de_forme(forme):
    """Ce qui n'est pas une courbe isolée (solides, coques, faces), gardé tel quel."""
    return [s for s in (forme.Solids or [])] + \
        [c for c in forme.Shells if not any(any(c.isSame(sh) for sh in s.Shells) for s in forme.Solids)] + \
        [f for f in forme.Faces if not forme.ancestorsOfType(f, Part.Shell)]


def _arete_entre(arete, debut, fin):
    """Même courbe, extrémités déplacées en debut et fin."""
    c = arete.Curve
    if isinstance(c, Part.Line):
        return Part.LineSegment(debut, fin).toShape()
    milieu = arete.valueAt((arete.FirstParameter + arete.LastParameter) / 2)
    if isinstance(c, Part.Circle) and not arete.isClosed():
        try:
            return Part.Arc(debut, milieu, fin).toShape()
        except Exception:
            pass
    pts = arete.discretize(24)
    pts[0], pts[-1] = debut, fin
    b = Part.BSplineCurve()
    b.interpolate(pts)
    return b.toShape()


def _extremites(e):
    return e.Vertexes[0].Point, e.Vertexes[-1].Point


def analyser_petites_courbes(forme, longueur=LONGUEUR_PETITE):
    return [_probleme("petite_courbe", [e], f"courbe de {e.Length:.3f} mm")
            for e in courbes_isolees(forme) if e.Length < longueur]


def retirer_petites_courbes(forme, longueur=LONGUEUR_PETITE):
    """Supprime les courbes trop courtes ; leurs voisines se rejoignent en leur milieu."""
    aretes = courbes_isolees(forme)
    petites = [e for e in aretes if e.Length < longueur]
    if not petites:
        raise GeomError("Aucune petite courbe.")
    gardees = [e for e in aretes if not any(e.isSame(p) for p in petites)]
    for p in petites:
        a, b = _extremites(p)
        m = (a + b) * 0.5
        nouvelles = []
        for e in gardees:
            d, f = _extremites(e)
            d2 = m if ((d - a).Length < 1e-7 or (d - b).Length < 1e-7) else d
            f2 = m if ((f - a).Length < 1e-7 or (f - b).Length < 1e-7) else f
            nouvelles.append(e if (d2 is d and f2 is f) else _arete_entre(e, d2, f2))
        gardees = nouvelles
    return _compound(_reste_de_forme(forme) + gardees)


def analyser_espaces_courbes(forme, tol=TOL_COUTURE * 10):
    """Extrémités de courbes presque jointives (écart de 1e-7 à tol)."""
    aretes = courbes_isolees(forme)
    problemes = []
    vus = set()
    for i, e1 in enumerate(aretes):
        for k1, p1 in enumerate(_extremites(e1)):
            for j, e2 in enumerate(aretes):
                if j <= i:
                    continue
                for k2, p2 in enumerate(_extremites(e2)):
                    d = (p1 - p2).Length
                    if 1e-7 < d <= tol and (j, k2) not in vus and (i, k1) not in vus:
                        vus.update({(i, k1), (j, k2)})
                        problemes.append(_probleme("espace_courbes", [Part.Vertex(p1), Part.Vertex(p2)],
                                                   f"espace de {d:.3f} mm", paire=(i, k1, j, k2), ecart=d))
    return problemes


def refermer_espaces_courbes(forme, tol=TOL_COUTURE * 10):
    aretes = courbes_isolees(forme)
    problemes = analyser_espaces_courbes(forme, tol)
    if not problemes:
        raise GeomError("Aucun espace entre courbes.")
    ext = [list(_extremites(e)) for e in aretes]
    for p in problemes:
        i, k1, j, k2 = p["paire"]
        m = (ext[i][k1] + ext[j][k2]) * 0.5
        ext[i][k1] = ext[j][k2] = m
    nouvelles = []
    for e, (d, f) in zip(aretes, ext):
        a, b = _extremites(e)
        nouvelles.append(e if ((a - d).Length < 1e-12 and (b - f).Length < 1e-12) else _arete_entre(e, d, f))
    return _compound(_reste_de_forme(forme) + nouvelles)


def _meme_arete(e1, e2, tol):
    if abs(e1.Length - e2.Length) > tol:
        return False
    a1, b1 = _extremites(e1)
    a2, b2 = _extremites(e2)
    bouts = ((a1 - a2).Length < tol and (b1 - b2).Length < tol) or \
        ((a1 - b2).Length < tol and (b1 - a2).Length < tol)
    if not bouts:
        return False
    m1 = e1.valueAt((e1.FirstParameter + e1.LastParameter) / 2)
    return Part.Vertex(m1).distToShape(e2)[0] < tol


def analyser_courbes_dupliquees(forme, tol=1e-4):
    aretes = courbes_isolees(forme)
    problemes, vus = [], set()
    for i, e1 in enumerate(aretes):
        for j in range(i + 1, len(aretes)):
            if j not in vus and _meme_arete(e1, aretes[j], tol):
                vus.add(j)
                problemes.append(_probleme("courbe_dupliquee", [aretes[j]], "courbe en double", indice=j))
    return problemes


def retirer_courbes_dupliquees(forme, tol=1e-4):
    aretes = courbes_isolees(forme)
    a_retirer = {p["indice"] for p in analyser_courbes_dupliquees(forme, tol)}
    if not a_retirer:
        raise GeomError("Aucune courbe en double.")
    return _compound(_reste_de_forme(forme) + [e for k, e in enumerate(aretes) if k not in a_retirer])


# --- Ajuster les courbes : chaînes de petits segments remplacées par une ligne, un arc ou une spline

def _chaines_segments(aretes, angle_max=ANGLE_LISSE, minimum=4):
    """Chaînes de segments de droite enchaînés sans cassure (au moins `minimum` segments)."""
    segs = [e for e in aretes if isinstance(e.Curve, Part.Line)]
    chaines = []
    for groupe in Part.sortEdges(segs):
        courant = [groupe[0]]
        for e in groupe[1:]:
            a, b = courant[-1], e
            da = _extremites(a)[1] - _extremites(a)[0]
            db = _extremites(b)[1] - _extremites(b)[0]
            if da.Length < 1e-12 or db.Length < 1e-12:
                continue
            angle = math.degrees(da.getAngle(db))
            if angle <= angle_max and (_extremites(a)[1] - _extremites(b)[0]).Length < 1e-6:
                courant.append(e)
            else:
                if len(courant) >= minimum:
                    chaines.append(courant)
                courant = [e]
        if len(courant) >= minimum:
            chaines.append(courant)
    return chaines


def _points_chaine(chaine):
    pts = [_extremites(chaine[0])[0]] + [_extremites(e)[1] for e in chaine]
    return pts


def _cercle_par(pts):
    """Cercle passant au mieux par des points (plan moyen, ajustement algébrique)."""
    c = Part.Arc(pts[0], pts[len(pts) // 2], pts[-1])
    cercle = c.toShape().Curve
    centre, r = App.Vector(cercle.Center), cercle.Radius
    ecart = max(abs((p - centre).Length - r) for p in pts)
    return cercle, ecart


def courbe_ajustee(chaine, tol=TOL_SIMPLIFIER):
    """Ligne, arc ou spline remplaçant une chaîne de segments."""
    pts = _points_chaine(chaine)
    a, b = pts[0], pts[-1]
    ab = b - a
    if ab.Length > 1e-9:
        u = App.Vector(ab).normalize()
        ecart = max(((p - a) - u * (p - a).dot(u)).Length for p in pts)
        if ecart <= tol:
            return Part.LineSegment(a, b).toShape(), "ligne"
    try:
        _, ecart = _cercle_par(pts)
        if ecart <= tol and (pts[0] - pts[-1]).Length > 1e-9:
            return Part.Arc(pts[0], pts[len(pts) // 2], pts[-1]).toShape(), "arc"
    except Exception:
        pass
    sp = Part.BSplineCurve()
    sp.approximate(Points=pts, Tolerance=max(tol, 1e-6))
    return sp.toShape(), "spline"


def analyser_ajuster_courbes(forme, tol=TOL_SIMPLIFIER):
    problemes = []
    for chaine in _chaines_segments(courbes_isolees(forme)):
        _, sorte = courbe_ajustee(chaine, tol)
        problemes.append(_probleme("ajuster_courbes", chaine,
                                   f"{len(chaine)} segments remplaçables par une {sorte}" if sorte != "arc"
                                   else f"{len(chaine)} segments remplaçables par un arc"))
    return problemes


def ajuster_courbes(forme, tol=TOL_SIMPLIFIER):
    aretes = courbes_isolees(forme)
    chaines = _chaines_segments(aretes)
    if not chaines:
        raise GeomError("Aucune chaîne de segments à ajuster.")
    dans_chaine = [e for c in chaines for e in c]
    gardees = [e for e in aretes if not any(e.isSame(x) for x in dans_chaine)]
    nouvelles = [courbe_ajustee(c, tol)[0] for c in chaines]
    return _compound(_reste_de_forme(forme) + gardees + nouvelles)


# =============================================================================
# FUSIONNER ET NETTOYER : fusionner des faces, petites faces, arêtes inexactes
# =============================================================================

def fusionner_faces(forme, faces):
    """Remplace des faces voisines par une seule face : fusion exacte si elles partagent le
    même support, sinon surface de remplissage sur leur contour commun."""
    if len(faces) < 2:
        raise GeomError("Fusionner les faces : choisis au moins deux faces voisines.")
    groupe = Part.Shell([f.copy() for f in faces]) if len(faces) > 1 else faces[0]
    autres = [f for f in forme.Faces if not any(f.isSame(g) for g in faces)]
    try:
        fusion = unifier(Part.makeCompound([f.copy() for f in faces]), True, True)
        fusion.sewShape()
    except GeomError:
        fusion = None
    if fusion is None or len(fusion.Faces) != 1:
        boucles = _boucles_libres(groupe)
        if len(boucles) != 1:
            raise GeomError("Fusionner les faces : les faces doivent former un seul morceau sans trou.")
        fusion = face_sur_contour(boucles[0])
    nouvelle = fusion.Faces[0]
    coque = Part.makeCompound(autres + [nouvelle])
    coque.sewShape()
    resultat = solidifier(coque)
    return resultat


def _largeur(face):
    return 2.0 * face.Area / max(face.Length, 1e-12)


def analyser_petites_faces(forme, largeur=LARGEUR_PETITE, aire=AIRE_PETITE):
    problemes = []
    for f in forme.Faces:
        if f.Area < aire:
            problemes.append(_probleme("petite_face", [f], f"face de {f.Area:.4f} mm²"))
        elif _largeur(f) < largeur:
            problemes.append(_probleme("petite_face", [f], f"face étroite ({_largeur(f):.3f} mm)"))
    return problemes


def retirer_petites_faces(forme, problemes):
    faces = [p["formes"][0] for p in problemes]
    if not faces:
        raise GeomError("Aucune petite face.")
    try:
        r = forme.defeaturing(faces)
        if r.isValid() and not r.isNull() and len(r.Faces) < len(forme.Faces):
            return r
    except Exception:
        pass
    fix = Part.ShapeFix.FixSmallFace(forme)
    fix.Precision = max(LARGEUR_PETITE, 1e-6)
    fix.perform()
    r = fix.shape()
    if r.isNull() or len(r.Faces) >= len(forme.Faces):
        raise GeomError("Ces petites faces n'ont pas pu être retirées.")
    return r


def analyser_aretes_inexactes(forme, tol=TOL_INEXACTE):
    return [_probleme("arete_inexacte", [e], f"tolérance {e.Tolerance:.4f} mm")
            for e in forme.Edges if e.Tolerance > tol]


def corriger_aretes_inexactes(forme, tol=TOL_INEXACTE):
    """Recalcule les arêtes (paramétrage, courbes sur les faces) et réduit leur tolérance."""
    fix = Part.ShapeFix.Shape(forme)
    fix.Precision = 1e-7
    fix.MinTolerance = 1e-7
    fix.MaxTolerance = max(tol, 1e-7)
    fix.perform()
    r = fix.shape()
    try:
        Part.ShapeFix.sameParameter(r, True, 1e-7)
    except Exception:
        pass
    try:
        r.limitTolerance(1e-7, max(tol, 1e-7))
    except Exception:
        pass
    return r


# =============================================================================
# SIMPLIFIER : surfaces libres remplacées par de vrais plans et cylindres
# =============================================================================

def _valeurs_propres_sym3(m):
    """Valeurs et vecteurs propres d'une matrice symétrique 3x3 (méthode de Jacobi)."""
    a = [row[:] for row in m]
    vec = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
    for _ in range(60):
        p, q, plus = 0, 1, abs(a[0][1])
        for i, j in ((0, 2), (1, 2)):
            if abs(a[i][j]) > plus:
                p, q, plus = i, j, abs(a[i][j])
        if plus < 1e-15:
            break
        theta = 0.5 * math.atan2(2 * a[p][q], a[q][q] - a[p][p])
        c, s = math.cos(theta), math.sin(theta)
        for k in range(3):
            akp, akq = a[k][p], a[k][q]
            a[k][p], a[k][q] = c * akp - s * akq, s * akp + c * akq
        for k in range(3):
            apk, aqk = a[p][k], a[q][k]
            a[p][k], a[q][k] = c * apk - s * aqk, s * apk + c * aqk
        for k in range(3):
            vkp, vkq = vec[k][p], vec[k][q]
            vec[k][p], vec[k][q] = c * vkp - s * vkq, s * vkp + c * vkq
    valeurs = [a[i][i] for i in range(3)]
    vecteurs = [V(vec[0][i], vec[1][i], vec[2][i]) for i in range(3)]
    return valeurs, vecteurs


def _echantillon(face, n=7):
    u0, u1, v0, v1 = face.ParameterRange
    pts, normales = [], []
    for i in range(n):
        for j in range(n):
            u = u0 + (u1 - u0) * (i + 0.5) / n
            v = v0 + (v1 - v0) * (j + 0.5) / n
            if not face.isInside(face.valueAt(u, v), 1e-6, True):
                continue
            pts.append(face.valueAt(u, v))
            try:
                normales.append(face.normalAt(u, v))
            except Exception:
                pass
    for e in face.Edges:
        pts.extend(e.discretize(8))
    return pts, normales


def _ajuster_plan(pts):
    g = V()
    for p in pts:
        g += p
    g = g * (1.0 / len(pts))
    m = [[0.0] * 3 for _ in range(3)]
    for p in pts:
        d = p - g
        c = (d.x, d.y, d.z)
        for i in range(3):
            for j in range(3):
                m[i][j] += c[i] * c[j]
    valeurs, vecteurs = _valeurs_propres_sym3(m)
    n = vecteurs[valeurs.index(min(valeurs))]
    ecart = max(abs((p - g).dot(n)) for p in pts)
    return g, n, ecart


def _ajuster_cylindre(pts, normales):
    if len(normales) < 6:
        return None
    m = [[0.0] * 3 for _ in range(3)]
    for n in normales:
        c = (n.x, n.y, n.z)
        for i in range(3):
            for j in range(3):
                m[i][j] += c[i] * c[j]
    valeurs, vecteurs = _valeurs_propres_sym3(m)
    axe = vecteurs[valeurs.index(min(valeurs))]
    if axe.Length < 1e-9:
        return None
    axe.normalize()
    # Repère du plan perpendiculaire à l'axe
    t = V(1, 0, 0) if abs(axe.x) < 0.9 else V(0, 1, 0)
    e1 = axe.cross(t).normalize()
    e2 = axe.cross(e1)
    xy = [((p.dot(e1)), (p.dot(e2))) for p in pts]
    # Cercle algébrique (Kåsa) : x² + y² + D x + E y + F = 0
    sxx = sum(x * x for x, _ in xy); syy = sum(y * y for _, y in xy); sxy = sum(x * y for x, y in xy)
    sx = sum(x for x, _ in xy); sy = sum(y for _, y in xy); n = len(xy)
    sz = [x * x + y * y for x, y in xy]
    bx = -sum(z * x for z, (x, _) in zip(sz, xy)); by = -sum(z * y for z, (_, y) in zip(sz, xy)); b1 = -sum(sz)
    a_ = [[sxx, sxy, sx], [sxy, syy, sy], [sx, sy, n]]
    det = (a_[0][0] * (a_[1][1] * a_[2][2] - a_[1][2] * a_[2][1]) - a_[0][1] * (a_[1][0] * a_[2][2] - a_[1][2] * a_[2][0])
           + a_[0][2] * (a_[1][0] * a_[2][1] - a_[1][1] * a_[2][0]))
    if abs(det) < 1e-18:
        return None

    def remplacer(col, b):
        mm = [row[:] for row in a_]
        for k in range(3):
            mm[k][col] = b[k]
        return (mm[0][0] * (mm[1][1] * mm[2][2] - mm[1][2] * mm[2][1]) - mm[0][1] * (mm[1][0] * mm[2][2] - mm[1][2] * mm[2][0])
                + mm[0][2] * (mm[1][0] * mm[2][1] - mm[1][1] * mm[2][0]))
    b = [bx, by, b1]
    d_, e_, f_ = remplacer(0, b) / det, remplacer(1, b) / det, remplacer(2, b) / det
    cx, cy = -d_ / 2, -e_ / 2
    r2 = cx * cx + cy * cy - f_
    if r2 <= 0:
        return None
    r = math.sqrt(r2)
    ecart = max(abs(math.hypot(x - cx, y - cy) - r) for x, y in xy)
    centre = e1 * cx + e2 * cy
    # centre ramené au niveau du premier point le long de l'axe
    centre = centre + axe * pts[0].dot(axe)
    return centre, axe, r, ecart


def _surface_libre(face):
    return not isinstance(face.Surface, (Part.Plane, Part.Cylinder, Part.Cone, Part.Sphere, Part.Toroid))


def reconnaitre(face, tol=TOL_SIMPLIFIER):
    """('plan', (point, normale)) ou ('cylindre', (centre, axe, rayon)) ou None."""
    pts, normales = _echantillon(face)
    if len(pts) < 4:
        return None
    g, n, ecart = _ajuster_plan(pts)
    if ecart <= tol:
        return "plan", (g, n)
    cyl = _ajuster_cylindre(pts, normales)
    if cyl is not None and cyl[3] <= tol:
        return "cylindre", cyl[:3]
    return None


def analyser_simplifier(forme, tol=TOL_SIMPLIFIER):
    problemes = []
    for f in forme.Faces:
        if not _surface_libre(f):
            continue
        r = reconnaitre(f, tol)
        if r is not None:
            nom = "un plan" if r[0] == "plan" else "un cylindre"
            problemes.append(_probleme("simplifier", [f], f"surface libre remplaçable par {nom}"))
    return problemes


def _arete_simplifiee(e, tol):
    """Arête libre (spline) remplacée par une ligne ou un arc si elle en est assez proche."""
    if isinstance(e.Curve, (Part.Line, Part.Circle)):
        return e
    pts = e.discretize(16)
    a, b = pts[0], pts[-1]
    if (b - a).Length > 1e-9:
        u = App.Vector(b - a).normalize()
        if max(((p - a) - u * (p - a).dot(u)).Length for p in pts) <= tol:
            return Part.LineSegment(a, b).toShape()
    try:
        if e.isClosed():
            # cercle complet : trois points bien répartis (le premier et le dernier sont confondus)
            c = Part.Circle(pts[0], pts[5], pts[10])
            centre = App.Vector(c.Center)
            if max(abs((p - centre).Length - c.Radius) for p in pts) <= tol:
                return Part.Edge(c)
        else:
            _, ecart = _cercle_par(pts)
            if ecart <= tol:
                return Part.Arc(a, pts[len(pts) // 2], b).toShape()
    except Exception:
        pass
    return e


def _cylindre_par_bornes(surface, face):
    """Morceau de cylindre découpé par bornes d'angle et de hauteur : cas d'une face bordée par
    des cercles perpendiculaires à l'axe (avec ou sans arête de couture)."""
    uv = [surface.parameter(p) for e in face.Edges for p in e.discretize(24)]
    vs = [v for _, v in uv]
    us = sorted(u % (2 * math.pi) for u, _ in uv)
    trous = [(us[k + 1] - us[k], k) for k in range(len(us) - 1)] + [(us[0] + 2 * math.pi - us[-1], len(us) - 1)]
    trou, k = max(trous)
    if trou < 0.5:                                   # tout le tour
        u0, u1 = 0.0, 2 * math.pi
    else:                                            # secteur : on part après le plus grand trou
        u0 = us[(k + 1) % len(us)]
        u1 = u0 + 2 * math.pi - trou
    return surface.toShape(u0, u1, min(vs), max(vs))


def _face_simplifiee(face, sorte, params, tol):
    fils = []
    for w in face.Wires:
        try:
            fils.append(Part.Wire([_arete_simplifiee(e, tol) for e in w.OrderedEdges]))
        except Exception:
            fils.append(w)
    if sorte == "plan":
        nouvelle = Part.makeFace(fils, "Part::FaceMakerBullseye").Faces[0]
    else:
        centre, axe, r = params
        surface = Part.Cylinder()
        surface.Center, surface.Axis, surface.Radius = centre, axe, r
        try:
            nouvelle = Part.Face(surface, fils)
            fix = Part.ShapeFix.Face(nouvelle)
            fix.perform()
            nouvelle = fix.face()
        except Exception:
            nouvelle = None
        if nouvelle is None or not nouvelle.isValid():
            nouvelle = _cylindre_par_bornes(surface, face)
    if not nouvelle.isValid() or abs(nouvelle.Area - face.Area) > max(1e-3, face.Area * 0.01):
        raise GeomError("Simplifier : face reconstruite trop différente.")
    return nouvelle


def simplifier(forme, tol=TOL_SIMPLIFIER):
    """Remplace les surfaces libres reconnues par des plans et des cylindres, puis recoud."""
    remplacees = 0
    faces = []
    for f in forme.Faces:
        nouvelle = f
        if _surface_libre(f):
            r = reconnaitre(f, tol)
            if r is not None:
                try:
                    nouvelle = _face_simplifiee(f, r[0], r[1], tol)
                    remplacees += 1
                except Exception:
                    nouvelle = f
        faces.append(nouvelle)
    if not remplacees:
        raise GeomError("Simplifier : aucune surface libre reconnue comme plan ou cylindre.")
    fusion = faces[0].generalFuse(faces[1:], max(tol, 1e-6))[0] if len(faces) > 1 else faces[0]
    coque = Part.makeCompound(fusion.Faces)
    coque.sewShape()
    return solidifier(coque), remplacees


# =============================================================================
# Registre : nom de l'outil -> (analyse, correction) pour l'interface
# =============================================================================

def bilan(forme):
    """Résumé lisible d'une forme (affiché après une correction)."""
    s = forme
    morceaux = []
    if s.Solids:
        morceaux.append(f"{len(s.Solids)} solide(s)")
    coques = [c for c in s.Shells if not c.isClosed()]
    if coques:
        morceaux.append(f"{len(coques)} coque(s) ouverte(s)")
    morceaux.append(f"{len(s.Faces)} faces")
    libres = len(bords_libres(s)) if s.Faces else 0
    if libres:
        morceaux.append(f"{libres} bord(s) libre(s)")
    morceaux.append("valide" if s.isValid() else "non valide")
    return ", ".join(morceaux)


# =============================================================================
# Registre des outils de l'onglet Réparer (utilisé par fastcad_outils.OutilReparer)
#   titre, aide, quoi (ce qui est montré en orange), tol (valeur par défaut, None si
#   l'outil n'en a pas), analyser(forme, tol), corriger(forme, problemes, tol).
#   faces : l'outil travaille sur les faces sélectionnées (Fusionner les faces).
# =============================================================================

OUTILS = {
    "FastCad_Coudre": dict(
        titre="Coudre", quoi="bord(s) à coudre", tol=TOL_COUTURE,
        aide="Coud les faces séparées dont les bords se touchent et en fait des solides.",
        analyser=analyser_coudre, corriger=lambda f, p, t: coudre(f, t)),
    "FastCad_Espaces": dict(
        titre="Espaces", quoi="espace(s) entre faces", tol=ECART_MAX,
        aide="Referme les petits espaces entre faces voisines (jusqu'à la tolérance).",
        analyser=lambda f, t: analyser_espaces(f, TOL_COUTURE, t),
        corriger=lambda f, p, t: refermer_espaces(f, p)),
    "FastCad_FacesManquantes": dict(
        titre="Faces manquantes", quoi="face(s) manquante(s)", tol=None,
        aide="Recrée les faces absentes sur les contours ouverts, puis ferme le solide.",
        analyser=lambda f, t: analyser_faces_manquantes(f),
        corriger=lambda f, p, t: recreer_faces_manquantes(f)),
    "FastCad_AretesDivisees": dict(
        titre="Arêtes divisées", quoi="arête(s) coupée(s) en deux", tol=None,
        aide="Réunit les arêtes coupées en plusieurs morceaux d'une même courbe.",
        analyser=lambda f, t: analyser_aretes_divisees(f),
        corriger=lambda f, p, t: fusionner_aretes_divisees(f)),
    "FastCad_AretesSurnumeraires": dict(
        titre="Arêtes surnuméraires", quoi="arête(s) en trop", tol=None,
        aide="Supprime les arêtes entre deux faces de même surface (plan, cylindre, sphère).",
        analyser=lambda f, t: analyser_aretes_surnumeraires(f),
        corriger=lambda f, p, t: retirer_aretes_surnumeraires(f)),
    "FastCad_FacesDupliquees": dict(
        titre="Faces dupliquées", quoi="face(s) en double", tol=None,
        aide="Supprime les faces posées deux fois au même endroit.",
        analyser=lambda f, t: analyser_faces_dupliquees(f),
        corriger=lambda f, p, t: retirer_faces_dupliquees(f, p)),
    "FastCad_AjusterCourbes": dict(
        titre="Ajuster les courbes", quoi="chaîne(s) de segments", tol=TOL_SIMPLIFIER,
        aide="Remplace les chaînes de petits segments par une ligne, un arc ou une courbe lisse.",
        analyser=analyser_ajuster_courbes, corriger=lambda f, p, t: ajuster_courbes(f, t)),
    "FastCad_EspacesCourbes": dict(
        titre="Espaces entre courbes", quoi="espace(s) entre courbes", tol=TOL_COUTURE * 10,
        aide="Rejoint les extrémités de courbes presque jointives.",
        analyser=analyser_espaces_courbes, corriger=lambda f, p, t: refermer_espaces_courbes(f, t)),
    "FastCad_CourbesDupliquees": dict(
        titre="Courbes dupliquées", quoi="courbe(s) en double", tol=None,
        aide="Supprime les courbes posées deux fois au même endroit.",
        analyser=lambda f, t: analyser_courbes_dupliquees(f),
        corriger=lambda f, p, t: retirer_courbes_dupliquees(f)),
    "FastCad_PetitesCourbes": dict(
        titre="Petites courbes", quoi="petite(s) courbe(s)", tol=LONGUEUR_PETITE,
        aide="Supprime les courbes plus courtes que la tolérance ; leurs voisines se rejoignent.",
        analyser=analyser_petites_courbes, corriger=lambda f, p, t: retirer_petites_courbes(f, t)),
    "FastCad_FusionnerFaces": dict(
        titre="Fusionner les faces", quoi="face(s) à fusionner", tol=None, faces=True,
        aide="Remplace plusieurs faces voisines sélectionnées par une seule face.",
        analyser=None, corriger=None),
    "FastCad_PetitesFaces": dict(
        titre="Petites faces", quoi="petite(s) face(s)", tol=LARGEUR_PETITE,
        aide="Supprime les faces minuscules ou très étroites (plus étroites que la tolérance).",
        analyser=lambda f, t: analyser_petites_faces(f, t),
        corriger=lambda f, p, t: retirer_petites_faces(f, p)),
    "FastCad_Simplifier": dict(
        titre="Simplifier", quoi="surface(s) libre(s) remplaçable(s)", tol=TOL_SIMPLIFIER,
        aide="Remplace les surfaces libres presque planes ou cylindriques par de vrais plans et cylindres.",
        analyser=analyser_simplifier, corriger=lambda f, p, t: simplifier(f, t)[0]),
    "FastCad_AretesInexactes": dict(
        titre="Arêtes inexactes", quoi="arête(s) inexacte(s)", tol=TOL_INEXACTE,
        aide="Recalcule les arêtes trop imprécises (tolérance plus grande que la valeur choisie).",
        analyser=analyser_aretes_inexactes, corriger=lambda f, p, t: corriger_aretes_inexactes(f, t)),
}
