# Tests de la partie réseau de fastcad_maj contre un faux GitHub local.
# Lancement : python3 tests/maj_reseau_test.py (sans FreeCAD).
import hashlib, http.server, json, os, sys, tempfile, threading, types

# PySide factice (seule la partie réseau est testée ici)
qt = types.ModuleType("PySide")
class _O:
    def __init__(self, *a, **k): pass
qt.QtCore = types.SimpleNamespace(QObject=_O, Signal=lambda *a: None)
qt.QtGui = types.SimpleNamespace()
sys.modules["PySide"] = qt

PORT = 8765
os.environ["FASTCAD_API"] = f"http://127.0.0.1:{PORT}"
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Mod", "FastCad"))
import fastcad_maj as M

DMG = os.urandom(3_000_000)
SHA = hashlib.sha256(DMG).hexdigest()
ETAT = {"mode": "ok", "requetes": 0}

def release(dmg=True, digest=True, taille=len(DMG)):
    a = [{"name": "FastCad-0.4.0-arm64.dmg", "size": taille,
          "browser_download_url": f"http://127.0.0.1:{PORT}/dl/FastCad-0.4.0-arm64.dmg"}]
    if digest: a[0]["digest"] = "sha256:" + SHA
    a.insert(0, {"name": "notes.txt", "size": 3, "browser_download_url": "x"})
    return {"tag_name": "v0.4.0", "html_url": "https://github.com/robin/fastcad/releases/tag/v0.4.0",
            "published_at": "2026-12-09T10:00:00Z", "body": "- Déplacer interactif",
            "assets": a if dmg else a[:1]}

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        ETAT["requetes"] += 1
        m = ETAT["mode"]
        if self.path.startswith("/repos/"):
            if m == "404": return self.send_error(404)
            if m == "403": return self.send_error(403)
            if m == "json": corps = b"<html>"
            else: corps = json.dumps(release(dmg=(m != "sansdmg"), digest=(m != "sansdigest"),
                                             taille=len(DMG) + (1 if m == "taille" else 0))).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(corps))); self.end_headers()
            self.wfile.write(corps); return
        if self.path.startswith("/dl/"):
            corps = DMG if m != "altere" else DMG[:-1] + b"\0"
            self.send_response(200); self.send_header("Content-Length", str(len(corps))); self.end_headers()
            try:
                self.wfile.write(corps)
            except (ConnectionError, BrokenPipeError):
                pass  # client qui annule : normal

srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

R = []
def check(n, c, i=""): R.append((n, bool(c), i))

# Versions
check("v0.4.0 > 0.3.9", M.plus_recente("v0.4.0", "0.3.9"))
check("0.10.0 > 0.9.0 (numérique)", M.plus_recente("0.10.0", "0.9.0"))
check("égales -> non", not M.plus_recente("0.4.0", "0.4"))
check("plus ancienne -> non", not M.plus_recente("0.3.0", "0.4.0"))
check("finale > bêta", M.plus_recente("0.4.0", "0.4.0-beta"))
check("bêta < finale", not M.plus_recente("0.4.0-beta.1", "0.4.0"))
check("dev locale -> proposée", M.plus_recente("0.1.0", "dev"))
check("tag illisible -> non", not M.plus_recente("nightly", "0.1.0"))

# Interrogation
info = M.interroger("robin/fastcad")
check("version lue", info["version"] == "0.4.0", info["version"])
check("bonne image choisie", info["nom"].endswith(".dmg"), info["nom"])
check("empreinte lue", info["sha256"] == SHA)
check("date", info["date"] == "2026-12-09")
for mode, attendu in [("404", "Aucune version"), ("403", "limite"), ("sansdmg", "image disque"),
                      ("json", "illisible")]:
    ETAT["mode"] = mode
    try: M.interroger("robin/fastcad"); check(f"erreur {mode}", False)
    except M.ErreurMaj as e: check(f"erreur {mode} expliquée", attendu in str(e), str(e))
try: M.interroger(""); check("dépôt vide", False)
except M.ErreurMaj as e: check("dépôt vide refusé", "aucun dépôt" in str(e), str(e))
try: M.interroger("robin/fastcad; rm -rf"); check("dépôt invalide", False)
except M.ErreurMaj: check("dépôt invalide refusé", True)

# Téléchargement
ETAT["mode"] = "ok"
vus = []
p = M.telecharger(info, lambda lu, t: vus.append((lu, t)))
check("fichier téléchargé intact", open(p, "rb").read() == DMG)
check("progression monotone jusqu'au total", vus and vus[-1][0] == len(DMG) and all(a[0] <= b[0] for a, b in zip(vus, vus[1:])))
check("pas de .part restant", not any(n.endswith(".part") for n in os.listdir(M.dossier_telechargements())))
n0 = ETAT["requetes"]; p2 = M.telecharger(info)
check("image en cache réutilisée sans réseau", p2 == p and ETAT["requetes"] == n0)

os.remove(p); ETAT["mode"] = "altere"
try: M.telecharger(info); check("altéré détecté", False)
except M.ErreurMaj as e: check("image altérée refusée", "altéré" in str(e), str(e))
check("image altérée supprimée", not os.listdir(M.dossier_telechargements()))

ETAT["mode"] = "ok"
try: M.telecharger(info, annule=lambda: True); check("annulation", False)
except M.Annule: check("annulation propre", not os.listdir(M.dossier_telechargements()))

ETAT["mode"] = "sansdigest"; info2 = M.interroger("robin/fastcad")
check("sans empreinte : taille seule", info2["sha256"] == "" and M.telecharger(info2))
# Ancienne image nettoyée quand une nouvelle arrive
vieux = os.path.join(M.dossier_telechargements(), "FastCad-0.3.0-arm64.dmg"); open(vieux, "wb").write(b"x")
os.remove(M.telecharger(info2)) if False else None
M.vider_cache(); M.telecharger(info2); open(vieux, "wb").write(b"x")
info3 = dict(info2, nom="FastCad-0.4.1-arm64.dmg"); M.telecharger(info3)
check("ancienne image effacée", not os.path.exists(vieux))

srv.shutdown()
# Serveur coupé
try: M.interroger("robin/fastcad", delai=2); check("hors ligne", False)
except M.ErreurMaj as e: check("hors ligne expliqué", "connexion" in str(e), str(e))

ok = sum(1 for r in R if r[1])
for n, c, i in R: print(("OK    " if c else "ECHEC ") + n + ("" if c else "  " + i))
print(f"{ok}/{len(R)}")
sys.exit(0 if ok == len(R) else 1)
