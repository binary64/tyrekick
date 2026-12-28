#!/usr/bin/env python3
"""Measure one or more releases for data/distro-versions.json, one JSON row per release.

  measure.py debian:12 fedora:45 almalinux:9 ...

Runs the official container image and reads glibc's version, the newest GLIBCXX_/CXXABI_
symbol version in its libstdc++.so.6, and the GTK/Qt majors its repositories offer.
DOCKER=podman picks another container tool.
"""
import json
import os
import subprocess
import sys

DOCKER = os.environ.get("DOCKER", "docker")
SCRIPT = r"""
echo "GLIBC $(ldd --version | head -1 | grep -oE '[0-9]+\.[0-9]+$')"
lib=$(ls /usr/lib/*-linux-gnu/libstdc++.so.6 /usr/lib64/libstdc++.so.6 2>/dev/null | head -1)
echo "GLIBCXX $(grep -aoE 'GLIBCXX_3\.4\.[0-9]+' "$lib" | sort -uV | tail -1 | cut -d_ -f2)"
echo "CXXABI $(grep -aoE 'CXXABI_1\.3\.[0-9]+' "$lib" | sort -uV | tail -1 | cut -d_ -f2)"
if command -v apt-get >/dev/null; then
  # Debian 10 has moved to the archive
  grep -q buster /etc/os-release && sed -i 's/deb.debian.org/archive.debian.org/;s/security.debian.org/archive.debian.org/;/-updates/d' /etc/apt/sources.list
  apt-get update -qq >/dev/null 2>&1
  has() { apt-cache pkgnames | grep -qxE "$2" && echo "$1"; }
  has "gtk 2" 'libgtk2.0-0(t64)?'; has "gtk 3" 'libgtk-3-0(t64)?'; has "gtk 4" 'libgtk-4-1'
  has "qt 5" 'libqt5core5(a|t64)'; has "qt 6" 'libqt6core6(t64)?'
else
  has() { [ -n "$(dnf -q repoquery --whatprovides "$2()(64bit)" 2>/dev/null)" ] && echo "$1"; }
  has "gtk 2" libgtk-x11-2.0.so.0; has "gtk 3" libgtk-3.so.0; has "gtk 4" libgtk-4.so.1
  has "qt 5" libQt5Core.so.5; has "qt 6" libQt6Core.so.6
fi
true
"""

for image in sys.argv[1:] or sys.exit(__doc__):
    name, _, version = image.partition(":")
    row = {"family": {"almalinux": "rhel"}.get(name, name), "version": version, "gtk": [], "qt": [],
           "source": f"docker.io/library/{image}"}
    out = subprocess.run([DOCKER, "run", "--rm", row["source"], "bash", "-c", SCRIPT],
                         capture_output=True, text=True, timeout=900, check=True).stdout
    for key, value in (line.split() for line in out.splitlines()):
        if key in ("gtk", "qt"):
            row[key].append(int(value))
        else:
            row[key] = value
    print(json.dumps(row), flush=True)
