#!/usr/bin/env bash
# Start the app four times, each time with an empty home folder, to measure what the main
# sandbox can't: strace slows an app down, and there it has a network and a 1x screen.
#
# usage: launches.sh <url> <sha256> <out-dir>
#
#   <out>/startup/        nothing attached; startup.json from startup.py
#   <out>/offline/        in a network namespace of its own with only loopback
#   <out>/accessibility/  accessibility switched on; tree.json from a11y-dump.py
#   <out>/hidpi/          twice the scale on a 2560x1600 screen; 2x.png
#
# shellcheck disable=SC2024      # the runner's shell writes the logs, on purpose
# shellcheck source=scripts/compat/lib.sh
. "$(dirname "$0")/lib.sh"
OUT="$3"; mkdir -p "$OUT"
sudo apt-get install -y -qq --no-install-recommends at-spi2-core python3-pyatspi gir1.2-atspi-2.0 libglib2.0-bin >/dev/null
fetch_app "$1" "$2"
make_user
start_x
Xvfb :98 -screen 0 2560x1600x24 -nolisten tcp >/dev/null 2>&1 &
sleep 2
DISPLAY=:98 openbox >/dev/null 2>&1 &
DISPLAY=:98 xhost +local: >/dev/null
# The app's user can't read the checkout in /home/runner
install -m 755 "$COMPAT/a11y-session.sh" "$COMPAT/a11y-dump.py" "$WORK/"

ELECTRON=("${EXTRA[@]}")               # --no-sandbox is only there for Electron (lib.sh)
COMMON=(APPIMAGE="$APP" APPDIR="$ROOT" ARGV0="$APP")

fresh() {   # <name> ; an empty home and no traces of the launch before
  echo "::group::$1"
  mkdir -p "$OUT/$1/trace"
  EXTRA=("${ELECTRON[@]}")
  sudo find /tmp /dev/shm -xdev -mindepth 1 -user "$SANDBOX_USER" ! -path "$RUNTIME" -delete 2>/dev/null || true
  sudo rm -rf "/home/$SANDBOX_USER"
  sudo cp -a --no-preserve=ownership /etc/skel "/home/$SANDBOX_USER"
  sudo chown -R "$SANDBOX_USER:$SANDBOX_USER" "/home/$SANDBOX_USER"
}

finish() {  # <name> <display> [key=value...] ; window list, stop, run.json
  local dir="$OUT/$1" display="$2"; shift 2
  list_windows "$display" > "$dir/windows.tsv"
  stop_app
  tail -c 3000 "$dir/trace/stderr" > "$dir/trace/tail"; mv "$dir/trace/tail" "$dir/trace/stderr"
  run_json "$dir/run.json" "$@"
  show "$dir/windows.tsv" "$dir/trace/stderr"
  echo "::endgroup::"
}

# ---------------------------------------------------------------- startup time, memory, CPU
fresh startup
CGROUP=/sys/fs/cgroup/tyrekick-app
sudo mkdir -p "$CGROUP"
sudo DISPLAY=:99 timeout $((RUN_SECONDS + 60)) python3 "$COMPAT/startup.py" "$CGROUP" "$RUNTIME/exec-time" "$RUN_SECONDS" > "$OUT/startup/startup.json" & SAMPLER=$!
sleep 1
# shellcheck disable=SC2016
sudo sh -c 'echo $$ > "$0/cgroup.procs"; exec "$@"' "$CGROUP" \
  "${AS_APP_USER[@]}" DISPLAY=:99 "${COMMON[@]}" dbus-run-session -- sh -c 'date +%s.%N > "$0"; exec "$@"' "$RUNTIME/exec-time" \
  "$ROOT/AppRun" "${EXTRA[@]}" >"$OUT/startup/trace/stdout" 2>"$OUT/startup/trace/stderr" & PID=$!
wait_for_exit "$PID"
wait "$SAMPLER" || echo "the sampler failed"
finish startup :99
cat "$OUT/startup/startup.json"

# ---------------------------------------------------------------- without a network
fresh offline
# shellcheck disable=SC2016
sudo unshare -n sh -c 'ip link set lo up; ip -o link | cut -d: -f2 | tr -d " " > "$0"; exec "$@"' "$WORK.interfaces" \
  "${AS_APP_USER[@]}" DISPLAY=:99 "${COMMON[@]}" dbus-run-session -- "$ROOT/AppRun" "${EXTRA[@]}" \
  >"$OUT/offline/trace/stdout" 2>"$OUT/offline/trace/stderr" & PID=$!
wait_for_exit "$PID"
finish offline :99 "interfaces=$(paste -sd' ' "$WORK.interfaces")"

# ---------------------------------------------------------------- accessibility
fresh accessibility
[ ${#ELECTRON[@]} -eq 0 ] || EXTRA+=(--force-renderer-accessibility)
as_app_user DISPLAY=:99 GTK_MODULES=gail:atk-bridge QT_ACCESSIBILITY=1 QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 ACCESSIBILITY_ENABLED=1 \
  "${COMMON[@]}" env -u NO_AT_BRIDGE dbus-run-session -- "$WORK/a11y-session.sh" "$ROOT/AppRun" "${EXTRA[@]}" \
  >"$OUT/accessibility/trace/stdout" 2>"$OUT/accessibility/trace/stderr" & PID=$!
wait_for_exit "$PID"
BUS=$(sudo head -c 300 "$RUNTIME/bus-address" 2>/dev/null | head -1 || true)
if [[ "$BUS" == unix:* ]]; then
  as_app_user DISPLAY=:99 DBUS_SESSION_BUS_ADDRESS="$BUS" timeout -k 5 120 /usr/bin/python3 "$WORK/a11y-dump.py" \
    > "$OUT/accessibility/tree.json" || echo "reading the accessibility tree failed ($?)"
  head -c 3000 "$OUT/accessibility/tree.json"
fi
finish accessibility :99

# ---------------------------------------------------------------- 2x screen
fresh hidpi
[ ${#ELECTRON[@]} -eq 0 ] || EXTRA+=(--force-device-scale-factor=2)
as_app_user DISPLAY=:98 GDK_SCALE=2 QT_SCALE_FACTOR=2 "${COMMON[@]}" \
  dbus-run-session -- "$ROOT/AppRun" "${EXTRA[@]}" >"$OUT/hidpi/trace/stdout" 2>"$OUT/hidpi/trace/stderr" & PID=$!
wait_for_exit "$PID"
DISPLAY=:98 timeout 30 import -window root -strip "$OUT/hidpi/2x.png" || echo "no screenshot"
finish hidpi :98
