#!/usr/bin/env bash
# Install a pinned scanner binary into /usr/local/bin, checked against its sha256.
# usage: get-tool.sh syft|grype
set -euo pipefail
case "$1" in
  syft)  V=1.58.0;  SHA=8bf6b1b9f1cd0b9eaca595f8f4b45f5d2815850a5b0f78d31fac0023772d24e8 ;;
  grype) V=0.124.0; SHA=eac3d7bfde660dcf286c32da3e470e1dd957fe5fe31bf4b32967587b35fb28fe ;;
  *) echo "unknown tool $1"; exit 1 ;;
esac
[ "$(uname -m)" = x86_64 ] || { echo "$1 is only pinned for x86_64"; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL --retry 3 -o "$tmp/t.tgz" "https://github.com/anchore/$1/releases/download/v$V/$1_${V}_linux_amd64.tar.gz"
echo "$SHA  $tmp/t.tgz" | sha256sum -c -
tar -xzf "$tmp/t.tgz" -C "$tmp" "$1"
sudo install -m 755 "$tmp/$1" "/usr/local/bin/$1"
"$1" version | sed -n '1,3p'
