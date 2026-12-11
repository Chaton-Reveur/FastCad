# -*- coding: utf-8 -*-
# Commandes de l'atelier Conception (interface graphique).

import os
import traceback

import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide import QtCore, QtGui

import concept_geom as G

ICONES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Resources", "icons")


def icone(nom):
    return os.path.join(ICONES, nom + ".svg")


# ---------------------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------------------

def avertir(message):
    QtGui.QMessageBox.warning(Gui.getMainWindow(), "Conception", message)


def demander_nombre(titre, libelle, defaut, mini=-1e6, maxi=1e6):
    val, ok = QtGui.QInputDialog.getDouble(Gui.getMainWindow(), titre, libelle,
                                           defaut, mini, maxi, 3)
    return val if ok else None


def demander_choix(titre, libelle, choix):
    val, ok = QtGui.QInputDialog.getItem(Gui.getMainWindow(), titre, libelle, choix, 0, False)
    return val if ok else None


def selection():
    return Gui.Selection.getSelectionEx()


def sous_elements(sel, classe):
    return [s for s in sel.SubObjects if isinstance(s, classe)]


def doc_actif():
    return App.ActiveDocument is not None


def executer(nom, fonction):
    """Exécute une opération dans une transaction annulable (Cmd + Z)."""
    doc = App.ActiveDocument
    doc.openTransaction(nom)
    try:
        fonction()
        doc.commitTransaction()
        doc.recompute()
        Gui.Selection.clearSelection()
    except G.GeomError as exc:
        doc.abortTransaction()
        avertir(str(exc))
    except Exception as exc:
        doc.abortTransaction()
        App.Console.PrintError(traceback.format_exc())
        avertir(f"{nom} : erreur inattendue.\n{exc}\n(détail dans la vue rapport)")


def copier_couleur(source, cible):
    try:
        cible.ViewObject.ShapeAppearance = source.ViewObject.ShapeAppearance
    except Exception:
        try:
            cible.ViewObject.ShapeColor = source.ViewObject.ShapeColor
        except Exception:
            pass


def appliquer(obj, forme):
    """Remplace la forme de l'objet (modification en place, comme SpaceClaim).
    Si l'objet est paramétrique, crée un nouvel objet et masque l'original."""
    if obj.TypeId == "Part::Feature":
        obj.Shape = forme
        return obj
    nouveau = obj.Document.addObject("Part::Feature", obj.Name + "_mod")
    nouveau.Label = obj.Label + " (modifié)"
    nouveau.Shape = forme
    copier_couleur(obj, nouveau)
    obj.Visibility = False
    return nouveau


def ajouter_corps(obj_ref, forme, suffixe):
    nouveau = obj_ref.Document.addObject("Part::Feature", obj_ref.Name + "_" + suffixe)
    nouveau.Label = obj_ref.Label + " " + suffixe
    nouveau.Shape = forme
    copier_couleur(obj_ref, nouveau)
    return nouveau


def remplacer_par_morceaux(obj, morceaux):
    """Le premier morceau reste dans l'objet d'origine, les autres deviennent de nouveaux corps."""
    appliquer(obj, morceaux[0])
    for i, m in enumerate(morceaux[1:], start=2):
        ajouter_corps(obj, m, str(i))


def remplacer_dans_objet(obj, ancien_solide, nouveau):
    """Remplace un solide dans un objet qui peut en contenir plusieurs."""
    forme = obj.Shape
    if len(forme.Solids) <= 1:
        return appliquer(obj, nouveau)
    autres = [s for s in forme.Solids if not s.isSame(ancien_solide)]
    return appliquer(obj, Part.makeCompound(autres + nouveau.Solids))


def selectionner_faces(obj, indices):
    Gui.Selection.clearSelection()
    for i in indices:
        Gui.Selection.addSelection(obj, f"Face{i}")


# ---------------------------------------------------------------------------
# Commande de base
# ---------------------------------------------------------------------------

class Commande:
    icone = ""
    texte = ""
    aide = ""
    raccourci = ""

    pour_edition = False   # reste actif pendant l'édition d'une esquisse

    def GetResources(self):
        res = {"Pixmap": icone(self.icone), "MenuText": self.texte, "ToolTip": self.aide}
        if self.raccourci:
            res["Accel"] = self.raccourci
        if self.pour_edition:
            res["CmdType"] = "ForEdit"
        return res

    def IsActive(self):
        return doc_actif()


# ---------------------------------------------------------------------------
# SÉLECTIONNER
# ---------------------------------------------------------------------------

class SelectionnerSemblables(Commande):
    icone = "SelSemblables"
    texte = "Sélectionner les faces semblables"
    aide = ("Sélectionne une face, puis lance la commande : tous les trous de même diamètre, "
            "congés de même rayon ou faces coplanaires de l'objet sont sélectionnés.")

    def Activated(self):
        sel = selection()
        if len(sel) != 1 or len(sous_elements(sel[0], Part.Face)) != 1:
            avertir("Sélectionne une seule face de référence.")
            return
        obj, face = sel[0].Object, sous_elements(sel[0], Part.Face)[0]
        try:
            idx = G.similar_faces(obj.Shape, face)
        except G.GeomError as exc:
            avertir(str(exc))
            return
        selectionner_faces(obj, idx)
        App.Console.PrintMessage(f"Conception : {len(idx)} face(s) sélectionnée(s).\n")


class SelectionnerConges(Commande):
    icone = "SelConges"
    texte = "Sélectionner les congés ≤ R"
    aide = "Sélectionne tous les congés de rayon inférieur ou égal à R dans l'objet sélectionné."

    def Activated(self):
        sel = selection()
        if len(sel) != 1:
            avertir("Sélectionne un objet (ou une de ses faces).")
            return
        r = demander_nombre("Congés", "Rayon maximal (mm) :", 2.0, 0.0)
        if r is None:
            return
        obj = sel[0].Object
        idx = G.fillet_faces(obj.Shape, r)
        selectionner_faces(obj, idx)
        App.Console.PrintMessage(f"Conception : {len(idx)} congé(s) sélectionné(s).\n")


class SelectionnerTrous(Commande):
    icone = "SelTrous"
    texte = "Sélectionner les trous ≤ Ø"
    aide = "Sélectionne tous les perçages complets de diamètre inférieur ou égal à Ø."

    def Activated(self):
        sel = selection()
        if len(sel) != 1:
            avertir("Sélectionne un objet (ou une de ses faces).")
            return
        d = demander_nombre("Trous", "Diamètre maximal (mm) :", 10.0, 0.0)
        if d is None:
            return
        obj = sel[0].Object
        idx = G.hole_faces(obj.Shape, d)
        selectionner_faces(obj, idx)
        App.Console.PrintMessage(f"Conception : {len(idx)} face(s) de perçage sélectionnée(s).\n")


class GroupeSelectionner:
    """Menu déroulant « Sélectionner », comme dans SpaceClaim."""

    def GetCommands(self):
        return ("Concept_SelSemblables", "Concept_SelConges", "Concept_SelTrous")

    def GetDefaultCommand(self):
        return 0

    def GetResources(self):
        return {"Pixmap": icone("Selectionner"), "MenuText": "Sélectionner",
                "ToolTip": "Sélections intelligentes"}

    def IsActive(self):
        return doc_actif()


# ---------------------------------------------------------------------------
# TIRER
# ---------------------------------------------------------------------------

class Tirer(Commande):
    icone = "Tirer"
    pour_edition = True
    texte = "Tirer"
    aide = ("Face(s) plane(s) : décaler le long de la normale (+ ajoute, − enlève).\n"
            "Face cylindrique : changer le diamètre du trou ou du bossage.\n"
            "Arête(s) : congé ou chanfrein.")
    raccourci = "P"

    def Activated(self):
        sel = selection()
        if not sel or not any(s.SubObjects for s in sel):
            avertir("Sélectionne une ou plusieurs faces ou arêtes.")
            return
        aretes = [e for s in sel for e in sous_elements(s, Part.Edge)]
        faces = [f for s in sel for f in sous_elements(s, Part.Face)]
        if aretes and faces:
            avertir("Sélectionne soit des faces, soit des arêtes, pas les deux.")
            return
        if aretes:
            self._aretes(sel)
        elif len(faces) == 1 and G.is_cylinder(faces[0]):
            self._cylindre(sel[0])
        else:
            self._faces(sel)

    def _faces(self, sel):
        d = demander_nombre("Tirer", "Distance (mm), + ajoute / − enlève :", 5.0)
        if d is None:
            return

        def op():
            for s in sel:
                faces = sous_elements(s, Part.Face)
                if not faces:
                    continue
                solide = G.owner_solid(s.Object.Shape, faces[0])
                remplacer_dans_objet(s.Object, solide, G.pull_faces(solide, faces, d))
        executer("Tirer", op)

    def _cylindre(self, s):
        face = sous_elements(s, Part.Face)[0]
        actuel = 2 * face.Surface.Radius
        d = demander_nombre("Tirer", f"Nouveau diamètre (mm), actuel {actuel:.3f} :", actuel, 0.0)
        if d is None:
            return

        def op():
            solide = G.owner_solid(s.Object.Shape, face)
            remplacer_dans_objet(s.Object, solide, G.resize_cylinder(solide, face, d))
        executer("Tirer diamètre", op)

    def _aretes(self, sel):
        mode = demander_choix("Tirer une arête", "Type :", ["Congé", "Chanfrein"])
        if mode is None:
            return
        v = demander_nombre("Tirer une arête",
                            "Rayon (mm) :" if mode == "Congé" else "Distance (mm) :", 1.0, 0.0)
        if v is None:
            return

        def op():
            for s in sel:
                aretes = sous_elements(s, Part.Edge)
                if not aretes:
                    continue
                solide = G.owner_solid(s.Object.Shape, aretes[0])
                res = G.pull_edges(solide, aretes, v, "conge" if mode == "Congé" else "chanfrein")
                remplacer_dans_objet(s.Object, solide, res)
        executer("Tirer arête", op)


# ---------------------------------------------------------------------------
# DÉPLACER
# ---------------------------------------------------------------------------

class DialogueDeplacer(QtGui.QDialog):
    def __init__(self):
        super().__init__(Gui.getMainWindow())
        self.setWindowTitle("Déplacer")
        form = QtGui.QFormLayout(self)
        self.champs = {}
        for nom in ("ΔX (mm)", "ΔY (mm)", "ΔZ (mm)", "Angle (°)"):
            c = QtGui.QDoubleSpinBox()
            c.setRange(-1e6, 1e6)
            c.setDecimals(3)
            form.addRow(nom, c)
            self.champs[nom] = c
        self.axe = QtGui.QComboBox()
        self.axe.addItems(["Z", "X", "Y"])
        form.addRow("Axe de rotation", self.axe)
        boutons = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
        boutons.accepted.connect(self.accept)
        boutons.rejected.connect(self.reject)
        form.addRow(boutons)

    def valeurs(self):
        c = self.champs
        return (c["ΔX (mm)"].value(), c["ΔY (mm)"].value(), c["ΔZ (mm)"].value(),
                self.axe.currentText(), c["Angle (°)"].value())


class Deplacer(Commande):
    icone = "Deplacer"
    pour_edition = True
    texte = "Déplacer"
    aide = ("Objet(s) entier(s) : translation et rotation.\n"
            "Face(s) d'un perçage, d'une poche ou d'un bossage : déplace la fonction dans le corps.\n"
            "La rotation se fait autour du centre de la sélection.")
    raccourci = "M"

    def Activated(self):
        sel = selection()
        if not sel:
            avertir("Sélectionne un objet ou les faces d'une fonction.")
            return
        dlg = DialogueDeplacer()
        if not dlg.exec_():
            return
        dx, dy, dz, axe, angle = dlg.valeurs()

        def op():
            for s in sel:
                faces = sous_elements(s, Part.Face)
                if faces:
                    solide = G.owner_solid(s.Object.Shape, faces[0])
                    centre = Part.makeCompound(faces).BoundBox.Center
                    pl = G.make_placement(dx, dy, dz, axe, angle, centre)
                    remplacer_dans_objet(s.Object, solide, G.move_feature(solide, faces, pl))
                else:
                    centre = s.Object.Shape.BoundBox.Center
                    pl = G.make_placement(dx, dy, dz, axe, angle, centre)
                    s.Object.Placement = pl.multiply(s.Object.Placement)
        executer("Déplacer", op)


# ---------------------------------------------------------------------------
# COMBLER et REMPLACER
# ---------------------------------------------------------------------------

class Combler(Commande):
    icone = "Combler"
    pour_edition = True
    texte = "Combler"
    aide = ("Supprime les faces sélectionnées (congés, chanfreins, trous, bossages, logos) "
            "et rebouche le corps.")
    raccourci = "F"

    def Activated(self):
        sel = [s for s in selection() if sous_elements(s, Part.Face)]
        if not sel:
            avertir("Sélectionne une ou plusieurs faces à supprimer.")
            return

        def op():
            for s in sel:
                faces = sous_elements(s, Part.Face)
                solide = G.owner_solid(s.Object.Shape, faces[0])
                remplacer_dans_objet(s.Object, solide, G.fill_faces(solide, faces))
        executer("Combler", op)


class Remplacer(Commande):
    icone = "Remplacer"
    texte = "Remplacer"
    aide = ("Sélectionne d'abord la face à déplacer, puis la face cible (plane et parallèle, "
            "même sur un autre corps). La première face vient dans le plan de la seconde.")

    def Activated(self):
        sel = selection()
        faces = [(s, f) for s in sel for f in sous_elements(s, Part.Face)]
        if len(faces) != 2:
            avertir("Sélectionne exactement deux faces : la face à déplacer, puis la face cible.")
            return
        (s1, f1), (_, f2) = faces

        def op():
            solide = G.owner_solid(s1.Object.Shape, f1)
            remplacer_dans_objet(s1.Object, solide, G.align_face(solide, f1, f2))
        executer("Remplacer", op)


# ---------------------------------------------------------------------------
# INTERSECTION : Combiner, Diviser un corps, Fractionner, Projeter, Séparer
# ---------------------------------------------------------------------------

class Combiner(Commande):
    icone = "Combiner"
    texte = "Combiner"
    aide = ("Sélectionne d'abord le corps cible, puis les autres corps.\n"
            "Fusion, soustraction (cible moins outils) ou intersection. Les outils sont masqués.")

    def Activated(self):
        sel = selection()
        if len(sel) < 2:
            avertir("Sélectionne au moins deux corps (la cible en premier).")
            return
        mode = demander_choix("Combiner", "Opération :", ["Fusion", "Soustraction", "Intersection"])
        if mode is None:
            return
        cible, outils = sel[0].Object, [s.Object for s in sel[1:]]

        def op():
            res = G.combine(cible.Shape, [o.Shape for o in outils], mode.lower())
            appliquer(cible, res)
            for o in outils:
                o.Visibility = False
        executer("Combiner", op)


class DiviserCorps(Commande):
    icone = "DiviserCorps"
    texte = "Diviser un corps"
    aide = ("Sélectionne d'abord le corps à couper, puis l'outil : une face plane "
            "(prolongée à l'infini, d'un autre corps ou d'un plan de référence) ou un autre corps.")

    def Activated(self):
        sel = selection()
        if len(sel) < 2:
            avertir("Sélectionne le corps à couper, puis l'outil (face plane ou corps).")
            return
        corps, outil_sel = sel[0], sel[-1]
        faces_outil = sous_elements(outil_sel, Part.Face)
        if corps.Object == outil_sel.Object and not faces_outil:
            avertir("L'outil doit être une face plane ou un autre corps.")
            return
        outil = faces_outil[0] if faces_outil else outil_sel.Object.Shape
        if not faces_outil and len(outil.Faces) == 1 and not outil.Solids:
            outil = outil.Faces[0]

        def op():
            forme = corps.Object.Shape
            solide = forme.Solids[0] if len(forme.Solids) == 1 else forme
            morceaux = G.split_body(solide, outil)
            remplacer_par_morceaux(corps.Object, morceaux)
        executer("Diviser un corps", op)


class Fractionner(Commande):
    icone = "Fractionner"
    texte = "Fractionner"
    aide = ("Coupe des faces par un plan sans couper le corps (utile pour préparer un calcul).\n"
            "Sélectionne d'abord les faces à fractionner, puis une face plane servant d'outil.")

    def Activated(self):
        sel = selection()
        if len(sel) < 2:
            avertir("Sélectionne les faces à fractionner, puis la face plane outil "
                    "(sur un autre objet ou un plan de référence).")
            return
        cible, outil_sel = sel[0], sel[-1]
        faces = sous_elements(cible, Part.Face)
        outils = sous_elements(outil_sel, Part.Face) or outil_sel.Object.Shape.Faces
        if not faces or not outils:
            avertir("Il faut des faces à fractionner et une face plane outil.")
            return

        def op():
            solide = G.owner_solid(cible.Object.Shape, faces[0])
            res = G.split_faces_by_plane(solide, faces, outils[0])
            remplacer_dans_objet(cible.Object, solide, res)
        executer("Fractionner", op)


class Projeter(Commande):
    icone = "Projeter"
    texte = "Projeter"
    aide = ("Projette une esquisse ou des arêtes sur une face et l'y incruste.\n"
            "Sélectionne d'abord la face cible, puis l'esquisse (ou des arêtes).\n"
            "Face plane : projection selon sa normale ; face courbe : selon la vue courante.")

    def Activated(self):
        sel = selection()
        if len(sel) < 2:
            avertir("Sélectionne la face cible, puis l'esquisse ou les arêtes à projeter.")
            return
        cible, source = sel[0], sel[-1]
        faces = sous_elements(cible, Part.Face)
        if len(faces) != 1:
            avertir("Sélectionne une seule face cible.")
            return
        aretes = sous_elements(source, Part.Edge) or source.Object.Shape.Edges
        direction = None
        if not G.is_planar(faces[0]):
            vue = Gui.ActiveDocument.ActiveView
            direction = vue.getViewDirection()

        def op():
            solide = G.owner_solid(cible.Object.Shape, faces[0])
            res = G.project_onto_face(solide, faces[0], Part.makeCompound(aretes), direction)
            remplacer_dans_objet(cible.Object, solide, res)
        executer("Projeter", op)


class Separer(Commande):
    icone = "Separer"
    texte = "Séparer les solides"
    aide = "Éclate un objet qui contient plusieurs solides en autant de corps séparés."

    def Activated(self):
        sel = selection()
        if not sel:
            avertir("Sélectionne un objet.")
            return

        def op():
            for s in sel:
                remplacer_par_morceaux(s.Object, G.separate_solids(s.Object.Shape))
        executer("Séparer", op)


class Verifier(Commande):
    icone = "Verifier"
    texte = "Vérifier la géométrie"
    aide = "Indique si les corps sélectionnés sont des solides valides et fermés, avec leur volume."

    def Activated(self):
        lignes = []
        for s in selection():
            f = s.Object.Shape
            etat = "valide" if f.isValid() else "INVALIDE"
            ferme = all(sh.isClosed() for sh in f.Shells) if f.Shells else False
            lignes.append(f"{s.Object.Label} : {etat}, {'fermé' if ferme else 'NON fermé'}, "
                          f"{len(f.Solids)} solide(s), {len(f.Faces)} faces, "
                          f"volume {f.Volume:.3f} mm³")
        if not lignes:
            avertir("Sélectionne un ou plusieurs objets.")
            return
        QtGui.QMessageBox.information(Gui.getMainWindow(), "Vérifier", "\n".join(lignes))


# ---------------------------------------------------------------------------
# Enregistrement
# ---------------------------------------------------------------------------

COMMANDES = {
    "Concept_SelSemblables": SelectionnerSemblables(),
    "Concept_SelConges": SelectionnerConges(),
    "Concept_SelTrous": SelectionnerTrous(),
    "Concept_Tirer": Tirer(),
    "Concept_Deplacer": Deplacer(),
    "Concept_Combler": Combler(),
    "Concept_Remplacer": Remplacer(),
    "Concept_Combiner": Combiner(),
    "Concept_DiviserCorps": DiviserCorps(),
    "Concept_Fractionner": Fractionner(),
    "Concept_Projeter": Projeter(),
    "Concept_Separer": Separer(),
    "Concept_Verifier": Verifier(),
}

for nom, cmd in COMMANDES.items():
    Gui.addCommand(nom, cmd)
Gui.addCommand("Concept_Selectionner", GroupeSelectionner())

BARRE_EDITER = ["Concept_Selectionner", "Concept_Tirer", "Concept_Deplacer",
                "Concept_Combler", "Concept_Remplacer"]
BARRE_INTERSECTION = ["Concept_Combiner", "Concept_DiviserCorps", "Concept_Fractionner",
                      "Concept_Projeter", "Concept_Separer"]
BARRE_OUTILS = ["Concept_Verifier", "Part_Import", "Part_Export"]
