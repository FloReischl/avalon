#!/usr/bin/env bash
set -euo pipefail

agent_dir="$HOME/dev/avalon/data/agent-communication"
snapshot_dir="$agent_dir/coder-baseline"

cd "$agent_dir"

rm -rf -- "$snapshot_dir"
mkdir -p -- "$snapshot_dir"

> ./findings-spec.md
echo "Keine eigene Overview nötig diesmal, weil nur eine Spec." > ./overview.md
> ./spec.md
> ./spec1.md
> ./spec2.md
> ./spec3.md
> ./spec4.md
> ./spec5.md

