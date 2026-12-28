#!/usr/bin/env bash
# What is there now that the app has been stopped.
set -euo pipefail
# shellcheck source=scripts/hooks/tree.sh
. "$(dirname "$0")/../tree.sh"
list_tree > "$EVIDENCE/tree-after.txt"
