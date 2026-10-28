#!/usr/bin/env bash
set -euo pipefail

agent_dir="$HOME/dev/avalon/data/agent-communication"
snapshot_dir="$agent_dir/coder-baseline"

cd "$agent_dir"

rm -rf -- "$snapshot_dir"
mkdir -p -- "$snapshot_dir"

echo "" > ./findings-spec.md
echo "" > ./overview.md
echo "" > ./spec.md
echo "" > ./spec1.md
echo "" > ./spec2.md
echo "" > ./spec3.md
echo "" > ./spec4.md
echo "" > ./spec5.md

