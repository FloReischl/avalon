#!/usr/bin/env bash
set -euo pipefail

cd ~/dev/avalon

agent_dir="data/agent-communication"
snapshot_dir="$agent_dir/coder-baseline"
overview="$agent_dir/overview.md"
spec="$agent_dir/findings-spec.md"

# Check required files
if [[ ! -f "$overview" || ! -f "$spec" ]]; then
    echo "ERROR: Overview or findings specification missing." >&2
    exit 1
fi

# Preserve the original baseline for the final review
if [[ ! -f "$snapshot_dir/head" ]]; then
    echo "ERROR: Original coder baseline missing." >&2
    exit 1
fi

# Start Codex without creating a new snapshot
# codex exec --profile avalon-coder \
codex --no-daemon --profile avalon-coder \
    "Fix the findings from the previous review.
For high-level context, read: $overview.
For your current task, read the Fix-Findings specification: $spec.
Implement only the required corrections and regression tests.
Preserve the existing coder baseline.
If you have no questions, implement the specified fixes."