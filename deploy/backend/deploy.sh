#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
AVALON_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
TARGET="/opt/avalon/backend"
PIP_CACHE_DIR="${PIP_CACHE_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/pip}"

sudo -v
echo Starting deployment... 
systemctl --user stop avalon-backend.service
sudo install -d -m 755 "$TARGET/src/avalon"
sudo rsync -a --delete --exclude='__pycache__/' --exclude='*.pyc' \
    "$AVALON_ROOT/src/avalon/" "$TARGET/src/avalon/"
sudo install -m 644 "$AVALON_ROOT/pyproject.toml" "$TARGET/pyproject.toml"

sudo python3 -m venv "$TARGET/.venv"
sudo "$TARGET/.venv/bin/python" -m pip install "$TARGET"
sudo chmod -R a+rX /opt/avalon/backend
# systemctl --user start avalon-backend.service

