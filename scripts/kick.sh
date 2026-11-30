#!/usr/bin/env bash
# Kick the tyres on one AppImage. Runs ONLY inside the throwaway `sandbox` job,
# which has a read-only token and no secrets. Treat the AppImage as hostile:
#   - it is unpacked with unsquashfs (its runtime is never executed for unpacking)
#   - it runs as a separate unprivileged user with no sudo and no token in its env
#   - everything it produces is data for the publish job, never code
#
# usage: kick.sh <slug> <download-url> <out-dir>
set -euo pipefail

SLUG="$1"; URL="$2"; OUT="$3"
RUN_SECONDS="${RUN_SECONDS:-40}"
mkdir -p "$OUT"
WORK=$(mktemp -d /tmp/tyrekick.XXXXXX)
chmod 755 "$WORK"
APP="$WORK/app.AppImage"
ROOT="$WORK/squashfs-root"
TRACE="$WORK/trace"; mkdir -p "$TRACE"

log() { echo "::group::$*"; }
end() { echo "::endgroup::"; }

# ---------------------------------------------------------------- download
log "download"
curl -fL --retry 3 --max-filesize 2147483648 -o "$APP" "$URL"
end

# ---------------------------------------------------------------- static
log "unpack (without executing the runtime)"
OFFSET=$(python3 "$(dirname "$0")/elf_end.py" "$APP")
echo "squashfs offset: $OFFSET"
unsquashfs -q -n -o "$OFFSET" -d "$ROOT" "$APP" >/dev/null 2>"$WORK/unsquashfs.err" \
  || { echo "unsquashfs failed"; cat "$WORK/unsquashfs.err"; }
end

# ---------------------------------------------------------------- dynamic
SANDBOX_USER=kicker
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
START=$(date +%s)
sudo -u "$SANDBOX_USER" -H env -i \
  DISPLAY=:99 HOME="/home/$SANDBOX_USER" USER="$SANDBOX_USER" PATH=/usr/local/bin:/usr/bin:/bin \
  LANG=C.UTF-8 APPIMAGE="$APP" APPDIR="$ROOT" ARGV0="$APP" \
  XDG_RUNTIME_DIR="/tmp/kicker-run" GTK_IM_MODULE=gtk-im-context-simple QT_IM_MODULE=compose XMODIFIERS= NO_AT_BRIDGE=1 \
  dbus-run-session -- strace -f -qq -tt -s 256 -o "$TRACE/strace" \
    -e trace=execve,connect,openat,unlink,unlinkat,rename,renameat,renameat2 -e signal=none \
    "$ROOT/AppRun" "${EXTRA[@]}" >"$TRACE/stdout" 2>"$TRACE/stderr" &
APPPID=$!

EXIT_CODE=""
for i in $(seq 1 "$RUN_SECONDS"); do
  if ! kill -0 "$APPPID" 2>/dev/null; then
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
done > "$WORK/windows.tsv" || true
DISPLAY=:99 import -window root "$OUT/screenshot.png" 2>/dev/null || true
end

sudo pkill -KILL -u "$SANDBOX_USER" 2>/dev/null || true
sleep 1
sudo kill "$TCPDUMP" 2>/dev/null || true
sleep 1

# ---------------------------------------------------------------- report
log "analyse"
sudo chmod -R a+r "$WORK/net.pcap" "$TRACE" 2>/dev/null || true
sudo tcpdump -nn -r "$WORK/net.pcap" 2>/dev/null > "$WORK/net.txt" || true
python3 "$(dirname "$0")/analyse.py" \
  --slug "$SLUG" --url "$URL" --app "$APP" --root "$ROOT" --trace "$TRACE" \
  --windows "$WORK/windows.tsv" --net "$WORK/net.txt" \
  --exit-code "$EXIT_CODE" --elapsed "$ELAPSED" --run-seconds "$RUN_SECONDS" \
  --extra="${EXTRA[*]:-}" --out "$OUT/report.json"
cat "$OUT/report.json"
end
