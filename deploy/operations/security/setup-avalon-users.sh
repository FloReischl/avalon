#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
    echo 'Dieses Skript muss als root ausgeführt werden.' >&2
    exit 1
fi

getent group avalon_users >/dev/null || groupadd avalon_users
usermod -aG avalon_users flo
usermod -aG avalon_users ingrid

sudoers_file=$(mktemp /etc/sudoers.d/.avalon-users.XXXXXX)
trap 'rm -f "$sudoers_file"' EXIT
printf '%%avalon_users ALL=(root) NOPASSWD: /usr/bin/docker restart avalon-faster-qwen3-tts\n' > "$sudoers_file"
chmod 0440 "$sudoers_file"
visudo -cf "$sudoers_file"
install -o root -g root -m 0440 "$sudoers_file" /etc/sudoers.d/avalon-users
