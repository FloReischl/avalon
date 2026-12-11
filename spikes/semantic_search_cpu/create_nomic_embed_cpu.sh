#!/usr/bin/env bash
set -euo pipefail

modelfile=$(mktemp)
trap 'rm -f "$modelfile"' EXIT
cat > "$modelfile" <<'EOF'
FROM nomic-embed-text-v2-moe:latest
PARAMETER num_gpu 0
EOF
ollama create nomic-embed-text-v2-moe-cpu -f "$modelfile"
