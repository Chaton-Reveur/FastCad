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
#  Taille d'un bouton du ruban : "G" = grand bouton, "p" = petit bouton avec son nom,
#  "i" = petit bouton sans nom (icône seule, nom dans l'info-bulle).
# ============================================================================

NOM = "FastCad"

# FreeCAD classique (ouvert par « Ouvrir dans FreeCAD »)
FREECAD_CLASSIQUE = "/Applications/FreeCAD.app"

# Thème visuel : "sombre_orange", "sombre_mac" ou "clair" (voir fastcad_theme.py)
THEME = "sombre_orange"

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
        # Outils de vue au bouton gauche (Échap pour quitter), comme le groupe Orienter de SpaceClaim
        ("Orienter", [("FastCad_Pivoter", "i"), ("FastCad_Translater", "i"), ("FastCad_Zoom", "i")]),
        ("Sélectionner", [("Concept_Selectionner", "G")]),
        ("Éditer", [("Concept_Tirer", "G"), ("Concept_Deplacer", "G"),
                    ("Concept_Combler", "G"), ("Concept_Remplacer", "p")]),
        ("Intersection", [("Concept_Combiner", "G"), ("Concept_DiviserCorps", "p"),
                          ("Concept_Fractionner", "p"), ("Concept_Projeter", "p"),
                          ("Concept_Separer", "p")]),
        # Références (plan, axe, point, repère), répétition et symétrie
        ("Créer", [("FastCad_Motif", "i"), ("FastCad_Symetrique", "i"), ("FastCad_Plan", "i"),
                   ("FastCad_Axe", "i"), ("FastCad_Point", "i"), ("FastCad_Repere", "i")]),
    ]),
    ("Esquisse", [
        ("Esquisse", [("FastCad_Esquisse", "G")]),
        # Outils de dessin toujours disponibles : hors esquisse, ils en ouvrent une sur la
        # face ou le plan sélectionné (sinon le plan XY) puis se lancent (fastcad_commands.DESSIN)
        ("Créer", [("FastCad_DessinPolyligne", "G"), ("FastCad_DessinLigne", "p"),
                   ("FastCad_DessinRectangle", "p"), ("FastCad_DessinCercle", "p"),
                   ("FastCad_DessinArc", "p"), ("FastCad_DessinOblong", "p"),
                   ("FastCad_DessinPolygone", "i"), ("FastCad_DessinCercle3P", "i"),
                   ("FastCad_DessinArc3P", "i"), ("FastCad_DessinEllipse", "i"),
                   ("FastCad_DessinSpline", "i"), ("FastCad_DessinPoint", "i")]),
        # Modifier, contraintes, fin d'esquisse : actifs seulement dans une esquisse ouverte
        ("Modifier", [("Sketcher_CreateFillet", "i"), ("Sketcher_CreateChamfer", "i"),
                      ("Sketcher_Trimming", "i"), ("Sketcher_Offset", "i"), ("Sketcher_Extend", "i"),
                      ("Sketcher_Split", "i"), ("Sketcher_Projection", "i"),
                      ("Sketcher_ToggleConstruction", "i")]),
        # Dans une esquisse ouverte : Tirer une zone en volume, Déplacer des courbes,
        # Combler un congé ou un chanfrein (fastcad_esquisse) ; ailleurs, comme en Conception
        ("Éditer", [("Concept_Tirer", "p"), ("Concept_Deplacer", "p"), ("Concept_Combler", "p")]),
        ("Contraintes", [("Sketcher_Dimension", "G"), ("Sketcher_ConstrainCoincidentUnified", "i"),
                         ("Sketcher_ConstrainHorizontal", "i"), ("Sketcher_ConstrainVertical", "i"),
                         ("Sketcher_ConstrainParallel", "i"), ("Sketcher_ConstrainPerpendicular", "i"),
                         ("Sketcher_ConstrainTangent", "i"), ("Sketcher_ConstrainEqual", "i"),
                         ("Sketcher_ConstrainSymmetric", "i"), ("Sketcher_ConstrainLock", "i"),
                         ("Sketcher_SwitchVirtualSpace", "i")]),
        ("Volume", [("FastCad_Extruder", "G"), ("FastCad_Revolution", "G")]),
        ("Terminer", [("Sketcher_ViewSketch", "i"), ("Sketcher_LeaveSketch", "G")]),
    ]),
    ("Créer", [
        ("Primitives", [("FastCad_Boite", "G"), ("FastCad_Cylindre", "G"),
                        ("FastCad_Sphere", "p"), ("FastCad_Cone", "p")]),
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
    # Chaque outil analyse la sélection (sinon les corps visibles), montre les problèmes en
    # orange et corrige avec Entrée ; tolérance tapée au clavier (fastcad_outils.OutilReparer)
    ("Réparer", [
        ("Solidifier", [("FastCad_Coudre", "G"), ("FastCad_Espaces", "G"),
                        ("FastCad_FacesManquantes", "G")]),
        ("Réparer", [("FastCad_AretesDivisees", "p"), ("FastCad_AretesSurnumeraires", "p"),
                     ("FastCad_FacesDupliquees", "p")]),
        ("Réparer les courbes", [("FastCad_AjusterCourbes", "G"), ("FastCad_EspacesCourbes", "p"),
                                 ("FastCad_CourbesDupliquees", "p"), ("FastCad_PetitesCourbes", "p")]),
        ("Ajuster", [("FastCad_FusionnerFaces", "G"), ("FastCad_PetitesFaces", "p"),
                     ("FastCad_Simplifier", "p"), ("FastCad_AretesInexactes", "p")]),
    ]),
]

# Onglet ouvert automatiquement à l'entrée dans une esquisse (titre en couleur d'accent
# tant que l'esquisse est ouverte)
ONGLET_ESQUISSE = "Esquisse"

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
    "FastCad_DessinLigne": "L",
    "FastCad_DessinRectangle": "R",
    "FastCad_DessinCercle": "C",
    "FastCad_DessinArc": "A",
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
    "cube_navigation": True,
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
