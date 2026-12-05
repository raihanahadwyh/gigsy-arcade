#!/usr/bin/env bash
# Removes the Gigsy program. Your settings and progress in ~/.local/share/Gigsy are kept unless you delete them.
set -euo pipefail
rm -rf "${XDG_DATA_HOME:-$HOME/.local/share}/gigsy-app" "$HOME/.local/share/applications/gigsy.desktop" "$HOME/.local/bin/gigsy"
echo "Gigsy removed."
