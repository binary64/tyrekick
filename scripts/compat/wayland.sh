#!/usr/bin/env bash
# Run the app under a headless Wayland compositor (weston) and see whether it opens a native
# Wayland window. If not, run it again with XWayland available.
#
# usage: wayland.sh <url> <sha256> <out-dir>
#
#   <out>/native/    WAYLAND_DISPLAY set, no DISPLAY, compositor without XWayland
#   <out>/xwayland/  both set; only if the first run opened no Wayland window
#
# The evidence for a native window is the compositor's own protocol log (WAYLAND_DEBUG=server),
# written by a different user than the app's, not anything the app says.
# shellcheck source=scripts/compat/lib.sh
. "$(dirname "$0")/lib.sh"
OUT="$3"; mkdir -p "$OUT"
sudo apt-get install -y -qq --no-install-recommends weston xwayland >/dev/null
weston --version | tee "$OUT/compositor"
fetch_app "$1" "$2"
make_user

WESTON_RUN=/tmp/weston-run
start_weston() {  # <log> [weston args...]
  local log="$1"; shift
  rm -rf "$WESTON_RUN"; mkdir -m 700 "$WESTON_RUN"
  XDG_RUNTIME_DIR="$WESTON_RUN" WAYLAND_DEBUG=server weston --backend=headless --renderer=pixman \
    --width=1280 --height=800 --shell=kiosk --socket=wayland-0 --idle-time=0 "$@" >"$log" 2>&1 &
  WESTON=$!
  for _ in $(seq 1 50); do [ -S "$WESTON_RUN/wayland-0" ] && break; sleep 0.2; done
  [ -S "$WESTON_RUN/wayland-0" ] || { echo "weston did not start"; cat "$log"; exit 1; }
  chmod 711 "$WESTON_RUN"; chmod 777 "$WESTON_RUN/wayland-0"     # the app's user may connect, nothing else
  sudo -u "$SANDBOX_USER" ln -sfn "$WESTON_RUN/wayland-0" "$RUNTIME/wayland-0"
}

attempt() {  # <name> [env assignments...]
  local dir="$OUT/$1" pid; shift
  mkdir -p "$dir/trace"
  as_app_user WAYLAND_DISPLAY=wayland-0 XDG_SESSION_TYPE=wayland "$@" APPIMAGE="$APP" APPDIR="$ROOT" ARGV0="$APP" \
    dbus-run-session -- "$ROOT/AppRun" "${EXTRA[@]}" >"$dir/trace/stdout" 2>"$dir/trace/stderr" & pid=$!
  wait_for_exit "$pid"
  tail -c 3000 "$dir/trace/stderr" > "$dir/trace/tail"; mv "$dir/trace/tail" "$dir/trace/stderr"
}

echo "::group::native Wayland"
start_weston "$WORK.native.log"
attempt native
stop_app; kill "$WESTON"; wait "$WESTON" 2>/dev/null || true
run_json "$OUT/native/run.json"
grep -aE 'get_xdg_surface|get_toplevel|set_title|set_app_id|wl_surface[@#][0-9]+\.attach' "$WORK.native.log" | head -c 2000000 > "$OUT/native/protocol" || true
grep -avE '\.attach' "$OUT/native/protocol" | head -20 || true
show "$OUT/native/trace/stderr"
echo "::endgroup::"

if ! grep -q 'get_toplevel' "$OUT/native/protocol"; then
  echo "::group::with XWayland"
  start_weston "$WORK.xwayland.log" --xwayland
  XDISPLAY=$(grep -aoE 'xserver listening on display :[0-9]+' "$WORK.xwayland.log" | grep -oE ':[0-9]+$' | head -1)
  DISPLAY="$XDISPLAY" xhost +local:          # also starts Xwayland, which weston launches on demand
  attempt xwayland DISPLAY="$XDISPLAY"
  list_windows "$XDISPLAY" > "$OUT/xwayland/windows.tsv"
  stop_app; kill "$WESTON"; wait "$WESTON" 2>/dev/null || true
  run_json "$OUT/xwayland/run.json"
  show "$OUT/xwayland/windows.tsv" "$OUT/xwayland/trace/stderr"
  echo "::endgroup::"
fi
