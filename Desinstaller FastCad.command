#!/bin/zsh
# Désinstalle FastCad (toutes les copies : Applications et ~/Applications).
# FreeCAD classique et ses réglages ne sont pas touchés.

NOM="FastCad"
PROFIL="${FASTCAD_PROFIL:-$HOME/Library/Application Support/$NOM}"
CACHE="$HOME/Library/Caches/$NOM"
APPS=("${FASTCAD_DEST:-/Applications}/$NOM.app" "$HOME/Applications/$NOM.app")

if pgrep -f "$NOM.app/Contents/MacOS" >/dev/null 2>&1; then
  echo "FastCad est ouvert : quitte-le d'abord."
  exit 1
fi

for app in $APPS; do
  if [[ -d "$app" ]]; then
    rm -rf "$app" && echo "Application supprimée : $app"
  fi
done
rm -rf "$CACHE" && echo "Cache supprimé : $CACHE"

if [[ -d "$PROFIL" ]]; then
  read "reponse?Supprimer aussi le profil FastCad (réglages, raccourcis, fastcad_perso.py) ? [o/N] "
  if [[ "$reponse" == [oO]* ]]; then
    rm -rf "$PROFIL" && echo "Profil supprimé : $PROFIL"
  else
    echo "Profil conservé : $PROFIL"
  fi
fi
