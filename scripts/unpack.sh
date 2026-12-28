#!/usr/bin/env bash
# Download an AppImage and unpack its squashfs. Nothing from it is executed.
# usage: unpack.sh <url> <sha256> <work-dir>   -> <work-dir>/app.AppImage, <work-dir>/squashfs-root
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$3"
curl -fsSL --retry 3 --proto '=https' --max-filesize 2147483648 -o "$3/app.AppImage" "$1"
echo "$2  $3/app.AppImage" | sha256sum -c -
offset=$(python3 "$HERE/elf_end.py" "$3/app.AppImage")
unsquashfs -q -n -no-xattrs -o "$offset" -d "$3/squashfs-root" "$3/app.AppImage" >/dev/null || echo "unsquashfs reported problems"
[ -d "$3/squashfs-root" ]
chmod -R u+rwX "$3/squashfs-root"
