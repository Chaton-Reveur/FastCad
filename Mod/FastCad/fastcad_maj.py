# -*- coding: utf-8 -*-
# Mises à jour de FastCad à partir des publications (« Releases ») GitHub.
#
# Principe : chaque publication du dépôt contient une image disque FastCad-x.y.z.dmg.
# FastCad interroge l'API GitHub, télécharge l'image (sans attribut de quarantaine,
# donc sans alerte Gatekeeper), l'ouvre dans le Finder et propose de quitter :
# il ne reste qu'à glisser FastCad sur Applications.
#
# La partie réseau (interroger, telecharger) ne dépend ni de Qt ni de FreeCAD :
# elle est testable seule. L'interface est en bas du fichier.

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

API = os.environ.get("FASTCAD_API", "https://api.github.com")
AGENT = "FastCad-mise-a-jour"
CURL = "/usr/bin/curl"
PARAMS = "User parameter:BaseApp/Preferences/FastCad"


class ErreurMaj(Exception):
    """Erreur expliquée à l'utilisateur."""


class Annule(Exception):
    """Téléchargement interrompu par l'utilisateur."""


# ---------------------------------------------------------------------------
# Versions
# ---------------------------------------------------------------------------

def version_tuple(texte):
    """« v0.4.2 » -> (0, 4, 2, 1). Une pré-version (« 0.4.2-beta ») vaut (0, 4, 2, 0),
    donc moins qu'une version finale. Texte sans numéro (« dev ») -> ()."""
    texte = (texte or "").strip().lstrip("vV")
    m = re.match(r"\d+(?:\.\d+)*", texte)
    if not m:
        return ()
    nums = [int(x) for x in m.group(0).split(".")]
    nums += [0] * (3 - len(nums))
    finale = 0 if texte[m.end():].startswith("-") else 1
    return tuple(nums) + (finale,)


def plus_recente(distante, locale):
    """Vrai si la version publiée est plus récente que la version installée.
    Une version de développement (« dev ») est toujours considérée comme ancienne."""
    d, l = version_tuple(distante), version_tuple(locale)
    if not d:
        return False
    return not l or d > l


def version_locale():
    import fastcad_version
    return fastcad_version.VERSION


def depot_configure():
    import fastcad_config
    import fastcad_version
    reglage = getattr(fastcad_config, "MISE_A_JOUR", {}) or {}
    return (reglage.get("depot") or fastcad_version.DEPOT or "").strip()


# ---------------------------------------------------------------------------
# Réseau (urllib ; repli sur curl si le Python embarqué n'a pas les certificats)
# ---------------------------------------------------------------------------

def _erreur_certificat(exc):
    return "CERTIFICATE" in str(getattr(exc, "reason", exc)).upper()


def _curl_disponible():
    return os.path.exists(CURL)


def _lire_json(url, delai=10):
    entetes = {"User-Agent": AGENT, "Accept": "application/vnd.github+json"}
    try:
        req = urllib.request.Request(url, headers=entetes)
        with urllib.request.urlopen(req, timeout=delai) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ErreurMaj("Aucune version publiée sur ce dépôt GitHub "
                            "(ou dépôt privé : il doit être public).")
        if exc.code in (403, 429):
            raise ErreurMaj("GitHub limite temporairement les vérifications. "
                            "Réessaie dans une heure.")
        raise ErreurMaj(f"GitHub a répondu par une erreur {exc.code}.")
    except (urllib.error.URLError, OSError) as exc:
        if _erreur_certificat(exc) and _curl_disponible():
            cmd = [CURL, "-fsSL", "--max-time", str(delai)]
            for k, v in entetes.items():
                cmd += ["-H", f"{k}: {v}"]
            try:
                sortie = subprocess.run(cmd + [url], capture_output=True, check=True,
                                        timeout=delai + 5).stdout
                return json.loads(sortie.decode("utf-8"))
            except Exception:
                pass
        raise ErreurMaj("Impossible de joindre GitHub. Vérifie la connexion à Internet.")
    except ValueError:
        raise ErreurMaj("Réponse de GitHub illisible.")


def interroger(depot, delai=10):
    """Dernière publication du dépôt : version, image disque et notes de version."""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", depot or ""):
        raise ErreurMaj("Cette copie de FastCad n'est reliée à aucun dépôt GitHub.")
    d = _lire_json(f"{API}/repos/{depot}/releases/latest", delai)
    tag = d.get("tag_name") or ""
    image = None
    for a in d.get("assets") or []:
        nom = (a.get("name") or "").lower()
        if nom.startswith("fastcad") and nom.endswith(".dmg"):
            image = a
            break
    if image is None:
        raise ErreurMaj(f"La version {tag or '?'} publiée ne contient pas d'image disque (.dmg). "
                        "Elle est peut-être encore en cours de construction.")
    empreinte = image.get("digest") or ""
    return {
        "version": tag.lstrip("vV"),
        "tag": tag,
        "nom": image["name"],
        "url": image["browser_download_url"],
        "taille": int(image.get("size") or 0),
        "sha256": empreinte[7:].lower() if empreinte.startswith("sha256:") else "",
        "notes": d.get("body") or "",
        "page": d.get("html_url") or "",
        "date": (d.get("published_at") or "")[:10],
    }


def dossier_telechargements():
    if sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Caches/FastCad")
    else:
        base = os.path.expanduser("~/.cache/FastCad")
    return os.path.join(base, "Mises à jour")


def _conforme(chemin, info):
    if info.get("taille") and os.path.getsize(chemin) != info["taille"]:
        return False
    if info.get("sha256"):
        h = hashlib.sha256()
        with open(chemin, "rb") as f:
            for bloc in iter(lambda: f.read(1 << 20), b""):
                h.update(bloc)
        return h.hexdigest() == info["sha256"]
    return True


def _telecharger_urllib(url, partiel, total, progression, annule):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=30) as r, open(partiel, "wb") as f:
        total = int(r.headers.get("Content-Length") or total or 0)
        lu = 0
        while True:
            if annule():
                raise Annule()
            bloc = r.read(256 * 1024)
            if not bloc:
                break
            f.write(bloc)
            lu += len(bloc)
            progression(lu, total)


def _telecharger_curl(url, partiel, total, progression, annule):
    p = subprocess.Popen([CURL, "-fsSL", "-o", partiel, url],
                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    while p.poll() is None:
        if annule():
            p.kill()
            raise Annule()
        if os.path.exists(partiel):
            progression(os.path.getsize(partiel), total)
        time.sleep(0.2)
    if p.returncode != 0:
        raise ErreurMaj("Le téléchargement a échoué.")


def telecharger(info, progression=None, annule=None):
    """Télécharge l'image disque dans le cache, vérifie taille et empreinte SHA-256
    (publiée par GitHub), puis renvoie son chemin. Une image déjà téléchargée et
    conforme est réutilisée."""
    progression = progression or (lambda lu, total: None)
    annule = annule or (lambda: False)
    dossier = dossier_telechargements()
    os.makedirs(dossier, exist_ok=True)
    final = os.path.join(dossier, info["nom"])
    if os.path.isfile(final) and _conforme(final, info):
        progression(info.get("taille") or 1, info.get("taille") or 1)
        return final
    partiel = final + ".part"
    try:
        try:
            _telecharger_urllib(info["url"], partiel, info.get("taille"), progression, annule)
        except (urllib.error.URLError, OSError) as exc:
            if not (_erreur_certificat(exc) and _curl_disponible()):
                raise ErreurMaj("Le téléchargement a échoué. Vérifie la connexion à Internet.")
            _telecharger_curl(info["url"], partiel, info.get("taille"), progression, annule)
        if not _conforme(partiel, info):
            raise ErreurMaj("Le fichier téléchargé est incomplet ou altéré. Réessaie.")
        os.replace(partiel, final)
    finally:
        if os.path.exists(partiel):
            os.remove(partiel)
    # Ménage : seule l'image courante est gardée
    for nom in os.listdir(dossier):
        chemin = os.path.join(dossier, nom)
        if chemin != final and os.path.isfile(chemin):
            try:
                os.remove(chemin)
            except OSError:
                pass
    return final


def application_actuelle():
    """Chemin du FastCad.app en cours d'exécution (ou None hors d'une application Mac)."""
    try:
        import FreeCAD as App
        chemin = App.getHomePath()
    except Exception:
        chemin = sys.executable
    m = re.match(r"(.*?\.app)(/|$)", chemin or "")
    return m.group(1) if m else None


def ouvrir_image(chemin):
    """Ouvre l'image disque comme un double-clic : le Finder la monte et affiche
    la fenêtre « glisse FastCad sur Applications »."""
    if sys.platform == "darwin":
        subprocess.Popen(["open", chemin])
    else:
        print(f"FastCad : image disque prête : {chemin}")


def ejecter_anciennes_images():
    """Démonte les volumes d'installation FastCad restés ouverts après une mise à jour."""
    if sys.platform != "darwin" or not os.path.isdir("/Volumes"):
        return
    ici = application_actuelle() or ""
    for nom in os.listdir("/Volumes"):
        vol = os.path.join("/Volumes", nom)
        if nom.startswith("FastCad") and os.path.isdir(os.path.join(vol, "FastCad.app")) \
                and not ici.startswith(vol + "/"):
            subprocess.Popen(["hdiutil", "detach", "-quiet", vol],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def vider_cache():
    shutil.rmtree(dossier_telechargements(), ignore_errors=True)


# ---------------------------------------------------------------------------
# Interface (Qt, FreeCAD)
# ---------------------------------------------------------------------------

from PySide import QtCore, QtGui  # noqa: E402

_en_cours = False
_ponts = set()


class _Pont(QtCore.QObject):
    """Ramène dans le fil principal le résultat d'un travail fait en arrière-plan."""
    fini = QtCore.Signal(object, object)
    avance = QtCore.Signal(object, object)

    def __init__(self, quand_fini, quand_avance=None):
        super().__init__()
        self._quand_fini = quand_fini
        self._quand_avance = quand_avance
        self.fini.connect(self._sur_fini)
        self.avance.connect(self._sur_avance)

    def _sur_fini(self, resultat, erreur):
        _ponts.discard(self)
        self._quand_fini(resultat, erreur)

    def _sur_avance(self, lu, total):
        if self._quand_avance is not None:
            self._quand_avance(lu, total)


def en_arriere_plan(travail, quand_fini, quand_avance=None):
    """travail(pont) tourne dans un fil séparé ; quand_fini(resultat, erreur) est
    appelé ensuite dans le fil de l'interface."""
    pont = _Pont(quand_fini, quand_avance)
    _ponts.add(pont)

    def executer():
        try:
            r = travail(pont)
        except Exception as exc:
            pont.fini.emit(None, exc)
        else:
            pont.fini.emit(r, None)

    threading.Thread(target=executer, name="FastCad-maj", daemon=True).start()
    return pont


def _params():
    import FreeCAD as App
    return App.ParamGet(PARAMS)


def _fenetre():
    import FreeCADGui as Gui
    return Gui.getMainWindow()


def _texte_erreur(exc):
    if isinstance(exc, ErreurMaj):
        return str(exc)
    return f"Erreur inattendue : {exc}"


def _elargir(boite, largeur=460):
    """Largeur minimale d'une QMessageBox (sinon le texte s'enroule sur une colonne étroite)."""
    grille = boite.layout()
    if grille is not None:
        grille.addItem(QtGui.QSpacerItem(largeur, 0, QtGui.QSizePolicy.Minimum,
                                         QtGui.QSizePolicy.Expanding),
                       grille.rowCount(), 0, 1, grille.columnCount())


def _nouveautes(notes, lignes_max=10):
    """Notes de version (Markdown simple) en HTML court, sans dépendre des traductions
    de Qt (le bouton « Show Details… » resterait en anglais)."""
    import html
    lignes = [l.strip() for l in (notes or "").splitlines() if l.strip()]
    lignes = [l for l in lignes
              if not l.startswith(("#", "**Installation", "**Full Changelog", "Depuis FastCad",
                                   "Basé sur"))]
    # « Correction du menu by @robin in https://github.com/… » -> « Correction du menu »
    lignes = [re.sub(r"\s+by @\S+(\s+in\s+\S+)?$", "", l) for l in lignes]
    if not lignes:
        return ""
    coupe = len(lignes) > lignes_max
    rendu = []
    for l in lignes[:lignes_max]:
        l = html.escape(l.lstrip("-*• ").replace("**", ""))
        rendu.append(f"• {l}")
    if coupe:
        rendu.append("…")
    return "<br><br><b>Nouveautés</b><br>" + "<br>".join(rendu)


def verifier(manuel=True):
    """Point d'entrée : vérifie la dernière version publiée."""
    global _en_cours
    if _en_cours:
        return
    depot = depot_configure()
    if not depot:
        if manuel:
            QtGui.QMessageBox.information(
                _fenetre(), "Mise à jour",
                "Cette copie de FastCad n'est reliée à aucun dépôt GitHub "
                "(version de développement).\n\n"
                "Les copies installées depuis une image disque publiée le sont automatiquement.")
        return
    _en_cours = True
    attente = None
    if manuel:
        attente = QtGui.QProgressDialog("Recherche d'une mise à jour…", "Annuler", 0, 0, _fenetre())
        attente.setWindowTitle("Mise à jour")
        attente.setMinimumDuration(400)
        attente.setAutoClose(False)
        attente.setValue(0)

    def fini(info, erreur):
        global _en_cours
        _en_cours = False
        if attente is not None:
            annule = attente.wasCanceled()
            attente.close()
            if annule:
                return
        _apres_verification(info, erreur, manuel)

    en_arriere_plan(lambda pont: interroger(depot), fini)


def _apres_verification(info, erreur, manuel):
    import FreeCAD as App
    if erreur is not None:
        App.Console.PrintLog(f"FastCad : vérification de mise à jour : {erreur}\n")
        if manuel:
            QtGui.QMessageBox.warning(_fenetre(), "Mise à jour", _texte_erreur(erreur))
        return
    _params().SetFloat("DerniereVerification", time.time())
    locale = version_locale()
    if not plus_recente(info["version"], locale):
        if manuel:
            QtGui.QMessageBox.information(
                _fenetre(), "Mise à jour",
                f"FastCad {locale} est à jour.\n\nDernière version publiée : "
                f"{info['version']} ({info['date']}).")
        return
    if not manuel and _params().GetString("VersionIgnoree", "") == info["version"]:
        return
    proposer(info, manuel)


def proposer(info, manuel=True):
    import html
    locale = version_locale()
    boite = QtGui.QMessageBox(_fenetre())
    boite.setWindowTitle("Mise à jour disponible")
    boite.setIcon(QtGui.QMessageBox.Information)
    boite.setTextFormat(QtCore.Qt.RichText)
    taille = f"{info['taille'] / 1e6:.0f} Mo" if info.get("taille") else "taille inconnue"
    boite.setText(f"<b>FastCad {html.escape(info['version'])}</b> est disponible.")
    boite.setInformativeText(
        f"Version installée : {html.escape(locale)}<br>"
        f"Publiée le {html.escape(info['date'] or '?')}, image disque de {taille}."
        + _nouveautes(info.get("notes")))
    _elargir(boite)
    oui = boite.addButton("Télécharger", QtGui.QMessageBox.AcceptRole)
    boite.addButton("Plus tard", QtGui.QMessageBox.RejectRole)
    ignorer = None
    if not manuel:
        ignorer = boite.addButton("Ignorer cette version", QtGui.QMessageBox.DestructiveRole)
    boite.setDefaultButton(oui)
    boite.exec_()
    choix = boite.clickedButton()
    if choix is oui:
        lancer_telechargement(info)
    elif ignorer is not None and choix is ignorer:
        _params().SetString("VersionIgnoree", info["version"])


def lancer_telechargement(info):
    global _en_cours
    _en_cours = True
    barre = QtGui.QProgressDialog(f"Téléchargement de FastCad {info['version']}…",
                                  "Annuler", 0, 1000, _fenetre())
    barre.setWindowTitle("Mise à jour")
    barre.setMinimumDuration(0)
    barre.setAutoClose(False)
    barre.setAutoReset(False)
    barre.setValue(0)
    drapeau = {"annule": False}
    barre.canceled.connect(lambda: drapeau.__setitem__("annule", True))

    def avance(lu, total):
        if total:
            barre.setValue(min(1000, int(1000 * lu / total)))
            barre.setLabelText(f"Téléchargement de FastCad {info['version']}…  "
                               f"{lu / 1e6:.0f} / {total / 1e6:.0f} Mo")

    def travail(pont):
        dernier = [0.0]

        def progression(lu, total):
            maintenant = time.monotonic()
            if maintenant - dernier[0] > 0.1 or lu >= total:
                dernier[0] = maintenant
                pont.avance.emit(lu, total)

        return telecharger(info, progression, lambda: drapeau["annule"])

    def fini(chemin, erreur):
        global _en_cours
        _en_cours = False
        barre.close()
        if isinstance(erreur, Annule):
            return
        if erreur is not None:
            QtGui.QMessageBox.warning(_fenetre(), "Mise à jour", _texte_erreur(erreur))
            return
        installer(chemin, info)

    en_arriere_plan(travail, fini, avance)


def installer(chemin, info):
    """Ouvre l'image disque puis propose de quitter FastCad pour la remplacer."""
    ouvrir_image(chemin)
    ici = application_actuelle()
    note = ""
    if ici and os.path.dirname(ici) != "/Applications":
        note = (f"<br><br>Ta version actuelle est dans <i>{ici}</i> : la nouvelle ira "
                "dans Applications. Mets ensuite l'ancienne à la corbeille.")
    boite = QtGui.QMessageBox(_fenetre())
    boite.setWindowTitle("Installer la mise à jour")
    boite.setIcon(QtGui.QMessageBox.Information)
    boite.setTextFormat(QtCore.Qt.RichText)
    boite.setText(f"<b>FastCad {info['version']}</b> est prêt à être installé.")
    boite.setInformativeText(
        "La fenêtre d'installation vient de s'ouvrir dans le Finder.<br><br>"
        "1. Quitte FastCad (bouton ci-dessous, tes documents te seront proposés à "
        "l'enregistrement).<br>"
        "2. Glisse <b>FastCad</b> sur <b>Applications</b> et choisis <b>Remplacer</b>.<br>"
        "3. Relance FastCad." + note)
    _elargir(boite)
    quitter = boite.addButton("Quitter FastCad", QtGui.QMessageBox.AcceptRole)
    boite.addButton("Plus tard", QtGui.QMessageBox.RejectRole)
    boite.setDefaultButton(quitter)
    boite.exec_()
    if boite.clickedButton() is quitter:
        QtCore.QTimer.singleShot(0, _fenetre().close)


# ---------------------------------------------------------------------------
# Au démarrage
# ---------------------------------------------------------------------------

def _verification_automatique(essai=0):
    # Pas de fenêtre par-dessus une autre fenêtre modale ou pendant un outil : on repousse.
    try:
        import fastcad_outils
        occupe = fastcad_outils.outil_actif() is not None
    except Exception:
        occupe = False
    if (QtGui.QApplication.activeModalWidget() is not None or occupe) and essai < 10:
        QtCore.QTimer.singleShot(30000, lambda: _verification_automatique(essai + 1))
        return
    verifier(manuel=False)


def planifier():
    """Appelé au démarrage : signale une mise à jour réussie, fait le ménage, puis
    programme une vérification discrète si la dernière date de plus de l'intervalle."""
    import FreeCAD as App
    import fastcad_config
    locale = version_locale()
    if not version_tuple(locale):
        return  # version de développement : pas de vérification automatique
    p = _params()
    precedente = p.GetString("DerniereVersionLancee", "")
    if precedente != locale:
        p.SetString("DerniereVersionLancee", locale)
        if precedente:
            App.Console.PrintMessage(f"FastCad : mis à jour de {precedente} vers {locale}.\n")
            vider_cache()
            QtCore.QTimer.singleShot(4000, ejecter_anciennes_images)
            QtCore.QTimer.singleShot(3000, lambda: _annoncer(precedente, locale))
    reglage = getattr(fastcad_config, "MISE_A_JOUR", {}) or {}
    if not reglage.get("verifier_au_demarrage", True) or not depot_configure():
        return
    ecart = time.time() - p.GetFloat("DerniereVerification", 0.0)
    if ecart < 3600 * float(reglage.get("intervalle_heures", 24)):
        return
    QtCore.QTimer.singleShot(8000, _verification_automatique)


def _annoncer(precedente, locale):
    try:
        import fastcad_outils
        fastcad_outils.message(f"FastCad est à jour : version {locale} (avant : {precedente}).",
                               erreur=False)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Commande du menu Fichier
# ---------------------------------------------------------------------------

class CommandeMiseAJour:
    def GetResources(self):
        icones = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
        return {"Pixmap": os.path.join(icones, "MiseAJour.svg"),
                "MenuText": "Rechercher une mise à jour…",
                "ToolTip": "Vérifie sur GitHub si une nouvelle version de FastCad est publiée "
                           "et l'installe en un glisser-déposer."}

    def IsActive(self):
        return not _en_cours

    def Activated(self):
        verifier(manuel=True)


def enregistrer():
    import FreeCADGui as Gui
    if "FastCad_MiseAJour" not in Gui.listCommands():
        Gui.addCommand("FastCad_MiseAJour", CommandeMiseAJour())
