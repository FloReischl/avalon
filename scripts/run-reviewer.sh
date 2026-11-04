#!/usr/bin/env bash
set -euo pipefail

cd $HOME/dev/avalon

agent_dir="data/agent-communication"
snapshot_dir="$agent_dir/coder-baseline"

if [[ ! -f "$snapshot_dir/head" ||
      ! -f "$snapshot_dir/tracked.patch" ||
      ! -f "$snapshot_dir/untracked.list" ||
      ! -f "$snapshot_dir/untracked.tar" ]]; then
    echo "ERROR: Coder baseline snapshot is missing or incomplete." >&2
    exit 1
fi

# get spec files
read -r -p "Overview file [data/agent-communication/overview.md]: " overview
overview="${overview:-data/agent-communication/overview.md}"

while true; do
    read -r -p "Spec file: " spec

    if [[ -f "$spec" ]]; then
        break
    fi

    echo "File not found. Please try again."
done

if [ "$overview" = "-" ]; then
  message="Read the specification: $spec."
else
  message="For high-level context, read: $overview.
For the approved requirements, read: $spec."
fi

# start codex
codex exec --no-daemon --profile avalon-reviewer \
    "Review the implementation of a completed change.

$message

The repository state before the Coder started is recorded in:
$snapshot_dir

Use the snapshot to identify changes introduced by the Coder.
The baseline includes:
- head: original Git HEAD
- tracked.patch: original staged and unstaged tracked changes
- untracked.list: original untracked files
- untracked.tar: original contents of untracked files

Compare the current working tree against this baseline.
Do not treat pre-existing changes as part of the implementation.
Include newly created files in the review.

Follow your reviewer instructions.

If blocking findings exist:
- Write a Fix-Findings specification to:
  `$agent_dir/findings-spec.md`
- The specification must be directly implementable by the Coder
  without requiring the original review conversation.
- Include for each finding:
  - Affected file or component
  - Confirmed defect and its impact
  - Required correction
  - Acceptance criteria
  - Required regression tests
- Reference the original specification.
- Do not introduce unrelated improvements.

If no blocking findings exist:
- Remove any existing findings-spec.md to prevent stale findings
  from being processed.
- Commit the changes to the current branch with a meaningful message.

Do not modify application code.
Report PASS or FAIL with concise findings."
