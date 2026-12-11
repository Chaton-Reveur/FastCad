# -*- coding: utf-8 -*-
# ============================================================================
#  CONTENU DE FASTCAD
#  Seul fichier à modifier pour ajouter, retirer ou déplacer une fonction.
#  Règle : seules les commandes listées ici apparaissent dans l'interface.
#
#  Ce fichier est remplacé à chaque mise à jour. Pour garder des réglages à toi
#  d'une version à l'autre, mets-les dans le fichier de réglages personnels :
#      ~/Library/Application Support/FastCad/fastcad_perso.py
#  (mêmes noms qu'ici, par exemple  THEME = "clair"). Il est lu en dernier.
#  Taille d'un bouton du ruban : "G" = grand bouton, "p" = petit bouton.
# ============================================================================

NOM = "FastCad"

# FreeCAD classique (ouvert par « Ouvrir dans FreeCAD »)
FREECAD_CLASSIQUE = "/Applications/FreeCAD.app"

# Thème visuel : "sombre_mac" ou "clair" (voir fastcad_theme.py)
THEME = "sombre_mac"

# Effets natifs macOS (sans effet ailleurs). Mettre à False en cas de souci d'affichage.
MAC = {
    "titre_integre": True,       # barre de titre fondue dans le ruban
    "verre": True,               # verre dépoli derrière le ruban et les panneaux
    "materiau": "barre_laterale",  # "barre_laterale", "fenetre", "titre" ou "hud"
}

# ---------------------------------------------------------------------------
# RUBAN : onglets -> groupes -> (commande, taille)
# ---------------------------------------------------------------------------
RUBAN = [
    ("Conception", [
        ("Presse-papiers", [("Std_Undo", "p"), ("Std_Redo", "p"), ("Std_Delete", "p"),
                            ("Std_Copy", "p"), ("Std_Paste", "p"),
                            ("Std_DuplicateSelection", "p")]),
        ("Sélectionner", [("Concept_Selectionner", "G")]),
        ("Éditer", [("Concept_Tirer", "G"), ("Concept_Deplacer", "G"),
                    ("Concept_Combler", "G"), ("Concept_Remplacer", "p")]),
        ("Intersection", [("Concept_Combiner", "G"), ("Concept_DiviserCorps", "p"),
                          ("Concept_Fractionner", "p"), ("Concept_Projeter", "p"),
                          ("Concept_Separer", "p")]),
    ]),
    ("Créer", [
        ("Primitives", [("FastCad_Boite", "G"), ("FastCad_Cylindre", "G"),
                        ("FastCad_Sphere", "p"), ("FastCad_Cone", "p")]),
        ("Esquisse", [("FastCad_Esquisse", "G"), ("FastCad_Extruder", "G"),
                      ("FastCad_Revolution", "G")]),
        ("Référence", [("FastCad_Plan", "G")]),
    ]),
    ("Vue", [
        ("Orienter", [("Std_ViewIsometric", "G"), ("Std_ViewFront", "p"), ("Std_ViewTop", "p"),
                      ("Std_ViewRight", "p"), ("Std_ViewRear", "p"), ("Std_ViewBottom", "p"),
                      ("Std_ViewLeft", "p")]),
        ("Ajuster", [("Std_ViewFitAll", "G"), ("Std_ViewFitSelection", "p")]),
        ("Style", [("FastCad_StyleOmbreAretes", "p"), ("FastCad_StyleOmbre", "p"),
                   ("FastCad_StyleFilaire", "p")]),
        ("Visibilité", [("FastCad_Masquer", "p"), ("FastCad_Afficher", "p"),
                        ("FastCad_Isoler", "p"), ("FastCad_ToutAfficher", "p"),
                        ("FastCad_Transparence", "p")]),
        ("Coupe", [("Std_ToggleClipPlane", "G")]),
    ]),
    ("Mesure", [
        ("Mesurer", [("FastCad_MesureDistance", "G"), ("FastCad_MesureAngle", "G"),
                     ("FastCad_MesureRayon", "G")]),
        ("Contrôle", [("Concept_Verifier", "G")]),
    ]),
]

# Onglet contextuel : n'apparaît que pendant l'édition d'une esquisse
RUBAN_ESQUISSE = ("Esquisse", [
    ("Géométrie", [("Sketcher_CreatePolyline", "G"), ("Sketcher_CreateLine", "p"),
                   ("Sketcher_CreateRectangle", "p"), ("Sketcher_CreateCircle", "p"),
                   ("Sketcher_CreateArc", "p"), ("Sketcher_CreateSlot", "p"),
                   ("Sketcher_CreateFillet", "p"), ("Sketcher_Trimming", "p"),
                   ("Sketcher_ToggleConstruction", "p")]),
    ("Contraintes", [("Sketcher_Dimension", "G"), ("Sketcher_ConstrainCoincidentUnified", "p"),
                     ("Sketcher_ConstrainHorizontal", "p"), ("Sketcher_ConstrainVertical", "p"),
                     ("Sketcher_ConstrainParallel", "p"), ("Sketcher_ConstrainPerpendicular", "p"),
                     ("Sketcher_ConstrainTangent", "p"), ("Sketcher_ConstrainEqual", "p"),
                     ("Sketcher_ConstrainSymmetric", "p"), ("Sketcher_ConstrainLock", "p")]),
    ("Terminer", [("Sketcher_ViewSketch", "p"), ("Sketcher_LeaveSketch", "G")]),
])

# ---------------------------------------------------------------------------
# MENUS (barre de menus en haut de l'écran sur Mac) : seulement Fichier et Édition,
# comme toute application Mac. Les outils de travail sont dans le ruban.
# Les raccourcis de toutes les commandes du ruban restent actifs quel que soit l'onglet.
# ---------------------------------------------------------------------------
MENUS = {
    "Fichier": ["Std_New", "Std_Open", "Std_RecentFiles", "Separator",
                "Std_Save", "Std_SaveAs", "Std_CloseActiveWindow", "Separator",
                "Std_Import", "Std_Export", "Separator", "FastCad_OuvrirFreeCAD",
                "Separator", "FastCad_MiseAJour"],
    "Édition": ["Std_Undo", "Std_Redo", "Separator", "Std_Copy", "Std_Paste",
                "Std_DuplicateSelection", "Std_Delete", "Separator", "Std_DlgPreferences"],
}

# Commandes de base dont FreeCAD a besoin en coulisse (sinon il plante).
# Elles sont rangées dans un menu jamais affiché.
MENU_INTERNE = ["Std_ClarifySelection"]

# ---------------------------------------------------------------------------
# CLIC DROIT (vue 3D et arbre), selon ce qui est sélectionné.
# Tout ce que FreeCAD ajouterait d'autre est retiré.
# ---------------------------------------------------------------------------
CLIC_DROIT = {
    "faces": ["Concept_Tirer", "Concept_Deplacer", "Concept_Combler", "Concept_Remplacer",
              "Separator", "Concept_SelSemblables", "FastCad_Esquisse", "Separator",
              "FastCad_MesureDistance", "FastCad_MesureRayon"],
    "aretes": ["Concept_Tirer", "Separator", "FastCad_MesureDistance", "FastCad_MesureAngle",
               "FastCad_MesureRayon"],
    "objets": ["FastCad_Masquer", "FastCad_Isoler", "FastCad_Transparence", "Separator",
               "Concept_Combiner", "Concept_Separer", "Std_DuplicateSelection", "Std_Delete",
               "Separator", "Std_ViewFitSelection"],
    "rien": ["Std_ViewIsometric", "Std_ViewFitAll", "FastCad_ToutAfficher"],
}

# ---------------------------------------------------------------------------
# RACCOURCIS CLAVIER (façon SpaceClaim). Ils ne s'appliquent qu'au profil FastCad.
# ---------------------------------------------------------------------------
RACCOURCIS = {
    "Concept_Tirer": "P",
    "Concept_Deplacer": "M",
    "Concept_Combler": "F",
    "Concept_Combiner": "I",
    "FastCad_Esquisse": "K",
    "FastCad_Extruder": "E",
    "Std_ViewIsometric": "H",
    "Std_ViewFitAll": "Z",
    "Std_ViewFitSelection": "Shift+Z",
    "FastCad_Masquer": "Space",
    "FastCad_Isoler": "Shift+Space",
    "FastCad_ToutAfficher": "Ctrl+Shift+H",
    "Std_Delete": "Del",
    "Std_Undo": "Ctrl+Z",
    "Std_Redo": "Ctrl+Shift+Z",
    "Sketcher_CreateLine": "L",
    "Sketcher_CreateRectangle": "R",
    "Sketcher_CreateCircle": "C",
    "Sketcher_CreateArc": "A",
    "Sketcher_Dimension": "D",
}

# ---------------------------------------------------------------------------
# NAVIGATION DANS LA VUE 3D (style TinkerCAD de FreeCAD) :
#   clic gauche = sélectionner, clic droit glissé = tourner, clic droit simple = menu,
#   molette enfoncée glissée = translater, molette = zoom (au curseur).
# ---------------------------------------------------------------------------
NAVIGATION = {
    "style": "Gui::TinkerCADNavigationStyle",
    "inverser_zoom": False,   # sens de la molette (FreeCAD l'inverse par défaut)
    "zoom_au_curseur": True,
}

# ---------------------------------------------------------------------------
# PANNEAUX ET VUE 3D
# ---------------------------------------------------------------------------
PANNEAUX = {
    "arbre": True,            # arbre du modèle + propriétés (vue combinée)
    "rapport": True,          # vue rapport (messages, erreurs)
    "console_python": False,  # console Python
    "taches": "auto",         # panneau des tâches : visible seulement quand un outil l'utilise
    "barre_etat": False,      # barre d'état
}

VUE_3D = {
    "cube_navigation": False,
    "triedre": True,
    "fond_degrade": True,
    "onglets_documents": True,
}

# ---------------------------------------------------------------------------
# MISES À JOUR (publiées sur GitHub, voir LISEZMOI.md)
# ---------------------------------------------------------------------------
MISE_A_JOUR = {
    "verifier_au_demarrage": True,   # vérification discrète, en arrière-plan
    "intervalle_heures": 24,         # au plus une vérification automatique par période
    "depot": None,                   # None = dépôt inscrit à la construction (fastcad_version.DEPOT)
}

# ---------------------------------------------------------------------------
# RÉGLAGES PERSONNELS : lus en dernier, ils survivent aux mises à jour.
# ---------------------------------------------------------------------------
def _charger_reglages_perso():
    import os
    profil = os.environ.get("FREECAD_USER_HOME") or os.path.expanduser(
        "~/Library/Application Support/FastCad")
    chemin = os.path.join(profil, "fastcad_perso.py")
    if not os.path.isfile(chemin):
        return
    try:
        with open(chemin, encoding="utf-8") as f:
            exec(compile(f.read(), chemin, "exec"), globals())
    except Exception as exc:  # un réglage perso cassé ne doit pas empêcher FastCad de démarrer
        print(f"FastCad : réglages personnels ignorés ({chemin}) : {exc}")


_charger_reglages_perso()
