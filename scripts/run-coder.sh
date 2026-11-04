#!/usr/bin/env bash
set -euo pipefail

cd $HOME/dev/avalon

agent_dir="data/agent-communication"
snapshot_dir="$agent_dir/coder-baseline"

# get spec files
read -r -p "Overview file [$agent_dir/overview.md]: " overview
overview="${overview:-$agent_dir/overview.md}"

while true; do
    read -r -p "Spec file: " spec

    if [[ -f "$spec" ]]; then
        break
    fi

    echo "File not found. Please try again."
done


# save git state
# Snapshot of the repository state before Codex starts.
rm -rf -- "$snapshot_dir"
mkdir -p -- "$snapshot_dir"

# Preserve the original HEAD.
git rev-parse HEAD > "$snapshot_dir/head"

# Preserve tracked changes, including staged changes.
git diff HEAD --binary > "$snapshot_dir/tracked.patch"

# Preserve the list of untracked files.
git ls-files --others --exclude-standard -z > "$snapshot_dir/untracked.list"

# Preserve the content of untracked files.
tar --null -T "$snapshot_dir/untracked.list" -cf "$snapshot_dir/untracked.tar"

if [ "$overview" = "-" ]; then
  message="New change.
Read the specification: $spec.
If you have no questions, implement the specified changes."
else
  message="New change.
For high-level context, read the overview document: $overview.
For your current task, read the specification: $spec.
If you have no questions, implement the specified changes."
fi

# start codex
#codex exec --no-daemon --profile avalon-coder "$message"
codex --no-daemon --profile avalon-coder "$message"