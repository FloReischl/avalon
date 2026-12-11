#!/usr/bin/env bash
set -euo pipefail

modelfile=$(mktemp)
trap 'rm -f "$modelfile"' EXIT
cat > "$modelfile" <<'EOF'
FROM qwen3:1.7b
PARAMETER num_gpu 0
EOF
ollama create qwen3:1.7b-cpu -f "$modelfile"
