# shellcheck shell=bash disable=SC2034
# Shared by the compat runners (distro.sh, fuse.sh, wayland.sh). Source it, don't run it.
#
# Same rules as scripts/kick.sh: these run ONLY in throwaway jobs with a read-only token and
# no secrets. The AppImage is hostile: it must match the sha256 from the `prepare` job, is
# unpacked with unsquashfs, and runs as a separate unprivileged user with a clean environment.
set -euo pipefail

COMPAT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK=/tmp/tyrekick
APP="$WORK/app.AppImage"
ROOT="$WORK/squashfs-root"
SANDBOX_USER=kicker
SANDBOX_UID=1500                       # same uid as in the test containers (baseline.py)
RUNTIME=/tmp/kicker-run                # the app's XDG_RUNTIME_DIR
RUN_SECONDS="${RUN_SECONDS:-40}"

fetch_app() {   # <url> <sha256>
  mkdir -p "$WORK"; chmod 755 "$WORK"
  curl -fsSL --retry 3 --max-filesize 2147483648 -o "$APP" "$1"
  local got; got=$(sha256sum "$APP" | cut -d' ' -f1)
  [ "$got" = "$2" ] || { echo "sha256 mismatch: expected $2, got $got"; exit 1; }
  unsquashfs -q -n -o "$(python3 "$COMPAT/../elf_end.py" "$APP")" -d "$ROOT" "$APP" >/dev/null 2>&1 \
    || echo "unsquashfs reported errors"
  chmod -R a+rX "$WORK"
  # Unpacked Electron apps lose chrome-sandbox's setuid bit (same rule as kick.sh).
  EXTRA=()
  if [ -e "$ROOT/chrome-sandbox" ] || compgen -G "$ROOT/resources/app.asar" >/dev/null || compgen -G "$ROOT/*/resources/app.asar" >/dev/null; then
    EXTRA+=(--no-sandbox)
  fi
}

make_user() {
  sudo useradd -m -u "$SANDBOX_UID" -s /bin/bash "$SANDBOX_USER"
  sudo chmod 700 "$HOME"
  sudo sysctl -q -w kernel.apparmor_restrict_unprivileged_userns=0 || true
  sudo install -d -o "$SANDBOX_USER" -m 700 "$RUNTIME"
}

AS_APP_USER=(sudo -u "$SANDBOX_USER" -H env -i HOME="/home/$SANDBOX_USER" USER="$SANDBOX_USER"
  PATH=/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 XDG_RUNTIME_DIR="$RUNTIME"
  GTK_IM_MODULE=gtk-im-context-simple QT_IM_MODULE=compose XMODIFIERS= NO_AT_BRIDGE=1)
as_app_user() { "${AS_APP_USER[@]}" "$@"; }   # env assignments and command

start_x() {
  Xvfb :99 -screen 0 1280x800x24 -nolisten tcp >/dev/null 2>&1 &
  sleep 2
  DISPLAY=:99 openbox >/dev/null 2>&1 &
  DISPLAY=:99 xhost +local: >/dev/null
}

show() {          # <file...> ; print the app's output without letting it talk to the terminal or the runner
  cat -v "$@" | cut -c1-500 | sed 's/##\[/## [/g; s/^/| /'
}

list_windows() {  # <display> > windows.tsv (format of kick.sh)
  local w n g
  DISPLAY="$1" timeout 20 xdotool search --onlyvisible --name '.' 2>/dev/null | while read -r w; do
    n=$(DISPLAY="$1" timeout 5 xdotool getwindowname "$w" 2>/dev/null || true)
    g=$(DISPLAY="$1" timeout 5 xdotool getwindowgeometry --shell "$w" 2>/dev/null | tr '\n' ' ' || true)
    printf '%s\t%s\t%s\n' "$w" "$n" "$g"
  done || true
}

wait_for_exit() {  # <pid> ; sets EXIT_CODE (empty = still running after RUN_SECONDS) and ELAPSED
  local start; start=$(date +%s); EXIT_CODE=""
  for _ in $(seq 1 "$RUN_SECONDS"); do
    # Not `kill -0`: while sudo is switching users it fails with EPERM on a live process,
    # and `wait` would then block for as long as the app runs.
    if [ ! -d "/proc/$1" ]; then
      wait "$1" && EXIT_CODE=0 || EXIT_CODE=$?
      break
    fi
    sleep 1
  done
  ELAPSED=$(( $(date +%s) - start ))
}

run_json() {  # <file> [key=value...] ; the run.json that checks/dynamic.py reads, plus extra strings
  EXIT_CODE="$EXIT_CODE" ELAPSED="$ELAPSED" EXTRA_ARGS="${EXTRA[*]:-}" python3 - "$ROOT" "$RUN_SECONDS" "$@" <<'PY'
import json, os, sys
root, seconds, out, *extra = sys.argv[1:]
code = os.environ["EXIT_CODE"]
data = {"exit_code": int(code) if code else None, "elapsed": int(os.environ["ELAPSED"]),
        "run_seconds": int(seconds), "extra_args": os.environ["EXTRA_ARGS"] or None,
        "appdir": root, "home": "/home/kicker"}
data.update(kv.split("=", 1) for kv in extra)
with open(out, "w") as f:
    json.dump(data, f, indent=2, sort_keys=True)
print(json.dumps(data))
PY
}

stop_app() { sudo pkill -KILL -u "$SANDBOX_USER" 2>/dev/null || true; sleep 1; }
