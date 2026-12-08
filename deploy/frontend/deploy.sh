#!/usr/bin/env bash
set -euo pipefail

sudo -v

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
AVALON_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"

cd "$AVALON_ROOT/frontend"
npm install
npm run tauri:build

sudo rm -rf /opt/avalon/frontend
sudo install -d -m 755 /opt/avalon/frontend
sudo install -m 755 "$AVALON_ROOT/src-tauri/target/release/avalon" /opt/avalon/frontend/avalon
sudo install -m 755 "$AVALON_ROOT/src-tauri/icons/icon.png" /opt/avalon/frontend/icon.png
