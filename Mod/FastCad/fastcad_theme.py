# -*- coding: utf-8 -*-
# Thèmes visuels de FastCad : interface (feuille de style Qt), palette, icônes, vue 3D.
# Le thème actif se choisit dans fastcad_config.py (THEME = "...").

import FreeCAD as App
from PySide import QtCore, QtGui

# ---------------------------------------------------------------------------
# Thèmes
#   ui      : couleurs de l'interface
#   verre   : variantes translucides utilisées quand le verre dépoli macOS est actif
#   vue     : couleurs de la vue 3D
#   ruban   : forme du ruban
# ---------------------------------------------------------------------------
THEMES = {
    "sombre_mac": {
        "nom": "Sombre macOS",
        "ui": {
            "fenetre": "#1c1c1e", "ruban": "#262628", "panneau": "#1f1f21",
            "controle": "rgba(255,255,255,0.07)", "carte": "#2c2c2e",
            "texte": "#f5f5f7", "texte2": "#a1a1a6", "texte3": "#636366",
            "accent": "#ff9f0a", "accent_doux": "rgba(255,159,10,0.28)", "sur_accent": "#1c1c1e",
            "accent_menu": "rgba(255,159,10,0.16)", "accent_texte": "#ffb340",
            "trait": "rgba(255,255,255,0.08)", "survol": "rgba(255,255,255,0.09)",
            "pastilles": "rgba(255,255,255,0.06)", "pastille_active": "rgba(255,255,255,0.16)",
            "fond_vue": "#141416",
            "onglet_actif_fond": "rgba(255,255,255,0.16)", "onglet_actif_texte": "#ffb340",
            "separateur": "rgba(255,255,255,0.08)",
        },
        "verre": {"fenetre": "transparent", "ruban": "rgba(38,38,40,0.55)",
                  "panneau": "rgba(30,30,32,0.45)"},
        "vue": {"haut": "#2b3038", "bas": "#0f1114", "piece": "#9aa4b2", "aretes": "#0b0d10",
                "selection": "#c46200", "presel": "#64d2ff"},
        "ruban": {"separateurs": False, "icone_grand": 36, "icone_petit": 22, "hauteur": 124,
                  "onglets_centres": True, "monochrome": "#b8b8be", "menus_arrondis": True,
                  "icones": {"corps": "#b8b8be", "accent": "#ff9f0a",
                             "corps_survol": "#ffffff", "accent_survol": "#ffc266"},
                  "survol_fond": (255, 255, 255, 26), "animation_ms": 160},
        "sombre": True,
    },
    "sombre_orange": {
        "nom": "Sombre orange foncé",
        "ui": {
            "fenetre": "#1c1c1e", "ruban": "#262628", "panneau": "#1f1f21",
            "controle": "rgba(255,255,255,0.07)", "carte": "#2c2c2e",
            "texte": "#f5f5f7", "texte2": "#a1a1a6", "texte3": "#8e8e93",
            # Texte blanc sur l'orange : contraste 4,9:1
            "accent": "#b8541a", "accent_doux": "rgba(184,84,26,0.28)", "sur_accent": "#ffffff",
            "accent_menu": "rgba(184,84,26,0.22)", "accent_texte": "#f2a472",
            "trait": "rgba(255,255,255,0.08)", "survol": "rgba(255,255,255,0.09)",
            "pastilles": "rgba(255,255,255,0.06)", "pastille_active": "rgba(255,255,255,0.16)",
            "fond_vue": "#141416",
            # Onglet actif rempli d'orange, texte blanc ; zones séparées par des traits noirs
            "onglet_actif_fond": "#b8541a", "onglet_actif_texte": "#ffffff",
            "separateur": "#000000",
        },
        "verre": {"fenetre": "transparent", "ruban": "rgba(38,38,40,0.55)",
                  "panneau": "rgba(30,30,32,0.45)"},
        # Dégradé radial : « haut » = centre, « bas » = bords
        "vue": {"haut": "#2b2b2f", "bas": "#18181a", "radial": True, "piece": "#8e9197",
                "aretes": "#121214", "selection": "#c8601e", "presel": "#64d2ff"},
        "ruban": {"separateurs": False, "icone_grand": 36, "icone_petit": 22, "hauteur": 124,
                  "onglets_centres": True, "monochrome": "#b8b8be", "menus_arrondis": True,
                  # Icônes entièrement grises au repos ; seul l'outil allumé passe en orange clair
                  "icones": {"corps": "#b8b8be", "accent": "#b8b8be",
                             "corps_survol": "#ffffff", "accent_survol": "#ffc266"},
                  "icone_active": {"corps": "#f2a472", "accent": "#f2a472"},
                  "noms_groupes": False,   # noms de groupe du ruban masqués (place gardée)
                  "survol_fond": (255, 255, 255, 26), "animation_ms": 160},
        # Cube de navigation (une seule couleur de face dans FreeCAD 1.1 : les arêtes et les
        # coins chanfreinés en sont des nuances calculées)
        "cube": {"faces": "#4a4a4e", "texte": "#e6e6e9", "survol": "#b8541a"},
        # Traits noirs aussi entre les sous-panneaux (arbre, propriétés, rapport) ;
        # chevrons de l'arbre redessinés (Qt les retire dès que ::branch est stylé)
        "qss_supplement": """
QSplitter::handle {{ background: {separateur}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical {{ height: 1px; }}
QTreeView::branch:has-children:closed {{ image: url({chevron_ferme}); }}
QTreeView::branch:has-children:open {{ image: url({chevron_ouvert}); }}
""",
        # Ligne sélectionnée (et survolée) de l'arbre dessinée par PeintreArbre : arrondie,
        # avec une marge, jamais dans la zone des flèches
        "arbre_arrondi": True,
        "sombre": True,
    },
    "clair": {
        "nom": "Clair épuré",
        "ui": {
            "fenetre": "#f3f4f6", "ruban": "#ffffff", "panneau": "#ffffff",
            "controle": "#f3f4f6", "carte": "#ffffff",
            "texte": "#111827", "texte2": "#6b7280", "texte3": "#9ca3af",
            "accent": "#2563eb", "accent_doux": "rgba(37,99,235,0.15)", "sur_accent": "#ffffff",
            "accent_menu": "rgba(37,99,235,0.12)", "accent_texte": "#2563eb",
            "trait": "#e5e7eb", "survol": "#eef2ff",
            "pastilles": "#f3f4f6", "pastille_active": "#ffffff", "fond_vue": "#e5e7eb",
            "onglet_actif_fond": "#ffffff", "onglet_actif_texte": "#2563eb",
            "separateur": "#e5e7eb",
        },
        "verre": {"fenetre": "transparent", "ruban": "rgba(255,255,255,0.6)",
                  "panneau": "rgba(255,255,255,0.5)"},
        "vue": {"haut": "#f8fafc", "bas": "#c3ccd8", "piece": "#b9c3d0", "aretes": "#1f2937",
                "selection": "#2563eb", "presel": "#f59e0b"},
        "ruban": {"separateurs": True, "icone_grand": 36, "icone_petit": 22, "hauteur": 126,
                  "onglets_centres": False, "monochrome": None, "menus_arrondis": False,
                  "icones": None, "survol_fond": (37, 99, 235, 22), "animation_ms": 160},
        "sombre": False,
    },
}

QSS = """
QMainWindow {{ background: {fenetre}; }}
QMainWindow::separator {{ background: {separateur}; width: 1px; height: 1px; }}

/* ---------- Ruban ---------- */
QToolBar#FastCadRuban {{ background: {ruban}; border: none; border-bottom: 1px solid {separateur};
    padding: 6px 10px 2px 10px; spacing: 0; }}
QTabWidget#FastCadOnglets::tab-bar {{ alignment: {alignement}; }}
QTabWidget#FastCadOnglets {{ background: transparent; border: none; }}
QTabWidget#FastCadOnglets::pane {{ border: none; background: transparent; top: 6px; }}
QTabWidget#FastCadOnglets > QTabBar {{ background: {pastilles}; border-radius: 9px; }}
QTabWidget#FastCadOnglets > QTabBar::tab {{ background: transparent; color: {texte2}; border: none;
    padding: 4px 18px; margin: 2px; border-radius: 7px; font-weight: 500; }}
QTabWidget#FastCadOnglets > QTabBar::tab:selected {{ background: {onglet_actif_fond}; color: {onglet_actif_texte}; }}
QTabWidget#FastCadOnglets > QTabBar::tab:hover:!selected {{ color: {texte}; }}
QWidget#FastCadPage {{ background: transparent; }}
QLabel#FastCadGroupe {{ color: {texte3}; font-size: 10px; padding-top: 1px; }}
QFrame#FastCadSep {{ color: {trait}; }}

QToolButton {{ color: {texte}; background: transparent; border: none; border-radius: 7px;
    padding: 3px 6px; }}
QToolButton:hover {{ background: {survol}; }}
QToolButton:pressed, QToolButton:checked {{ background: {accent_doux}; }}
QToolButton:disabled {{ color: {texte3}; }}
QToolButton::menu-indicator {{ width: 0; height: 0; image: none; }}
/* Boutons du ruban : le survol est dessiné et animé par FastCad */
QToolButton#FastCadBouton:hover {{ background: transparent; }}
QToolButton#FastCadBouton:pressed {{ background: {accent_doux}; }}

/* ---------- Panneaux ---------- */
QDockWidget {{ color: {texte2}; }}
QDockWidget::title {{ background: transparent; color: {texte2}; padding: 6px 10px; text-align: left; }}
QTreeView, QTreeWidget, QTableView, QListView {{ background: {panneau}; color: {texte};
    border: none; outline: 0; alternate-background-color: {panneau};
    selection-background-color: {accent}; selection-color: {sur_accent}; }}
QAbstractScrollArea {{ border: none; }}
QTreeView, QTreeWidget {{ show-decoration-selected: 0; selection-background-color: transparent; }}
Gui--PropertyView QFrame {{ border: none; }}
QTreeView::branch {{ background: transparent; }}
QTreeView::item, QTreeWidget::item {{ padding: 3px 2px; border-radius: 5px; }}
QTreeView::item:hover:!selected {{ {fond_survol_arbre} }}
QTreeView::item:selected {{ {fond_selection_arbre}color: {sur_accent}; }}
Gui--PropertyEditor--PropertyEditor {{ qproperty-groupBackground: {carte};
    qproperty-groupTextColor: {texte}; qproperty-itemBackground: {panneau}; }}
QHeaderView::section {{ background: transparent; color: {texte2}; border: none; padding: 4px; }}
QTextEdit, QPlainTextEdit {{ background: {panneau}; color: {texte}; border: none; }}
QTabBar::tab {{ background: transparent; color: {texte2}; border: none; padding: 5px 12px;
    margin: 2px; border-radius: 6px; }}
QTabBar::tab:selected {{ background: {pastille_active}; color: {texte}; }}
QMdiArea {{ background: {fond_vue}; }}

/* ---------- Menus ---------- */
QMenuBar {{ background: {ruban}; color: {texte}; }}
QMenuBar::item:selected {{ background: {survol}; border-radius: 5px; }}
QMenu {{ background: {carte}; color: {texte}; border: 1px solid {trait};
    border-radius: {rayon_menu}px; padding: 5px; }}
QMenu::item {{ padding: 5px 24px 5px 22px; border-radius: 5px; border-left: 2px solid transparent; }}
QMenu::item:selected {{ background: {accent_menu}; color: {texte}; border-left: 2px solid {accent}; }}
QMenu::item:disabled {{ color: {texte3}; }}
QMenu::separator {{ height: 1px; background: {trait}; margin: 4px 8px; }}

/* ---------- Dialogues et champs ---------- */
QDialog, QMessageBox {{ background: {carte}; color: {texte}; }}
QLabel {{ color: {texte}; background: transparent; }}
QCheckBox, QRadioButton {{ color: {texte}; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {controle}; color: {texte};
    border: 1px solid {trait}; border-radius: 6px; padding: 4px 8px;
    selection-background-color: {accent}; selection-color: {sur_accent}; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 0; border: none; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {accent}; }}
QComboBox QAbstractItemView {{ background: {carte}; color: {texte}; border: 1px solid {trait};
    selection-background-color: {accent}; selection-color: {sur_accent}; }}
QPushButton {{ background: {controle}; color: {texte}; border: 1px solid {trait}; border-radius: 6px;
    padding: 5px 16px; }}
QPushButton:hover {{ background: {survol}; }}
QPushButton:default {{ background: {accent}; color: {sur_accent}; border-color: {accent}; }}
QGroupBox {{ color: {texte2}; border: 1px solid {trait}; border-radius: 8px; margin-top: 12px;
    padding-top: 6px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}
QToolTip {{ background: {carte}; color: {texte}; border: 1px solid {trait};
    border-top: 2px solid {accent}; padding: 6px 8px; }}

/* ---------- Barres de défilement fines ---------- */
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {trait}; border-radius: 3px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {trait}; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    width: 0; height: 0; background: none; }}
"""


def theme(nom):
    return THEMES.get(nom, THEMES["sombre_mac"])


def _uint(hexa):
    """Couleur « #rrggbb » au format entier des préférences de FreeCAD."""
    h = hexa.lstrip("#")
    return (int(h[0:2], 16) << 24) | (int(h[2:4], 16) << 16) | (int(h[4:6], 16) << 8)


# ---------------------------------------------------------------------------
# Vue 3D
# ---------------------------------------------------------------------------

def regler_vue(nom):
    t = theme(nom)["vue"]
    p = App.ParamGet("User parameter:BaseApp/Preferences/View")
    # Dégradé radial (FreeCAD 1.1 : couleur 2 au centre, couleur 3 aux bords) ou vertical
    radial = bool(t.get("radial", False))
    p.SetBool("Simple", False)
    p.SetBool("Gradient", not radial)
    p.SetBool("RadialGradient", radial)
    p.SetBool("UseBackgroundColorMid", False)
    p.SetUnsigned("BackgroundColor2", _uint(t["haut"]))
    p.SetUnsigned("BackgroundColor3", _uint(t["bas"]))
    p.SetUnsigned("DefaultShapeColor", _uint(t["piece"]))
    p.SetBool("RandomColor", False)
    p.SetUnsigned("DefaultShapeLineColor", _uint(t["aretes"]))
    p.SetUnsigned("HighlightColor", _uint(t["presel"]))
    p.SetUnsigned("SelectionColor", _uint(t["selection"]))
    # Cube de navigation : couleurs du thème, sinon celles de FreeCAD
    cube = App.ParamGet("User parameter:BaseApp/Preferences/NaviCube")
    couleurs = theme(nom).get("cube")
    for cle, param in (("faces", "BaseColor"), ("texte", "EmphaseColor"), ("survol", "HiliteColor")):
        if couleurs:
            cube.SetUnsigned(param, _uint(couleurs[cle]) | 0xFF)   # opaque
        else:
            cube.RemUnsigned(param)


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------

def palette(nom):
    """Palette Qt cohérente avec le thème (pour ce que la feuille de style ne couvre pas)."""
    u = theme(nom)["ui"]
    pal = QtGui.QPalette()
    def c(h):
        return QtGui.QColor(h) if h.startswith("#") else QtGui.QColor(u["carte"])
    pal.setColor(QtGui.QPalette.Window, c(u["fenetre"]))
    pal.setColor(QtGui.QPalette.WindowText, c(u["texte"]))
    pal.setColor(QtGui.QPalette.Base, c(u["panneau"]))
    pal.setColor(QtGui.QPalette.AlternateBase, c(u["panneau"]))
    pal.setColor(QtGui.QPalette.Text, c(u["texte"]))
    pal.setColor(QtGui.QPalette.Button, c(u["carte"]))
    pal.setColor(QtGui.QPalette.ButtonText, c(u["texte"]))
    pal.setColor(QtGui.QPalette.Highlight, c(u["accent"]))
    pal.setColor(QtGui.QPalette.HighlightedText, c(u["sur_accent"]))
    pal.setColor(QtGui.QPalette.ToolTipBase, c(u["carte"]))
    pal.setColor(QtGui.QPalette.ToolTipText, c(u["texte"]))
    pal.setColor(QtGui.QPalette.PlaceholderText, c(u["texte3"]))
    for role in (QtGui.QPalette.WindowText, QtGui.QPalette.Text, QtGui.QPalette.ButtonText):
        pal.setColor(QtGui.QPalette.Disabled, role, c(u["texte3"]))
    return pal


def appliquer_theme(nom, verre=False):
    """Feuille de style et palette de toute l'application.
    verre=True : fonds translucides (verre dépoli macOS actif)."""
    t = theme(nom)
    valeurs = dict(t["ui"])
    if verre:
        valeurs.update(t["verre"])
    valeurs["alignement"] = "center" if t["ruban"]["onglets_centres"] else "left"
    valeurs["rayon_menu"] = 9 if t["ruban"]["menus_arrondis"] else 0
    # Fonds de l'arbre : par la feuille de style, ou par PeintreArbre (« arbre_arrondi »)
    arrondi = t.get("arbre_arrondi", False)
    valeurs["fond_survol_arbre"] = "" if arrondi else f"background: {valeurs['survol']};"
    valeurs["fond_selection_arbre"] = "" if arrondi else f"background: {valeurs['accent']}; "
    valeurs["chevron_ferme"], valeurs["chevron_ouvert"] = _chevrons(t["ui"]["texte2"])
    app = QtGui.QApplication.instance()
    app.setPalette(palette(nom))
    app.setStyleSheet(QSS.format(**valeurs) + t.get("qss_supplement", "").format(**valeurs))
    # Fond de la zone des documents (non couvert par la feuille de style)
    try:
        import FreeCADGui
        zone = FreeCADGui.getMainWindow().findChild(QtGui.QMdiArea)
        if zone is not None:
            zone.setBackground(QtGui.QBrush(QtGui.QColor(t["ui"]["fond_vue"])))
    except Exception:
        pass
    arrondir_arbres(nom)
    regler_vue(nom)


# ---------------------------------------------------------------------------
# Arbre : chevrons et ligne sélectionnée arrondie
# ---------------------------------------------------------------------------

def _dossier_cache():
    import os
    import sys
    base = "~/Library/Caches/FastCad" if sys.platform == "darwin" else "~/.cache/FastCad"
    dossier = os.path.join(os.path.expanduser(base), "theme")   # chemin sans espace (url() du QSS)
    os.makedirs(dossier, exist_ok=True)
    return dossier


def _chevrons(couleur):
    """Fichiers SVG des flèches de l'arbre (fermé, ouvert), dans la couleur donnée."""
    import os
    dossier = _dossier_cache()
    chemins = []
    for nom, trace in (("ferme", "M6 4l4 4-4 4"), ("ouvert", "M4 6l4 4 4-4")):
        chemin = os.path.join(dossier, f"chevron_{nom}_{couleur.lstrip('#')}.svg")
        if not os.path.exists(chemin):
            with open(chemin, "w", encoding="utf-8") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
                        f'<path d="{trace}" fill="none" stroke="{couleur}" stroke-width="1.6" '
                        'stroke-linecap="round" stroke-linejoin="round"/></svg>')
        chemins.append(chemin.replace("\\", "/"))
    return chemins


class PeintreArbre(QtCore.QObject):
    """Fond de la ligne sélectionnée ou survolée de l'arbre : rectangle arrondi (5 px) avec
    une petite marge, peint juste avant que l'arbre dessine ses lignes. La zone des flèches
    reste vide (avec une feuille de style, Qt la peindrait du fond de l'élément, jusqu'au
    bord gauche)."""

    def __init__(self, vue, selection, survol):
        super().__init__(vue)          # détruit avec la zone d'affichage de l'arbre
        self._selection = QtGui.QColor(selection)
        self._survol = _qcolor(survol)

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.Paint:
            try:
                self._peindre(obj)
            except Exception:
                pass                   # jamais d'erreur en plein dessin
        return False

    def _peindre(self, vue):
        arbre = vue.parentWidget()     # relu à chaque fois : PySide peut invalider les références
        if arbre is None or not hasattr(arbre, "selectionModel"):
            return
        modele = arbre.selectionModel()
        if modele is None:
            return
        p = QtGui.QPainter(vue)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setPen(QtCore.Qt.NoPen)
        visibles = vue.rect()
        dessinees = set()
        for index in modele.selectedIndexes():
            index = index.sibling(index.row(), 0)
            cle = (index.row(), id(index.internalPointer()))
            r = arbre.visualRect(index)
            if cle in dessinees or not r.isValid() or not r.intersects(visibles):
                continue
            dessinees.add(cle)
            p.setBrush(self._selection)
            p.drawRoundedRect(QtCore.QRectF(r).adjusted(2, 1, -4, -1), 5, 5)
        survol = arbre.indexAt(vue.mapFromGlobal(QtGui.QCursor.pos()))
        if survol.isValid() and vue.underMouse() and not modele.isSelected(survol):
            r = arbre.visualRect(survol.sibling(survol.row(), 0))
            p.setBrush(self._survol)
            p.drawRoundedRect(QtCore.QRectF(r).adjusted(2, 1, -4, -1), 5, 5)
        p.end()


def _qcolor(texte):
    """« #rrggbb » ou « rgba(r,g,b,a) » vers QColor."""
    if texte.startswith("rgba"):
        r, g, b, a = [x.strip() for x in texte[texte.index("(") + 1:-1].split(",")]
        return QtGui.QColor(int(r), int(g), int(b), int(float(a) * 255))
    return QtGui.QColor(texte)


def arrondir_arbres(nom):
    """Pose PeintreArbre sur les arbres de FreeCAD si le thème le demande."""
    t = theme(nom)
    if not t.get("arbre_arrondi"):
        return
    try:
        import FreeCADGui
        mw = FreeCADGui.getMainWindow()
    except Exception:
        return
    for arbre in mw.findChildren(QtGui.QTreeWidget):
        if arbre.metaObject().className() != "Gui::TreeWidget" or arbre.property("fastcad_arbre"):
            continue
        vue = arbre.viewport()
        peintre = PeintreArbre(vue, t["ui"]["accent"], t["ui"]["survol"])
        vue.installEventFilter(peintre)
        vue.setAttribute(QtCore.Qt.WA_Hover, True)
        arbre.setProperty("fastcad_arbre", True)


# ---------------------------------------------------------------------------
# Icônes monochromes (façon SF Symbols)
# ---------------------------------------------------------------------------

_cache_icones = {}


def icone_monochrome(icone, couleur, taille=64):
    """Transforme une icône colorée en icône monochrome : les traits sombres deviennent
    des traits clairs, les aplats clairs s'effacent (rendu « contour »)."""
    if icone is None or icone.isNull():
        return icone
    cle = (icone.cacheKey(), couleur, taille)
    if cle in _cache_icones:
        return _cache_icones[cle]
    src = icone.pixmap(taille, taille).toImage().convertToFormat(QtGui.QImage.Format_ARGB32)
    gris = src.convertToFormat(QtGui.QImage.Format_Grayscale8)
    gris.invertPixels()
    sortie = QtGui.QImage(src.size(), QtGui.QImage.Format_ARGB32)
    sortie.fill(QtGui.QColor(couleur))
    sortie.setAlphaChannel(gris)
    peintre = QtGui.QPainter(sortie)
    peintre.setCompositionMode(QtGui.QPainter.CompositionMode_DestinationIn)
    peintre.drawImage(0, 0, src)
    peintre.end()
    resultat = QtGui.QIcon(QtGui.QPixmap.fromImage(sortie))
    _cache_icones[cle] = resultat
    return resultat


# ---------------------------------------------------------------------------
# Menus arrondis : fond translucide pour que les coins arrondis soient propres
# ---------------------------------------------------------------------------

class _MenusArrondis(QtCore.QObject):
    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.Polish and isinstance(obj, QtGui.QMenu) \
                and not obj.property("fastcad_arrondi"):
            obj.setProperty("fastcad_arrondi", True)
            obj.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
            obj.setWindowFlags(obj.windowFlags() | QtCore.Qt.FramelessWindowHint)
        return False


_filtre_menus = None


def installer_menus_arrondis():
    global _filtre_menus
    if _filtre_menus is None:
        _filtre_menus = _MenusArrondis()
        QtGui.QApplication.instance().installEventFilter(_filtre_menus)
