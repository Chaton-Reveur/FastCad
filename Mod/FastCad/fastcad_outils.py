# -*- coding: utf-8 -*-
# Outils interactifs de FastCad, façon SpaceClaim :
#   - on choisit l'outil d'abord, la sélection ensuite (ou l'inverse) ;
#   - l'outil actif est allumé dans le ruban, une consigne s'affiche dans la vue ;
#   - Tirer, Combler et les mesures restent actifs pour enchaîner ; Échap pour sortir ;
#   - Tirer se manipule à la souris (flèche, glisser, aperçu) ou au clavier (valeur).
# Les messages et résultats s'affichent dans la vue, sans fenêtre bloquante.

import math

import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide import QtCore, QtGui

import concept_geom as G
import fastcad_config as C

ORANGE = (0.878, 0.478, 0.227)   # #e07a3a
BLANC = (1.0, 1.0, 1.0)
ROUGE = (1.0, 0.27, 0.23)


def valide(widget):
    """Vrai si l'objet Qt existe encore (il disparaît quand on ferme le document de sa vue)."""
    if widget is None:
        return False
    try:
        import shiboken6 as shiboken
    except ImportError:
        try:
            import shiboken2 as shiboken
        except ImportError:
            shiboken = None
    if shiboken is not None:
        try:
            return shiboken.isValid(widget)
        except Exception:
            return False
    try:
        widget.objectName()
        return True
    except RuntimeError:
        return False


def _accent():
    import fastcad_theme
    return fastcad_theme.theme(C.THEME)["ui"]["accent"]


# =============================================================================
# Vue 3D : accès, conversions d'écran, rayons
# =============================================================================

def vue_active():
    gd = Gui.ActiveDocument
    if gd is None:
        return None
    try:
        v = gd.ActiveView
        if v is None or not hasattr(v, "getSize") or not hasattr(v, "graphicsView"):
            return None
        # Vue d'un document en cours de fermeture : FreeCAD la désigne encore un instant
        return v if valide(v.graphicsView()) and valide(v.graphicsView().viewport()) else None
    except Exception:
        return None


def widgets_vue(v):
    gv = v.graphicsView()
    return gv, gv.viewport()


def vers_coin(v, pos):
    """Position Qt (origine en haut à gauche, points logiques) vers Coin
    (origine en bas à gauche, pixels de l'image, Retina compris)."""
    _, vp = widgets_vue(v)
    l, h = v.getSize()
    k = l / max(1.0, float(vp.width()))
    return (pos.x() * k, h - pos.y() * k)


def vers_qt(v, xy):
    _, vp = widgets_vue(v)
    l, h = v.getSize()
    k = l / max(1.0, float(vp.width()))
    return QtCore.QPointF(xy[0] / k, (h - xy[1]) / k)


def _vecteur(sb):
    try:
        x, y, z = sb.getValue()
    except Exception:
        x, y, z = sb[0], sb[1], sb[2]
    return App.Vector(x, y, z)


def rayon(v, pos):
    """Rayon de visée (origine, direction) sous la souris."""
    cx, cy = vers_coin(v, pos)
    p = v.getPoint(int(round(cx)), int(round(cy)))
    if v.getCameraType() == "Perspective":
        e = _vecteur(v.getCameraNode().position.getValue())
        d = p - e
        return e, (d.normalize() if d.Length > 1e-12 else App.Vector(v.getViewDirection()))
    d = App.Vector(v.getViewDirection())
    return p - d * 1e5, d.normalize()


def parametre_sur_axe(a, n, o, d):
    """Paramètre t du point de l'axe (a + t.n) le plus proche du rayon (o + s.d)."""
    w0 = a - o
    aa, b, c = n.dot(n), n.dot(d), d.dot(d)
    dd, e = n.dot(w0), d.dot(w0)
    den = aa * c - b * b
    if abs(den) < 1e-12:
        return None
    return (b * e - c * dd) / den


def vers_ecran(v, point):
    """Point 3D -> position Qt dans la vue."""
    return vers_qt(v, v.getPointOnScreen(point))


# =============================================================================
# Éléments graphiques Coin (flèche, aperçu fantôme)
# =============================================================================

def _coin():
    from pivy import coin
    return coin


def _separateur_non_selectionnable():
    coin = _coin()
    sep = coin.SoSeparator()
    style = coin.SoPickStyle()
    style.style = coin.SoPickStyle.UNPICKABLE
    sep.addChild(style)
    return sep


def noeud_fleche(p, n, longueur, couleur=ORANGE, poignee=True):
    coin = _coin()
    sep = _separateur_non_selectionnable()
    try:
        profondeur = coin.SoDepthBuffer()
        profondeur.test = False
        sep.addChild(profondeur)
    except Exception:
        pass
    # Couleur unie, sans ombrage : la pointe garde la couleur de la flèche sous tous les angles
    lumiere = coin.SoLightModel()
    lumiere.model = coin.SoLightModel.BASE_COLOR
    sep.addChild(lumiere)
    teinte = coin.SoBaseColor()
    teinte.rgb = couleur
    sep.addChild(teinte)
    trait = coin.SoDrawStyle()
    trait.lineWidth = 4
    sep.addChild(trait)
    q = p + n * longueur
    coords = coin.SoCoordinate3()
    coords.point.setValues(0, 2, [[p.x, p.y, p.z], [q.x, q.y, q.z]])
    sep.addChild(coords)
    sep.addChild(coin.SoLineSet())
    hauteur = longueur * 0.34
    sommet = q + n * (hauteur / 2.0)
    pointe = coin.SoSeparator()
    tr = coin.SoTransform()
    tr.translation.setValue(sommet.x, sommet.y, sommet.z)
    tr.rotation.setValue(coin.SbRotation(coin.SbVec3f(0, 1, 0), coin.SbVec3f(n.x, n.y, n.z)))
    pointe.addChild(tr)
    cone = coin.SoCone()
    cone.bottomRadius = longueur * 0.15
    cone.height = hauteur
    pointe.addChild(cone)
    sep.addChild(pointe)
    if poignee:
        # Poignée ronde blanche à la base de la flèche, par-dessus le trait, de taille fixe
        # à l'écran (9 px) quel que soit le zoom
        boule = coin.SoSeparator()
        teinte_p = coin.SoBaseColor()
        teinte_p.rgb = BLANC
        boule.addChild(teinte_p)
        coords_p = coin.SoCoordinate3()
        coords_p.point.setValues(0, 1, [[p.x, p.y, p.z]])
        boule.addChild(coords_p)
        point = coin.SoMarkerSet()
        point.markerIndex = coin.SoMarkerSet.CIRCLE_FILLED_9_9
        boule.addChild(point)
        sep.addChild(boule)
    return sep


def valeur_affichee(v, decimales=2, signe=True):
    """« + 12,10 » / « − 3,40 » : virgule décimale, espace après le signe."""
    texte = f"{abs(v):.{decimales}f}".replace(".", ",")
    if not signe:
        return ("−" if v < 0 else "") + texte
    return ("− " if v < 0 else "+ ") + texte


def lire_valeur(texte):
    """Valeur tapée, avec virgule ou point, espaces et signe « − » acceptés."""
    t = texte.replace(" ", "").replace("\u00a0", "").replace("−", "-").replace(",", ".")
    return float(t)


def noeud_fantome(forme, couleur, transparence=0.55, contour=False):
    coin = _coin()
    sep = _separateur_non_selectionnable()
    matiere = coin.SoMaterial()
    matiere.diffuseColor = couleur
    matiere.emissiveColor = tuple(c * 0.35 for c in couleur)
    matiere.transparency = transparence
    sep.addChild(matiere)
    indices = coin.SoShapeHints()
    indices.shapeType = coin.SoShapeHints.UNKNOWN_SHAPE_TYPE
    indices.vertexOrdering = coin.SoShapeHints.UNKNOWN_ORDERING
    sep.addChild(indices)
    tol = max(forme.BoundBox.DiagonalLength * 0.004, 0.01)
    points, triangles = forme.tessellate(tol)
    coords = coin.SoCoordinate3()
    coords.point.setValues(0, len(points), [[p.x, p.y, p.z] for p in points])
    sep.addChild(coords)
    faces = coin.SoIndexedFaceSet()
    idx = []
    for t in triangles:
        idx.extend([t[0], t[1], t[2], -1])
    faces.coordIndex.setValues(0, len(idx), idx)
    sep.addChild(faces)
    if contour:
        # Contour fin, opaque, par-dessus le volume translucide
        traits = []
        for e in forme.Edges:
            try:
                traits.append(e.discretize(Deflection=tol))
            except Exception:
                pass
        sep.addChild(noeud_traits(traits, couleur, 1.5, devant=False))
    return sep


def noeud_traits(polylignes, couleur=ORANGE, epaisseur=3, devant=True):
    """Lignes brisées (listes de points) : contours d'aperçu, courbes d'esquisse déplacées,
    anneau de rotation."""
    coin = _coin()
    sep = _separateur_non_selectionnable()
    if devant:
        try:
            profondeur = coin.SoDepthBuffer()
            profondeur.test = False
            sep.addChild(profondeur)
        except Exception:
            pass
    lumiere = coin.SoLightModel()
    lumiere.model = coin.SoLightModel.BASE_COLOR
    sep.addChild(lumiere)
    teinte = coin.SoBaseColor()
    teinte.rgb = couleur
    sep.addChild(teinte)
    trait = coin.SoDrawStyle()
    trait.lineWidth = epaisseur
    sep.addChild(trait)
    points, nombres = [], []
    for pl in polylignes:
        if len(pl) < 2:
            continue
        points.extend([p.x, p.y, p.z] for p in pl)
        nombres.append(len(pl))
    coords = coin.SoCoordinate3()
    coords.point.setValues(0, len(points), points)
    sep.addChild(coords)
    lignes = coin.SoLineSet()
    lignes.numVertices.setValues(0, len(nombres), nombres)
    sep.addChild(lignes)
    return sep


class Calque:
    """Ensemble de nœuds temporaires ajoutés à la scène d'une vue."""

    def __init__(self):
        self._noeuds = []
        self._vue = None

    def ajouter(self, v, noeud):
        if v is None:
            return
        self._vue = v
        v.getSceneGraph().addChild(noeud)
        self._noeuds.append(noeud)

    def vider(self):
        if self._vue is not None and self._noeuds:
            try:
                if valide(self._vue.graphicsView()):
                    racine = self._vue.getSceneGraph()
                    for n in self._noeuds:
                        racine.removeChild(n)
            except Exception:
                pass
        self._noeuds = []
        self._vue = None


# =============================================================================
# Bandeau (consigne, messages) et pastille (valeur au curseur, saisie)
# =============================================================================

class Bandeau(QtGui.QFrame):
    """Bandeau flottant en haut de la vue 3D."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("FastCadBandeau")
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)
        lay = QtGui.QHBoxLayout(self)
        lay.setContentsMargins(14, 7, 14, 7)
        self.texte = QtGui.QLabel()
        self.texte.setTextFormat(QtCore.Qt.RichText)
        lay.addWidget(self.texte)
        self._minuterie = QtCore.QTimer(self)
        self._minuterie.setSingleShot(True)
        self._minuterie.timeout.connect(self._fin_message)
        self._consigne = ""
        self.hide()

    def _style(self, couleur):
        self.setStyleSheet(
            "QFrame#FastCadBandeau { background: rgba(28,28,30,0.92); border-radius: 9px;"
            f" border: 1px solid rgba(255,255,255,0.10); border-left: 3px solid {couleur}; }}"
            " QLabel { color: #f5f5f7; font-size: 12px; background: transparent; }")

    def _placer(self):
        self.adjustSize()
        p = self.parentWidget()
        self.move(max(8, (p.width() - self.width()) // 2), 12)
        self.raise_()

    def consigne(self, html):
        self._consigne = html
        if not self._minuterie.isActive():
            self._style(_accent())
            self.texte.setText(html)
            self._placer()
            self.show()

    def message(self, html, erreur=False, duree_ms=4500):
        self._style("#ff453a" if erreur else "#30d158")
        self.texte.setText(html)
        self._placer()
        self.show()
        self._minuterie.start(duree_ms)

    def _fin_message(self):
        if self._consigne:
            self._style(_accent())
            self.texte.setText(self._consigne)
            self._placer()
        else:
            self.hide()

    def effacer_consigne(self):
        self._consigne = ""
        if not self._minuterie.isActive():
            self.hide()


class Pastille(QtGui.QFrame):
    """Valeur qui suit le curseur ; devient un champ de saisie quand on tape."""

    valider = QtCore.Signal(float)
    annuler = QtCore.Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("FastCadPastille")
        # Chiffres en police à chasse fixe (SF Mono, sinon Menlo) : la valeur ne « danse » pas
        mono = "'SF Mono', Menlo, Monaco, monospace"
        self.setStyleSheet(
            "QFrame#FastCadPastille { background: rgba(28,28,30,0.95); border-radius: 7px;"
            f" border: 1px solid {_accent()}; }}"
            f" QLabel {{ color: #f5f5f7; font-family: {mono}; font-size: 12px; font-weight: 600;"
            " background: transparent; }"
            f" QLineEdit {{ background: transparent; border: none; color: #ffffff; font-family: {mono};"
            f" font-size: 12px; font-weight: 600; selection-background-color: {_accent()}; }}")
        lay = QtGui.QHBoxLayout(self)
        lay.setContentsMargins(9, 4, 9, 4)
        lay.setSpacing(6)
        self.prefixe = QtGui.QLabel()
        self.valeur = QtGui.QLabel()
        self.champ = QtGui.QLineEdit()
        self.champ.setFixedWidth(80)
        # Virgule ou point, signe et espaces acceptés (QDoubleValidator dépend de la langue)
        self.champ.setValidator(QtGui.QRegularExpressionValidator(
            QtCore.QRegularExpression(r"^[+\-−]?\s*\d{0,7}([.,]\d{0,4})?$")))
        self.unite = QtGui.QLabel("mm")
        for w in (self.prefixe, self.valeur, self.champ, self.unite):
            lay.addWidget(w)
        self.champ.hide()
        self.champ.returnPressed.connect(self._entree)
        self.champ.installEventFilter(self)
        self.hide()

    def eventFilter(self, obj, event):
        if obj is self.champ and event.type() == QtCore.QEvent.KeyPress:
            if event.key() == QtCore.Qt.Key_Escape:
                self.fermer_saisie()
                self.annuler.emit()
                return True
        return False

    def montrer(self, pos, prefixe, texte):
        self.prefixe.setText(prefixe)
        self.valeur.setText(texte)
        self.valeur.show()
        self.champ.hide()
        self.adjustSize()
        self.move(int(pos.x()) + 18, int(pos.y()) + 18)
        self.raise_()
        self.show()

    def saisir(self, pos, prefixe, initial=""):
        self.prefixe.setText(prefixe)
        self.valeur.hide()
        self.champ.show()
        self.champ.setText(initial)
        self.adjustSize()
        self.move(int(pos.x()) + 18, int(pos.y()) + 18)
        self.raise_()
        self.show()
        self.champ.setFocus()
        self.champ.end(False)

    def en_saisie(self):
        return self.isVisible() and self.champ.isVisible()

    def _entree(self):
        try:
            v = lire_valeur(self.champ.text())
        except ValueError:
            return
        self.fermer_saisie()
        self.valider.emit(v)

    def fermer_saisie(self):
        self.champ.hide()
        self.hide()


_bandeau = None


def bandeau():
    """Bandeau de la vue active (recréé si la vue a changé)."""
    global _bandeau
    v = vue_active()
    parent = widgets_vue(v)[0] if v is not None else Gui.getMainWindow()
    if not valide(_bandeau) or _bandeau.parentWidget() is not parent:
        if valide(_bandeau):
            _bandeau.deleteLater()
        _bandeau = Bandeau(parent)
    return _bandeau


def message(texte, erreur=True):
    """Message non bloquant (remplace les fenêtres d'avertissement)."""
    import html
    App.Console.PrintMessage(f"FastCad : {texte}\n")
    try:
        bandeau().message(html.escape(texte).replace("\n", "<br>"), erreur=erreur)
    except Exception:
        QtGui.QMessageBox.warning(Gui.getMainWindow(), "FastCad", texte)


def resultat(titre, lignes):
    """Résultat de mesure affiché dans la vue (et dans la vue rapport)."""
    import html
    App.Console.PrintMessage(f"{titre} : " + " | ".join(lignes) + "\n")
    lignes = list(lignes)
    if lignes and lignes[0].startswith(titre + " :"):
        lignes[0] = lignes[0][len(titre) + 2:].strip()   # pas de « Distance Distance : »
    corps = "&nbsp;&nbsp;·&nbsp;&nbsp;".join(html.escape(l) for l in lignes)
    try:
        bandeau().message(f"<b style='color:{_accent()}'>{html.escape(titre)}</b>&nbsp;&nbsp;{corps}",
                          erreur=False, duree_ms=9000)
    except Exception:
        QtGui.QMessageBox.information(Gui.getMainWindow(), titre, "\n".join(lignes))


# =============================================================================
# Gestionnaire d'outils
# =============================================================================

class _ObservateurSelection:
    """Regroupe les notifications de sélection : plusieurs changements rapprochés
    (ex. deux faces ajoutées d'un coup) ne déclenchent qu'une seule évaluation."""

    def __init__(self, rappel):
        self._rappel = rappel
        self._en_attente = False

    def _plus_tard(self):
        if not self._en_attente:
            self._en_attente = True
            QtCore.QTimer.singleShot(0, self._evaluer)

    def _evaluer(self):
        self._en_attente = False
        self._rappel()

    def addSelection(self, doc, obj, sub, pnt):
        self._plus_tard()

    def removeSelection(self, doc, obj, sub):
        self._plus_tard()

    def setSelection(self, doc):
        self._plus_tard()

    def clearSelection(self, doc):
        self._plus_tard()


class _FiltreVue(QtCore.QObject):
    """Branché sur la vue 3D seulement pendant qu'un outil est actif."""

    def __init__(self, outil):
        super().__init__()
        self.outil = outil

    def eventFilter(self, obj, event):
        try:
            return self.outil.evenement(obj, event)
        except Exception:
            import traceback
            App.Console.PrintError(traceback.format_exc())
            return False


class Outil:
    nom = ""            # commande associée (pour allumer le bouton)
    titre = ""
    consigne = ""
    persistant = False

    def __init__(self):
        self._observateur = None
        self._filtre = None
        self._vue = None
        self._widgets = []

    # --- cycle de vie ---
    def commencer(self):
        import fastcad_interface
        fastcad_interface.allumer_outil(self.nom, True)
        self._observateur = _ObservateurSelection(self._selection_changee)
        Gui.Selection.addObserver(self._observateur)
        self._brancher_vue()
        self.afficher_consigne()
        self._selection_changee()

    def terminer(self):
        import fastcad_interface
        fastcad_interface.allumer_outil(self.nom, False)
        if self._observateur is not None:
            try:
                Gui.Selection.removeObserver(self._observateur)
            except Exception:
                pass
            self._observateur = None
        self._debrancher_vue()
        try:
            bandeau().effacer_consigne()
        except Exception:
            pass
        self.nettoyer()

    def _brancher_vue(self):
        v = vue_active()
        if v is None:
            return
        self._vue = v
        self._filtre = _FiltreVue(self)
        try:
            gv, vp = widgets_vue(v)
            self._widgets = [gv, vp]
            for w in self._widgets:
                w.installEventFilter(self._filtre)
            vp.setMouseTracking(True)
            # Document fermé pendant que l'outil est actif : on quitte l'outil proprement
            gv.destroyed.connect(lambda *_: QtCore.QTimer.singleShot(0, _vue_fermee))
        except RuntimeError:
            self._widgets = []

    def _debrancher_vue(self):
        for w in self._widgets:
            if valide(w):
                try:
                    w.removeEventFilter(self._filtre)
                except Exception:
                    pass
        self._widgets = []
        self._filtre = None

    def afficher_consigne(self):
        bandeau().consigne(f"<b style='color:{_accent()}'>{self.titre}</b>&nbsp;&nbsp;{self.consigne}"
                           "&nbsp;&nbsp;<span style='color:#8e8e93'>Échap pour quitter</span>")

    # --- à redéfinir ---
    def _selection_changee(self):
        pass

    def valider(self):
        pass

    def nettoyer(self):
        pass

    def touches_reservees(self, event):
        return event.key() in (QtCore.Qt.Key_Escape, QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter)

    def evenement(self, obj, event):
        t = event.type()
        if t == QtCore.QEvent.ShortcutOverride and self.touches_reservees(event):
            # La touche revient à l'outil et pas à un raccourci de FreeCAD (ex. « 1 » = vue de face)
            event.accept()
            return True
        if t == QtCore.QEvent.KeyPress:
            if event.key() == QtCore.Qt.Key_Escape:
                arreter()
                return True
            if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                self.valider()
                return True
        return False


_actif = None


def outil_actif():
    return _actif


def demarrer(outil):
    global _actif
    if _actif is not None:
        _actif.terminer()
    if App.ActiveDocument is None or vue_active() is None:
        _actif = None
        if App.ActiveDocument is None:
            message("Ouvre ou crée d'abord un document.")
        return
    _actif = outil
    outil.commencer()


def _vue_fermee():
    o = outil_actif()
    if o is not None and not all(valide(w) for w in o._widgets):
        arreter()


def arreter():
    global _actif
    if _actif is not None:
        o, _actif = _actif, None
        o.terminer()


# =============================================================================
# Outils « sélection puis action » (Combler, Combiner, mesures…)
# =============================================================================

def _compte_selection():
    n = 0
    for s in Gui.Selection.getSelectionEx():
        n += max(1, len(s.SubElementNames))
    return n


class OutilSelection(Outil):
    """Attend une sélection suffisante puis lance la commande d'origine.
    auto : lance dès que le nombre d'éléments est atteint ; sinon Entrée (ou re-clic)."""

    def __init__(self, nom, titre, consigne, action, minimum=1, auto=True, persistant=False):
        super().__init__()
        self.nom, self.titre, self.consigne = nom, titre, consigne
        self.action, self.minimum, self.auto, self.persistant = action, minimum, auto, persistant
        self._en_cours = False

    def _selection_changee(self):
        if self.auto and not self._en_cours and _compte_selection() >= self.minimum:
            self._executer()

    def valider(self):
        if _compte_selection() >= self.minimum:
            self._executer()
        else:
            message(f"{self.titre} : sélection insuffisante.")

    def _executer(self):
        self._en_cours = True
        try:
            self.action()
        finally:
            self._en_cours = False
        if not self.persistant and outil_actif() is self:
            arreter()
        else:
            QtCore.QTimer.singleShot(0, self._apres)

    def _apres(self):
        if outil_actif() is self and self.auto and _compte_selection() >= self.minimum:
            # La commande n'a pas consommé la sélection (ex. mesure) : on la vide pour enchaîner
            Gui.Selection.clearSelection()


# =============================================================================
# TIRER interactif
# =============================================================================

class OutilTirer(Outil):
    nom = "Concept_Tirer"
    titre = "Tirer"
    persistant = True
    consigne_base = ("clique une face, puis glisse-la (ou sa flèche). Tape une valeur puis Entrée "
                     "pour une cote exacte. Maj : pas de 1 mm.")

    def __init__(self):
        super().__init__()
        self.consigne = self.consigne_base
        self.calque = Calque()
        self.fantome = Calque()
        self.pastille = None
        self.cible = None          # dict décrivant ce qui est tiré
        self.glisse = None         # état du glisser en cours
        self.dernier_pos = QtCore.QPointF(100, 100)
        self.mode_arete = "congé"

    # --- sélection ---
    def _selection_changee(self):
        if self.glisse is not None:
            return
        self.calque.vider()
        self.fantome.vider()
        self.cible = None
        sel = Gui.Selection.getSelectionEx()
        faces = [(s, f) for s in sel for f in s.SubObjects if isinstance(f, Part.Face)]
        aretes = [(s, e) for s in sel for e in s.SubObjects if isinstance(e, Part.Edge)]
        v = vue_active()
        if faces and len(set(s.Object.Name for s, _ in faces)) == 1:
            s0 = faces[0][0]
            obj = s0.Object
            liste = [f for _, f in faces]
            try:
                solide = G.owner_solid(obj.Shape, liste[0])
            except Exception:
                return
            if len(liste) == 1 and G.is_cylinder(liste[0]):
                self._cible_cylindre(obj, solide, liste[0], v)
            elif all(G.is_planar(f) for f in liste):
                self._cible_plane(obj, solide, liste, v)
            else:
                message("Tirer : faces planes, ou une seule face cylindrique.")
        elif aretes and not faces:
            s0 = aretes[0][0]
            obj = s0.Object
            liste = [e for _, e in aretes if _.Object is obj]
            try:
                solide = G.owner_solid(obj.Shape, liste[0])
            except Exception:
                return
            self.cible = {"type": "aretes", "obj": obj, "solide": solide, "aretes": liste}
            self.consigne = (f"arête(s) : tape le rayon du {self.mode_arete} puis Entrée "
                             "(Tab : congé / chanfrein).")
            self.afficher_consigne()
            self._ouvrir_saisie("")
            return
        self.consigne = self.consigne_base
        self.afficher_consigne()

    def _longueur_fleche(self, obj):
        return max(5.0, obj.Shape.BoundBox.DiagonalLength * 0.12)

    def _cible_plane(self, obj, solide, faces, v):
        f0 = faces[0]
        p, _, _ = G.point_on_face(f0)
        n = G.outward_normal(solide, f0)
        self.cible = {"type": "plan", "obj": obj, "solide": solide, "faces": faces,
                      "origine": p, "axe": n, "noms": self._noms(obj, faces)}
        self.calque.ajouter(v, noeud_fleche(p, n, self._longueur_fleche(obj)))

    def _cible_cylindre(self, obj, solide, face, v):
        c = face.Surface
        p, _, _ = G.point_on_face(face)
        axe = App.Vector(c.Axis).normalize()
        d = p - c.Center
        radial = d - axe * d.dot(axe)
        if radial.Length < 1e-9:
            return
        radial.normalize()
        groupe = G.cylinder_faces(solide, face)
        ts = [(vx.Point - c.Center).dot(axe) for f in groupe for vx in f.Vertexes]
        self.cible = {"type": "cylindre", "obj": obj, "solide": solide, "face": face,
                      "origine": p, "axe": radial, "rayon": c.Radius, "centre": App.Vector(c.Center),
                      "axe_cyl": axe, "t0": min(ts), "t1": max(ts), "noms": self._noms(obj, [face])}
        self.calque.ajouter(v, noeud_fleche(p, radial, self._longueur_fleche(obj)))

    @staticmethod
    def _noms(obj, faces):
        noms = set()
        for i, f in enumerate(obj.Shape.Faces):
            if any(f.isSame(g) for g in faces):
                noms.add(f"Face{i + 1}")
        return noms

    # --- calculs ---
    def _valeur(self, d):
        """Distance (plan) ou diamètre (cylindre) pour un déplacement d le long de l'axe."""
        if self.cible["type"] == "cylindre":
            return 2.0 * max(0.01, self.cible["rayon"] + d)
        return d

    def _arrondir(self, d, pas_mm):
        return round(d / pas_mm) * pas_mm

    def _apercu(self, d):
        self.fantome.vider()
        c = self.cible
        v = vue_active()
        if abs(d) < 1e-6 or v is None:
            return
        try:
            if c["type"] == "plan":
                prismes = [f.extrude(G.outward_normal(c["solide"], f) * d) for f in c["faces"]]
                forme = prismes[0] if len(prismes) == 1 else Part.makeCompound(prismes)
                couleur = ORANGE if d > 0 else ROUGE
            else:
                r = max(0.01, c["rayon"] + d)
                forme = Part.makeCylinder(r, c["t1"] - c["t0"], c["centre"] + c["axe_cyl"] * c["t0"],
                                          c["axe_cyl"])
                couleur = ORANGE
            # Volume discret (opacité 18 %) et contour fin : la face tirée reste visible
            self.fantome.ajouter(v, noeud_fantome(forme, couleur, 0.82, contour=True))
        except Exception:
            pass

    def _texte(self, d):
        c = self.cible
        if c["type"] == "cylindre":
            return "Ø", valeur_affichee(self._valeur(d), signe=False)
        return "", valeur_affichee(d)

    # --- application ---
    def appliquer(self, valeur, depuis_saisie=False):
        """valeur : distance (plan), diamètre (cylindre, si saisie) ou rayon (arêtes)."""
        c = self.cible
        if c is None:
            return
        from concept_commands import executer, remplacer_dans_objet
        obj, solide = c["obj"], c["solide"]
        reselection = None
        if c["type"] == "plan":
            if abs(valeur) < 1e-6:
                return
            centre = c["faces"][0].CenterOfMass + c["axe"] * valeur
            reselection = (c["axe"], centre)
            executer("Tirer", lambda: remplacer_dans_objet(obj, solide, G.pull_faces(solide, c["faces"], valeur)))
        elif c["type"] == "cylindre":
            diam = valeur if depuis_saisie else self._valeur(valeur)
            executer("Tirer diamètre", lambda: remplacer_dans_objet(
                obj, solide, G.resize_cylinder(solide, c["face"], diam)))
        else:
            mode = "conge" if self.mode_arete == "congé" else "chanfrein"
            executer("Tirer arête", lambda: remplacer_dans_objet(
                obj, solide, G.pull_edges(solide, c["aretes"], valeur, mode)))
        self.fantome.vider()
        if reselection is not None:
            QtCore.QTimer.singleShot(0, lambda: self._reselectionner(obj, *reselection))

    def _reselectionner(self, obj, normale, centre):
        """Après un tirage, resélectionne la face déplacée pour pouvoir continuer à tirer."""
        meilleur, ecart = None, None
        for i, f in enumerate(obj.Shape.Faces):
            pl = G.plane_of(f)
            if pl is None or abs(abs(pl[1].dot(normale)) - 1) > 1e-6:
                continue
            e = (f.CenterOfMass - centre).Length
            if abs((pl[0] - centre).dot(normale)) < 1e-4 and (ecart is None or e < ecart):
                meilleur, ecart = i + 1, e
        if meilleur is not None:
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(obj, f"Face{meilleur}")

    # --- saisie clavier ---
    def _ouvrir_saisie(self, initial):
        if self.cible is None:
            return
        v = vue_active()
        if v is None:
            return
        self._assurer_pastille(v)
        t = self.cible["type"]
        prefixe = {"plan": "Distance", "cylindre": "Ø", "aretes": "Congé R" if self.mode_arete == "congé"
                   else "Chanfrein"}[t]
        self.pastille.saisir(self.dernier_pos, prefixe, initial)

    def _assurer_pastille(self, v):
        parent = widgets_vue(v)[0]
        if not valide(self.pastille) or self.pastille.parentWidget() is not parent:
            self.pastille = Pastille(parent)
            self.pastille.valider.connect(self._valeur_saisie)
            self.pastille.annuler.connect(lambda: self.fantome.vider())

    def _valeur_saisie(self, valeur):
        if self.cible is not None:
            self.appliquer(valeur, depuis_saisie=True)
        v = vue_active()
        if v is not None:
            widgets_vue(v)[1].setFocus()

    # --- souris et clavier ---
    def touches_reservees(self, event):
        if super().touches_reservees(event):
            return True
        texte = event.text()
        if self.cible is None:
            return False
        if event.key() == QtCore.Qt.Key_Tab and self.cible["type"] == "aretes":
            return True
        return bool(texte) and (texte.isdigit() or texte in "-.,") \
            and not (event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.MetaModifier))

    def evenement(self, obj, event):
        t = event.type()
        v = vue_active()
        if v is None:
            return False
        _, vp = widgets_vue(v)
        if t == QtCore.QEvent.ShortcutOverride:
            return super().evenement(obj, event)
        if t == QtCore.QEvent.KeyPress:
            texte = event.text()
            if event.key() == QtCore.Qt.Key_Tab and self.cible and self.cible["type"] == "aretes":
                self.mode_arete = "chanfrein" if self.mode_arete == "congé" else "congé"
                self._selection_changee()
                return True
            if texte and (texte.isdigit() or texte in "-.,") and self.cible is not None:
                self._ouvrir_saisie(texte)
                return True
            return super().evenement(obj, event)
        if obj is not vp:
            return False
        if t == QtCore.QEvent.MouseMove:
            pos = event.position() if hasattr(event, "position") else QtCore.QPointF(event.pos())
            self.dernier_pos = pos
            if self.glisse is not None:
                self._glisser(v, pos, event.modifiers())
                return True
            return False
        if t == QtCore.QEvent.MouseButtonPress and event.button() == QtCore.Qt.LeftButton:
            pos = event.position() if hasattr(event, "position") else QtCore.QPointF(event.pos())
            if self.cible is not None and self.cible["type"] in ("plan", "cylindre") \
                    and self._sur_poignee(v, pos):
                o, d = rayon(v, pos)
                t0 = parametre_sur_axe(self.cible["origine"], self.cible["axe"], o, d)
                if t0 is not None:
                    self.glisse = {"t0": t0, "d": 0.0, "bouge": False}
                    # La face tirée garde sa couleur de sélection (pas celle du survol)
                    try:
                        Gui.Selection.removePreselection()
                    except Exception:
                        pass
                    return True
            return False
        if t == QtCore.QEvent.MouseButtonRelease and event.button() == QtCore.Qt.LeftButton \
                and self.glisse is not None:
            g, self.glisse = self.glisse, None
            if valide(self.pastille) and not self.pastille.en_saisie():
                self.pastille.hide()
            if g["bouge"] and abs(g["d"]) > 1e-6:
                self.appliquer(g["d"])
            else:
                self.fantome.vider()
            return True
        return False

    def _sur_poignee(self, v, pos):
        """Clic sur la face sélectionnée elle-même, ou près de la flèche (à l'écran)."""
        c = self.cible
        cx, cy = vers_coin(v, pos)
        try:
            info = v.getObjectInfo((int(round(cx)), int(round(cy))))
        except Exception:
            info = None
        if info and info.get("Object") == c["obj"].Name and info.get("Component") in c["noms"]:
            return True
        try:
            a = vers_ecran(v, c["origine"])
            b = vers_ecran(v, c["origine"] + c["axe"] * self._longueur_fleche(c["obj"]) * 1.3)
        except Exception:
            return False
        ab = b - a
        l2 = ab.x() ** 2 + ab.y() ** 2
        if l2 < 1:
            return False
        u = max(0.0, min(1.0, ((pos.x() - a.x()) * ab.x() + (pos.y() - a.y()) * ab.y()) / l2))
        px, py = a.x() + u * ab.x(), a.y() + u * ab.y()
        return math.hypot(pos.x() - px, pos.y() - py) < 14

    def _glisser(self, v, pos, modificateurs):
        o, d = rayon(v, pos)
        t = parametre_sur_axe(self.cible["origine"], self.cible["axe"], o, d)
        if t is None:
            return
        pas = 1.0 if modificateurs & QtCore.Qt.ShiftModifier else 0.1
        dist = self._arrondir(t - self.glisse["t0"], pas)
        if abs(dist - self.glisse["d"]) < 1e-9 and self.glisse["bouge"]:
            return
        self.glisse["d"] = dist
        self.glisse["bouge"] = True
        self._apercu(dist)
        self._assurer_pastille(v)
        prefixe, texte = self._texte(dist)
        self.pastille.montrer(pos, prefixe, texte)

    def nettoyer(self):
        self.calque.vider()
        self.fantome.vider()
        if valide(self.pastille):
            self.pastille.hide()
        self.glisse = None


# =============================================================================
# ORIENTER : Pivoter, Translater, Zoom au bouton gauche (groupe Orienter, façon SpaceClaim)
# =============================================================================

def camera(v):
    """Nœud caméra de la vue (pivy doit être chargé pour que FreeCAD le rende)."""
    _coin()
    return v.getCameraNode()


def _rotation_camera(cam):
    q = cam.orientation.getValue().getValue()
    return App.Rotation(q[0], q[1], q[2], q[3])


def _poser_camera(cam, rotation, position):
    q = rotation.Q
    cam.orientation.setValue(q[0], q[1], q[2], q[3])
    cam.position.setValue(position.x, position.y, position.z)


def pivoter_vue(v, dx, dy, centre, degres_par_pixel=0.4):
    """Fait tourner la caméra autour de `centre` : glisser horizontal = rotation autour de
    l'axe vertical de l'écran, vertical = autour de l'axe horizontal."""
    cam = camera(v)
    rot = _rotation_camera(cam)
    haut = rot.multVec(App.Vector(0, 1, 0))
    droite = rot.multVec(App.Vector(1, 0, 0))
    r = App.Rotation(haut, -dx * degres_par_pixel).multiply(App.Rotation(droite, -dy * degres_par_pixel))
    pos = _vecteur(cam.position.getValue())
    _poser_camera(cam, r.multiply(rot), centre + r.multVec(pos - centre))


def _mm_par_pixel(v):
    cam = camera(v)
    _, vp = widgets_vue(v)
    h = max(1.0, float(vp.height()))
    if v.getCameraType() == "Perspective":
        return 2.0 * cam.focalDistance.getValue() * math.tan(cam.heightAngle.getValue() / 2.0) / h
    return cam.height.getValue() / h


def translater_vue(v, dx, dy):
    """Déplace la caméra dans le plan de l'écran : la scène suit le curseur."""
    cam = camera(v)
    rot = _rotation_camera(cam)
    k = _mm_par_pixel(v)
    pos = _vecteur(cam.position.getValue())
    pos = pos - rot.multVec(App.Vector(1, 0, 0)) * (dx * k) + rot.multVec(App.Vector(0, 1, 0)) * (dy * k)
    cam.position.setValue(pos.x, pos.y, pos.z)


def zoomer_vue(v, dy, sensibilite=0.01):
    """Glisser vers le haut (dy < 0) rapproche, vers le bas éloigne."""
    cam = camera(v)
    facteur = math.exp(dy * sensibilite)
    if v.getCameraType() == "Perspective":
        rot = _rotation_camera(cam)
        f = cam.focalDistance.getValue()
        pos = _vecteur(cam.position.getValue()) + rot.multVec(App.Vector(0, 0, -1)) * (f * (1.0 - facteur))
        cam.position.setValue(pos.x, pos.y, pos.z)
        cam.focalDistance.setValue(f * facteur)
    else:
        cam.height.setValue(cam.height.getValue() * facteur)


class OutilVue(Outil):
    """Pivoter, Translater ou Zoom : le bouton gauche manipule la vue au lieu de sélectionner.
    La molette et les autres boutons gardent leur rôle habituel. Échap pour quitter."""
    persistant = True
    CONSIGNES = {
        "Pivoter": "glisse dans la vue pour la faire tourner (autour du point cliqué).",
        "Translater": "glisse dans la vue pour la déplacer.",
        "Zoom": "glisse vers le haut pour zoomer, vers le bas pour dézoomer.",
    }
    CURSEURS = {"Pivoter": QtCore.Qt.OpenHandCursor, "Translater": QtCore.Qt.SizeAllCursor,
                "Zoom": QtCore.Qt.SizeVerCursor}

    def __init__(self, mode):
        super().__init__()
        self.mode = mode
        self.nom = "FastCad_" + mode
        self.titre = mode
        self.consigne = self.CONSIGNES[mode]
        self.glisse = None        # (dernière position, centre de rotation)

    def commencer(self):
        super().commencer()
        for w in self._widgets[1:]:
            w.setCursor(self.CURSEURS[self.mode])

    def nettoyer(self):
        for w in self._widgets[1:]:
            if valide(w):
                w.unsetCursor()
        self.glisse = None

    def terminer(self):
        # Curseur rendu avant que les widgets soient oubliés par _debrancher_vue
        for w in self._widgets[1:]:
            if valide(w):
                w.unsetCursor()
        super().terminer()

    def _centre(self, v, pos):
        """Point de la pièce sous le curseur, sinon le point visé au centre de l'écran."""
        try:
            cx, cy = vers_coin(v, pos)
            info = v.getObjectInfo((int(round(cx)), int(round(cy))))
            if info and "x" in info:
                return App.Vector(info["x"], info["y"], info["z"])
        except Exception:
            pass
        cam = camera(v)
        rot = _rotation_camera(cam)
        return _vecteur(cam.position.getValue()) + rot.multVec(App.Vector(0, 0, -1)) * cam.focalDistance.getValue()

    def evenement(self, obj, event):
        t = event.type()
        v = vue_active()
        if v is None:
            return False
        _, vp = widgets_vue(v)
        if t in (QtCore.QEvent.ShortcutOverride, QtCore.QEvent.KeyPress):
            return super().evenement(obj, event)
        if obj is not vp:
            return False
        pos = event.position() if hasattr(event, "position") else QtCore.QPointF(event.pos()) \
            if hasattr(event, "pos") else None
        if t == QtCore.QEvent.MouseButtonPress and event.button() == QtCore.Qt.LeftButton:
            centre = self._centre(v, pos) if self.mode == "Pivoter" else None
            self.glisse = (pos, centre)
            if self.mode == "Pivoter":
                vp.setCursor(QtCore.Qt.ClosedHandCursor)
            return True
        if t == QtCore.QEvent.MouseMove and self.glisse is not None:
            avant, centre = self.glisse
            dx, dy = pos.x() - avant.x(), pos.y() - avant.y()
            if self.mode == "Pivoter":
                pivoter_vue(v, dx, dy, centre)
            elif self.mode == "Translater":
                translater_vue(v, dx, dy)
            else:
                zoomer_vue(v, dy)
            self.glisse = (pos, centre)
            return True
        if t == QtCore.QEvent.MouseButtonRelease and event.button() == QtCore.Qt.LeftButton \
                and self.glisse is not None:
            self.glisse = None
            vp.setCursor(self.CURSEURS[self.mode])
            return True
        if t == QtCore.QEvent.MouseButtonDblClick and event.button() == QtCore.Qt.LeftButton:
            return True
        return False


# =============================================================================
# RÉPARER : analyse dès l'ouverture, problèmes en orange, Entrée pour corriger
# =============================================================================

def noeud_points(points, couleur=ORANGE):
    """Points visibles à travers la pièce (taille fixe à l'écran)."""
    coin = _coin()
    sep = _separateur_non_selectionnable()
    try:
        profondeur = coin.SoDepthBuffer()
        profondeur.test = False
        sep.addChild(profondeur)
    except Exception:
        pass
    teinte = coin.SoBaseColor()
    teinte.rgb = couleur
    sep.addChild(teinte)
    coords = coin.SoCoordinate3()
    coords.point.setValues(0, len(points), [[p.x, p.y, p.z] for p in points])
    sep.addChild(coords)
    marques = coin.SoMarkerSet()
    marques.markerIndex = coin.SoMarkerSet.CIRCLE_FILLED_9_9
    sep.addChild(marques)
    return sep


def noeuds_problemes(formes):
    """Faces translucides avec contour, arêtes épaisses, sommets en points : tout en orange."""
    noeuds, traits, points = [], [], []
    for f in formes:
        if isinstance(f, Part.Face):
            noeuds.append(noeud_fantome(f, ORANGE, 0.45, contour=True))
        elif isinstance(f, Part.Edge):
            try:
                traits.append(f.discretize(Deflection=max(f.BoundBox.DiagonalLength * 0.004, 0.001)))
            except Exception:
                pass
        elif isinstance(f, Part.Vertex):
            points.append(f.Point)
    if traits:
        noeuds.append(noeud_traits(traits, ORANGE, 4))
    if points:
        noeuds.append(noeud_points(points))
    return noeuds


class OutilReparer(Outil):
    """Outil de l'onglet Réparer : analyse les corps sélectionnés (sinon tous les corps
    visibles), montre les problèmes, corrige avec Entrée. La tolérance se tape au clavier."""
    persistant = True

    def __init__(self, nom):
        super().__init__()
        import fastcad_reparer
        self.nom = nom
        self.spec = fastcad_reparer.OUTILS[nom]
        self.titre = self.spec["titre"]
        self.tol = self.spec["tol"]
        self.calque = Calque()
        self.pastille = None
        self.trouves = []          # [(objet, forme, problèmes)]
        self.dernier_pos = QtCore.QPointF(100, 100)

    # --- cibles ---
    @staticmethod
    def _corps():
        """(objets choisis, sélection explicite ?) : sélection, sinon corps visibles."""
        choisis = []
        for s in Gui.Selection.getSelectionEx():
            o = s.Object
            if hasattr(o, "Shape") and o.TypeId != "Sketcher::SketchObject" and o not in choisis:
                choisis.append(o)
        if choisis:
            return choisis, True
        doc = App.ActiveDocument
        if doc is None:
            return [], False
        return [o for o in doc.Objects if hasattr(o, "Shape") and o.ViewObject is not None
                and o.Visibility and o.TypeId != "Sketcher::SketchObject"
                and not o.Shape.isNull()], False

    def _analyser(self):
        self.trouves = []
        if self.spec.get("faces"):
            # Fusionner les faces : les faces sélectionnées, d'un même corps
            for s in Gui.Selection.getSelectionEx():
                faces = [f for f in s.SubObjects if isinstance(f, Part.Face)]
                if faces:
                    self.trouves.append((s.Object, s.Object.Shape, faces))
            return
        objets, _ = self._corps()
        for o in objets:
            try:
                problemes = self.spec["analyser"](o.Shape, self.tol)
            except Exception as exc:
                App.Console.PrintLog(f"FastCad : analyse de {o.Label} impossible : {exc}\n")
                continue
            if problemes:
                self.trouves.append((o, o.Shape, problemes))

    def _montrer(self):
        self.calque.vider()
        v = vue_active()
        formes = []
        for _, _, problemes in self.trouves:
            if self.spec.get("faces"):
                continue       # les faces choisies sont déjà en couleur de sélection
            for p in problemes:
                formes.extend(p["formes"])
        for n in noeuds_problemes(formes):
            self.calque.ajouter(v, n)

    def afficher_consigne(self):
        import html
        tol = ""
        if self.tol is not None:
            tol = (f"&nbsp;&nbsp;·&nbsp;&nbsp;tolérance {valeur_affichee(self.tol, 3, signe=False)} mm "
                   "<span style='color:#8e8e93'>(tape une valeur)</span>")
        if self.spec.get("faces"):
            n = sum(len(f) for _, _, f in self.trouves)
            etat = ("sélectionne les faces voisines à fusionner (Maj pour plusieurs)" if n < 2
                    else f"{n} faces à fusionner&nbsp;&nbsp;·&nbsp;&nbsp;<b>Entrée</b> pour corriger")
        else:
            n = sum(len(p) for _, _, p in self.trouves)
            _, explicite = self._corps()
            ou = "dans la sélection" if explicite else "dans les corps visibles"
            if n:
                corps = len(self.trouves)
                etat = (f"{n} {html.escape(self.spec['quoi'])} sur {corps} corps"
                        "&nbsp;&nbsp;·&nbsp;&nbsp;<b>Entrée</b> pour corriger")
            else:
                etat = f"aucun problème {ou}"
        bandeau().consigne(f"<b style='color:{_accent()}'>{self.titre}</b>&nbsp;&nbsp;{etat}{tol}"
                           "&nbsp;&nbsp;<span style='color:#8e8e93'>Échap pour quitter</span>")

    def _selection_changee(self):
        if valide(self.pastille) and self.pastille.en_saisie():
            return
        QtGui.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            self._analyser()
        finally:
            QtGui.QApplication.restoreOverrideCursor()
        self._montrer()
        self.afficher_consigne()

    # --- correction ---
    def valider(self):
        import concept_commands as CC
        import fastcad_reparer as R
        if not self.trouves:
            message(f"{self.titre} : rien à corriger.", erreur=False)
            return
        if self.spec.get("faces") and sum(len(f) for _, _, f in self.trouves) < 2:
            message("Fusionner les faces : choisis au moins deux faces voisines.")
            return
        bilans = []

        def op():
            for obj, forme, problemes in self.trouves:
                if self.spec.get("faces"):
                    nouvelle = R.fusionner_faces(forme, problemes)
                else:
                    nouvelle = self.spec["corriger"](forme, problemes, self.tol)
                if nouvelle is None or nouvelle.isNull():
                    raise G.GeomError(f"{self.titre} : la correction a échoué sur {obj.Label}.")
                CC.appliquer(obj, nouvelle)
                bilans.append(f"{obj.Label} : {R.bilan(nouvelle)}")

        CC.executer(self.titre, op)
        if bilans:
            resultat(self.titre, bilans)
        # executer vide la sélection : la nouvelle analyse suit d'elle-même ; au cas où la
        # sélection était déjà vide, on la relance
        QtCore.QTimer.singleShot(0, self._selection_changee)

    # --- tolérance au clavier ---
    def _assurer_pastille(self, v):
        parent = widgets_vue(v)[0]
        if not valide(self.pastille) or self.pastille.parentWidget() is not parent:
            self.pastille = Pastille(parent)
            self.pastille.valider.connect(self._tolerance_saisie)

    def _tolerance_saisie(self, valeur):
        if valeur > 0:
            self.tol = valeur
        else:
            message("La tolérance doit être positive.")
        v = vue_active()
        if v is not None:
            widgets_vue(v)[1].setFocus()
        self._selection_changee()

    def touches_reservees(self, event):
        if super().touches_reservees(event):
            return True
        texte = event.text()
        return self.tol is not None and bool(texte) and (texte.isdigit() or texte in ".,") \
            and not (event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.MetaModifier))

    def evenement(self, obj, event):
        t = event.type()
        if t == QtCore.QEvent.MouseMove:
            self.dernier_pos = event.position() if hasattr(event, "position") \
                else QtCore.QPointF(event.pos())
            return False
        if t == QtCore.QEvent.KeyPress and self.tol is not None:
            texte = event.text()
            if texte and (texte.isdigit() or texte in ".,") \
                    and not (event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.MetaModifier)):
                v = vue_active()
                if v is not None:
                    self._assurer_pastille(v)
                    self.pastille.saisir(self.dernier_pos, "Tolérance", texte)
                return True
        return super().evenement(obj, event)

    def nettoyer(self):
        self.calque.vider()
        if valide(self.pastille):
            self.pastille.hide()
        self.trouves = []


# =============================================================================
# Branchement sur les commandes
# =============================================================================

# nom : (titre, consigne, minimum, auto, persistant)
SPECS = {
    "Concept_Combler": ("Combler", "sélectionne les faces à supprimer (Maj pour plusieurs), puis Entrée.",
                        1, False, True),
    "Concept_Deplacer": ("Déplacer", "sélectionne les faces d'un perçage, d'une poche ou d'un bossage "
                         "(ou un corps dans l'arbre), puis Entrée.", 1, False, False),
    "Concept_Remplacer": ("Remplacer", "clique la face à déplacer, puis la face cible.", 2, True, False),
    "Concept_Combiner": ("Combiner", "clique le corps cible, puis les autres corps, puis Entrée.",
                         2, False, False),
    "Concept_DiviserCorps": ("Diviser un corps", "clique le corps, puis la face plane ou le corps outil.",
                             2, True, False),
    "Concept_Fractionner": ("Fractionner", "clique les faces à couper, puis la face plane outil, puis Entrée.",
                            2, False, False),
    "Concept_Projeter": ("Projeter", "clique la face cible, puis l'esquisse ou les arêtes.", 2, True, False),
    "Concept_Separer": ("Séparer", "clique le corps à séparer.", 1, True, False),
    "Concept_SelSemblables": ("Faces semblables", "clique une face de référence.", 1, True, False),
    "Concept_SelConges": ("Congés ≤ R", "clique le corps (ou une de ses faces).", 1, True, False),
    "Concept_SelTrous": ("Trous ≤ Ø", "clique le corps (ou une de ses faces).", 1, True, False),
    "Concept_Verifier": ("Vérifier", "clique le ou les corps à vérifier.", 1, True, False),
    "FastCad_MesureDistance": ("Distance", "clique deux éléments (points, arêtes, faces).", 2, True, True),
    "FastCad_MesureAngle": ("Angle", "clique deux arêtes droites ou faces planes.", 2, True, True),
    "FastCad_MesureRayon": ("Rayon", "clique une arête circulaire ou une face cylindrique.", 1, True, True),
    "FastCad_Masquer": ("Masquer", "clique les corps à masquer.", 1, True, True),
    "FastCad_Isoler": ("Isoler", "clique le corps à isoler.", 1, True, False),
    "FastCad_Transparence": ("Transparence", "clique les corps à rendre transparents.", 1, True, True),
    "FastCad_Motif": ("Motif", "sélectionne les faces d'une fonction ou des corps (et un axe ou une arête "
                      "pour la direction), puis Entrée.", 1, False, False),
    "FastCad_Symetrique": ("Symétrique", "sélectionne les corps ou les faces d'une fonction, puis le plan "
                           "(face plane ou plan de référence), puis Entrée.", 1, False, False),
    "FastCad_Extruder": ("Extruder", "clique l'esquisse à extruder.", 1, True, False),
    "FastCad_Revolution": ("Révolution", "clique l'esquisse à faire tourner.", 1, True, False),
}

_installe = False


def installer():
    """Remplace le comportement des commandes : outil d'abord, sélection ensuite."""
    global _installe
    if _installe:
        return
    _installe = True
    import concept_commands as CC
    import fastcad_commands as FC
    # Messages et résultats non bloquants
    CC.avertir = lambda m: message(m, erreur=True)
    FC.avertir = lambda m: message(m, erreur=True)
    FC.afficher_resultat = resultat
    commandes = dict(CC.COMMANDES)
    commandes.update(FC.COMMANDES)
    import fastcad_esquisse
    # Dans une esquisse ouverte, Tirer, Déplacer et Combler ont leur version 2D (fastcad_esquisse)
    en_esquisse = ("Concept_Tirer", "Concept_Deplacer", "Concept_Combler")
    # Tirer : toujours interactif
    tirer = commandes["Concept_Tirer"]
    tirer.Activated = lambda: (fastcad_esquisse.lancer("Concept_Tirer")
                               or (arreter() if isinstance(outil_actif(), OutilTirer)
                                   else demarrer(OutilTirer())))
    # Les autres : immédiat si la sélection suffit, sinon attente de sélection
    for nom, (titre, consigne, minimum, auto, persistant) in SPECS.items():
        cmd = commandes.get(nom)
        if cmd is None:
            continue
        original = cmd.Activated

        def activer(nom=nom, original=original, titre=titre, consigne=consigne, minimum=minimum,
                    auto=auto, persistant=persistant):
            if nom in en_esquisse and fastcad_esquisse.lancer(nom):
                return
            o = outil_actif()
            if isinstance(o, OutilSelection) and o.nom == nom:
                if auto:
                    arreter()          # re-clic sur l'outil actif : on le quitte
                else:
                    o.valider()        # re-clic : on valide la sélection en cours
                return
            outil = OutilSelection(nom, titre, consigne, original, minimum, auto, persistant)
            if _compte_selection() >= minimum:
                # Sélection déjà faite (façon SpaceClaim : sélection puis touche de l'outil)
                arreter()
                original()
                if persistant and App.ActiveDocument is not None:
                    Gui.Selection.clearSelection()
                    demarrer(outil)
                return
            demarrer(outil)
        cmd.Activated = activer
