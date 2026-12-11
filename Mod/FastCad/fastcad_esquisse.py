# -*- coding: utf-8 -*-
# Tirer, Déplacer et Combler utilisés dans une esquisse ouverte, façon SpaceClaim :
#   - Tirer : l'esquisse se ferme et une de ses zones fermées se tire en volume à la
#     souris (flèche, aperçu, valeur tapée) ; sur un corps, + ajoute et - enlève ;
#   - Déplacer : deux flèches et un anneau sur les courbes choisies, pour les déplacer
#     ou les tourner dans le plan ; les courbes reliées suivent ;
#   - Combler : un clic sur un congé ou un chanfrein le retire, le coin se referme.
# La géométrie est dans fastcad_geom (testée sans interface).

import math

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

import fastcad_geom as F
from concept_geom import GeomError
from fastcad_outils import (ORANGE, ROUGE, Calque, Outil, OutilSelection, OutilTirer, Pastille,
                            arreter, demarrer, message, noeud_fantome, noeud_fleche, noeud_traits,
                            outil_actif, parametre_sur_axe, rayon, valide, vers_ecran, vue_active,
                            widgets_vue)

X, Y, Z = App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(0, 0, 1)
BLEU = (0.39, 0.82, 1.0)
PRES_PX = 14          # distance à l'écran pour attraper une poignée


def esquisse_en_edition():
    import fastcad_commands
    return fastcad_commands.esquisse_en_edition()


def courbes_selectionnees(sk):
    """Indices (à partir de 0) des courbes de l'esquisse sélectionnées en édition."""
    ids = set()
    for s in Gui.Selection.getSelectionEx():
        if s.ObjectName != sk.Name:
            continue
        for n in s.SubElementNames:
            n = n.split(".")[-1]
            if n.startswith("Edge") and n[4:].isdigit():
                i = int(n[4:]) - 1
                if 0 <= i < sk.GeometryCount:
                    ids.add(i)
    return sorted(ids)


def point_sur_plan(v, pos, origine, normale):
    """Point du plan (origine, normale) sous la souris, ou None si le plan est vu par la tranche."""
    o, d = rayon(v, pos)
    den = d.dot(normale)
    if abs(den) < 1e-9:
        return None
    return o + d * ((origine - o).dot(normale) / den)


def distance_segment(pos, a, b):
    ab = b - a
    l2 = ab.x() ** 2 + ab.y() ** 2
    if l2 < 1:
        return math.hypot(pos.x() - a.x(), pos.y() - a.y())
    u = max(0.0, min(1.0, ((pos.x() - a.x()) * ab.x() + (pos.y() - a.y()) * ab.y()) / l2))
    return math.hypot(pos.x() - (a.x() + u * ab.x()), pos.y() - (a.y() + u * ab.y()))


class _AvecPastille:
    """Valeur au curseur et saisie clavier, partagées par les outils d'esquisse."""
    pastille = None
    dernier_pos = QtCore.QPointF(100, 100)

    def _assurer_pastille(self, v):
        parent = widgets_vue(v)[0]
        if not valide(self.pastille) or self.pastille.parentWidget() is not parent:
            self.pastille = Pastille(parent)
            self.pastille.valider.connect(self._valeur_saisie)
            self.pastille.annuler.connect(lambda: self.fantome.vider())

    def _cacher_pastille(self):
        if valide(self.pastille) and not self.pastille.en_saisie():
            self.pastille.hide()

    @staticmethod
    def _chiffre(event):
        texte = event.text()
        return bool(texte) and (texte.isdigit() or texte in "-.,") \
            and not (event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.MetaModifier))

    @staticmethod
    def _pos(event):
        return event.position() if hasattr(event, "position") else QtCore.QPointF(event.pos())


# =============================================================================
# TIRER une zone de l'esquisse en volume
# =============================================================================

class OutilTirerZone(_AvecPastille, Outil):
    nom = "Concept_Tirer"
    titre = "Tirer"
    persistant = True

    def __init__(self, sk, zones):
        super().__init__()
        self.sk = sk
        self.zones = zones
        self.normale = sk.Placement.Rotation.multVec(Z)
        self.origine_plan = sk.Placement.Base
        import fastcad_commands
        self.corps = fastcad_commands.cible_de(sk)
        self.zone = 0 if len(zones) == 1 else None
        self.survol = None
        self.calque = Calque()
        self.fantome = Calque()
        self.halo = Calque()
        self.glisse = None
        self._consigne()

    def _consigne(self):
        if self.zone is None:
            self.consigne = "clique la zone de l'esquisse à tirer en volume."
        else:
            sens = " (+ ajoute, - enlève)" if self.corps is not None else ""
            self.consigne = ("glisse la zone (ou sa flèche) pour la tirer en volume" + sens +
                             ". Tape une valeur puis Entrée pour une cote exacte. Maj : pas de 1 mm.")

    def commencer(self):
        super().commencer()
        self._montrer_zone()

    # --- zone choisie ---
    def _origine(self):
        return self.zones[self.zone].CenterOfMass

    def _longueur(self):
        return max(5.0, self.zones[self.zone].BoundBox.DiagonalLength * 0.3)

    def _montrer_zone(self):
        self.calque.vider()
        v = vue_active()
        if self.zone is None or v is None:
            return
        self.calque.ajouter(v, noeud_fantome(self.zones[self.zone], ORANGE, 0.75))
        self.calque.ajouter(v, noeud_fleche(self._origine(), self.normale, self._longueur()))
        self._consigne()
        self.afficher_consigne()

    def _zone_sous(self, v, pos):
        p = point_sur_plan(v, pos, self.origine_plan, self.normale)
        if p is None:
            return None
        for i, z in enumerate(self.zones):
            try:
                if z.isInside(p, 1e-6, True):
                    return i
            except Exception:
                pass
        return None

    def _sur_poignee(self, v, pos):
        if self.zone is None:
            return False
        if self._zone_sous(v, pos) == self.zone:
            return True
        try:
            a = vers_ecran(v, self._origine())
            b = vers_ecran(v, self._origine() + self.normale * self._longueur() * 1.3)
        except Exception:
            return False
        return distance_segment(pos, a, b) < PRES_PX

    # --- aperçu et application ---
    def _apercu(self, d):
        self.fantome.vider()
        v = vue_active()
        if abs(d) < 1e-6 or v is None:
            return
        try:
            prisme = self.zones[self.zone].extrude(self.normale * d)
            couleur = ROUGE if (d < 0 and self.corps is not None) else ORANGE
            self.fantome.ajouter(v, noeud_fantome(prisme, couleur))
        except Exception:
            pass

    def appliquer(self, d):
        if self.zone is None or abs(d) < 1e-6:
            return
        from concept_commands import appliquer, executer
        import fastcad_commands
        face, n, corps, sk = self.zones[self.zone], self.normale, self.corps, self.sk
        resultat = []

        def op():
            if corps is not None:
                solide = corps.Shape.Solids[0] if len(corps.Shape.Solids) == 1 else corps.Shape
                resultat.append(appliquer(corps, F.extruder(face, n, d, solide)))
            else:
                resultat.append(fastcad_commands.nouveau_corps("Extrusion", F.extruder(face, n, d)))
            sk.Visibility = False
        executer("Tirer", op)
        if not resultat:
            return
        # On continue avec Tirer en 3D, la face tirée sélectionnée (façon SpaceClaim)
        obj, centre = resultat[0], face.CenterOfMass + n * d
        arreter()
        suite = OutilTirer()
        demarrer(suite)
        QtCore.QTimer.singleShot(0, lambda: suite._reselectionner(obj, n, centre))

    def _valeur_saisie(self, valeur):
        self.appliquer(valeur)

    # --- souris et clavier ---
    def touches_reservees(self, event):
        return super().touches_reservees(event) or (self.zone is not None and self._chiffre(event))

    def evenement(self, obj, event):
        t = event.type()
        v = vue_active()
        if v is None:
            return False
        _, vp = widgets_vue(v)
        if t == QtCore.QEvent.ShortcutOverride:
            return super().evenement(obj, event)
        if t == QtCore.QEvent.KeyPress:
            if self.zone is not None and self._chiffre(event):
                self._assurer_pastille(v)
                self.pastille.saisir(self.dernier_pos, "Distance", event.text().replace(",", "."))
                return True
            return super().evenement(obj, event)
        if obj is not vp:
            return False
        if t == QtCore.QEvent.MouseMove:
            pos = self._pos(event)
            self.dernier_pos = pos
            if self.glisse is not None:
                self._glisser(v, pos, event.modifiers())
                return True
            self._survoler(v, pos)
            return False
        if t == QtCore.QEvent.MouseButtonPress and event.button() == QtCore.Qt.LeftButton:
            pos = self._pos(event)
            if self._sur_poignee(v, pos):
                o, d = rayon(v, pos)
                t0 = parametre_sur_axe(self._origine(), self.normale, o, d)
                if t0 is not None:
                    self.glisse = {"t0": t0, "d": 0.0, "bouge": False}
                    return True
            i = self._zone_sous(v, pos)
            if i is not None:
                self.zone = i
                self.halo.vider()
                self._montrer_zone()
                return True
            return False
        if t == QtCore.QEvent.MouseButtonRelease and event.button() == QtCore.Qt.LeftButton \
                and self.glisse is not None:
            g, self.glisse = self.glisse, None
            self._cacher_pastille()
            if g["bouge"] and abs(g["d"]) > 1e-6:
                self.appliquer(g["d"])
            else:
                self.fantome.vider()
            return True
        return False

    def _survoler(self, v, pos):
        i = self._zone_sous(v, pos)
        if i == self.survol:
            return
        self.survol = i
        self.halo.vider()
        if i is not None and i != self.zone:
            self.halo.ajouter(v, noeud_fantome(self.zones[i], BLEU, 0.7))

    def _glisser(self, v, pos, modificateurs):
        o, d = rayon(v, pos)
        t = parametre_sur_axe(self._origine(), self.normale, o, d)
        if t is None:
            return
        pas = 1.0 if modificateurs & QtCore.Qt.ShiftModifier else 0.1
        dist = round((t - self.glisse["t0"]) / pas) * pas
        if abs(dist - self.glisse["d"]) < 1e-9 and self.glisse["bouge"]:
            return
        self.glisse.update(d=dist, bouge=True)
        self._apercu(dist)
        self._assurer_pastille(v)
        self.pastille.montrer(pos, "", f"{dist:+.2f}")

    def nettoyer(self):
        for c in (self.calque, self.fantome, self.halo):
            c.vider()
        if valide(self.pastille):
            self.pastille.hide()
        self.glisse = None


# =============================================================================
# DÉPLACER des courbes de l'esquisse (deux flèches, un anneau)
# =============================================================================

class OutilDeplacerEsquisse(_AvecPastille, Outil):
    nom = "Concept_Deplacer"
    titre = "Déplacer"
    persistant = True
    MODES = ("x", "y", "r")

    def __init__(self, sk):
        super().__init__()
        self.esquisse = sk
        self.ids = []
        self.centre = App.Vector()
        self.calque = Calque()
        self.fantome = Calque()
        self.glisse = None
        self.mode = "x"
        self.taille = 5.0

    # --- repère de l'esquisse ---
    def _global(self, p):
        return self.esquisse.Placement.multVec(p)

    def _axe(self, mode):
        return self.esquisse.Placement.Rotation.multVec(X if mode == "x" else Y)

    def _normale(self):
        return self.esquisse.Placement.Rotation.multVec(Z)

    def _local(self, p):
        return self.esquisse.Placement.inverse().multVec(p)

    # --- sélection : poignées sur les courbes choisies ---
    def _selection_changee(self):
        if self.glisse is not None:
            return
        if esquisse_en_edition() is not self.esquisse:
            QtCore.QTimer.singleShot(0, arreter)
            return
        self.ids = courbes_selectionnees(self.esquisse)
        self.calque.vider()
        self.fantome.vider()
        if not self.ids:
            self.consigne = "sélectionne les courbes à déplacer (Maj pour plusieurs)."
            self.afficher_consigne()
            return
        geos = list(self.esquisse.Geometry)
        self.centre = F.centre_geometries(geos, self.ids)
        diag = 0.0
        for i in self.ids:
            diag = max(diag, geos[i].toShape().BoundBox.DiagonalLength)
        self.taille = max(5.0, diag * 0.35)
        self._dessiner_poignees()
        self.consigne = ("glisse une flèche pour déplacer, l'anneau pour tourner. Tape une valeur "
                         "puis Entrée (Tab : flèche X, flèche Y, rotation). Maj : pas de 1 mm ou 15°.")
        self.afficher_consigne()

    def _anneau(self):
        r = self.taille * 0.75
        return [self._global(self.centre + App.Vector(r * math.cos(a), r * math.sin(a), 0))
                for a in (2 * math.pi * k / 64 for k in range(65))]

    def _dessiner_poignees(self):
        v = vue_active()
        if v is None:
            return
        g = self._global(self.centre)
        for mode in ("x", "y"):
            couleur = ORANGE if mode == self.mode else (0.75, 0.55, 0.2)
            self.calque.ajouter(v, noeud_fleche(g, self._axe(mode), self.taille, couleur))
        couleur = BLEU if self.mode == "r" else (0.3, 0.55, 0.7)
        self.calque.ajouter(v, noeud_traits([self._anneau()], couleur, 3))

    def _poignee_sous(self, v, pos):
        if not self.ids:
            return None
        g = self._global(self.centre)
        try:
            a = vers_ecran(v, g)
            for mode in ("x", "y"):
                b = vers_ecran(v, g + self._axe(mode) * self.taille * 1.3)
                if distance_segment(pos, a, b) < PRES_PX:
                    return mode
            pts = [vers_ecran(v, p) for p in self._anneau()]
        except Exception:
            return None
        if min(distance_segment(pos, p, q) for p, q in zip(pts, pts[1:])) < PRES_PX * 0.8:
            return "r"
        return None

    # --- valeurs ---
    def _transformation(self, mode, valeur):
        if mode == "r":
            return App.Vector(), valeur
        return (X if mode == "x" else Y) * valeur, 0.0

    def _apercu(self, mode, valeur):
        self.fantome.vider()
        v = vue_active()
        if v is None or abs(valeur) < 1e-9:
            return
        trans, angle = self._transformation(mode, valeur)
        geos = F.geometries_deplacees(list(self.esquisse.Geometry), self.ids, trans, angle, self.centre)
        traits = []
        for i in self.ids:
            try:
                pts = geos[i].toShape().discretize(Number=48)
            except Exception:
                continue
            traits.append([self._global(p) for p in pts])
        self.fantome.ajouter(v, noeud_traits(traits, ORANGE, 3))

    def _texte(self, mode, valeur):
        return {"x": ("ΔX", f"{valeur:+.2f}"), "y": ("ΔY", f"{valeur:+.2f}"),
                "r": ("∠", f"{valeur:+.1f}°")}[mode]

    def appliquer(self, mode, valeur):
        if not self.ids or abs(valeur) < 1e-9:
            self.fantome.vider()
            return
        from concept_commands import executer
        sk, ids, centre = self.esquisse, list(self.ids), App.Vector(self.centre)
        trans, angle = self._transformation(mode, valeur)
        executer("Déplacer", lambda: F.deplacer_esquisse(sk, ids, trans, angle, centre))
        self.fantome.vider()
        # Les mêmes courbes restent sélectionnées pour enchaîner
        QtCore.QTimer.singleShot(0, lambda: self._reselectionner(ids))

    def _reselectionner(self, ids):
        if esquisse_en_edition() is not self.esquisse:
            return
        Gui.Selection.clearSelection()
        for i in ids:
            Gui.Selection.addSelection(self.esquisse.Document.Name, self.esquisse.Name, f"Edge{i + 1}")
        self._selection_changee()

    def _valeur_saisie(self, valeur):
        self.appliquer(self.mode, valeur)

    # --- souris et clavier ---
    def touches_reservees(self, event):
        if super().touches_reservees(event):
            return True
        if not self.ids:
            return False
        return event.key() == QtCore.Qt.Key_Tab or self._chiffre(event)

    def evenement(self, obj, event):
        t = event.type()
        v = vue_active()
        if v is None:
            return False
        if esquisse_en_edition() is not self.esquisse:
            QtCore.QTimer.singleShot(0, arreter)
            return False
        _, vp = widgets_vue(v)
        if t == QtCore.QEvent.ShortcutOverride:
            return super().evenement(obj, event)
        if t == QtCore.QEvent.KeyPress:
            if self.ids and event.key() == QtCore.Qt.Key_Tab:
                self.mode = self.MODES[(self.MODES.index(self.mode) + 1) % 3]
                self.calque.vider()
                self._dessiner_poignees()
                return True
            if self.ids and self._chiffre(event):
                self._assurer_pastille(v)
                prefixe = self._texte(self.mode, 0.0)[0]
                self.pastille.saisir(self.dernier_pos, prefixe, event.text().replace(",", "."))
                return True
            return super().evenement(obj, event)
        if obj is not vp:
            return False
        if t == QtCore.QEvent.MouseMove:
            pos = self._pos(event)
            self.dernier_pos = pos
            if self.glisse is not None:
                self._glisser(v, pos, event.modifiers())
                return True
            return False
        if t == QtCore.QEvent.MouseButtonPress and event.button() == QtCore.Qt.LeftButton:
            pos = self._pos(event)
            mode = self._poignee_sous(v, pos)
            if mode is None:
                return False            # clic ailleurs : sélection normale de Sketcher
            depart = self._mesure(v, pos, mode)
            if depart is None:
                return True
            if mode != self.mode:
                self.mode = mode
                self.calque.vider()
                self._dessiner_poignees()
            self.glisse = {"mode": mode, "depart": depart, "valeur": 0.0, "bouge": False}
            return True
        if t == QtCore.QEvent.MouseButtonRelease and event.button() == QtCore.Qt.LeftButton \
                and self.glisse is not None:
            g, self.glisse = self.glisse, None
            self._cacher_pastille()
            if g["bouge"]:
                self.appliquer(g["mode"], g["valeur"])
            else:
                self.fantome.vider()
            return True
        return False

    def _mesure(self, v, pos, mode):
        """Position le long d'une flèche (mm), ou angle autour du centre (degrés)."""
        g = self._global(self.centre)
        if mode == "r":
            p = point_sur_plan(v, pos, g, self._normale())
            if p is None:
                return None
            q = self._local(p) - self.centre
            return math.degrees(math.atan2(q.y, q.x))
        o, d = rayon(v, pos)
        return parametre_sur_axe(g, self._axe(mode), o, d)

    def _glisser(self, v, pos, modificateurs):
        g = self.glisse
        m = self._mesure(v, pos, g["mode"])
        if m is None:
            return
        brut = m - g["depart"]
        if g["mode"] == "r":
            brut = (brut + 180.0) % 360.0 - 180.0
            pas = 15.0 if modificateurs & QtCore.Qt.ShiftModifier else 1.0
        else:
            pas = 1.0 if modificateurs & QtCore.Qt.ShiftModifier else 0.1
        valeur = round(brut / pas) * pas
        if abs(valeur - g["valeur"]) < 1e-9 and g["bouge"]:
            return
        g.update(valeur=valeur, bouge=True)
        self._apercu(g["mode"], valeur)
        self._assurer_pastille(v)
        self.pastille.montrer(pos, *self._texte(g["mode"], valeur))

    def nettoyer(self):
        self.calque.vider()
        self.fantome.vider()
        if valide(self.pastille):
            self.pastille.hide()
        self.glisse = None


# =============================================================================
# COMBLER un congé ou un chanfrein de l'esquisse
# =============================================================================

def _combler(sk):
    ids = courbes_selectionnees(sk)
    if not ids:
        message("Combler : clique un arc de congé ou un segment de chanfrein de l'esquisse.")
        Gui.Selection.clearSelection()
        return
    from concept_commands import executer

    def op():
        for i in sorted(ids, reverse=True):    # du plus grand indice au plus petit : rien ne se décale
            F.combler_esquisse(sk, i)
    executer("Combler", op)


class OutilComblerEsquisse(OutilSelection):
    def __init__(self, sk):
        super().__init__("Concept_Combler", "Combler", "clique un congé ou un chanfrein de "
                         "l'esquisse : il disparaît et le coin se referme.",
                         lambda: _combler(sk), minimum=1, auto=True, persistant=True)
        self.esquisse = sk

    def _selection_changee(self):
        if esquisse_en_edition() is not self.esquisse:
            QtCore.QTimer.singleShot(0, arreter)
            return
        super()._selection_changee()


# =============================================================================
# Point d'entrée : Tirer, Déplacer, Combler appelés dans une esquisse ouverte
# =============================================================================

def lancer(nom):
    sk = esquisse_en_edition()
    if sk is None:
        return False
    o = outil_actif()
    if nom == "Concept_Tirer":
        try:
            zones = F.regions_esquisse(sk.Shape)
        except GeomError as exc:
            message(f"Tirer : {exc}")
            return True
        Gui.ActiveDocument.resetEdit()
        App.ActiveDocument.recompute()
        demarrer(OutilTirerZone(sk, zones))
    elif nom == "Concept_Deplacer":
        if isinstance(o, OutilDeplacerEsquisse):
            arreter()
        else:
            demarrer(OutilDeplacerEsquisse(sk))
    elif nom == "Concept_Combler":
        if isinstance(o, OutilComblerEsquisse):
            arreter()
            return True
        outil = OutilComblerEsquisse(sk)
        if courbes_selectionnees(sk):
            _combler(sk)              # sélection déjà faite : on comble tout de suite
            Gui.Selection.clearSelection()
        demarrer(outil)
    else:
        return False
    return True
