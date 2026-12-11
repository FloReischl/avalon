#!/usr/bin/env bash
set -euo pipefail

ollama create gemma4:e2b-cpu -f - <<'EOF'
FROM gemma4:e2b
PARAMETER num_gpu 0
EOF
