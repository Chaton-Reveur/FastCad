# -*- coding: utf-8 -*-
# Jeu d'icônes au trait de FastCad, bicolore façon Fusion 360 : le corps de l'icône est gris,
# la partie qui exprime l'action (flèche, plus, face active, coche…) est orange.
# Grille 24 x 24, trait 1,7, extrémités arrondies.
#   « C » = couleur du corps, « A » = couleur d'accent (remplacées à l'affichage).
# Deux états : normal, et survol (corps plus clair, accent plus lumineux).

from PySide import QtCore, QtGui

# --- Éléments réutilisables -------------------------------------------------
CUBE = ('<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/>'
        '<path d="M4 7.5L12 12l8-4.5M12 12v9"/>')
CUBE_CACHE = '<path d="M4 16.5L12 12l8 4.5M12 3v9" stroke="A" stroke-dasharray="1.5 2.5"/>'


def _face(points, opacite=".75", couleur="A"):
    return f'<path d="{points}" fill="{couleur}" fill-opacity="{opacite}" stroke="none"/>'


F_HAUT = "M12 3l8 4.5-8 4.5-8-4.5z"
F_GAUCHE = "M4 7.5L12 12v9l-8-4.5z"
F_DROITE = "M20 7.5L12 12v9l8-4.5z"
F_BAS = "M4 16.5L12 12l8 4.5-8 4.5z"
F_ARR_G = "M4 7.5L12 3v9l-8 4.5z"
F_ARR_D = "M20 7.5L12 3v9l8 4.5z"
COINS = '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>'
OEIL = '<path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z"/>'
CURSEUR_PETIT = '<path d="M3 3l8 4.6-3.4.9-1.6 3.4z"/>'


def _pt(x, y, couleur="A"):
    return f'<circle cx="{x}" cy="{y}" r="1.7" fill="{couleur}" stroke="none"/>'


ICONES = {
    # ---------- Fichier ----------
    "Std_New": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M12 11v6M9 14h6" stroke="A"/>',
    "Std_Open": ('<path d="M3 7a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z"/>'
                 '<path d="M3 11h18" stroke="A"/>'),
    "Std_Save": ('<path d="M5 3h11l3 3v13a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2z"/>'
                 '<path d="M8 3v5h7V3"/><rect x="8" y="13" width="8" height="8" rx="1" stroke="A"/>'),
    "Std_SaveAs": ('<path d="M12 21H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9l3 3v4"/><path d="M8 3v5h7V3"/>'
                   '<path d="M14 21l.8-3.2 5-5 2.4 2.4-5 5z" stroke="A"/>'),
    "Std_RecentFiles": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2" stroke="A"/>',
    "Std_CloseActiveWindow": ('<rect x="3.5" y="3.5" width="17" height="17" rx="4"/>'
                              '<path d="M9 9l6 6M15 9l-6 6" stroke="A"/>'),
    "Std_Import": ('<path d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4"/>'
                   '<path d="M3 12h11M10 8l4 4-4 4" stroke="A"/>'),
    "Std_Export": ('<path d="M10 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h4"/>'
                   '<path d="M9 12h12M17 8l4 4-4 4" stroke="A"/>'),
    "FastCad_OuvrirFreeCAD": ('<path d="M11 4H7a3 3 0 0 0-3 3v10a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-4"/>'
                              '<path d="M11 13l9-9M14 4h6v6" stroke="A"/>'),
    "FastCad_MiseAJour": ('<path d="M20 11a8 8 0 0 0-14.3-4.9M4 13a8 8 0 0 0 14.3 4.9"/>'
                          '<path d="M5.5 3v3.5H9M18.5 21v-3.5H15"/>'
                          '<path d="M12 8v7M9 12.5l3 3 3-3" stroke="A"/>'),
    "Std_DlgPreferences": ('<path d="M4 7h9M17 7h3M4 12h3M11 12h9M4 17h11M19 17h1"/>'
                           '<circle cx="15" cy="7" r="2" stroke="A"/><circle cx="9" cy="12" r="2" stroke="A"/>'
                           '<circle cx="17" cy="17" r="2" stroke="A"/>'),
    # ---------- Presse-papiers ----------
    "Std_Undo": '<path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/><path d="M9 14L4 9l5-5" stroke="A"/>',
    "Std_Redo": '<path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/><path d="M15 14l5-5-5-5" stroke="A"/>',
    "Std_Delete": ('<path d="M4 7h16M10 3h4M6 7l1 13a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1l1-13"/>'
                   '<path d="M10 11v6M14 11v6" stroke="A"/>'),
    "Std_Copy": ('<path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>'
                 '<rect x="8" y="8" width="12" height="12" rx="2" stroke="A"/>'),
    "Std_Paste": ('<path d="M9 4H7a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2h-2"/>'
                  '<rect x="9" y="2.5" width="6" height="3.5" rx="1" stroke="A"/>'),
    "Std_DuplicateSelection": ('<rect x="8" y="8" width="12" height="12" rx="2"/>'
                               '<path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>'
                               '<path d="M14 11v6M11 14h6" stroke="A"/>'),
    # ---------- Sélection ----------
    "Concept_Selectionner": ('<path d="M6 3l13 7.5-5.5 1.5L11 18z" fill="A" fill-opacity=".35"/>'
                             '<path d="M13.5 12l4.5 6"/>'),
    "Concept_SelSemblables": (CURSEUR_PETIT + '<circle cx="11" cy="17" r="3.5" stroke="A"/>'
                              '<circle cx="18.5" cy="17" r="3.5" stroke="A"/>'),
    "Concept_SelConges": CURSEUR_PETIT + '<path d="M11 21v-4a6 6 0 0 1 6-6h4" stroke="A"/>',
    "Concept_SelTrous": (CURSEUR_PETIT + '<rect x="10" y="10" width="11" height="11" rx="2.5"/>'
                         '<circle cx="15.5" cy="15.5" r="2.5" stroke="A"/>'),
    # ---------- Éditer ----------
    "Concept_Tirer": ('<path d="M3 19l4-3h14l-4 3z" fill="C" fill-opacity=".3"/>'
                      '<path d="M12 14V3M8 7l4-4 4 4" stroke="A"/>'),
    "Concept_Deplacer": ('<path d="M12 3v18M3 12h18"/>'
                         '<path d="M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3" stroke="A"/>'),
    "Concept_Combler": CUBE + '<path d="M9.2 6.4L12 4.9l2.8 1.5-2.8 1.6z" fill="A" stroke="A" stroke-width="1"/>',
    "Concept_Remplacer": '<path d="M4 4v16M20 4v16"/><path d="M8 12h8M13 9l3 3-3 3" stroke="A"/>',
    # ---------- Intersection ----------
    "Concept_Combiner": ('<rect x="3" y="3" width="12" height="12" rx="2.5"/>'
                         '<rect x="9" y="9" width="12" height="12" rx="2.5" stroke="A" fill="A" fill-opacity=".3"/>'),
    "Concept_DiviserCorps": CUBE + '<path d="M2 15L22 9" stroke="A" stroke-dasharray="2.5 2"/>',
    "Concept_Fractionner": ('<rect x="3.5" y="3.5" width="17" height="17" rx="3"/>'
                            '<path d="M3.5 15L15 3.5" stroke="A"/>'),
    "Concept_Projeter": ('<circle cx="12" cy="5" r="2.5"/><path d="M3 20l3-2h15l-3 2z"/>'
                         '<path d="M12 9v7M9 13l3 3 3-3" stroke="A"/>'),
    "Concept_Separer": ('<rect x="2.5" y="8" width="7" height="8" rx="1.5"/>'
                        '<rect x="14.5" y="8" width="7" height="8" rx="1.5" stroke="A"/><path d="M11.5 12h1"/>'),
    "Concept_Verifier": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.8 2.8L16.5 9" stroke="A"/>',
    # ---------- Créer ----------
    "FastCad_Boite": _face(F_HAUT, ".45") + CUBE,
    "FastCad_Cylindre": ('<path d="M5 6v12M19 6v12"/><path d="M5 18a7 3 0 0 0 14 0"/>'
                         '<ellipse cx="12" cy="6" rx="7" ry="3" stroke="A" fill="A" fill-opacity=".3"/>'),
    "FastCad_Sphere": '<circle cx="12" cy="12" r="9"/><path d="M3 12a9 3.5 0 0 0 18 0" stroke="A"/>',
    "FastCad_Cone": ('<path d="M12 3L5 18M12 3l7 15"/><path d="M5 18a7 3 0 0 1 14 0" stroke-opacity=".4"/>'
                     '<path d="M5 18a7 3 0 0 0 14 0" stroke="A"/>'),
    "FastCad_Esquisse": '<path d="M4 21h16"/><path d="M14.5 4.5l3 3L8 17H5v-3z" stroke="A"/>',
    "FastCad_Extruder": ('<path d="M3 20l4-3h14l-4 3z" fill="C" fill-opacity=".3"/>'
                         '<path d="M3 9l4-3h14l-4 3z" stroke-dasharray="2 2"/>'
                         '<path d="M12 16V8M9 11l3-3 3 3" stroke="A"/>'),
    "FastCad_Revolution": ('<path d="M12 2v20" stroke-dasharray="2 2"/>'
                           '<path d="M19 12.5a7 3 0 1 1-4-2.7M15 6.8l.1 3 2.9.1" stroke="A"/>'),
    "FastCad_Plan": '<path d="M2 17l5-8h15l-5 8z" stroke="A" fill="A" fill-opacity=".3"/>',
    "FastCad_Axe": ('<path d="M2 17l5-8h15l-5 8z" stroke-opacity=".45"/>'
                    '<path d="M12 2v20" stroke="A" stroke-dasharray="4 2 1 2"/>'),
    "FastCad_Point": ('<path d="M2 17l5-8h15l-5 8z" stroke-opacity=".45"/>'
                      '<path d="M12 9.5v6M9 12.5h6" stroke="A"/>' + _pt(12, 12.5)),
    "FastCad_Repere": ('<path d="M6 18V5M6 18h13M6 18l-3.5 3.5"/><path d="M6 5l-2 2.5M6 5l2 2.5M19 18'
                       'l-2.5-2M19 18l-2.5 2"/>' + _pt(6, 18)),
    "FastCad_Motif": ('<rect x="3" y="3" width="6" height="6" rx="1"/>'
                      '<rect x="15" y="3" width="6" height="6" rx="1" stroke="A"/>'
                      '<rect x="3" y="15" width="6" height="6" rx="1" stroke="A"/>'
                      '<rect x="15" y="15" width="6" height="6" rx="1" stroke="A"/>'),
    "FastCad_Symetrique": ('<path d="M12 2v20" stroke-dasharray="2 2"/><path d="M9 6L3 18h6z"/>'
                           '<path d="M15 6l6 12h-6z" stroke="A"/>'),
    # ---------- Orienter (outils de vue au bouton gauche) ----------
    "FastCad_Pivoter": ('<ellipse cx="12" cy="12" rx="9" ry="4"/>'
                        '<path d="M12 3a9 9 0 0 1 8.5 6M20.5 9l.3-3.6M20.5 9l-3.5-.8" stroke="A"/>'
                        + _pt(12, 12, "C")),
    "FastCad_Translater": ('<path d="M12 3v18M3 12h18"/>'
                           '<path d="M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3" stroke="A"/>'),
    "FastCad_Zoom": ('<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/>'
                     '<path d="M10.5 7.5v6M7.5 10.5h6" stroke="A"/>'),
    # ---------- Vue ----------
    "Std_ViewIsometric": CUBE + '<circle cx="12" cy="12" r="1.6" fill="A" stroke="none"/>',
    "Std_ViewFront": _face(F_GAUCHE) + CUBE,
    "Std_ViewTop": _face(F_HAUT) + CUBE,
    "Std_ViewRight": _face(F_DROITE) + CUBE,
    "Std_ViewRear": _face(F_ARR_D) + CUBE + CUBE_CACHE,
    "Std_ViewBottom": _face(F_BAS) + CUBE + CUBE_CACHE,
    "Std_ViewLeft": _face(F_ARR_G) + CUBE + CUBE_CACHE,
    "Std_ViewFitAll": COINS + '<path d="M9 12h6M12 9v6" stroke="A"/>',
    "Std_ViewFitSelection": COINS + '<rect x="9" y="9" width="6" height="6" rx="1" stroke="A" fill="A" fill-opacity=".4"/>',
    "FastCad_StyleOmbreAretes": (_face(F_HAUT, ".25", "C") + _face(F_GAUCHE, ".45", "C")
                                 + _face(F_DROITE, ".65", "A") + CUBE),
    "FastCad_StyleOmbre": _face(F_HAUT, ".35", "C") + _face(F_GAUCHE, ".6", "C") + _face(F_DROITE, ".85", "A"),
    "FastCad_StyleFilaire": CUBE + CUBE_CACHE,
    "FastCad_Masquer": OEIL + '<circle cx="12" cy="12" r="3"/><path d="M4 4l16 16" stroke="A"/>',
    "FastCad_Afficher": OEIL + '<circle cx="12" cy="12" r="3" stroke="A" fill="A" fill-opacity=".35"/>',
    "FastCad_Isoler": ('<rect x="8" y="8" width="8" height="8" rx="1.5" stroke="A" fill="A" fill-opacity=".35"/>'
                       '<rect x="2.5" y="9" width="3" height="6" rx="1" stroke-dasharray="1.5 1.5"/>'
                       '<rect x="18.5" y="9" width="3" height="6" rx="1" stroke-dasharray="1.5 1.5"/>'),
    "FastCad_ToutAfficher": ('<rect x="2.5" y="9" width="5" height="6" rx="1"/>'
                             '<rect x="9.5" y="9" width="5" height="6" rx="1" stroke="A"/>'
                             '<rect x="16.5" y="9" width="5" height="6" rx="1"/>'),
    "FastCad_Transparence": ('<rect x="3" y="3" width="12" height="12" rx="2.5"/>'
                             '<rect x="9" y="9" width="12" height="12" rx="2.5" stroke="A"'
                             ' stroke-dasharray="2 2" fill="A" fill-opacity=".15"/>'),
    "Std_ToggleClipPlane": (CUBE + _face("M4 16.5L12 21l8-4.5v-4L12 17l-8-4.5z", ".45")
                            + '<path d="M2 12.5l10 5.5 10-5.5" stroke="A" stroke-width="2.2"/>'),
    # ---------- Mesure ----------
    "FastCad_MesureDistance": ('<path d="M4 6v12M20 6v12"/>'
                               '<path d="M7 12h10M10 9l-3 3 3 3M14 9l3 3-3 3" stroke="A"/>'),
    "FastCad_MesureAngle": '<path d="M4 20h16M4 20L15 5"/><path d="M11 20a7 7 0 0 0-2.4-5.3" stroke="A"/>',
    "FastCad_MesureRayon": ('<circle cx="12" cy="12" r="9"/><path d="M12 12l6-6" stroke="A"/>'
                            + _pt(12, 12, "C")),
    # ---------- Réparer ----------
    # Solidifier : deux faces écartées réunies (aiguille), espace refermé, face qui revient
    "FastCad_Coudre": ('<path d="M3 15l6-3v8l-6 3zM21 15l-6-3v8l6 3z"/>'
                       '<path d="M9 14l6 0M9 17l6 0M9 20l6 0" stroke="A"/>'),
    "FastCad_Espaces": ('<path d="M3 9h7v10H3M21 9h-7v10h7"/>'
                        '<path d="M10 5v3M14 5v3M10 14h4M12 12l2 2-2 2" stroke="A"/>'),
    "FastCad_FacesManquantes": ('<path d="M12 3l8 4.5-8 4.5-8-4.5zM4 7.5v9L12 21v-9"/>'
                                + _face(F_DROITE, ".3")
                                + '<path d="M20 7.5v9L12 21" stroke="A" stroke-dasharray="1.6 2"/>'),
    # Arêtes et faces en trop
    "FastCad_AretesDivisees": ('<path d="M4 18L20 6"/>'
                               + _pt(12, 12) + '<path d="M9 9l-2-2M15 15l2 2" stroke="A"/>'),
    "FastCad_AretesSurnumeraires": ('<rect x="3.5" y="5" width="17" height="14" rx="1.5"/>'
                                    '<path d="M12 5v14" stroke="A" stroke-dasharray="2 2"/>'),
    "FastCad_FacesDupliquees": ('<rect x="3.5" y="8" width="12" height="12" rx="1.5"/>'
                                '<rect x="8.5" y="3.5" width="12" height="12" rx="1.5" stroke="A"/>'),
    # Courbes
    "FastCad_AjusterCourbes": ('<path d="M3 19l3-6 3-3 4-2 4 0 4 2"/>'
                               '<path d="M3 16c4-9 12-11 18-7" stroke="A"/>'),
    "FastCad_EspacesCourbes": ('<path d="M3 17c3-8 6-9 8-9M21 17c-3-8-6-9-8-9"/>'
                               + _pt(11, 8) + _pt(13, 8)),
    "FastCad_CourbesDupliquees": ('<path d="M3 18c4-10 10-12 18-10"/>'
                                  '<path d="M3 14c4-10 10-12 18-10" stroke="A" stroke-dasharray="2 2"/>'),
    "FastCad_PetitesCourbes": ('<path d="M3 16l8-2M13 14l8-4"/>'
                               '<path d="M11 14l2 0" stroke="A" stroke-width="3"/>'
                               '<circle cx="12" cy="14" r="4" stroke="A"/>'),
    # Ajuster
    "FastCad_FusionnerFaces": ('<rect x="3.5" y="5" width="17" height="14" rx="1.5"/>'
                               + _face("M5 6.5h14v11H5z", ".35")
                               + '<path d="M9 12h6M13 10l2 2-2 2" stroke="A"/>'),
    "FastCad_PetitesFaces": ('<path d="M3 8h18M3 16h18"/>'
                             + _face("M3 11h18v2H3z", ".9")),
    "FastCad_Simplifier": ('<path d="M3 9c3-3 5 3 8 0s5-3 8 0"/>'
                           '<path d="M3 16h18" stroke="A"/><path d="M12 11v3M10.5 12.5L12 14l1.5-1.5" stroke="A"/>'),
    "FastCad_AretesInexactes": ('<path d="M4 18L20 6"/>'
                                '<path d="M4 15.5L18 5M6 20.5L20 10" stroke="A" stroke-dasharray="1.5 2"/>'),
    # ---------- Esquisse : géométrie ----------
    "Sketcher_CreatePolyline": '<path d="M3 19l5-9 5 5 8-11"/>' + _pt(3, 19) + _pt(8, 10) + _pt(13, 15) + _pt(21, 4),
    "Sketcher_CreateLine": '<path d="M5 19L19 5"/>' + _pt(5, 19) + _pt(19, 5),
    "Sketcher_CreateRectangle": ('<rect x="4" y="6" width="16" height="12" rx="1"/>'
                                 + _pt(4, 6) + _pt(20, 6) + _pt(4, 18) + _pt(20, 18)),
    "Sketcher_CreateCircle": '<circle cx="12" cy="12" r="8"/>' + _pt(12, 12),
    "Sketcher_CreateArc": '<path d="M4 17a9 9 0 0 1 16-6"/>' + _pt(4, 17) + _pt(20, 11),
    "Sketcher_CreateSlot": '<rect x="3" y="8" width="18" height="8" rx="4"/>' + _pt(7, 12) + _pt(17, 12),
    "Sketcher_CreateFillet": ('<path d="M5 21v-8a8 8 0 0 1 8-8h8" stroke-opacity=".35"/>'
                              '<path d="M5 13a8 8 0 0 1 8-8" stroke="A"/>'),
    "Sketcher_Trimming": ('<circle cx="6" cy="6" r="2.5"/><circle cx="6" cy="18" r="2.5"/>'
                          '<path d="M8 7.5L20 17M8 16.5L20 7" stroke="A"/>'),
    "Sketcher_ToggleConstruction": '<path d="M4 20L20 4" stroke="A" stroke-dasharray="2.5 2.5"/>',
    "Sketcher_CreateRegularPolygon": ('<path d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z"/>' + _pt(12, 12)),
    "Sketcher_Create3PointCircle": ('<circle cx="12" cy="12" r="8"/>'
                                    + _pt(4, 12) + _pt(17.7, 6.3) + _pt(17.7, 17.7)),
    "Sketcher_Create3PointArc": '<path d="M4 18a9 9 0 0 1 16 0"/>' + _pt(4, 18) + _pt(12, 9.5) + _pt(20, 18),
    "Sketcher_CreateEllipseByCenter": '<ellipse cx="12" cy="12" rx="9" ry="5.5"/>' + _pt(12, 12),
    "Sketcher_CreateBSpline": ('<path d="M3 17c4-12 8 8 11-2s5-6 7-8"/>'
                               '<path d="M3 17L8 5l6 9 7-8" stroke="A" stroke-opacity=".45" '
                               'stroke-dasharray="2 2"/>' + _pt(3, 17) + _pt(21, 6)),
    "Sketcher_CreatePoint": '<path d="M8 12h8M12 8v8" stroke-opacity=".45"/>' + _pt(12, 12),
    "Sketcher_CreateChamfer": ('<path d="M5 21V13l8-8h8" stroke-opacity=".35"/>'
                               '<path d="M5 13l8-8" stroke="A"/>'),
    "Sketcher_Offset": ('<rect x="7" y="7" width="10" height="10" rx="1"/>'
                        '<rect x="3" y="3" width="18" height="18" rx="3" stroke="A"/>'),
    "Sketcher_Extend": ('<path d="M3 21l8-8"/><path d="M11 13l5.5-5.5" stroke="A" stroke-dasharray="2.5 2"/>'
                        '<path d="M13 3l8 8"/>' + _pt(11, 13)),
    "Sketcher_Split": '<path d="M3 17L10 10M14 14l7-7"/>' + _pt(12, 12) + '<path d="M9 5l6 14" stroke="A"/>',
    "Sketcher_Projection": ('<path d="M4 6h10l6 6H10z" stroke-opacity=".55"/>'
                            '<path d="M7 21h12" stroke="A"/><path d="M8 12v6M16 12v6" stroke="A" '
                            'stroke-dasharray="2 2"/>'),
    "Sketcher_SwitchVirtualSpace": ('<path d="M4 12h16" stroke-opacity=".4"/>'
                                    '<path d="M2 12s4-6 10-6 10 6 10 6-4 6-10 6S2 12 2 12z" stroke="A"/>'
                                    '<circle cx="12" cy="12" r="2.5"/>'),
    # ---------- Esquisse : contraintes ----------
    "Sketcher_Dimension": ('<path d="M4 7v10M20 7v10"/>'
                           '<path d="M4 12h16M7 9.5L4 12l3 2.5M17 9.5l3 2.5-3 2.5" stroke="A"/>'),
    "Sketcher_ConstrainCoincidentUnified": ('<path d="M4 20l8-8M12 12l8-8" stroke-opacity=".5"/>'
                                            '<circle cx="12" cy="12" r="3" fill="A" stroke="none"/>'),
    "Sketcher_ConstrainHorizontal": '<path d="M4 12h16"/>' + _pt(4, 12) + _pt(20, 12),
    "Sketcher_ConstrainVertical": '<path d="M12 4v16"/>' + _pt(12, 4) + _pt(12, 20),
    "Sketcher_ConstrainParallel": '<path d="M5 18L13 4"/><path d="M11 20l8-14" stroke="A"/>',
    "Sketcher_ConstrainPerpendicular": '<path d="M4 20h16M10 20V4"/><path d="M10 16h4v4" stroke="A"/>',
    "Sketcher_ConstrainTangent": '<circle cx="12" cy="14" r="6"/><path d="M3 8h18" stroke="A"/>',
    "Sketcher_ConstrainEqual": '<path d="M5 9h14"/><path d="M5 15h14" stroke="A"/>',
    "Sketcher_ConstrainSymmetric": ('<path d="M12 3v18" stroke-dasharray="2 2"/>'
                                    + _pt(6, 12) + _pt(18, 12)),
    "Sketcher_ConstrainLock": ('<rect x="6" y="11" width="12" height="9" rx="2"/>'
                               '<path d="M9 11V8a3 3 0 0 1 6 0v3" stroke="A"/>'),
    "Sketcher_ViewSketch": ('<path d="M4 8V4h4M20 8V4h-4M4 16v4h4M20 16v4h-4"/>'
                            '<circle cx="12" cy="12" r="3" stroke="A"/>'),
    "Sketcher_LeaveSketch": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.8 2.8L16.5 9" stroke="A"/>',
}


def svg(nom, corps_couleur, accent):
    """Texte SVG complet d'une icône, ou None si l'icône n'existe pas."""
    corps = ICONES.get(nom)
    if corps is None:
        return None
    corps = corps.replace('"C"', f'"{corps_couleur}"').replace('"A"', f'"{accent}"')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
            f'stroke="{corps_couleur}" stroke-width="1.7" stroke-linecap="round" '
            f'stroke-linejoin="round">{corps}</svg>')


def _pixmaps(texte, tailles):
    from PySide import QtSvg
    rendu = QtSvg.QSvgRenderer(QtCore.QByteArray(texte.encode("utf-8")))
    for t in tailles:
        image = QtGui.QImage(t, t, QtGui.QImage.Format_ARGB32_Premultiplied)
        image.fill(QtCore.Qt.transparent)
        peintre = QtGui.QPainter(image)
        peintre.setRenderHint(QtGui.QPainter.Antialiasing)
        rendu.render(peintre)
        peintre.end()
        yield QtGui.QPixmap.fromImage(image)


_cache = {}


def icone(nom, couleurs, tailles=(16, 22, 32, 36, 44, 64, 72)):
    """QIcon à deux états : normal (corps gris + accent) et survol (QIcon.Active,
    utilisé par les boutons du ruban et l'élément surligné des menus). Rendu net aux
    tailles du ruban (22 et 36 px) et au double pour les écrans Retina (44 et 72 px).
    couleurs : dict avec corps, accent, corps_survol, accent_survol."""
    cle = (nom, tuple(sorted(couleurs.items())))
    if cle in _cache:
        return _cache[cle]
    normal = svg(nom, couleurs["corps"], couleurs["accent"])
    if normal is None:
        return None
    survol = svg(nom, couleurs["corps_survol"], couleurs["accent_survol"])
    resultat = QtGui.QIcon()
    for pm in _pixmaps(normal, tailles):
        resultat.addPixmap(pm, QtGui.QIcon.Normal)
    for pm in _pixmaps(survol, tailles):
        resultat.addPixmap(pm, QtGui.QIcon.Active)
        resultat.addPixmap(pm, QtGui.QIcon.Selected)
    _cache[cle] = resultat
    return resultat
