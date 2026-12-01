#!/bin/sh
# Installs CursorPort Lite for this user, with an entry in the app list.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
for need in python3 bash tar; do command -v $need >/dev/null || { echo "$need is needed." >&2; exit 1; }; done
command -v node >/dev/null || command -v nodejs >/dev/null || echo "Install Node (nodejs) before use."
target="$HOME/.local/share/cursorport-lite"
mkdir -p "$target" "$HOME/.local/share/applications"
cp "$here/cursorport_lite.py" "$here/convert.js" "$here/../js/cursorport-core.js" "$target/"
cat > "$HOME/.local/share/applications/cursorport-lite.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=CursorPort Lite
Comment=Install a Windows cursor pack
Exec=python3 "$target/cursorport_lite.py"
Icon=preferences-desktop-peripherals
Categories=Settings;DesktopSettings;
ENTRY
echo "Installed. Open CursorPort Lite from the app list."
