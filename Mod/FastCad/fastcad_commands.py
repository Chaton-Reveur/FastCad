# -*- coding: utf-8 -*-
# Commandes propres à FastCad : vue, visibilité, mesures, création, passerelle FreeCAD.

import os
import subprocess
import sys

import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide import QtGui

import fastcad_geom as F
import fastcad_reparer
from concept_commands import ajouter_corps, appliquer, avertir, executer, remplacer_dans_objet, sous_elements
from concept_geom import GeomError, owner_solid

ICONES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
Z = App.Vector(0, 0, 1)


def icone(nom):
    return os.path.join(ICONES, nom + ".svg")


def doc_actif():
    return App.ActiveDocument is not None


# ---------------------------------------------------------------------------
# Formulaire générique
# ---------------------------------------------------------------------------

def formulaire(titre, champs):
    """champs : liste de (clé, libellé, valeur par défaut). Valeur float -> champ numérique,
    liste -> liste déroulante. Renvoie un dict ou None si annulé."""
    dlg = QtGui.QDialog(Gui.getMainWindow())
    dlg.setWindowTitle(titre)
    form = QtGui.QFormLayout(dlg)
    widgets = {}
    for cle, libelle, defaut in champs:
        if isinstance(defaut, list):
            w = QtGui.QComboBox()
            w.addItems(defaut)
        else:
            w = QtGui.QDoubleSpinBox()
            w.setRange(-1e6, 1e6)
            w.setDecimals(3)
            w.setValue(float(defaut))
        form.addRow(libelle, w)
        widgets[cle] = w
    boutons = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
    boutons.accepted.connect(dlg.accept)
    boutons.rejected.connect(dlg.reject)
    form.addRow(boutons)
    if not dlg.exec_():
        return None
    return {c: (w.currentText() if isinstance(w, QtGui.QComboBox) else w.value())
            for c, w in widgets.items()}


def afficher_resultat(titre, lignes):
    texte = "\n".join(lignes)
    App.Console.PrintMessage(f"{titre} : " + " | ".join(lignes) + "\n")
    QtGui.QMessageBox.information(Gui.getMainWindow(), titre, texte)


def nouveau_corps(nom, forme, couleur=None):
    doc = App.ActiveDocument
    obj = doc.addObject("Part::Feature", nom)
    obj.Shape = forme
    if couleur and obj.ViewObject:
        try:
            obj.ViewObject.ShapeColor = couleur
        except Exception:
            pass
    return obj


def objets_geometriques():
    return [o for o in App.ActiveDocument.Objects
            if hasattr(o, "Shape") and o.ViewObject is not None
            and o.TypeId != "Sketcher::SketchObject"]


def face_plane_selectionnee():
    """(objet, face, solide) pour la première face plane sélectionnée, sinon None."""
    for s in Gui.Selection.getSelectionEx():
        for f in sous_elements(s, Part.Face):
            if F.plane_of(f) is not None:
                solide = owner_solid(s.Object.Shape, f) if s.Object.Shape.Solids else None
                return s.Object, f, solide
    return None


def plan_selectionne():
    """Objet plan entier sélectionné (par exemple un plan de référence FastCad)."""
    for s in Gui.Selection.getSelectionEx():
        if not s.SubObjects:
            forme = s.Object.Shape if hasattr(s.Object, "Shape") else None
            if forme is not None and len(forme.Faces) == 1 and not forme.Solids:
                if F.plane_of(forme.Faces[0]) is not None:
                    return s.Object, forme.Faces[0]
    return None


class Commande:
    icone = ""
    texte = ""
    aide = ""

    def GetResources(self):
        res = {"MenuText": self.texte, "ToolTip": self.aide}
        # Les icônes au trait viennent de fastcad_icones (ruban, menus) ; le fichier .svg n'est
        # qu'un secours : ne le déclarer que s'il existe, sinon FreeCAD avertit à chaque lancement
        chemin = icone(self.icone)
        if os.path.isfile(chemin):
            res["Pixmap"] = chemin
        return res

    def IsActive(self):
        return doc_actif()


# ---------------------------------------------------------------------------
# VUE : styles d'affichage
# ---------------------------------------------------------------------------

class Style(Commande):
    def __init__(self, icone_, texte, nom_style):
        self.icone, self.texte, self.nom_style = icone_, texte, nom_style
        self.aide = f"Affichage : {texte.lower()}"

    def IsActive(self):
        return Gui.ActiveDocument is not None and Gui.ActiveDocument.ActiveView is not None

    def Activated(self):
        actions = Gui.Command.get("Std_DrawStyle").getAction() or []
        for i, a in enumerate(actions):
            if a.objectName() == self.nom_style:
                Gui.runCommand("Std_DrawStyle", i)
                return


# ---------------------------------------------------------------------------
# VUE : visibilité
# ---------------------------------------------------------------------------

class Masquer(Commande):
    icone, texte, aide = "Masquer", "Masquer", "Masque les corps sélectionnés."

    def Activated(self):
        for o in Gui.Selection.getSelection():
            o.Visibility = False
        Gui.Selection.clearSelection()


class Afficher(Commande):
    icone, texte, aide = "Afficher", "Afficher", "Affiche les corps sélectionnés (dans l'arbre)."

    def Activated(self):
        for o in Gui.Selection.getSelection():
            o.Visibility = True


class Isoler(Commande):
    icone, texte, aide = "Isoler", "Isoler", "N'affiche que les corps sélectionnés."

    def Activated(self):
        garder = set(o.Name for o in Gui.Selection.getSelection())
        if not garder:
            avertir("Sélectionne les corps à isoler.")
            return
        for o in objets_geometriques():
            o.Visibility = o.Name in garder


class ToutAfficher(Commande):
    icone, texte, aide = "ToutAfficher", "Tout afficher", "Affiche tous les corps (pas les esquisses)."

    def Activated(self):
        for o in objets_geometriques():
            # Les objets masqués par une opération (outils combinés, originaux) restent visibles ensuite
            o.Visibility = True


class Transparence(Commande):
    icone, texte, aide = "Transparence", "Transparence", "Rend les corps sélectionnés transparents (ou opaques)."

    def Activated(self):
        for o in Gui.Selection.getSelection():
            vo = o.ViewObject
            if vo is not None and hasattr(vo, "Transparency"):
                vo.Transparency = 0 if vo.Transparency > 0 else 70


# ---------------------------------------------------------------------------
# MESURES
# ---------------------------------------------------------------------------

def elements_selectionnes():
    """Sous-éléments sélectionnés (en coordonnées globales), ou objets entiers."""
    res = []
    for s in Gui.Selection.getSelectionEx():
        if s.SubObjects:
            res.extend(s.SubObjects)
        elif hasattr(s.Object, "Shape"):
            res.append(s.Object.Shape)
    return res


class MesureDistance(Commande):
    icone, texte = "MesureDistance", "Distance"
    aide = "Distance minimale entre deux éléments (points, arêtes, faces, corps)."

    def Activated(self):
        el = elements_selectionnes()
        if len(el) != 2:
            avertir("Sélectionne exactement deux éléments.")
            return
        try:
            d, dv, _, _ = F.mesure_distance(el[0], el[1])
        except Exception as exc:
            avertir(f"Mesure impossible : {exc}")
            return
        afficher_resultat("Distance", [f"Distance : {d:.4f} mm",
                                       f"ΔX : {dv.x:.4f}   ΔY : {dv.y:.4f}   ΔZ : {dv.z:.4f}"])


class MesureAngle(Commande):
    icone, texte = "MesureAngle", "Angle"
    aide = "Angle entre deux arêtes droites, deux faces planes ou deux axes."

    def Activated(self):
        el = elements_selectionnes()
        if len(el) != 2:
            avertir("Sélectionne exactement deux arêtes ou faces.")
            return
        try:
            a, s = F.mesure_angle(el[0], el[1])
        except GeomError as exc:
            avertir(str(exc))
            return
        afficher_resultat("Angle", [f"Angle : {a:.4f}°", f"Supplément : {s:.4f}°"])


class MesureRayon(Commande):
    icone, texte = "MesureRayon", "Rayon"
    aide = "Rayon et diamètre d'une arête circulaire, d'un cylindre, d'une sphère ou d'un congé."

    def Activated(self):
        el = elements_selectionnes()
        if len(el) != 1:
            avertir("Sélectionne une seule arête circulaire ou face cylindrique.")
            return
        try:
            r = F.mesure_rayon(el[0])
        except GeomError as exc:
            avertir(str(exc))
            return
        afficher_resultat("Rayon", [f"Rayon : {r:.4f} mm", f"Diamètre : {2 * r:.4f} mm"])


# ---------------------------------------------------------------------------
# CRÉATION : primitives
# ---------------------------------------------------------------------------

def placement_de_creation():
    """Sur une face plane sélectionnée (Z sortant), sinon à l'origine."""
    sel = face_plane_selectionnee()
    if sel:
        return F.repere_sur_face(sel[1], sel[2])
    return App.Placement()


class Primitive(Commande):
    def __init__(self, icone_, texte, champs, fabrique):
        self.icone, self.texte = icone_, texte
        self.aide = (f"Crée un(e) {texte.lower()}. Si une face plane est sélectionnée, "
                     "la primitive est posée dessus.")
        self.champs, self.fabrique = champs, fabrique

    def Activated(self):
        pl = placement_de_creation()
        v = formulaire(self.texte, self.champs)
        if v is None:
            return

        def op():
            forme = self.fabrique(v, pl)
            nouveau_corps(self.texte, forme)
        executer(self.texte, op)


def _boite(v, pl):
    F.verifier_dimensions(v["l"], v["w"], v["h"])
    return F.boite(v["l"], v["w"], v["h"], pl)


def _cylindre(v, pl):
    F.verifier_dimensions(v["d"], v["h"])
    return F.cylindre(v["d"] / 2.0, v["h"], pl)


def _sphere(v, pl):
    F.verifier_dimensions(v["d"])
    return F.sphere(v["d"] / 2.0, pl)


def _cone(v, pl):
    F.verifier_dimensions(v["d1"], v["h"])
    if v["d2"] < 0:
        raise GeomError("Le diamètre du haut doit être positif ou nul.")
    return F.cone(v["d1"] / 2.0, v["d2"] / 2.0, v["h"], pl)


# ---------------------------------------------------------------------------
# CRÉATION : plan de référence
# ---------------------------------------------------------------------------

class Plan(Commande):
    icone, texte = "Plan", "Plan"
    aide = ("Crée un plan de référence : sur la face plane sélectionnée, ou sur un plan "
            "global (XY, XZ, YZ), avec un décalage. Sert d'outil pour Diviser, Fractionner, "
            "Esquisse.")

    def Activated(self):
        sel = face_plane_selectionnee()
        choix = (["Face sélectionnée"] if sel else []) + ["XY", "XZ", "YZ"]
        v = formulaire("Plan de référence", [("base", "Base", choix), ("dec", "Décalage (mm)", 0.0)])
        if v is None:
            return

        def op():
            if v["base"] == "Face sélectionnée":
                p, n = F.plane_of(sel[1])
                if sel[2] is not None:
                    from concept_geom import outward_normal
                    n = outward_normal(sel[2], sel[1])
                nom = "Plan"
            else:
                p, n = F.PLANS_GLOBAUX[v["base"]]
                nom = "Plan " + v["base"]
            boite = App.BoundBox()
            for o in objets_geometriques():
                if o.Shape.BoundBox.isValid():
                    boite.add(o.Shape.BoundBox)
            taille = max(100.0, boite.DiagonalLength * 1.2) if boite.isValid() else 100.0
            forme = F.plan_reference(p, n, v["dec"], taille)
            obj = nouveau_corps(nom, forme, (0.4, 0.6, 1.0))
            if obj.ViewObject:
                obj.ViewObject.Transparency = 70
        executer("Plan", op)


def taille_scene(minimum=100.0):
    """Taille des références créées : un peu plus que l'ensemble des corps."""
    boite = App.BoundBox()
    for o in objets_geometriques():
        if o.Shape.BoundBox.isValid():
            boite.add(o.Shape.BoundBox)
    return max(minimum, boite.DiagonalLength * 1.2) if boite.isValid() else minimum


def _reference(nom, forme, couleur=(0.4, 0.6, 1.0)):
    obj = nouveau_corps(nom, forme, couleur)
    if obj.ViewObject:
        try:
            obj.ViewObject.LineWidth = 2
            obj.ViewObject.PointSize = 6
            obj.ViewObject.LineColor = couleur
            obj.ViewObject.PointColor = couleur
        except Exception:
            pass
    return obj


class Axe(Commande):
    icone, texte = "Axe", "Axe"
    aide = ("Crée un axe de référence : sur l'arête droite ou circulaire, la face cylindrique ou "
            "plane (normale), ou les deux points sélectionnés. Sans sélection : axe X, Y ou Z.")

    def Activated(self):
        elements = [x for s in Gui.Selection.getSelectionEx() for x in s.SubObjects]
        choix = None
        if not elements:
            v = formulaire("Axe de référence", [("axe", "Axe", ["X", "Y", "Z"])])
            if v is None:
                return
            choix = v["axe"]

        def op():
            if choix:
                p, d, nom = App.Vector(), F.AXES_GLOBAUX[choix], "Axe " + choix
            else:
                p, d = F.axe_de(elements)
                nom = "Axe"
            _reference(nom, F.axe_reference(p, d, taille_scene()))
        executer("Axe", op)


class Point(Commande):
    icone, texte = "Point", "Point"
    aide = ("Crée un point de référence sur chaque élément sélectionné : sommet, centre d'un cercle, "
            "milieu d'une arête, centre d'une face. Sans sélection : l'origine.")

    def Activated(self):
        elements = elements_selectionnes()

        def op():
            points = [F.point_de(e) for e in elements] or [App.Vector()]
            for p in points:
                _reference("Point", Part.Vertex(p))
        executer("Point", op)


class Repere(Commande):
    icone, texte = "Repere", "Repère"
    aide = ("Crée un repère (origine et axes X, Y, Z) : sur la face plane sélectionnée (Z sortant), "
            "ou au point sélectionné. Sans sélection : le repère global.")

    def Activated(self):
        sel = face_plane_selectionnee()
        elements = elements_selectionnes()

        def op():
            if sel:
                pl = F.repere_sur_face(sel[1], sel[2])
            elif elements:
                pl = App.Placement(F.point_de(elements[0]), App.Rotation())
            else:
                pl = App.Placement()
            _reference("Repere", F.repere_reference(pl, taille_scene(100.0) / 6.0))
        executer("Repère", op)


def _direction_selectionnee(sel):
    """Axe choisi dans la sélection : arête (droite ou circulaire) ou objet « axe » (une seule
    arête, sans face). Renvoie ((point, direction), élément) ou (None, None)."""
    for s in sel:
        for x in s.SubObjects:
            if isinstance(x, Part.Edge):
                try:
                    return F.axe_de([x]), x
                except GeomError:
                    pass
        forme = getattr(s.Object, "Shape", None)
        if not s.SubObjects and forme is not None and len(forme.Edges) == 1 and not forme.Faces:
            return F.axe_de([forme.Edges[0]]), s.Object
    return None, None


def _plan_selectionne_dernier(sel):
    """Dernier plan de la sélection : face plane, ou plan de référence. ((point, normale), s, face)"""
    for s in reversed(sel):
        for x in reversed(s.SubObjects):
            if isinstance(x, Part.Face) and F.plane_of(x) is not None:
                return F.plane_of(x), s, x
        forme = getattr(s.Object, "Shape", None)
        if not s.SubObjects and forme is not None and len(forme.Faces) == 1 and not forme.Solids \
                and F.plane_of(forme.Faces[0]) is not None:
            return F.plane_of(forme.Faces[0]), s, None
    return None, None, None


class Motif(Commande):
    icone, texte = "Motif", "Motif"
    aide = ("Répète les faces d'une fonction (perçage, poche, bossage) dans son corps, ou des corps "
            "entiers. Linéaire (nombre, pas) ou circulaire (nombre, angle total). Direction : "
            "l'arête ou l'axe sélectionné, sinon X, Y ou Z.")

    def Activated(self):
        sel = Gui.Selection.getSelectionEx()
        (axe, element) = _direction_selectionnee(sel)
        fonctions = [(s, [f for f in sous_elements(s, Part.Face)]) for s in sel]
        fonctions = [(s, f) for s, f in fonctions if f]
        corps = [s.Object for s in sel if not s.SubObjects and getattr(s.Object, "Shape", None) is not None
                 and s.Object.Shape.Solids]
        if not fonctions and not corps:
            avertir("Motif : sélectionne les faces d'une fonction ou un corps (et éventuellement un axe).")
            return
        directions = (["Arête ou axe sélectionné"] if axe else []) + ["X", "Y", "Z"]
        v = formulaire("Motif", [("type", "Type", ["Linéaire", "Circulaire"]),
                                 ("dir", "Direction ou axe", directions),
                                 ("n", "Nombre d'exemplaires", 3.0),
                                 ("pas", "Pas, linéaire (mm)", 10.0),
                                 ("angle", "Angle total, circulaire (°)", 360.0)])
        if v is None:
            return

        def op():
            if v["dir"] == "Arête ou axe sélectionné":
                point, d = axe
            else:
                point, d = App.Vector(), F.AXES_GLOBAUX[v["dir"]]
            n = int(round(v["n"]))
            if v["type"] == "Linéaire":
                pls = F.placements_motif("lineaire", n, pas=v["pas"], direction=d)
            else:
                pls = F.placements_motif("circulaire", n, centre=point, axe=d, angle=v["angle"])
            for s, faces in fonctions:
                solide = owner_solid(s.Object.Shape, faces[0])
                remplacer_dans_objet(s.Object, solide, F.motif_fonction(solide, faces, pls))
            for o in corps:
                for k, c in enumerate(F.motif_corps(o.Shape, pls), start=2):
                    ajouter_corps(o, c, str(k))
        executer("Motif", op)


class Symetrique(Commande):
    icone, texte = "Symetrique", "Symétrique"
    aide = ("Symétrique par un plan (le dernier élément choisi : face plane ou plan de référence) des "
            "faces d'une fonction ou de corps entiers. Un corps collé au plan est fusionné avec son "
            "image. Seule une face plane d'un corps : le corps est complété par sa symétrie.")

    def Activated(self):
        sel = Gui.Selection.getSelectionEx()
        plan, s_plan, face_plan = _plan_selectionne_dernier(sel)
        fonctions, corps = [], []
        for s in sel:
            faces = [f for f in sous_elements(s, Part.Face) if face_plan is None or not f.isSame(face_plan)]
            if faces:
                fonctions.append((s, faces))
            elif not s.SubObjects and s is not s_plan and getattr(s.Object, "Shape", None) is not None \
                    and s.Object.Shape.Solids:
                corps.append(s.Object)
        if plan is not None and not fonctions and not corps and face_plan is not None:
            corps = [s_plan.Object]          # une face plane seule : symétrie du corps par sa face
        if not fonctions and not corps:
            avertir("Symétrique : sélectionne des corps ou les faces d'une fonction, puis le plan.")
            return
        if plan is None:
            v = formulaire("Symétrique", [("plan", "Plan de symétrie", ["YZ", "XZ", "XY"])])
            if v is None:
                return
            plan = F.PLANS_GLOBAUX[v["plan"]]

        def op():
            point, normale = plan
            for s, faces in fonctions:
                solide = owner_solid(s.Object.Shape, faces[0])
                remplacer_dans_objet(s.Object, solide, F.symetrique_fonction(solide, faces, point, normale))
            for o in corps:
                forme, copie = F.symetrique_corps(o.Shape, point, normale)
                if copie is None:
                    appliquer(o, forme)
                else:
                    ajouter_corps(o, copie, "sym")
        executer("Symétrique", op)


# ---------------------------------------------------------------------------
# CRÉATION : esquisse, extrusion, révolution
# ---------------------------------------------------------------------------

def esquisse_en_edition():
    """Esquisse actuellement ouverte en édition, ou None."""
    gdoc = Gui.ActiveDocument
    vp = gdoc.getInEdit() if gdoc is not None else None
    obj = getattr(vp, "Object", None)
    return obj if getattr(obj, "TypeId", "") == "Sketcher::SketchObject" else None


def ouvrir_esquisse(plan_par_defaut=None):
    """Crée une esquisse sur la face plane ou le plan sélectionné et l'ouvre en édition.
    Sans sélection : plan_par_defaut (« XY », « XZ », « YZ ») s'il est donné, sinon le
    plan est demandé. Renvoie l'esquisse, ou None si l'utilisateur a annulé."""
    cible = ""
    sel = face_plane_selectionnee()
    plan = plan_selectionne()
    if sel:
        pl = F.repere_sur_face(sel[1], sel[2])
        cible = sel[0].Name if sel[2] is not None else ""
    elif plan:
        p, n = F.plane_of(plan[1])
        pl = F.repere(p, n)
    else:
        base = plan_par_defaut
        if base is None:
            v = formulaire("Esquisse", [("base", "Plan", ["XY", "XZ", "YZ"])])
            if v is None:
                return None
            base = v["base"]
        p, n = F.PLANS_GLOBAUX[base]
        pl = F.repere(p, n)
    cree = []

    def op():
        doc = App.ActiveDocument
        sk = doc.addObject("Sketcher::SketchObject", "Esquisse")
        # Placement fixe (pas d'accrochage à une face) : robuste aux modifications du corps
        sk.Placement = pl
        sk.addProperty("App::PropertyString", "FastCadCible", "FastCad",
                       "Corps sur lequel l'esquisse a été posée")
        sk.FastCadCible = cible
        cree.append(sk)
    executer("Esquisse", op)
    if not cree:
        return None
    Gui.Selection.clearSelection()
    Gui.ActiveDocument.setEdit(cree[0].Name)
    return cree[0]


class Esquisse(Commande):
    icone, texte = "Esquisse", "Esquisse"
    aide = ("Ouvre une esquisse sur la face plane ou le plan sélectionné "
            "(sinon sur XY, XZ ou YZ, au choix).")

    def GetResources(self):
        return dict(super().GetResources(), CmdType="ForEdit")

    def Activated(self):
        if Gui.ActiveDocument is not None and Gui.ActiveDocument.getInEdit():
            Gui.ActiveDocument.resetEdit()
        ouvrir_esquisse()


class Dessin(Commande):
    """Outil de dessin toujours disponible dans l'onglet Esquisse : dans une esquisse
    ouverte, lance l'outil de Sketcher ; sinon ouvre d'abord une esquisse sur la face ou le
    plan sélectionné (sinon le plan XY), puis lance l'outil."""

    def __init__(self, commande, texte, aide):
        self.commande, self.texte = commande, texte
        self.aide = (f"{aide} Hors esquisse : en ouvre une sur la face ou le plan "
                     "sélectionné, sinon sur le plan XY.")

    def GetResources(self):
        # ForEdit : reste actif pendant l'édition d'une esquisse (FreeCAD grise sinon)
        return {"Pixmap": self.commande, "MenuText": self.texte, "ToolTip": self.aide,
                "CmdType": "ForEdit"}

    def Activated(self):
        import fastcad_outils
        fastcad_outils.arreter()       # un outil FastCad en cours (Déplacer en esquisse…) cède la place
        if esquisse_en_edition() is not None:
            Gui.runCommand(self.commande)
            return
        if Gui.ActiveDocument is not None and Gui.ActiveDocument.getInEdit():
            Gui.ActiveDocument.resetEdit()
        if ouvrir_esquisse("XY") is None:
            return
        # L'édition s'installe au tour suivant de la boucle d'événements
        from PySide import QtCore
        QtCore.QTimer.singleShot(150, self._lancer)

    def _lancer(self):
        if esquisse_en_edition() is not None:
            Gui.runCommand(self.commande)


# nom FastCad : (commande Sketcher, texte, aide)
DESSIN = {
    "FastCad_DessinPolyligne": ("Sketcher_CreatePolyline", "Polyligne",
                                "Segments et arcs enchaînés."),
    "FastCad_DessinLigne": ("Sketcher_CreateLine", "Ligne", "Segment de droite."),
    "FastCad_DessinRectangle": ("Sketcher_CreateRectangle", "Rectangle",
                                "Rectangle par deux coins opposés."),
    "FastCad_DessinCercle": ("Sketcher_CreateCircle", "Cercle", "Cercle par centre et rayon."),
    "FastCad_DessinArc": ("Sketcher_CreateArc", "Arc", "Arc par centre, début et fin."),
    "FastCad_DessinOblong": ("Sketcher_CreateSlot", "Oblong", "Trou oblong (rainure)."),
    "FastCad_DessinPolygone": ("Sketcher_CreateRegularPolygon", "Polygone",
                               "Polygone régulier (nombre de côtés dans le panneau)."),
    "FastCad_DessinCercle3P": ("Sketcher_Create3PointCircle", "Cercle 3 points",
                               "Cercle passant par trois points."),
    "FastCad_DessinArc3P": ("Sketcher_Create3PointArc", "Arc 3 points",
                            "Arc par son début, sa fin et un point de passage."),
    "FastCad_DessinEllipse": ("Sketcher_CreateEllipseByCenter", "Ellipse",
                              "Ellipse par son centre et ses deux demi-axes."),
    "FastCad_DessinSpline": ("Sketcher_CreateBSpline", "Spline", "Courbe libre par points de contrôle."),
    "FastCad_DessinPoint": ("Sketcher_CreatePoint", "Point", "Point isolé."),
}


def esquisse_selectionnee():
    for o in Gui.Selection.getSelection():
        if o.TypeId == "Sketcher::SketchObject":
            return o
    return None


def cible_de(sk):
    nom = getattr(sk, "FastCadCible", "")
    return App.ActiveDocument.getObject(nom) if nom else None


class Extruder(Commande):
    icone, texte = "Extruder", "Extruder"
    aide = ("Extrude les contours fermés de l'esquisse sélectionnée. Si l'esquisse est posée sur "
            "un corps : distance positive = ajoute de la matière, négative = en enlève.")

    def Activated(self):
        sk = esquisse_selectionnee()
        if sk is None:
            avertir("Sélectionne une esquisse (dans l'arbre ou dans la vue).")
            return
        cible = cible_de(sk)
        aide = "Distance (mm), + ajoute / − enlève :" if cible else "Distance (mm) :"
        v = formulaire("Extruder", [("d", aide, 10.0)])
        if v is None:
            return

        def op():
            face = F.face_depuis_contours(sk.Shape)
            n = sk.Placement.Rotation.multVec(Z)
            if cible is not None:
                solide = cible.Shape.Solids[0] if len(cible.Shape.Solids) == 1 else cible.Shape
                appliquer(cible, F.extruder(face, n, v["d"], solide))
            else:
                nouveau_corps("Extrusion", F.extruder(face, n, v["d"]))
            sk.Visibility = False
        executer("Extruder", op)


class Revolution(Commande):
    icone, texte = "Revolution", "Révolution"
    aide = ("Fait tourner les contours fermés de l'esquisse sélectionnée autour d'un axe "
            "de l'esquisse ou de sa première ligne de construction.")

    def Activated(self):
        sk = esquisse_selectionnee()
        if sk is None:
            avertir("Sélectionne une esquisse.")
            return
        cible = cible_de(sk)
        axes = ["Axe X de l'esquisse", "Axe Y de l'esquisse"]
        ligne = self._ligne_construction(sk)
        if ligne is not None:
            axes.insert(0, "Ligne de construction")
        champs = [("axe", "Axe", axes), ("a", "Angle (°)", 360.0)]
        if cible is not None:
            champs.append(("mode", "Opération", ["Ajouter", "Enlever"]))
        v = formulaire("Révolution", champs)
        if v is None:
            return

        def op():
            face = F.face_depuis_contours(sk.Shape)
            pl = sk.Placement
            if v["axe"] == "Ligne de construction":
                a, b = ligne
                centre, axe = pl.multVec(a), pl.Rotation.multVec(b - a)
            elif v["axe"] == "Axe X de l'esquisse":
                centre, axe = pl.Base, pl.Rotation.multVec(App.Vector(1, 0, 0))
            else:
                centre, axe = pl.Base, pl.Rotation.multVec(App.Vector(0, 1, 0))
            if cible is not None:
                solide = cible.Shape.Solids[0] if len(cible.Shape.Solids) == 1 else cible.Shape
                res = F.revolution(face, centre, axe, v["a"], solide, v.get("mode") == "Enlever")
                appliquer(cible, res)
            else:
                nouveau_corps("Revolution", F.revolution(face, centre, axe, v["a"]))
            sk.Visibility = False
        executer("Révolution", op)

    @staticmethod
    def _ligne_construction(sk):
        for i, g in enumerate(sk.Geometry):
            try:
                construction = sk.getConstruction(i)
            except Exception:
                construction = False
            if construction and isinstance(g, Part.LineSegment):
                return g.StartPoint, g.EndPoint
        return None


# ---------------------------------------------------------------------------
# PASSERELLE vers FreeCAD classique
# ---------------------------------------------------------------------------

def chemin_application_freecad():
    """FreeCAD classique : sur Mac, l'application déclarée dans fastcad_config
    (FastCad est lui-même une copie de FreeCAD, il ne faut pas se rouvrir soi-même)."""
    import fastcad_config
    if sys.platform == "darwin":
        return fastcad_config.FREECAD_CLASSIQUE
    maison = App.getHomePath()
    exe = os.path.join(maison, "bin", "freecad")
    return exe if os.path.exists(exe) else sys.executable


class OuvrirFreeCAD(Commande):
    icone, texte = "OuvrirFreeCAD", "Ouvrir dans FreeCAD"
    aide = ("Enregistre le document et l'ouvre dans FreeCAD classique "
            "(PartDesign, mise en plan, calcul…), avec ses réglages habituels.")

    def Activated(self):
        doc = App.ActiveDocument
        if not doc.FileName:
            Gui.runCommand("Std_SaveAs")
            if not doc.FileName:
                return
        else:
            doc.save()
        env = dict(os.environ)
        env.pop("FREECAD_USER_HOME", None)  # FreeCAD classique retrouve son propre profil
        app = chemin_application_freecad()
        if sys.platform == "darwin" and not os.path.isdir(app):
            avertir(f"FreeCAD classique introuvable : {app}\n"
                    "Corrige FREECAD_CLASSIQUE dans fastcad_config.py.")
            return
        if sys.platform == "darwin":
            # -n : nouvelle instance, sinon macOS rouvrirait le fichier dans FastCad
            cmd = ["open", "-n", "-a", app, "--args", doc.FileName]
        else:
            cmd = [app, doc.FileName]
        try:
            subprocess.Popen(cmd, env=env)
            App.Console.PrintMessage(f"FastCad : ouverture dans FreeCAD de {doc.FileName}\n")
        except Exception as exc:
            avertir(f"Impossible de lancer FreeCAD : {exc}")


# ---------------------------------------------------------------------------
# RÉPARER : outils interactifs (fastcad_outils.OutilReparer, noyau fastcad_reparer)
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# ORIENTER : Pivoter, Translater, Zoom au bouton gauche (fastcad_outils.OutilVue)
# ---------------------------------------------------------------------------

class Vue(Commande):
    def __init__(self, mode, texte, aide):
        self.mode, self.icone, self.texte, self.aide = mode, "Vue" + mode, texte, aide

    def IsActive(self):
        return doc_actif()

    def Activated(self):
        import fastcad_outils as O
        o = O.outil_actif()
        if isinstance(o, O.OutilVue) and o.mode == self.mode:
            O.arreter()
        else:
            O.demarrer(O.OutilVue(self.mode))


class Reparer(Commande):
    def __init__(self, nom, spec):
        self.nom = nom
        self.icone, self.texte, self.aide = nom, spec["titre"], spec["aide"]

    def Activated(self):
        import fastcad_outils as O
        o = O.outil_actif()
        if isinstance(o, O.OutilReparer) and o.nom == self.nom:
            O.arreter()          # re-clic sur l'outil actif : on le quitte
        else:
            O.demarrer(O.OutilReparer(self.nom))


# ---------------------------------------------------------------------------
# Enregistrement
# ---------------------------------------------------------------------------

COMMANDES = {
    "FastCad_StyleOmbreAretes": Style("StyleOmbreAretes", "Ombré avec arêtes", "Std_DrawStyleFlatLines"),
    "FastCad_StyleOmbre": Style("StyleOmbre", "Ombré", "Std_DrawStyleShaded"),
    "FastCad_StyleFilaire": Style("StyleFilaire", "Filaire", "Std_DrawStyleWireframe"),
    "FastCad_Masquer": Masquer(),
    "FastCad_Afficher": Afficher(),
    "FastCad_Isoler": Isoler(),
    "FastCad_ToutAfficher": ToutAfficher(),
    "FastCad_Transparence": Transparence(),
    "FastCad_MesureDistance": MesureDistance(),
    "FastCad_MesureAngle": MesureAngle(),
    "FastCad_MesureRayon": MesureRayon(),
    "FastCad_Boite": Primitive("Boite", "Boîte", [("l", "Longueur X (mm)", 50.0),
                                                  ("w", "Largeur Y (mm)", 30.0),
                                                  ("h", "Hauteur Z (mm)", 10.0)], _boite),
    "FastCad_Cylindre": Primitive("Cylindre", "Cylindre", [("d", "Diamètre (mm)", 20.0),
                                                           ("h", "Hauteur (mm)", 20.0)], _cylindre),
    "FastCad_Sphere": Primitive("Sphere", "Sphère", [("d", "Diamètre (mm)", 20.0)], _sphere),
    "FastCad_Cone": Primitive("Cone", "Cône", [("d1", "Diamètre bas (mm)", 20.0),
                                               ("d2", "Diamètre haut (mm)", 0.0),
                                               ("h", "Hauteur (mm)", 20.0)], _cone),
    "FastCad_Plan": Plan(),
    "FastCad_Axe": Axe(),
    "FastCad_Point": Point(),
    "FastCad_Repere": Repere(),
    "FastCad_Motif": Motif(),
    "FastCad_Symetrique": Symetrique(),
    "FastCad_Pivoter": Vue("Pivoter", "Pivoter", "Glisser au bouton gauche pour faire tourner la vue "
                           "(autour du point cliqué). Échap pour quitter."),
    "FastCad_Translater": Vue("Translater", "Translater", "Glisser au bouton gauche pour déplacer la vue. "
                              "Échap pour quitter."),
    "FastCad_Zoom": Vue("Zoom", "Zoom", "Glisser au bouton gauche vers le haut pour zoomer, vers le bas "
                        "pour dézoomer. Échap pour quitter."),
    "FastCad_Esquisse": Esquisse(),
    "FastCad_Extruder": Extruder(),
    "FastCad_Revolution": Revolution(),
    "FastCad_OuvrirFreeCAD": OuvrirFreeCAD(),
}
COMMANDES.update({nom: Dessin(*v) for nom, v in DESSIN.items()})
COMMANDES.update({nom: Reparer(nom, spec) for nom, spec in fastcad_reparer.OUTILS.items()})

# Les outils de dessin prennent l'icône au trait de l'outil Sketcher qu'ils lancent
import fastcad_icones  # noqa: E402
for _nom, (_sk, _, _) in DESSIN.items():
    if _sk in fastcad_icones.ICONES:
        fastcad_icones.ICONES.setdefault(_nom, fastcad_icones.ICONES[_sk])

for _nom, _cmd in COMMANDES.items():
    Gui.addCommand(_nom, _cmd)
