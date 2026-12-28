#!/usr/bin/env bash
# Run one AppImage in one distro's container and capture raw evidence.
#
# usage: distro.sh <distro> <url> <sha256> <out-dir>
#
# The container has only the packages in data/desktop-baseline.json, built before the app is
# downloaded. Everything needed to observe the app stays on the host VM so it can't add
# libraries to the container: Xvfb + openbox (shared socket), the D-Bus session bus, xdotool,
# and strace, which attaches to the container's first process from outside.
# shellcheck source=scripts/compat/lib.sh
. "$(dirname "$0")/lib.sh"
DISTRO="$1"; OUT="$4"
mkdir -p "$OUT/trace"

echo "::group::build the $DISTRO container"
python3 "$COMPAT/baseline.py" dockerfile "$DISTRO" > "$OUT/Dockerfile"
IMAGE=$(sed -n 's/^FROM //p' "$OUT/Dockerfile")
for attempt in 1 2 3; do
  docker pull -q "$IMAGE" && docker build -t compat - < "$OUT/Dockerfile" && break
  if [ "$attempt" = 3 ]; then
    echo '{"not_tested": "the container could not be built (distro mirror problem)"}' > "$OUT/run.json"
    exit 0
  fi
  sleep $((attempt * 20))
done
echo "::endgroup::"
# shellcheck disable=SC2016
FACTS=$(docker run --rm compat sh -c '. /etc/os-release; echo "$PRETTY_NAME"; ldd --version 2>/dev/null | head -1 | grep -oE "[0-9]+\.[0-9]+$"')
DIGEST=$(docker image inspect --format '{{index .RepoDigests 0}}' "$IMAGE")

fetch_app "$2" "$3"
make_user
start_x
# shellcheck disable=SC2024
as_app_user DISPLAY=:99 dbus-daemon --session --nofork --address="unix:path=$RUNTIME/bus" >/dev/null 2>&1 &
sleep 1

echo "::group::run for ${RUN_SECONDS}s in $DISTRO"
GO=/tmp/compat-go; mkdir -p "$GO"
# seccomp/AppArmor off: a desktop doesn't have docker's filters, and this VM is thrown away.
docker run -d --name app --user "$SANDBOX_UID:$SANDBOX_UID" \
  --cap-drop ALL --security-opt no-new-privileges --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  --ipc host --pids-limit 4000 --hostname desktop \
  -v "$WORK:$WORK:ro" -v /tmp/.X11-unix:/tmp/.X11-unix:ro -v "$RUNTIME:$RUNTIME" -v "$GO:$GO:ro" \
  -e DISPLAY=:99 -e HOME=/home/kicker -e USER=kicker -e LANG=C.UTF-8 -e APPIMAGE="$APP" -e APPDIR="$ROOT" -e ARGV0="$APP" \
  -e XDG_RUNTIME_DIR="$RUNTIME" -e DBUS_SESSION_BUS_ADDRESS="unix:path=$RUNTIME/bus" \
  -e GTK_IM_MODULE=gtk-im-context-simple -e QT_IM_MODULE=compose -e XMODIFIERS= -e NO_AT_BRIDGE=1 -w /home/kicker \
  compat sh -c "while [ ! -e $GO/go ]; do sleep 0.2; done; exec \"\$@\"" sh "$ROOT/AppRun" "${EXTRA[@]}"
sudo strace -f -qq -tt -s 256 -o "$WORK.strace" -e trace=execve,openat,writev -e signal=none \
  -p "$(docker inspect --format '{{.State.Pid}}' app)" >/dev/null 2>&1 &
sleep 2
touch "$GO/go"

# shellcheck disable=SC2034  # EXIT_CODE and ELAPSED are read by run_json
EXIT_CODE=""; START=$(date +%s)
for _ in $(seq 1 "$RUN_SECONDS"); do
  if [ "$(docker inspect --format '{{.State.Running}}' app)" != true ]; then
    EXIT_CODE=$(docker inspect --format '{{.State.ExitCode}}' app); break
  fi
  sleep 1
done
ELAPSED=$(( $(date +%s) - START ))
list_windows :99 > "$OUT/windows.tsv"
DISPLAY=:99 import -window root "$OUT/screenshot.png" 2>/dev/null || true
docker logs app 2>"$OUT/trace/stderr.full" | tail -c 3000 > "$OUT/trace/stdout" || true
tail -c 3000 "$OUT/trace/stderr.full" > "$OUT/trace/stderr"; rm "$OUT/trace/stderr.full"
docker kill app >/dev/null 2>&1 || true
echo "::endgroup::"

sleep 1
sudo cat "$WORK.strace" | grep -E '\.so|execve|writev\(2,|resumed' > "$OUT/trace/strace" || true
run_json "$OUT/run.json" "os=$(sed -n 1p <<<"$FACTS")" "glibc=$(sed -n 2p <<<"$FACTS")" "image=$DIGEST"
show "$OUT/windows.tsv" "$OUT/trace/stderr"
