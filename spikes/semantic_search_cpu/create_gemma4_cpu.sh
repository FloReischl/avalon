#!/usr/bin/env bash
set -euo pipefail

modelfile=$(mktemp)
trap 'rm -f "$modelfile"' EXIT
cat > "$modelfile" <<'EOF'
FROM gemma4:e2b
PARAMETER num_gpu 0
EOF
ollama create gemma4:e2b-cpu -f "$modelfile"
