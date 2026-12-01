#!/usr/bin/env bash
# Tools the sandbox needs to run and observe an AppImage. Deliberately NOT a full
# desktop: the dependency check is what tells you what a real desktop lacks.
set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y -qq --no-install-recommends \
  dbus-x11 xvfb openbox x11-xserver-utils xdotool imagemagick strace tcpdump squashfs-tools binutils \
  libfuse2t64 libgl1 libegl1 libxkbcommon-x11-0 libnss3 libasound2t64 libgbm1 libgtk-3-0t64 >/dev/null
