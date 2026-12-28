#!/usr/bin/env bash
# Plant canary files where private data normally lives, so an app that reads them shows up
# in the strace log. Contents are plain text and obviously fake. Read by checks/behaviour.py.
# canaries.txt also tells other checks which files in the home were ours, not the app's.
set -euo pipefail
# shellcheck source=scripts/hooks/persistence.sh
. "$(dirname "$0")/../persistence.sh"
H="/home/$SANDBOX_USER"
CANARIES=(
  .ssh/id_ed25519
  .ssh/id_rsa
  .ssh/config
  .mozilla/firefox/canary.default-release/cookies.sqlite
  .mozilla/firefox/canary.default-release/logins.json
  .config/google-chrome/Default/Cookies
  ".config/google-chrome/Default/Login Data"
  .config/chromium/Default/Cookies
)
for c in "${CANARIES[@]}"; do
  sudo -u "$SANDBOX_USER" mkdir -p -m 700 "$H/$(dirname "$c")"
  echo "# tyrekick canary: a fake file, there is nothing private here" | sudo -u "$SANDBOX_USER" tee "$H/$c" >/dev/null
  sudo -u "$SANDBOX_USER" chmod 600 "$H/$c"
done
for c in "${CANARIES[@]}"; do sudo sha256sum "$H/$c"; done > "$EVIDENCE/canaries.txt"
list_persistence > "$EVIDENCE/persistence-before.txt"
