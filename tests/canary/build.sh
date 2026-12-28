#!/usr/bin/env bash
# Build a tiny AppImage-shaped file from tests/canary/AppRun: a real ELF (standing in for the
# runtime, never run) followed by a squashfs with a setuid file and one with a capability.
# usage: build.sh <out.AppImage>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/dir"
install -m 755 "$here/AppRun" "$tmp/dir/AppRun"
cp /bin/true "$tmp/dir/setuid-tool"
cp /bin/true "$tmp/dir/raw-net-tool"
# m = mode; x = extended attribute (this value is cap_net_raw=ep)
printf '%s\n' 'setuid-tool m 4755 0 0' 'raw-net-tool x security.capability=0sAQAAAgAgAAAAAAAAAAAAAAAAAAA=' > "$tmp/pseudo"
mksquashfs "$tmp/dir" "$tmp/fs" -quiet -no-progress -all-root -pf "$tmp/pseudo"
cp /bin/true "$tmp/app"
end=$(python3 "$here/../../scripts/elf_end.py" "$tmp/app")
truncate -s "$end" "$tmp/app"
printf 'AI\002' | dd of="$tmp/app" bs=1 seek=8 conv=notrunc status=none
cat "$tmp/fs" >> "$tmp/app"
install -m 755 "$tmp/app" "$1"
