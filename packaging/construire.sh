#!/bin/zsh
# =============================================================================
#  Construit FastCad.app et son image disque d'installation (FastCad-<version>.dmg).
#
#  Utilisé par GitHub Actions à chaque publication, et utilisable sur un Mac :
#    packaging/construire.sh --freecad-app /Applications/FreeCAD.app
#    packaging/construire.sh --freecad-dmg ~/Downloads/FreeCAD_1.1.3-macOS-arm64-py311.dmg \
#                            --version 0.4.0 --depot robin/fastcad
#
#  L'application produite est autonome : FreeCAD allégé + modules FastCad dans le
#  paquet, lanceur qui choisit le profil ~/Library/Application Support/FastCad.
# =============================================================================

set -e
setopt NULL_GLOB

ICI="${0:A:h}"
RACINE="${ICI:h}"
NOM="FastCad"
VERSION="dev"
DEPOT=""
SORTIE="$RACINE/dist"
FREECAD_APP=""
FREECAD_DMG=""
TESTER=0
SANS_DMG=0

MODULES_INUTILES=(AddonManager Assembly BIM CAM Fem Help Inspection OpenSCAD PartDesign
                  Plot Points ReverseEngineering Robot Spreadsheet Start Surface TechDraw
                  Test Tux Web)
MODULES_REQUIS=(Part Sketcher Import Mesh MeshPart Draft Material Measure Show)

etape() { print -P "%F{208}==>%f $1" }
erreur() { print -P "%F{red}Erreur :%f $1" >&2; exit 1 }

usage() {
  cat <<FIN
Usage : construire.sh (--freecad-app CHEMIN | --freecad-dmg CHEMIN) [options]
  --version X.Y.Z     version de FastCad (défaut : dev)
  --depot user/depot  dépôt GitHub des mises à jour (défaut : aucun)
  --sortie DOSSIER    dossier de sortie (défaut : dist/)
  --tester            lance les tests de géométrie avec le FreeCAD embarqué
  --sans-dmg          s'arrête à FastCad.app
FIN
  exit 1
}

while (( $# )); do
  case "$1" in
    --freecad-app) FREECAD_APP="$2"; shift 2 ;;
    --freecad-dmg) FREECAD_DMG="$2"; shift 2 ;;
    --version)     VERSION="${2#v}"; shift 2 ;;
    --depot)       DEPOT="$2"; shift 2 ;;
    --sortie)      SORTIE="$2"; shift 2 ;;
    --tester)      TESTER=1; shift ;;
    --sans-dmg)    SANS_DMG=1; shift ;;
    -h|--help)     usage ;;
    *)             erreur "option inconnue : $1" ;;
  esac
done
[[ -n "$FREECAD_APP$FREECAD_DMG" ]] || usage
[[ "$VERSION" == "dev" || "$VERSION" =~ '^[0-9]+(\.[0-9]+)*(-[0-9A-Za-z.]+)?$' ]] \
  || erreur "version invalide : $VERSION (attendu : 0.4.0 ou 0.4.0-beta.1)"
[[ -z "$DEPOT" || "$DEPOT" =~ '^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$' ]] || erreur "dépôt invalide : $DEPOT"

for outil in plutil codesign hdiutil clang sips iconutil ditto rsync; do
  command -v $outil >/dev/null || erreur "outil macOS manquant : $outil"
done

TRAVAIL="$(mktemp -d)"
MONTAGE=""
nettoyer() {
  if [[ -n "$MONTAGE" ]]; then hdiutil detach -quiet "$MONTAGE" 2>/dev/null || true; fi
  rm -rf "$TRAVAIL"
}
trap nettoyer EXIT

# --- 1. FreeCAD de départ ----------------------------------------------------------
if [[ -n "$FREECAD_DMG" ]]; then
  etape "Ouverture de l'image FreeCAD"
  [[ -f "$FREECAD_DMG" ]] || erreur "image introuvable : $FREECAD_DMG"
  MONTAGE="$TRAVAIL/freecad_monte"
  mkdir -p "$MONTAGE"
  # « echo Y » accepte une éventuelle licence affichée à l'ouverture
  echo Y | hdiutil attach -nobrowse -readonly -noautoopen -mountpoint "$MONTAGE" "$FREECAD_DMG" >/dev/null \
    || erreur "impossible d'ouvrir $FREECAD_DMG"
  FREECAD_APP=$(print -l "$MONTAGE"/*.app(N) | head -1)
  [[ -n "$FREECAD_APP" ]] || erreur "aucune application dans l'image FreeCAD"
fi
[[ -x "$FREECAD_APP/Contents/MacOS/FreeCAD" ]] || erreur "FreeCAD introuvable dans $FREECAD_APP"
# Version de FreeCAD : Info.plist, sinon le nom de l'image (FreeCAD_1.1.4-macOS-arm64-py311.dmg)
FC_VERSION=""
for cle in CFBundleShortVersionString CFBundleVersion; do
  [[ -n "$FC_VERSION" ]] || FC_VERSION=$(plutil -extract $cle raw -o - "$FREECAD_APP/Contents/Info.plist" 2>/dev/null || true)
done
if [[ -z "$FC_VERSION" && "${FREECAD_DMG:t}" =~ '^FreeCAD_([0-9][0-9.]*)' ]]; then
  FC_VERSION="${match[1]%.}"
fi
[[ -n "$FC_VERSION" ]] || FC_VERSION="?"
echo "    FreeCAD $FC_VERSION"

# --- 2. Copie allégée ---------------------------------------------------------------
APP="$TRAVAIL/$NOM.app"
etape "Copie de FreeCAD dans $NOM.app"
ditto "$FREECAD_APP" "$APP"
if [[ -n "$MONTAGE" ]]; then
  hdiutil detach -quiet "$MONTAGE" || true
  MONTAGE=""
fi

MOD=""
for candidat in "$APP/Contents/Resources/Mod" "$APP/Contents/share/Mod" "$APP/Contents/Mod"; do
  if [[ -d "$candidat/Part" ]]; then MOD="$candidat"; break; fi
done
[[ -n "$MOD" ]] || MOD=$(find "$APP/Contents" -maxdepth 4 -type d -name Mod -exec test -d "{}/Part" \; -print -quit)
[[ -n "$MOD" ]] || erreur "dossier des modules introuvable dans FreeCAD"
echo "    modules : ${MOD#$APP/}"

etape "Allègement"
for m in $MODULES_INUTILES; do
  if [[ -d "$MOD/$m" ]]; then rm -rf "$MOD/$m"; echo "    - $m"; fi
done
for m in $MODULES_REQUIS; do
  [[ -d "$MOD/$m" ]] || erreur "module requis absent : $m (version de FreeCAD inattendue)"
done

# --- 3. Modules FastCad dans le paquet ------------------------------------------------
etape "Modules FastCad $VERSION"
for m in FastCad Conception; do
  rsync -a --delete --exclude "__pycache__" --exclude ".DS_Store" "$RACINE/Mod/$m/" "$MOD/$m/"
done
cat > "$MOD/FastCad/fastcad_version.py" <<FIN
# -*- coding: utf-8 -*-
# Fichier généré par packaging/construire.sh : ne pas modifier.
VERSION = "$VERSION"
DEPOT = "$DEPOT"
FREECAD = "$FC_VERSION"
FIN

# --- 4. Lanceur -----------------------------------------------------------------------
etape "Lanceur"
clang -O2 -Wall -Werror -arch arm64 -mmacosx-version-min=11.0 \
  -o "$APP/Contents/MacOS/$NOM" "$ICI/lanceur.c"

# --- 5. Identité ------------------------------------------------------------------------
etape "Nom, icône, version"
ICONSET="$TRAVAIL/$NOM.iconset"
mkdir -p "$ICONSET"
for s in 16 32 128 256 512; do
  sips -z $s $s "$RACINE/FastCad.png" --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  sips -z $((s * 2)) $((s * 2)) "$RACINE/FastCad.png" --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/$NOM.icns"

PLIST="$APP/Contents/Info.plist"
VERSION_BUNDLE="${VERSION%%-*}"
[[ "$VERSION" == "dev" ]] && VERSION_BUNDLE="0.0.0"
plutil -replace CFBundleExecutable -string "$NOM" "$PLIST"
plutil -replace CFBundleName -string "$NOM" "$PLIST"
plutil -replace CFBundleDisplayName -string "$NOM" "$PLIST"
plutil -replace CFBundleIdentifier -string "perso.fastcad" "$PLIST"
plutil -replace CFBundleIconFile -string "$NOM.icns" "$PLIST"
plutil -replace CFBundleShortVersionString -string "$VERSION_BUNDLE" "$PLIST"
plutil -replace CFBundleVersion -string "$VERSION" "$PLIST"
plutil -replace NSHumanReadableCopyright -string "FastCad $VERSION, basé sur FreeCAD $FC_VERSION (LGPL)" "$PLIST"
for cle in CFBundleIconName CFBundleDocumentTypes UTExportedTypeDeclarations LSEnvironment; do
  plutil -remove $cle "$PLIST" 2>/dev/null || true   # pas d'associations de fichiers, pas d'ancien profil
done
plutil -lint "$PLIST" >/dev/null || erreur "Info.plist invalide"

# Licence de FreeCAD (LGPL) : visible à côté de FastCad
cp "$RACINE/packaging/A_PROPOS.txt" "$APP/Contents/Resources/A propos de FastCad.txt" 2>/dev/null || true

# --- 6. Précompilation Python ----------------------------------------------------------
# Tout est compilé maintenant (mode « hash non vérifié » : valide même si la date des
# fichiers change à la copie). Ainsi FastCad n'écrit jamais de .pyc dans son paquet,
# ce qui casserait la signature.
CMD=$(find "$APP/Contents" \( -name FreeCADCmd -o -name freecadcmd \) -type f -perm -u+x -print -quit)
if [[ -n "$CMD" ]]; then
  etape "Précompilation Python"
  cat > "$TRAVAIL/precompiler.py" <<FIN
import compileall, py_compile, sys
sys.dont_write_bytecode = False
# workers=1 : le Python embarqué ne peut pas lancer de processus fils (sys.executable
# désigne FreeCADCmd, pas un interpréteur Python)
ok = compileall.compile_dir("$APP/Contents", quiet=2, workers=1,
                            invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
open("$TRAVAIL/precompile.ok", "w").write("ok" if ok else "partiel")
FIN
  LC_ALL=en_US.UTF-8 FREECAD_USER_HOME="$TRAVAIL/profil_compil" "$CMD" "$TRAVAIL/precompiler.py" \
    > "$TRAVAIL/precompile.log" 2>&1 || true
  if [[ -f "$TRAVAIL/precompile.ok" ]]; then
    echo "    $(find "$APP/Contents" -name '*.pyc' | wc -l | tr -d ' ') fichiers compilés ($(cat "$TRAVAIL/precompile.ok"))"
  else
    echo "    (précompilation impossible : les .pyc seront compilés en mémoire)"
    tail -20 "$TRAVAIL/precompile.log" | sed 's/^/    | /'
  fi
  rm -rf "$TRAVAIL/profil_compil"
fi

# --- 7. Signature locale -------------------------------------------------------------------
etape "Signature"
xattr -cr "$APP" 2>/dev/null || true
codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || erreur "signature impossible"
codesign --verify --deep "$APP" || erreur "signature invalide"

# --- 8. Tests avec le FreeCAD embarqué (sans écrire dans le paquet) --------------------------
if (( TESTER )); then
  etape "Tests de géométrie"
  [[ -n "$CMD" ]] || erreur "FreeCADCmd introuvable dans le paquet"
  # Les tests lisent une copie des modules du paquet : rien ne doit s'écrire dans le paquet
  MOD_TEST="$TRAVAIL/mod_test"
  mkdir -p "$MOD_TEST"
  for m in FastCad Conception; do cp -R "$MOD/$m" "$MOD_TEST/$m"; done
  BILAN="$TRAVAIL/bilan.txt"
  for t in "$RACINE"/tests/test_*.py; do
    LC_ALL=en_US.UTF-8 FREECAD_USER_HOME="$TRAVAIL/profil_test" PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 \
      FASTCAD_MOD="$MOD_TEST" FASTCAD_BILAN="$BILAN" "$CMD" "$t" > "$TRAVAIL/${t:t}.log" 2>&1 || true
  done
  [[ -f "$BILAN" ]] || { cat "$TRAVAIL"/*.log; erreur "les tests n'ont pas produit de bilan"; }
  cat "$BILAN"
  # (certaines versions de FreeCADCmd exécutent le script deux fois : noms dédoublonnés)
  NB=$(cut -d" " -f1 "$BILAN" | sort -u | grep -c .); ATTENDU=$(print -l "$RACINE"/tests/test_*.py | wc -l | tr -d ' ')
  (( NB == ATTENDU )) || { cat "$TRAVAIL"/*.log; erreur "un fichier de tests ne s'est pas terminé"; }
  while read -r nom score; do
    if [[ "${score%/*}" != "${score#*/}" ]]; then
      cat "$TRAVAIL/$nom.py.log"
      erreur "échec dans $nom ($score)"
    fi
  done < "$BILAN"
  codesign --verify --deep "$APP" || erreur "les tests ont modifié le paquet"
fi

mkdir -p "$SORTIE"
if (( SANS_DMG )); then
  rm -rf "$SORTIE/$NOM.app"
  ditto "$APP" "$SORTIE/$NOM.app"
  etape "Terminé : $SORTIE/$NOM.app"
  exit 0
fi

# --- 9. Image disque « glisse dans Applications » -------------------------------------------
etape "Image disque"
DMG="$SORTIE/$NOM-$VERSION-arm64.dmg"
rm -f "$DMG"
FOND="$TRAVAIL/fond.tiff"
tiffutil -cathidpicheck "$ICI/fond_dmg.png" "$ICI/fond_dmg@2x.png" -out "$FOND" >/dev/null 2>&1 \
  || cp "$ICI/fond_dmg.png" "${FOND:r}.png"
[[ -f "$FOND" ]] || FOND="${FOND:r}.png"

if command -v dmgbuild >/dev/null; then
  dmgbuild -s "$ICI/reglages_dmg.py" \
    -D app="$APP" -D fond="$FOND" -D icone_volume="$APP/Contents/Resources/$NOM.icns" \
    "$NOM" "$DMG" || erreur "dmgbuild a échoué"
else
  echo "    (dmgbuild absent : image sans fond ; « pip3 install dmgbuild » pour la version soignée)"
  SCENE="$TRAVAIL/scene"
  mkdir -p "$SCENE"
  ditto "$APP" "$SCENE/$NOM.app"
  ln -s /Applications "$SCENE/Applications"
  hdiutil create -quiet -volname "$NOM" -srcfolder "$SCENE" -fs HFS+ -format ULMO "$DMG" \
    || erreur "hdiutil create a échoué"
fi
hdiutil verify -quiet "$DMG" || erreur "image disque corrompue"
( cd "$SORTIE" && shasum -a 256 "${DMG:t}" > "${DMG:t}.sha256" )

TAILLE=$(du -h "$DMG" | cut -f1)
etape "Terminé : $DMG ($TAILLE)"
