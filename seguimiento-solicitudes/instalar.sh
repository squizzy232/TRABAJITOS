#!/bin/sh
# Añade TRABAJITOS al menú de aplicaciones del usuario actual.
set -e
AQUI=$(cd "$(dirname "$0")" && pwd)
DATOS=${XDG_DATA_HOME:-$HOME/.local/share}

chmod +x "$AQUI/solicitudes.py"
install -Dm644 "$AQUI/iconos/org.squizzy.Trabajitos.png" \
    "$DATOS/icons/hicolor/512x512/apps/org.squizzy.Trabajitos.png"
mkdir -p "$DATOS/applications"
sed "s|^Exec=.*|Exec=\"$AQUI/solicitudes.py\"|" "$AQUI/seguimiento-solicitudes.desktop" \
    > "$DATOS/applications/seguimiento-solicitudes.desktop"
gtk-update-icon-cache -q "$DATOS/icons/hicolor" 2>/dev/null || true
update-desktop-database -q "$DATOS/applications" 2>/dev/null || true
echo "TRABAJITOS instalado. Búscalo en el menú de aplicaciones."
