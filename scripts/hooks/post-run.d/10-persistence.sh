#!/usr/bin/env bash
# What starts by itself now that the app has run? Compared with the pre-run listing by
# checks/behaviour.py.
set -euo pipefail
# shellcheck source=scripts/hooks/persistence.sh
. "$(dirname "$0")/../persistence.sh"
list_persistence > "$EVIDENCE/persistence-after.txt"
