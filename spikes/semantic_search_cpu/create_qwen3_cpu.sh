#!/usr/bin/env bash
set -euo pipefail

ollama create qwen3:1.7b-cpu -f - <<'EOF'
FROM qwen3:1.7b
PARAMETER num_gpu 0
EOF
