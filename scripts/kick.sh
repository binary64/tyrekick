#!/usr/bin/env bash
# Kick the tyres on one AppImage and capture raw evidence. Runs ONLY in a throwaway
# sandbox job, which has a read-only token and no secrets. Treat the AppImage as hostile:
#   - the download must match the sha256 resolved by the `prepare` job
#   - it is unpacked with unsquashfs (its runtime is never executed for unpacking)
#   - it runs as a separate unprivileged user with no sudo and no token in its env
#   - everything it produces is data for later jobs, never code
#
# This script only collects evidence. The checks in checks/ turn evidence into results
# (scripts/run_checks.py), so they can be re-run later on a saved evidence bundle.
#
# usage: kick.sh <download-url> <sha256> <work-dir> <out-dir>
#   <work-dir>/app.AppImage, <work-dir>/squashfs-root   the file and its extracted tree
#                                                        (must be under /tmp, readable by the app's user)
#   <out-dir>/evidence/                                  raw evidence (bundled later)
#   <out-dir>/screenshot.png
#
# Hooks: executable files in scripts/hooks/pre-run.d/ run just before the app starts and
# those in scripts/hooks/post-run.d/ just after it is stopped (as the runner user, not as
# the app). They get EVIDENCE, APP, ROOT, DISPLAY, SANDBOX_USER and APPPID in the env
# and may add files under $EVIDENCE. Add a new sampler there instead of editing this file.
set -euo pipefail

URL="$1"; SHA256="$2"; WORK="$3"; OUT="$4"
case "$WORK" in
  /tmp/*) ;;
  *) echo "work dir must be under /tmp: the app's user can't reach /home/runner"; exit 1 ;;
esac
RUN_SECONDS="${RUN_SECONDS:-40}"
HERE="$(cd "$(dirname "$0")" && pwd)"
EVIDENCE="$OUT/evidence"
mkdir -p "$WORK" "$EVIDENCE/trace"
chmod 755 "$WORK"
APP="$WORK/app.AppImage"
ROOT="$WORK/squashfs-root"
TRACE="$WORK/trace"; mkdir -p "$TRACE"
SANDBOX_USER=kicker
KHOME="/home/$SANDBOX_USER"
export EVIDENCE APP ROOT SANDBOX_USER

log() { echo "::group::$*"; }
end() { echo "::endgroup::"; }
hooks() {
  local d="$HERE/hooks/$1.d" h
  [ -d "$d" ] || return 0
  for h in "$d"/*; do
    [ -f "$h" ] && [ -x "$h" ] || continue
    echo "hook $1: $(basename "$h")"
    DISPLAY=:99 "$h" || echo "hook $(basename "$h") failed ($?)"
  done
}

# ---------------------------------------------------------------- download
log "download"
curl -fL --retry 3 --max-filesize 2147483648 -o "$APP" "$URL"
got=$(sha256sum "$APP" | cut -d' ' -f1)
[ "$got" = "$SHA256" ] || { echo "sha256 mismatch: expected $SHA256, got $got"; exit 1; }
echo "sha256 $got"
end

# ---------------------------------------------------------------- unpack
log "unpack (without executing the runtime)"
OFFSET=$(python3 "$HERE/elf_end.py" "$APP")
echo "squashfs offset: $OFFSET"
unsquashfs -q -n -o "$OFFSET" -d "$ROOT" "$APP" >/dev/null 2>"$WORK/unsquashfs.err" \
  || { echo "unsquashfs failed"; cat "$WORK/unsquashfs.err"; }
end

# ---------------------------------------------------------------- run
sudo useradd -m -s /bin/bash "$SANDBOX_USER" 2>/dev/null || true
sudo chmod 700 /home/runner || true
# Ubuntu 24.04 blocks unprivileged user namespaces by default; most Electron/Chromium
# sandboxes need them, as do bubblewrap-based launchers.
sudo sysctl -q -w kernel.apparmor_restrict_unprivileged_userns=0 || true
chmod -R a+rX "$WORK"
sudo install -d -o "$SANDBOX_USER" -m 700 /tmp/kicker-run
chmod 1777 "$TRACE"   # app writes strace here; runner shell owns stdout/stderr

log "start X"
Xvfb :99 -screen 0 1280x800x24 -nolisten tcp >/dev/null 2>&1 &
sleep 2
DISPLAY=:99 openbox >/dev/null 2>&1 &
DISPLAY=:99 xhost +SI:localuser:"$SANDBOX_USER" >/dev/null
end

log "capture network"
sudo tcpdump -i any -nn -U -w "$WORK/net.pcap" 'not port 22' >/dev/null 2>&1 &
TCPDUMP=$!
sleep 1
end

EXTRA=()
if [ -e "$ROOT/chrome-sandbox" ] || compgen -G "$ROOT/resources/app.asar" >/dev/null || compgen -G "$ROOT/*/resources/app.asar" >/dev/null; then
  EXTRA+=(--no-sandbox)   # chrome-sandbox lost its setuid bit when unpacked
fi

log "run for ${RUN_SECONDS}s as $SANDBOX_USER"
APPPID=""
export APPPID
hooks pre-run
TESTED_AT=$(date -u +%Y-%m-%dT%H:%M:%SZ)
START=$(date +%s)
sudo -u "$SANDBOX_USER" -H env -i \
  DISPLAY=:99 HOME="$KHOME" USER="$SANDBOX_USER" PATH=/usr/local/bin:/usr/bin:/bin \
  LANG=C.UTF-8 APPIMAGE="$APP" APPDIR="$ROOT" ARGV0="$APP" \
  XDG_RUNTIME_DIR="/tmp/kicker-run" GTK_IM_MODULE=gtk-im-context-simple QT_IM_MODULE=compose XMODIFIERS= NO_AT_BRIDGE=1 \
  dbus-run-session -- strace -f -qq -tt -s 256 -o "$TRACE/strace" \
    -e 'trace=execve,connect,bind,listen,openat,?open,?creat,?unlink,unlinkat,?rename,?renameat,renameat2,?link,linkat,?symlink,symlinkat' \
    -e signal=none \
    "$ROOT/AppRun" "${EXTRA[@]}" >"$TRACE/stdout" 2>"$TRACE/stderr" &
APPPID=$!

EXIT_CODE=""
for i in $(seq 1 "$RUN_SECONDS"); do
  # Not `kill -0`: while sudo is switching users it fails with EPERM on a live process,
  # and `wait` would then block for as long as the app runs.
  if [ ! -d "/proc/$APPPID" ]; then
    wait "$APPPID" && EXIT_CODE=0 || EXIT_CODE=$?
    break
  fi
  sleep 1
done
ELAPSED=$(( $(date +%s) - START ))

DISPLAY=:99 xdotool search --onlyvisible --name '.' 2>/dev/null | while read -r w; do
  n=$(DISPLAY=:99 xdotool getwindowname "$w" 2>/dev/null || true)
  g=$(DISPLAY=:99 xdotool getwindowgeometry --shell "$w" 2>/dev/null | tr '\n' ' ' || true)
  echo "$w	$n	$g"
done > "$EVIDENCE/windows.tsv" || true
DISPLAY=:99 import -window root "$OUT/screenshot.png" 2>/dev/null || true
end

sudo pkill -KILL -u "$SANDBOX_USER" 2>/dev/null || true
sleep 1
sudo kill "$TCPDUMP" 2>/dev/null || true
sleep 1
hooks post-run

# ---------------------------------------------------------------- evidence
log "collect evidence"
# Regular files only: the app could have planted symlinks in the trace directory.
sudo find "$TRACE" -maxdepth 1 -type f \( -name 'strace*' -o -name stdout -o -name stderr \) \
  -exec cp --no-preserve=all -t "$EVIDENCE/trace/" {} +
sudo cp --no-preserve=all "$WORK/net.pcap" "$EVIDENCE/net.pcap" 2>/dev/null || true
sudo tcpdump -nn -r "$EVIDENCE/net.pcap" 2>/dev/null > "$EVIDENCE/net.txt" || true
# Every file left in the app's home (path, size, mtime): writes that strace's openat misses.
sudo find "$KHOME" -xdev \( -type f -o -type l \) -printf '%P\t%s\t%TY-%Tm-%TdT%TH:%TM:%TS\t%y\n' 2>/dev/null \
  | LC_ALL=C sort > "$EVIDENCE/home-files.tsv" || true
[ -s "$OUT/screenshot.png" ] && cp "$OUT/screenshot.png" "$EVIDENCE/screenshot.png"
sudo chown -R "$(id -u):$(id -g)" "$EVIDENCE"
python3 - "$EVIDENCE/run.json" <<PY
import json, sys
json.dump({
    "exit_code": int("$EXIT_CODE") if "$EXIT_CODE" else None,
    "elapsed": $ELAPSED,
    "run_seconds": $RUN_SECONDS,
    "extra_args": "${EXTRA[*]:-}" or None,
    "appdir": "$ROOT",
    "home": "$KHOME",
    "tested_at": "$TESTED_AT",
    "unpacked": $( [ -d "$ROOT" ] && echo True || echo False ),
}, open(sys.argv[1], "w"), indent=2, sort_keys=True)
PY
cat "$EVIDENCE/run.json"
ls -la "$EVIDENCE" "$EVIDENCE/trace"
end
