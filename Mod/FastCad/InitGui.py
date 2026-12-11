# -*- coding: utf-8 -*-
# Atelier unique de FastCad : il retire toute l'interface de base de FreeCAD et ne montre
# que ce qui est déclaré dans fastcad_config.py.
# FreeCAD exécute ce fichier dans un espace de noms particulier :
# tout est importé à l'intérieur des méthodes.


class FastCadWorkbench(Workbench):  # noqa: F821 (classe fournie par FreeCAD)
    MenuText = "FastCad"
    ToolTip = "CAO rapide"

    def __init__(self):
        import os
        import fastcad_config
        dossier = os.path.dirname(os.path.abspath(fastcad_config.__file__))
        self.__class__.Icon = os.path.join(dossier, "FastCad.svg")

    def Initialize(self):
        import PartGui  # noqa: F401 (import et export de formats CAO)
        import SketcherGui  # noqa: F401 (commandes d'esquisse)
        import concept_commands  # noqa: F401 (outils Conception)
        import fastcad_commands  # noqa: F401 (outils FastCad)
        import fastcad_maj
        fastcad_maj.enregistrer()  # « Rechercher une mise à jour… » (menu Fichier)
        import fastcad_config as C
        import fastcad_interface as I
        # 1. Retirer tous les menus et barres d'outils de base.
        #    Exception : FreeCAD plante si le menu « &Help » n'existe plus ;
        #    il reste dans la structure et fastcad_interface le masque à l'écran.
        for menu in self.listMenus():
            if menu != "&Help":
                self.removeMenu(menu)
        for barre in self.listToolbars():
            self.removeToolbar(barre)
        # 2. Menus déclarés (le ruban est construit à l'activation)
        for nom, commandes in C.MENUS.items():
            self.appendMenu(nom, commandes)
        # Menu jamais affiché : il oblige FreeCAD à créer les actions de toutes les
        # commandes du ruban, du clic droit et de l'esquisse (sinon elles n'existent pas).
        internes = list(C.MENU_INTERNE)
        for _, groupes in C.RUBAN + [C.RUBAN_ESQUISSE]:
            for _, cmds in groupes:
                for n, _ in cmds:
                    if n not in internes and n not in I.GROUPES:
                        internes.append(n)
        for n in I.GROUPES.get("Concept_Selectionner", []):
            if n not in internes:
                internes.append(n)
        for liste in C.CLIC_DROIT.values():
            for n in liste:
                if n != "Separator" and n not in internes:
                    internes.append(n)
        self.appendMenu("FastCadInterne", internes)
        import fastcad_outils
        fastcad_outils.installer()
        I.appliquer_raccourcis()

    def ContextMenu(self, recipient):
        import fastcad_interface as I
        if recipient in ("View", "Tree"):
            self.appendContextMenu("", I.contenu_clic_droit())

    def Activated(self):
        import fastcad_interface as I
        I.appliquer()
        I.appliquer_plus_tard()  # après la fin du démarrage

    def Deactivated(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(FastCadWorkbench())  # noqa: F821

import fastcad_interface  # noqa: E402
fastcad_interface.preparer_demarrage()

try:  # vérification discrète des mises à jour (jamais bloquante au démarrage)
    import fastcad_maj  # noqa: E402
    fastcad_maj.planifier()
except Exception as _exc:
    FreeCAD.Console.PrintLog(f"FastCad : mises à jour indisponibles : {_exc}\n")  # noqa: F821
