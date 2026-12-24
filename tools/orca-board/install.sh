#!/bin/bash
# Installs the board service in the VM, for the current user only. Run again to update it.
set -euo pipefail
cd "$(dirname "$0")"
app=~/.local/share/orca-board; units=~/.config/systemd/user
mkdir -p -m 700 "$app"; mkdir -p "$units"
install -m 644 orca_board.py "$app/"
install -m 644 orca-board.service "$units/"
systemctl --user daemon-reload
systemctl --user enable orca-board.service
systemctl --user restart orca-board.service
echo "Ready. Connect the app once:  adb shell am start -d \"\$(python3 $app/orca_board.py pair)\""
