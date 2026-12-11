# -*- coding: utf-8 -*-
# Interface de FastCad : ruban, masquage de l'interface de base, panneaux, raccourcis.

import os

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui

import fastcad_config as C

DOSSIER = os.path.dirname(os.path.abspath(__file__))
ICONES = os.path.join(DOSSIER, "icons")

# Noms d'objet internes des panneaux de FreeCAD
DOCKS = {
    "arbre": ("Combo View", "Tree view", "Property view", "Model"),
    "rapport": ("Report view",),
    "console_python": ("Python console",),
    "taches": ("Tasks",),
}

# Commandes « groupes » : bouton avec menu déroulant
GROUPES = {
    "Concept_Selectionner": ["Concept_SelSemblables", "Concept_SelConges", "Concept_SelTrous"],
}

ICONES_DE_SECOURS = {"Std_RecentFiles": "Recents", "Concept_Selectionner": "Selectionner"}


# ---------------------------------------------------------------------------
# Démarrage
# ---------------------------------------------------------------------------

def preparer_demarrage():
    """Paramètres propres au profil FastCad (FreeCAD classique n'est pas touché)."""
    gen = App.ParamGet("User parameter:BaseApp/Preferences/General")
    gen.SetString("AutoloadModule", "FastCadWorkbench")
    if not gen.GetString("Language"):
        gen.SetString("Language", "French")
    App.ParamGet("User parameter:BaseApp/Preferences/Mod/Start").SetBool("ShowOnStartup", False)
    vue = App.ParamGet("User parameter:BaseApp/Preferences/View")
    nav = getattr(C, "NAVIGATION", {})
    if nav:
        vue.SetString("NavigationStyle", nav.get("style", "Gui::TinkerCADNavigationStyle"))
        vue.SetBool("InvertZoom", bool(nav.get("inverser_zoom", False)))
        vue.SetBool("ZoomAtCursor", bool(nav.get("zoom_au_curseur", True)))
    vue.SetBool("ShowNaviCube", C.VUE_3D["cube_navigation"])
    App.ParamGet("User parameter:BaseApp/Preferences/NaviCube").SetInt("CornerNaviCube", 1)  # haut droite
    vue.SetBool("CornerCoordSystem", C.VUE_3D["triedre"])
    vue.SetBool("Gradient", C.VUE_3D["fond_degrade"])
    vue.SetBool("Simple", not C.VUE_3D["fond_degrade"])
    import fastcad_theme
    import fastcad_macos
    fastcad_theme.regler_vue(C.THEME)
    fastcad_macos.preparer_fenetre(Gui.getMainWindow(), C.MAC.get("verre", False))
    global _observateur
    if _observateur is None:
        _observateur = _ObservateurDocuments()
        App.addDocumentObserver(_observateur)


class _ObservateurDocuments:
    def slotCreatedDocument(self, doc):
        appliquer_plus_tard()

    def slotActivateDocument(self, doc):
        appliquer_plus_tard()


_observateur = None


def appliquer_plus_tard(delai_ms=300):
    QtCore.QTimer.singleShot(delai_ms, appliquer)


# ---------------------------------------------------------------------------
# Raccourcis
# ---------------------------------------------------------------------------

def _portable(sequence):
    """Raccourci au format portable (« Ctrl+Z »), quel que soit le système (⌘Z sur Mac)."""
    return QtGui.QKeySequence(sequence).toString(QtGui.QKeySequence.PortableText)


def appliquer_raccourcis():
    """Attribue les raccourcis de FastCad et désactive ceux des autres commandes qui entrent
    en conflit (y compris les séquences qui commencent par la même touche).
    Les valeurs sont écrites dans les préférences du profil (groupe « Shortcut ») :
    c'est la seule méthode durable, FreeCAD les relit à chaque création d'action.
    Une valeur vide y désactive réellement le raccourci par défaut."""
    prefs = App.ParamGet("User parameter:BaseApp/Preferences/Shortcut")
    nos_commandes = set(C.RACCOURCIS)
    touches = set(_portable(t) for t in C.RACCOURCIS.values())
    for nom in Gui.Command.listAll():
        if nom in nos_commandes:
            continue
        cmd = Gui.Command.get(nom)
        try:
            sc = _portable(cmd.getShortcut())
        except Exception:
            continue
        if sc and (sc in touches or sc.split(",")[0].strip() in touches):
            prefs.SetString(nom, "")
            cmd.setShortcut("")
    for nom, sc in C.RACCOURCIS.items():
        prefs.SetString(nom, sc)
        cmd = Gui.Command.get(nom)
        if cmd is not None:
            cmd.setShortcut(sc)


# ---------------------------------------------------------------------------
# Ruban
# ---------------------------------------------------------------------------

def _texte(action_ou_info):
    t = action_ou_info.text() if hasattr(action_ou_info, "text") else action_ou_info
    return t.replace("&", "").replace("...", "").replace("…", "").strip()


def _actions(nom):
    cmd = Gui.Command.get(nom)
    if cmd is None:
        return []
    try:
        return cmd.getAction() or []
    except Exception:
        return []


def _forme():
    import fastcad_theme
    return fastcad_theme.theme(C.THEME)["ruban"]


def _monochrome(icone):
    import fastcad_theme
    couleur = _forme()["monochrome"]
    return fastcad_theme.icone_monochrome(icone, couleur) if couleur else icone


def _icone_ligne(nom):
    """Icône bicolore du jeu au trait FastCad pour une commande, ou None."""
    import fastcad_icones
    couleurs = _forme().get("icones")
    return fastcad_icones.icone(nom, couleurs) if couleurs else None


def _teinter_actions(actions, nom=None):
    """Icônes du thème posées sur les actions elles-mêmes (ruban, menus, clic droit) :
    jeu au trait FastCad si l'icône existe, sinon conversion monochrome."""
    if not _forme()["monochrome"]:
        return
    for a in actions:
        if a.property("fastcad_mono"):
            continue
        a.setProperty("fastcad_mono", True)
        ligne = _icone_ligne(nom or a.objectName())
        a.setIcon(ligne if ligne is not None else _monochrome(a.icon()))


class BoutonRuban(QtGui.QToolButton):
    """Bouton du ruban qui réagit au survol (façon Altair Inspire) : le fond apparaît en
    fondu, une barre d'accent grandit sous le bouton (ou à gauche pour les petits boutons)
    et l'icône passe dans son état lumineux."""

    def __init__(self, grand):
        super().__init__()
        self.setObjectName("FastCadBouton")
        self._grand = grand
        self._t = 0.0
        self._anim = QtCore.QVariantAnimation(self)
        self._anim.setDuration(_forme().get("animation_ms", 160))
        self._anim.setEasingCurve(QtCore.QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._avancer)
        self._actif = False
        self.nom_commande = None    # pour l'icône de l'outil allumé

    def definir_actif(self, actif):
        self._actif = bool(actif)
        self.update()

    def _icone_active(self):
        """Icône de l'outil allumé, si le thème lui donne sa propre couleur (sinon None)."""
        couleurs = _forme().get("icone_active")
        if not couleurs or not self.nom_commande:
            return None
        import fastcad_icones
        return fastcad_icones.icone(self.nom_commande, {
            "corps": couleurs["corps"], "accent": couleurs["accent"],
            "corps_survol": couleurs["corps"], "accent_survol": couleurs["accent"]})

    def _avancer(self, valeur):
        self._t = float(valeur)
        self.update()

    def _animer(self, fin):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(float(fin))
        self._anim.start()

    def enterEvent(self, event):
        if self.isEnabled():
            self._animer(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animer(0.0)
        super().leaveEvent(event)

    _couleurs = None

    @classmethod
    def _palette(cls):
        if cls._couleurs is None:
            import fastcad_theme
            rr, gg, bb, aa = _forme().get("survol_fond", (255, 255, 255, 26))
            cls._couleurs = ((rr, gg, bb, aa), fastcad_theme.theme(C.THEME)["ui"]["accent"])
        return cls._couleurs

    def paintEvent(self, event):
        if self._actif:
            # Outil en cours : fond orangé et barre d'accent pleine
            (rr, gg, bb, aa), accent_hex = self._palette()
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            p.setPen(QtCore.Qt.NoPen)
            r = QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1)
            fond = QtGui.QColor(accent_hex)
            fond.setAlphaF(0.22)
            p.setBrush(fond)
            p.drawRoundedRect(r, 7, 7)
            p.setBrush(QtGui.QColor(accent_hex))
            if self._grand:
                w = r.width() * 0.6
                p.drawRoundedRect(QtCore.QRectF(r.center().x() - w / 2, r.bottom() - 3, w, 3), 1.5, 1.5)
            else:
                h = r.height() * 0.7
                p.drawRoundedRect(QtCore.QRectF(r.left() + 0.5, r.center().y() - h / 2, 3, h), 1.5, 1.5)
            p.end()
        elif self._t > 0.01:
            (rr, gg, bb, aa), accent_hex = self._palette()
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            p.setPen(QtCore.Qt.NoPen)
            r = QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1)
            p.setBrush(QtGui.QColor(rr, gg, bb, int(aa * self._t)))
            p.drawRoundedRect(r, 7, 7)
            accent = QtGui.QColor(accent_hex)
            accent.setAlphaF(min(1.0, self._t))
            p.setBrush(accent)
            if self._grand:
                w = r.width() * 0.42 * self._t
                p.drawRoundedRect(QtCore.QRectF(r.center().x() - w / 2, r.bottom() - 2.5, w, 2.5), 1.2, 1.2)
            else:
                h = r.height() * 0.6 * self._t
                p.drawRoundedRect(QtCore.QRectF(r.left() + 0.5, r.center().y() - h / 2, 2.5, h), 1.2, 1.2)
            p.end()
        icone = self._icone_active() if self._actif else None
        if icone is not None:
            # Même dessin que QToolButton, avec l'icône de l'outil allumé
            opt = QtGui.QStyleOptionToolButton()
            self.initStyleOption(opt)
            opt.icon = icone
            peintre = QtGui.QStylePainter(self)
            peintre.drawComplexControl(QtGui.QStyle.CC_ToolButton, opt)
            peintre.end()
            return
        super().paintEvent(event)


def _info_bulle(nom, action=None):
    """Info-bulle riche : nom en gras, raccourci en couleur d'accent, description."""
    import html
    import fastcad_theme
    cmd = Gui.Command.get(nom)
    info = cmd.getInfo() if cmd is not None else {}
    titre = _texte(info.get("menuText", nom))
    aide = (info.get("toolTip") or "").strip()
    if action is not None and not aide:
        aide = action.toolTip()
    raccourci = ""
    if action is not None and not action.shortcut().isEmpty():
        raccourci = action.shortcut().toString(QtGui.QKeySequence.NativeText)
    u = fastcad_theme.theme(C.THEME)["ui"]
    texte = f"<b>{html.escape(titre)}</b>"
    if raccourci:
        texte += f"&nbsp;&nbsp;<span style='color:{u['accent']}'>{html.escape(raccourci)}</span>"
    if aide and _texte(aide) != titre:
        aide_html = html.escape(aide).replace("\n", "<br>")
        texte += f"<br><span style='color:{u['texte2']}'>{aide_html}</span>"
    return f"<div style='max-width:280px'>{texte}</div>"


BOUTONS = {}  # nom de commande -> boutons du ruban (pour allumer l'outil actif)


def allumer_outil(nom, actif):
    """Allume (ou éteint) le bouton d'un outil en cours, façon SpaceClaim."""
    for b in BOUTONS.get(nom, []):
        b.definir_actif(actif)


def _attacher_a_la_fenetre(actions):
    """Raccourcis actifs quel que soit l'onglet affiché : l'action est aussi portée par
    la fenêtre principale (toujours visible)."""
    mw = Gui.getMainWindow()
    for a in actions:
        if not a.property("fastcad_fenetre"):
            a.setProperty("fastcad_fenetre", True)
            mw.addAction(a)


def _bouton(nom, grand):
    """Bouton du ruban pour une commande. Renvoie None si la commande n'existe pas."""
    btn = _bouton_brut(nom, grand)
    if btn is not None:
        BOUTONS.setdefault(nom, []).append(btn)
        if nom in GROUPES:
            for n in GROUPES[nom]:
                _attacher_a_la_fenetre(_actions(n)[:1])
        else:
            _attacher_a_la_fenetre(_actions(nom)[:1])
    return btn


def _bouton_brut(nom, grand):
    btn = BoutonRuban(grand)
    btn.nom_commande = nom
    btn.setAutoRaise(True)
    taille = _forme()["icone_grand"] if grand else _forme()["icone_petit"]
    btn.setIconSize(QtCore.QSize(taille, taille))
    btn.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon if grand
                           else QtCore.Qt.ToolButtonTextBesideIcon)
    if nom in GROUPES:
        sous = []
        for n in GROUPES[nom]:
            acts_n = _actions(n)[:1]
            _teinter_actions(acts_n, n)
            sous.extend(acts_n)
        if not sous:
            return None
        menu = QtGui.QMenu(btn)
        _preparer_menu_arrondi(menu)
        for a in sous:
            menu.addAction(a)
        btn.setMenu(menu)
        btn.setPopupMode(QtGui.QToolButton.InstantPopup)
        info = Gui.Command.get(nom).getInfo()
        btn.setText(_texte(info["menuText"]))
        btn.setIcon(_icone_ligne(nom) or _monochrome(
            QtGui.QIcon(os.path.join(ICONES, ICONES_DE_SECOURS[nom] + ".svg"))))
        btn.setToolTip(_info_bulle(nom))
        return btn
    acts = _actions(nom)
    if not acts:
        App.Console.PrintWarning(f"FastCad : commande introuvable « {nom} »\n")
        return None
    if len(acts) == 1:
        _teinter_actions(acts, nom)
        acts[0].setToolTip(_info_bulle(nom, acts[0]))
        btn.setDefaultAction(acts[0])
        btn.setText(_texte(acts[0]))
        return btn
    # Commande à plusieurs actions (ex. fichiers récents) : menu déroulant
    menu = QtGui.QMenu(btn)
    _preparer_menu_arrondi(menu)
    for a in acts:
        menu.addAction(a)
    btn.setMenu(menu)
    btn.setPopupMode(QtGui.QToolButton.InstantPopup)
    info = Gui.Command.get(nom).getInfo()
    btn.setText(_texte(info["menuText"]))
    btn.setToolTip(_info_bulle(nom))
    btn.setIcon(_icone_ligne(nom) or _monochrome(
        QtGui.QIcon(os.path.join(ICONES, ICONES_DE_SECOURS.get(nom, "Recents") + ".svg"))))
    return btn


def _groupe(titre, commandes):
    cadre = QtGui.QWidget()
    vbox = QtGui.QVBoxLayout(cadre)
    vbox.setContentsMargins(4, 2, 4, 0)
    vbox.setSpacing(0)
    zone = QtGui.QHBoxLayout()
    zone.setSpacing(2)
    colonne, n_petits = None, 0
    for nom, taille in commandes:
        btn = _bouton(nom, taille == "G")
        if btn is None:
            continue
        if taille == "G":
            btn.setMinimumWidth(64)
            btn.setSizePolicy(QtGui.QSizePolicy.Preferred, QtGui.QSizePolicy.Expanding)
            zone.addWidget(btn)
            colonne = None
        else:
            if taille == "i":
                btn.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)
            # Petits boutons empilés par trois
            if colonne is None or n_petits == 3:
                colonne = QtGui.QVBoxLayout()
                colonne.setSpacing(0)
                zone.addLayout(colonne)
                n_petits = 0
            btn.setSizePolicy(QtGui.QSizePolicy.Fixed if taille == "i" else QtGui.QSizePolicy.Expanding,
                              QtGui.QSizePolicy.Fixed)
            colonne.addWidget(btn)
            n_petits += 1
    if colonne is not None and n_petits < 3:
        colonne.addStretch(1)
    vbox.addLayout(zone, 1)
    etiquette = QtGui.QLabel(titre)
    etiquette.setObjectName("FastCadGroupe")
    etiquette.setAlignment(QtCore.Qt.AlignCenter)
    if not _forme().get("noms_groupes", True):
        # Nom masqué, place gardée : les boutons ne bougent pas
        etiquette.setFixedHeight(etiquette.sizeHint().height())
        etiquette.setToolTip(titre)
        etiquette.setText("")
    vbox.addWidget(etiquette)
    return cadre


def _onglet(groupes):
    page = QtGui.QWidget()
    page.setObjectName("FastCadPage")
    hbox = QtGui.QHBoxLayout(page)
    hbox.setContentsMargins(4, 2, 4, 2)
    hbox.setSpacing(0 if _forme()["separateurs"] else 14)
    for i, (titre, commandes) in enumerate(groupes):
        if i and _forme()["separateurs"]:
            sep = QtGui.QFrame()
            sep.setFrameShape(QtGui.QFrame.VLine)
            sep.setObjectName("FastCadSep")
            hbox.addWidget(sep)
        hbox.addWidget(_groupe(titre, commandes))
    hbox.addStretch(1)
    return page


_ruban = None


def construire_ruban():
    global _ruban
    mw = Gui.getMainWindow()
    if _ruban is not None:
        return _ruban
    barre = QtGui.QToolBar("Ruban", mw)
    barre.setObjectName("FastCadRuban")
    barre.setMovable(False)
    barre.setFloatable(False)
    onglets = QtGui.QTabWidget()
    onglets.setObjectName("FastCadOnglets")
    if _forme()["onglets_centres"]:
        # Pastille centrée façon contrôle segmenté macOS
        onglets.setDocumentMode(False)
        onglets.tabBar().setExpanding(False)
        onglets.tabBar().setDrawBase(False)
    else:
        onglets.setDocumentMode(True)
    for titre, groupes in C.RUBAN:
        page = _onglet(groupes)
        # Un onglet trop large pour l'écran est coupé à droite au lieu d'élargir la fenêtre
        page.setSizePolicy(QtGui.QSizePolicy.Ignored, QtGui.QSizePolicy.Preferred)
        page.setMinimumWidth(0)
        onglets.addTab(page, titre)
    onglets.setFixedHeight(_forme()["hauteur"])
    barre.addWidget(onglets)
    mw.addToolBar(QtCore.Qt.TopToolBarArea, barre)
    _ruban = {"barre": barre, "onglets": onglets, "en_esquisse": False}
    return _ruban


def _mettre_a_jour_onglet_esquisse(en_esquisse):
    """À l'ouverture d'une esquisse, l'onglet Esquisse passe devant, titre en couleur
    d'accent ; à la fermeture, il garde la main (Extruder et Révolution y sont)."""
    r = _ruban
    if r is None or r["en_esquisse"] == en_esquisse:
        return
    onglets = r["onglets"]
    for i in range(onglets.count()):
        if onglets.tabText(i) == C.ONGLET_ESQUISSE:
            if en_esquisse:
                onglets.setCurrentIndex(i)
                import fastcad_theme
                accent = fastcad_theme.theme(C.THEME)["ui"]["accent"]
                onglets.tabBar().setTabTextColor(i, QtGui.QColor(accent))
            else:
                onglets.tabBar().setTabTextColor(i, QtGui.QColor())
    r["en_esquisse"] = en_esquisse


# ---------------------------------------------------------------------------
# Masquage de l'interface de base
# ---------------------------------------------------------------------------

class _Masqueur(QtCore.QObject):
    """Remasque un widget dès que FreeCAD le réaffiche."""

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.Show and not obj.property("fastcad_autorise"):
            QtCore.QTimer.singleShot(0, obj.hide)
        return False


_masqueur = None


def _masquer_definitivement(widget):
    global _masqueur
    if _masqueur is None:
        _masqueur = _Masqueur()
    widget.hide()
    if not widget.property("fastcad_masque"):
        widget.setProperty("fastcad_masque", True)
        widget.installEventFilter(_masqueur)


def _effets_mac():
    """Effets natifs macOS ; si le verre dépoli est actif, fonds translucides."""
    import fastcad_macos
    import fastcad_theme
    mw = Gui.getMainWindow()
    etat = fastcad_macos.appliquer(mw, sombre=fastcad_theme.theme(C.THEME)["sombre"],
                                   titre_integre=C.MAC.get("titre_integre", False),
                                   verre=C.MAC.get("verre", False),
                                   materiau=C.MAC.get("materiau", "barre_laterale"))
    if etat["verre"]:
        fastcad_theme.appliquer_theme(C.THEME, verre=True)
    if etat["titre"] and _ruban is not None:
        installer_deplacement(_ruban["barre"])


def _pos_globale(event):
    """Position globale de la souris (Qt 6, avec repli Qt 5)."""
    if hasattr(event, "globalPosition"):
        return event.globalPosition().toPoint()
    return event.globalPos()


class _Deplaceur(QtCore.QObject):
    """Barre de titre intégrée : glisser une zone vide du ruban déplace la fenêtre,
    un double-clic l'agrandit (comportement macOS)."""

    def __init__(self):
        super().__init__()
        self._origine = None

    def eventFilter(self, obj, event):
        mw = Gui.getMainWindow()
        t = event.type()
        if t == QtCore.QEvent.MouseButtonDblClick and event.button() == QtCore.Qt.LeftButton:
            mw.showNormal() if mw.isMaximized() else mw.showMaximized()
            return True
        if t == QtCore.QEvent.MouseButtonPress and event.button() == QtCore.Qt.LeftButton:
            poignee = mw.windowHandle()
            if poignee is not None and poignee.startSystemMove():
                return True
            self._origine = _pos_globale(event) - mw.frameGeometry().topLeft()
            return True
        if t == QtCore.QEvent.MouseMove and self._origine is not None:
            mw.move(_pos_globale(event) - self._origine)
            return True
        if t == QtCore.QEvent.MouseButtonRelease:
            self._origine = None
        return False


_deplaceur = None


def installer_deplacement(barre):
    global _deplaceur
    if _deplaceur is None:
        _deplaceur = _Deplaceur()
        # Zones vides : la barre, le widget d'onglets, chaque page et la barre d'onglets
        cibles = [barre] + barre.findChildren(QtGui.QTabWidget) \
            + [w for w in barre.findChildren(QtGui.QWidget) if w.objectName() == "FastCadPage"]
        for w in cibles:
            w.installEventFilter(_deplaceur)


def _cle_dock(dock):
    for cle, noms in DOCKS.items():
        if dock.objectName() in noms:
            return cle
    return None


def _en_edition():
    gd = Gui.ActiveDocument
    if gd is None:
        return None
    try:
        return gd.getInEdit()
    except Exception:
        return None


def _taches_utiles():
    try:
        if Gui.Control.activeDialog():
            return True
    except Exception:
        pass
    return _en_edition() is not None


def _regler_docks(mw):
    for dock in mw.findChildren(QtGui.QDockWidget):
        cle = _cle_dock(dock)
        regle = C.PANNEAUX.get(cle, False) if cle else False
        if regle == "auto":
            visible = _taches_utiles()
        else:
            visible = bool(regle)
        dock.setProperty("fastcad_autorise", visible)
        if visible:
            dock.show()
        else:
            _masquer_definitivement(dock)


_raccourcis_faits = False
_garde_installee = False


_geometrie_avant = None


def _garder_atelier(nom):
    """FreeCAD bascule vers d'autres ateliers (Sketcher en édition d'esquisse) :
    FastCad reprend immédiatement la main. Pendant ce bref passage, les barres d'outils de
    l'autre atelier redimensionnent la fenêtre : sa taille d'avant est remise ensuite."""
    global _geometrie_avant
    mw = Gui.getMainWindow()
    if nom and nom != "FastCadWorkbench":
        if _geometrie_avant is None:
            _geometrie_avant = mw.geometry()
        QtCore.QTimer.singleShot(0, lambda: Gui.activateWorkbench("FastCadWorkbench"))
    elif nom == "FastCadWorkbench" and _geometrie_avant is not None:
        g, _geometrie_avant = _geometrie_avant, None
        QtCore.QTimer.singleShot(0, lambda: _remettre_geometrie(g))


def _remettre_geometrie(g):
    mw = Gui.getMainWindow()
    if mw.isMaximized() or mw.isFullScreen():
        return
    if mw.geometry() != g:
        mw.setGeometry(g)


_cache = {"overlays": [], "docks": []}


def _rafraichir_cache(mw):
    """Liste des panneaux et panneaux superposés, recalculée dans appliquer() (au démarrage et
    à l'ouverture d'un document) et par la surveillance quand un panneau du cache a disparu."""
    # Garder la fenêtre principale : si son objet Python est libéré, les panneaux trouvés à
    # partir d'elle deviennent « already deleted » au tour de surveillance suivant
    _cache["fenetre"] = mw
    _cache["docks"] = mw.findChildren(QtGui.QDockWidget)
    _cache["overlays"] = [w for w in mw.findChildren(QtGui.QWidget)
                          if w.metaObject().className() == "Gui::OverlayTabWidget"]


def appliquer():
    """Remet l'interface dans l'état décrit par fastcad_config."""
    global _raccourcis_faits, _garde_installee
    mw = Gui.getMainWindow()
    import fastcad_theme
    fastcad_theme.arrondir_arbres(C.THEME)   # arbres créés après le démarrage
    if not _garde_installee:
        try:
            mw.workbenchActivated.connect(_garder_atelier)
        except Exception:
            pass
        _garde_installee = True
    # À chaque passage (et pas seulement au premier) : quand FreeCAD active un autre
    # atelier (Sketcher en édition d'esquisse), il crée de nouvelles actions avec leurs
    # raccourcis par défaut, qu'il faut neutraliser à leur tour.
    # Avant le ruban, pour que les info-bulles affichent les raccourcis.
    appliquer_raccourcis()
    construire_ruban()
    installer_filtre_menus()
    if not _raccourcis_faits:
        _raccourcis_faits = True
        import fastcad_theme
        fastcad_theme.appliquer_theme(C.THEME)
        QtCore.QTimer.singleShot(600, _effets_mac)
        # Vue rapport basse et arbre étroit au premier affichage
        for dock in mw.findChildren(QtGui.QDockWidget):
            if _cle_dock(dock) == "rapport":
                mw.resizeDocks([dock], [110], QtCore.Qt.Vertical)
            elif _cle_dock(dock) == "arbre":
                mw.resizeDocks([dock], [260], QtCore.Qt.Horizontal)
    titre = mw.windowTitle()
    if C.NOM not in titre:
        mw.setWindowTitle(titre.replace("FreeCAD", C.NOM) if "FreeCAD" in titre else C.NOM)
    QtGui.QApplication.setWindowIcon(QtGui.QIcon(os.path.join(DOSSIER, "FastCad.svg")))
    _rafraichir_cache(mw)
    _regler_docks(mw)
    # Panneaux superposés à la vue 3D (mode « overlay » de FreeCAD 1.x)
    for w in _cache["overlays"]:
        _masquer_definitivement(w)
    surveiller_clic_droit(mw)
    arrondir_menus_connus(mw)
    # Barres d'outils : seul le ruban est autorisé
    for tb in mw.findChildren(QtGui.QToolBar):
        if tb.objectName() == "FastCadRuban":
            tb.show()
        else:
            _masquer_definitivement(tb)
    # Menus de base impossibles à retirer de la structure (Aide) : masqués à l'écran
    autorises = set(C.MENUS)
    for action in mw.menuBar().actions():
        menu = action.menu()
        nom = menu.objectName() if menu is not None else ""
        if nom not in autorises and _texte(action) not in autorises:
            action.setVisible(False)
    mw.statusBar().setVisible(C.PANNEAUX.get("barre_etat", False))
    # Onglets de documents
    zone = mw.findChild(QtGui.QMdiArea)
    if zone is not None:
        zone.setViewMode(QtGui.QMdiArea.TabbedView if C.VUE_3D["onglets_documents"]
                         else QtGui.QMdiArea.SubWindowView)
    _demarrer_surveillance()


# ---------------------------------------------------------------------------
# Surveillance : onglet Esquisse et panneau des tâches
# ---------------------------------------------------------------------------

_minuterie = None


def _forcer_icones(noms):
    """Remet les icônes au trait si FreeCAD les a remplacées (Sketcher le fait en édition)."""
    for nom in noms:
        icone = _icone_ligne(nom)
        if icone is None:
            continue
        for a in _actions(nom):
            if a.icon().cacheKey() != icone.cacheKey():
                a.setIcon(icone)


# Commandes Sketcher de l'onglet Esquisse : Sketcher change leurs icônes en édition
_COMMANDES_ESQUISSE = [n for titre, groupes in C.RUBAN if titre == C.ONGLET_ESQUISSE
                       for _, cmds in groupes for n, _ in cmds if n.startswith("Sketcher_")]


def _surveiller():
    en_edition = _en_edition()
    en_esquisse = (en_edition is not None
                   and getattr(en_edition.Object, "TypeId", "") == "Sketcher::SketchObject")
    _mettre_a_jour_onglet_esquisse(en_esquisse)
    # Un outil d'esquisse (Déplacer, Combler) s'arrête quand l'esquisse se ferme
    import fastcad_outils
    o = fastcad_outils.outil_actif()
    if o is not None and getattr(o, "esquisse", None) is not None and not en_esquisse:
        fastcad_outils.arreter()
    if en_esquisse and _forme()["monochrome"]:
        _forcer_icones(_COMMANDES_ESQUISSE)
    mw = Gui.getMainWindow()
    utile = _taches_utiles()
    # FreeCAD peut détruire puis recréer des panneaux (au démarrage notamment) : un panneau du
    # cache disparu oblige à refaire la liste, sinon Qt lève « already deleted »
    if not _cache["docks"] or not all(fastcad_outils.valide(w) for w in _cache["docks"] + _cache["overlays"]):
        _rafraichir_cache(mw)
    modele = None
    for dock in _cache["docks"]:
        if _cle_dock(dock) == "arbre" and dock.isVisible():
            modele = dock
    for dock in _cache["docks"]:
        if _cle_dock(dock) == "taches" and C.PANNEAUX.get("taches") == "auto":
            dock.setProperty("fastcad_autorise", utile)
            if utile and not dock.isVisible():
                _placer_taches(mw, dock, modele)
                dock.show()
                dock.raise_()
            elif not utile and dock.isVisible():
                dock.hide()
                if modele is not None:
                    modele.raise_()
    # Les panneaux superposés contiennent parfois le panneau des tâches
    for w in _cache["overlays"]:
        contient_taches = any(d.objectName() == "Tasks" for d in w.findChildren(QtGui.QDockWidget))
        w.setProperty("fastcad_autorise", utile and contient_taches)
    titre = mw.windowTitle()
    if "FreeCAD" in titre:
        mw.setWindowTitle(titre.replace("FreeCAD", C.NOM))


def _placer_taches(mw, dock, modele):
    """Panneau des tâches à gauche, en onglet à côté de l'arbre (comme le panneau
    Options de SpaceClaim), et sorti du mode superposé s'il y était."""
    if dock.parent() is not mw or mw.dockWidgetArea(dock) != QtCore.Qt.LeftDockWidgetArea:
        dock.setFloating(False)
        mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, dock)
        if modele is not None and modele is not dock:
            mw.tabifyDockWidget(modele, dock)


def _demarrer_surveillance():
    global _minuterie
    if _minuterie is None:
        _minuterie = QtCore.QTimer()
        _minuterie.timeout.connect(_surveiller)
        _minuterie.start(400)


# ---------------------------------------------------------------------------
# Clic droit
# ---------------------------------------------------------------------------

class _FiltreMenus(QtCore.QObject):
    """Ne laisse dans les menus contextuels (vue 3D, arbre) que les commandes de FastCad.
    Pour ne rien coûter en temps normal, ce filtre n'est branché sur l'application que
    pendant un clic droit (voir _GuetteurClicDroit), puis il se débranche."""

    PARENTS = ("Quarter", "View3D", "GLWidget", "TreeWidget", "TreeView")

    def eventFilter(self, obj, event):
        t = event.type()
        if t == QtCore.QEvent.Polish and isinstance(obj, QtGui.QMenu):
            _preparer_menu_arrondi(obj)
        elif t == QtCore.QEvent.Show and isinstance(obj, QtGui.QMenu) \
                and not obj.property("fastcad_filtre"):
            parent = obj.parentWidget()
            classe = parent.metaObject().className() if parent is not None else ""
            noms = set(a.objectName() for a in obj.actions())
            tous = set(n for liste in C.CLIC_DROIT.values() for n in liste) - {"Separator"}
            vue_ou_arbre = parent is None or any(k in classe for k in self.PARENTS)
            if vue_ou_arbre and noms & tous:
                obj.setProperty("fastcad_filtre", True)
                _nettoyer_menu(obj, set(contenu_clic_droit()))
                desarmer_filtre_menus()
        return False


class _GuetteurClicDroit(QtCore.QObject):
    """Posé uniquement sur la vue 3D et l'arbre : au clic droit, arme le filtre de menus."""

    def eventFilter(self, obj, event):
        t = event.type()
        if (t in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.MouseButtonRelease)
                and event.button() == QtCore.Qt.RightButton) or t == QtCore.QEvent.ContextMenu:
            armer_filtre_menus()
        return False


_filtre_menus = None
_filtre_arme = False
_guetteur = None


def armer_filtre_menus():
    global _filtre_menus, _filtre_arme
    if _filtre_menus is None:
        _filtre_menus = _FiltreMenus()
    if not _filtre_arme:
        QtGui.QApplication.instance().installEventFilter(_filtre_menus)
        _filtre_arme = True
        # Sécurité : débranché au plus tard après 3 s
        QtCore.QTimer.singleShot(3000, desarmer_filtre_menus)


def desarmer_filtre_menus():
    global _filtre_arme
    if _filtre_arme and _filtre_menus is not None:
        QtGui.QApplication.instance().removeEventFilter(_filtre_menus)
        _filtre_arme = False


def installer_filtre_menus():
    """Compatibilité : le filtre n'est plus permanent, il est armé au clic droit."""
    surveiller_clic_droit(Gui.getMainWindow())


def surveiller_clic_droit(mw):
    """Pose le guetteur de clic droit sur les vues 3D et l'arbre (une fois par widget)."""
    global _guetteur
    if _guetteur is None:
        _guetteur = _GuetteurClicDroit()
    cibles = []
    for w in mw.findChildren(QtGui.QWidget):
        classe = w.metaObject().className()
        if classe in ("QOpenGLWidget", "SIM::Coin3D::Quarter::QuarterWidget") or "View3DInventorViewer" in classe:
            cibles.append(w)
        elif classe == "Gui::TreeWidget":
            cibles.append(w.viewport())
    for w in cibles:
        if not w.property("fastcad_guette"):
            w.setProperty("fastcad_guette", True)
            w.installEventFilter(_guetteur)


def _preparer_menu_arrondi(menu):
    if _forme().get("menus_arrondis") and not menu.property("fastcad_arrondi"):
        menu.setProperty("fastcad_arrondi", True)
        menu.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        menu.setWindowFlags(menu.windowFlags() | QtCore.Qt.FramelessWindowHint)


def arrondir_menus_connus(mw):
    """Menus créés par FastCad (barre de menus, ruban) : arrondis dès leur création."""
    for m in mw.menuBar().findChildren(QtGui.QMenu):
        if not m.isVisible():
            _preparer_menu_arrondi(m)


def _nettoyer_menu(menu, autorises):
    for a in list(menu.actions()):
        if not a.isSeparator() and a.objectName() not in autorises:
            menu.removeAction(a)
    # Séparateurs en double, au début ou à la fin
    precedent_sep = True
    for a in list(menu.actions()):
        if a.isSeparator():
            if precedent_sep:
                menu.removeAction(a)
            precedent_sep = True
        else:
            precedent_sep = False
    actions = menu.actions()
    if actions and actions[-1].isSeparator():
        menu.removeAction(actions[-1])
    menu.adjustSize()


def contenu_clic_droit():
    sel = Gui.Selection.getSelectionEx()
    if not sel:
        return C.CLIC_DROIT["rien"]
    noms = [n for s in sel for n in s.SubElementNames]
    if any(n.startswith("Face") for n in noms):
        return C.CLIC_DROIT["faces"]
    if any(n.startswith("Edge") for n in noms):
        return C.CLIC_DROIT["aretes"]
    return C.CLIC_DROIT["objets"]
