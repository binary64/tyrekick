#!/usr/bin/env bash
# Start the AppImage the way a user does, by running the file itself, and see whether its
# runtime can mount it.
#
# usage: fuse.sh <url> <sha256> <out-dir>
#
#   <out>/plain/     ./App.AppImage on a system with fuse3 but no libfuse2 (Ubuntu 22.04 and later)
#   <out>/extract/   ./App.AppImage --appimage-extract-and-run (needs no FUSE at all)
#   <out>/libfuse2/  ./App.AppImage again after `apt install libfuse2t64`; only if plain didn't mount
#
# No strace here: tracing would strip the setuid bit from fusermount3 and break mounting.
# shellcheck source=scripts/compat/lib.sh
. "$(dirname "$0")/lib.sh"
OUT="$3"; mkdir -p "$OUT"
RUN_SECONDS=25

sudo apt-get install -y -qq --no-install-recommends fuse3 >/dev/null
sudo apt-get remove -y -qq libfuse2t64 >/dev/null
if ldconfig -p | grep -q 'libfuse\.so\.2'; then echo "libfuse2 is still installed"; exit 1; fi
fetch_app "$1" "$2"
chmod 755 "$APP"
make_user
start_x

attempt() {  # <name> [runtime args...]
  local name="$1"; shift
  local dir="$OUT/$name" pid watcher
  mkdir -p "$dir/trace"
  echo "::group::$name: ./app.AppImage $* ${EXTRA[*]:-}"
  # Watch from outside: a FUSE mount appearing, and processes started from the app's files.
  ( while sleep 0.2; do
      grep -q ' /tmp/\.mount_[^ ]* fuse' /proc/mounts && touch "$dir/mounted"
      pgrep -u "$SANDBOX_USER" -f '^([^ ]*/)?(ba|da)?sh /tmp/(\.mount_|appimage_extracted_)|^/tmp/(\.mount_|appimage_extracted_)' >/dev/null && touch "$dir/started"
    done ) & watcher=$!
  as_app_user DISPLAY=:99 dbus-run-session -- "$APP" "$@" "${EXTRA[@]}" >"$dir/trace/stdout" 2>"$dir/trace/stderr" & pid=$!
  wait_for_exit "$pid"
  list_windows :99 > "$dir/windows.tsv"
  kill "$watcher" 2>/dev/null || true
  stop_app
  # Killing the app leaves its mount behind, which the next attempt would mistake for its own.
  awk '$2 ~ "^/tmp/[.]mount_" {print $2}' /proc/mounts | xargs -r -n1 sudo umount -l
  run_json "$dir/run.json" "mounted=$([ -e "$dir/mounted" ] && echo yes || echo no)" "started=$([ -e "$dir/started" ] && echo yes || echo no)"
  rm -f "$dir/mounted" "$dir/started"
  tail -c 3000 "$dir/trace/stderr" | tee "$dir/trace/tail"; mv "$dir/trace/tail" "$dir/trace/stderr"
  show "$dir/windows.tsv"
  echo "::endgroup::"
}

attempt plain
attempt extract --appimage-extract-and-run
if grep -q '"mounted": "no"' "$OUT/plain/run.json"; then
  sudo apt-get install -y -qq --no-install-recommends libfuse2t64 >/dev/null
  attempt libfuse2
fi
