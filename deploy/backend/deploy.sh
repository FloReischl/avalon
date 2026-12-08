#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
AVALON_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
TARGET="/opt/avalon/backend"
PIP_CACHE_DIR="${PIP_CACHE_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/pip}"

sudo -v
systemctl --user stop avalon-backend.service
sudo install -d -m 755 "$TARGET/src/avalon"
sudo rsync -a --delete --exclude='__pycache__/' --exclude='*.pyc' \
    "$AVALON_ROOT/src/avalon/" "$TARGET/src/avalon/"
sudo install -m 644 "$AVALON_ROOT/pyproject.toml" "$TARGET/pyproject.toml"
sudo install -d -m 755 /opt/avalon/data/tts/kokoro_victoria
sudo rsync -a --delete "$AVALON_ROOT/data/tts/kokoro_victoria/" /opt/avalon/data/tts/kokoro_victoria/
sudo rsync -a --delete "$AVALON_ROOT/data/tts/chatterbox/" /opt/avalon/data/tts/chatterbox/

sudo python3 -m venv "$TARGET/.venv"
sudo env PIP_CACHE_DIR="$PIP_CACHE_DIR" "$TARGET/.venv/bin/python" -m pip install "$TARGET"
sudo chmod -R a+rX /opt/avalon/backend
systemctl --user start avalon-backend.service


### get write permissions for user
# sudo chmod -R go+w /opt/avalon/backend

# install -d -m 755 "$TARGET/src/avalon"
# rsync -a --delete --exclude='__pycache__/' --exclude='*.pyc' \
#     "$AVALON_ROOT/src/avalon/" "$TARGET/src/avalon/"
# install -m 644 "$AVALON_ROOT/pyproject.toml" "$TARGET/pyproject.toml"

# python3 -m venv "$TARGET/.venv"
# env PIP_CACHE_DIR="$PIP_CACHE_DIR" "$TARGET/.venv/bin/python" -m pip install "$TARGET"
