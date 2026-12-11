# -*- coding: utf-8 -*-
# Réglages de dmgbuild (https://github.com/dmgbuild/dmgbuild) pour l'image disque de FastCad.
# dmgbuild écrit lui-même la mise en page du Finder (.DS_Store) : pas d'AppleScript,
# donc fiable sur une machine d'intégration continue sans session graphique.
# Variables reçues par « -D cle=valeur » : app, fond, icone_volume.
import os

application = defines["app"]                 # noqa: F821 (fourni par dmgbuild)
nom_app = os.path.basename(application)

format = "ULMO"                               # LZMA : image la plus petite (macOS 10.15+)
files = [application]
symlinks = {"Applications": "/Applications"}
hide_extensions = [nom_app]
icon = defines.get("icone_volume")            # noqa: F821

background = defines["fond"]                  # noqa: F821 (TIFF 1x + 2x, Retina)
window_rect = ((200, 140), (660, 400))
default_view = "icon-view"
show_status_bar = False
show_tab_view = False
show_toolbar = False
show_pathbar = False
show_sidebar = False
icon_size = 128
text_size = 13
icon_locations = {
    nom_app: (165, 190),
    "Applications": (495, 190),
}
