#!/usr/bin/env bash
# What was there before the app ran (after the canaries were planted).
set -euo pipefail
# shellcheck source=scripts/hooks/tree.sh
. "$(dirname "$0")/../tree.sh"
list_tree > "$EVIDENCE/tree-before.txt"
