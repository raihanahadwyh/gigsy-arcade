#!/usr/bin/env bash
# Gigsy Linux installer: copies Gigsy to ~/.local/share/gigsy-app and adds it to the applications menu.
# Player data and settings stay in ~/.local/share/Gigsy, so installing an update keeps them.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TARGET="${XDG_DATA_HOME:-$HOME/.local/share}/gigsy-app"
rm -rf "$TARGET.new" && mkdir -p "$TARGET.new"
cp -a "$HERE/Gigsy/." "$TARGET.new/"
rm -rf "$TARGET" && mv "$TARGET.new" "$TARGET"
mkdir -p "$HOME/.local/share/applications" "$HOME/.local/bin"
cat > "$HOME/.local/share/applications/gigsy.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Gigsy
Comment=Pick a gig. Find your thing.
Exec=$TARGET/gigsy
Icon=$TARGET/gigsy.png
Categories=Game;Education;
Terminal=false
DESKTOP
ln -sf "$TARGET/gigsy" "$HOME/.local/bin/gigsy"
echo "Gigsy installed. Open it from your applications menu, or run: gigsy"
