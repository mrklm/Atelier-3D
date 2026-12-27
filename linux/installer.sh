#!/bin/bash
# Installe Atelier 3D pour l'utilisateur courant, sans droits d'administrateur. Relancer pour mettre à jour.
# ./linux/installer.sh --retirer : désinstalle (les réglages et les pièces sont conservés).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
DONNEES="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DONNEES/atelier-3d"
LANCEUR="$DONNEES/applications/atelier-3d.desktop"
ICONE="$DONNEES/icons/hicolor/scalable/apps/atelier-3d.svg"

if [ "${1:-}" = "--retirer" ]; then
  rm -rf "$APP" "$LANCEUR" "$ICONE"
  echo "Atelier 3D est désinstallé."
  exit 0
fi

/usr/bin/python3 - <<'PY' || { echo "Il manque des composants : sudo apt install python3-gi gir1.2-webkit2-4.1 gir1.2-vte-2.91"; exit 1; }
import gi
for nom, version in (('Gtk', '3.0'), ('WebKit2', '4.1'), ('Vte', '2.91')):
    gi.require_version(nom, version)
PY

[ -d node_modules ] || npm ci --no-audit --no-fund
npm run build
mkdir -p "$APP" "$(dirname "$LANCEUR")" "$(dirname "$ICONE")"
rm -rf "$APP/dist"
cp -r dist "$APP/dist"
cp linux/atelier3d.py linux/fichiers.py linux/themes.py LICENSE "$APP/"
cp linux/atelier-3d.svg "$ICONE"
cat > "$LANCEUR" <<FIN
[Desktop Entry]
Type=Application
Name=Atelier 3D
Comment=Voir et créer des pièces à imprimer en 3D
Exec=/usr/bin/python3 "$APP/atelier3d.py" %f
Icon=atelier-3d
Terminal=false
Categories=Graphics;3DGraphics;
StartupWMClass=atelier-3d
FIN
update-desktop-database "$(dirname "$LANCEUR")" 2>/dev/null || true
echo "Atelier 3D est installé : il se trouve dans le menu des applications."
