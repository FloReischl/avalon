#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

install -d -m 755 "$UNIT_DIR"
install -m 644 "$SCRIPT_DIR/avalon-backend.service" "$UNIT_DIR/avalon-backend.service"
systemctl --user daemon-reload
systemctl --user enable --now avalon-backend.service
