# -*- coding: utf-8 -*-
# Effets natifs macOS pour FastCad, via l'API Objective-C (ctypes, sans dépendance) :
#   - apparence sombre du système (menus natifs, dialogues de fichiers, barres)
#   - barre de titre intégrée au ruban (fenêtre « plein contenu »)
#   - verre dépoli (NSVisualEffectView) derrière la fenêtre
# Chaque étape est protégée : en cas d'échec, FastCad continue avec un fond opaque.
# Sans effet sur Linux et Windows.

import ctypes
import ctypes.util
import sys

import FreeCAD as App
from PySide import QtCore

EST_MAC = sys.platform == "darwin"

# Constantes AppKit
NS_FULL_SIZE_CONTENT_VIEW = 1 << 15
NS_TITLE_HIDDEN = 1
NS_WINDOW_BELOW = -1
NS_VIEW_WIDTH_SIZABLE = 2
NS_VIEW_HEIGHT_SIZABLE = 16
NS_BLENDING_BEHIND_WINDOW = 0
NS_EFFECT_STATE_ACTIVE = 1
MATERIAUX = {"barre_laterale": 7, "fenetre": 21, "titre": 3, "hud": 13}


class _NSRect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double),
                ("w", ctypes.c_double), ("h", ctypes.c_double)]


_objc = None


def _runtime():
    global _objc
    if _objc is None:
        _objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        ctypes.cdll.LoadLibrary(ctypes.util.find_library("AppKit"))
        _objc.objc_getClass.restype = ctypes.c_void_p
        _objc.objc_getClass.argtypes = [ctypes.c_char_p]
        _objc.sel_registerName.restype = ctypes.c_void_p
        _objc.sel_registerName.argtypes = [ctypes.c_char_p]
    return _objc


def _classe(nom):
    return _runtime().objc_getClass(nom.encode())


def _msg(obj, selecteur, *args, restype=ctypes.c_void_p, argtypes=()):
    """objc_msgSend typé (obligatoire sur Apple Silicon : pas d'appel variadique)."""
    rt = _runtime()
    proto = ctypes.CFUNCTYPE(restype, ctypes.c_void_p, ctypes.c_void_p, *argtypes)
    fonction = ctypes.cast(rt.objc_msgSend, proto)
    return fonction(obj, rt.sel_registerName(selecteur.encode()), *args)


def _nsstring(texte):
    return _msg(_classe("NSString"), "stringWithUTF8String:", texte.encode("utf-8"),
                argtypes=[ctypes.c_char_p])


def _journal(message):
    App.Console.PrintLog(f"FastCad macOS : {message}\n")


# ---------------------------------------------------------------------------
# Étape 1 (avant l'affichage de la fenêtre) : fenêtre principale translucide
# ---------------------------------------------------------------------------

def preparer_fenetre(mw, verre):
    """À appeler avant que la fenêtre ne soit créée : Qt ne peut rendre une fenêtre
    translucide qu'à sa création."""
    if not (EST_MAC and verre):
        return
    try:
        if not mw.testAttribute(QtCore.Qt.WA_WState_Created):
            mw.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
            _journal("fenêtre préparée en translucide")
    except Exception as exc:
        _journal(f"préparation impossible : {exc}")


# ---------------------------------------------------------------------------
# Étape 2 (fenêtre affichée) : apparence, barre de titre, verre dépoli
# ---------------------------------------------------------------------------

def appliquer(mw, sombre=True, titre_integre=True, verre=True, materiau="barre_laterale"):
    """Renvoie un dict indiquant ce qui a réellement été appliqué."""
    etat = {"apparence": False, "titre": False, "verre": False}
    if not EST_MAC:
        return etat
    try:
        vue = ctypes.c_void_p(int(mw.winId()))
        fenetre = _msg(vue, "window")
        if not fenetre:
            return etat
    except Exception as exc:
        _journal(f"fenêtre native introuvable : {exc}")
        return etat

    # Apparence sombre (ou claire) pour toute l'application
    try:
        nom = "NSAppearanceNameDarkAqua" if sombre else "NSAppearanceNameAqua"
        apparence = _msg(_classe("NSAppearance"), "appearanceNamed:", _nsstring(nom),
                         argtypes=[ctypes.c_void_p])
        app = _msg(_classe("NSApplication"), "sharedApplication")
        _msg(app, "setAppearance:", apparence, restype=None, argtypes=[ctypes.c_void_p])
        etat["apparence"] = True
    except Exception as exc:
        _journal(f"apparence : {exc}")

    # Barre de titre fondue dans le ruban
    if titre_integre:
        try:
            _msg(fenetre, "setTitlebarAppearsTransparent:", True, restype=None,
                 argtypes=[ctypes.c_bool])
            _msg(fenetre, "setTitleVisibility:", NS_TITLE_HIDDEN, restype=None,
                 argtypes=[ctypes.c_long])
            masque = _msg(fenetre, "styleMask", restype=ctypes.c_ulong)
            _msg(fenetre, "setStyleMask:", masque | NS_FULL_SIZE_CONTENT_VIEW, restype=None,
                 argtypes=[ctypes.c_ulong])
            etat["titre"] = True
        except Exception as exc:
            _journal(f"barre de titre : {exc}")

    # Verre dépoli derrière la fenêtre (seulement si Qt a pu la rendre translucide)
    if verre and mw.testAttribute(QtCore.Qt.WA_TranslucentBackground):
        try:
            cadre = _msg(vue, "superview")
            bornes = _msg(cadre, "bounds", restype=_NSRect)
            effet = _msg(_msg(_classe("NSVisualEffectView"), "alloc"), "initWithFrame:", bornes,
                         argtypes=[_NSRect])
            _msg(effet, "setAutoresizingMask:", NS_VIEW_WIDTH_SIZABLE | NS_VIEW_HEIGHT_SIZABLE,
                 restype=None, argtypes=[ctypes.c_ulong])
            _msg(effet, "setBlendingMode:", NS_BLENDING_BEHIND_WINDOW, restype=None,
                 argtypes=[ctypes.c_long])
            _msg(effet, "setMaterial:", MATERIAUX.get(materiau, 7), restype=None,
                 argtypes=[ctypes.c_long])
            _msg(effet, "setState:", NS_EFFECT_STATE_ACTIVE, restype=None,
                 argtypes=[ctypes.c_long])
            _msg(cadre, "addSubview:positioned:relativeTo:", effet, NS_WINDOW_BELOW, vue,
                 restype=None, argtypes=[ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p])
            _msg(fenetre, "setOpaque:", False, restype=None, argtypes=[ctypes.c_bool])
            transparent = _msg(_classe("NSColor"), "clearColor")
            _msg(fenetre, "setBackgroundColor:", transparent, restype=None,
                 argtypes=[ctypes.c_void_p])
            etat["verre"] = True
        except Exception as exc:
            _journal(f"verre dépoli : {exc}")
    _journal(f"état {etat}")
    return etat
