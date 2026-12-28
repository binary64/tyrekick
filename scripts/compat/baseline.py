#!/usr/bin/env python3
"""The desktop baseline the distro matrix installs (data/desktop-baseline.json).

  baseline.py dockerfile <distro>   Dockerfile for the test container (stdout)
  baseline.py verify [<distro>...]  ask each distro's package manager what its default GNOME
                                    desktop installs (simulated, in a container) and fail if
                                    the baseline contains a package that desktop doesn't have

Never touches an AppImage. DOCKER=podman picks another container tool.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOCKER = os.environ.get("DOCKER", "docker")
UID = 1500          # the app's user, same uid on the host and in every container

INSTALL = {
    "apt": "apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends {}",
    "dnf": "dnf install -y -q --setopt=install_weak_deps=False {}",
    "pacman": "pacman -Syu --noconfirm --needed {}",
    "zypper": "zypper -n -q refresh && zypper -n -q install --no-recommends {}",
}
INSTALLED = {
    "apt": "dpkg-query -W -f '${Package}\\n'",
    "dnf": "rpm -qa --qf '%{NAME}\\n'",
    "pacman": "pacman -Qq",
    "zypper": "rpm -qa --qf '%{NAME}\\n'",
}
DESKTOP = {
    "apt": "apt-get update -qq >/dev/null 2>&1; apt-get install -s -y {} | sed -n 's/^Inst \\([^ ]*\\).*/\\1/p'",
    "dnf": "dnf -y group install --assumeno {} 2>/dev/null",
    "pacman": "pacman -Sy >/dev/null 2>&1; yes '' 2>/dev/null | pacman -Sp --print-format %n {}",
    "zypper": "zypper -n -q refresh >/dev/null; zypper -n install --dry-run --recommends {}",
}


def load():
    with open(os.path.join(REPO, "data", "desktop-baseline.json"), encoding="utf-8") as f:
        return json.load(f)


def packages(data, distro):
    return [p for c in data["components"] for p in c["packages"][distro]]


def dockerfile(data, distro):
    d = data["distros"][distro]
    return (f"FROM docker.io/{'' if '/' in d['image'] else 'library/'}{d['image']}\n"
            f"RUN {INSTALL[d['manager']].format(' '.join(packages(data, distro)))}\n"
            f"RUN useradd -m -u {UID} kicker && ldconfig\n")


def default_desktop(d):
    """Package names of the distro's default desktop, plus what its base image already has."""
    m, desktop = d["manager"], d["default_desktop"]
    image = f"docker.io/{'' if '/' in d['image'] else 'library/'}{d['image']}"
    names = set()
    script = INSTALLED[m]
    if desktop.startswith("https://"):          # Ubuntu publishes the exact list per release
        base = desktop.split()[0]
        with urllib.request.urlopen(base, timeout=60) as r:
            found = set(re.findall(r"ubuntu-[0-9.]+-desktop-amd64\.manifest", r.read().decode()))
        newest = max(found, key=lambda x: [int(n) for n in re.findall(r"\d+", x)])
        with urllib.request.urlopen(base + newest, timeout=60) as r:
            names |= {ln.split()[0].split(":")[0] for ln in r.read().decode().splitlines() if ln.strip()}
    else:
        script += "; " + DESKTOP[m].format(desktop)
    p = subprocess.run([DOCKER, "run", "--rm", image, "bash", "-c", script],
                       capture_output=True, text=True, timeout=1200)
    return names | set(p.stdout.split())


def verify(data, distros):
    bad = 0
    for distro in distros:
        have, want = default_desktop(data["distros"][distro]), packages(data, distro)
        extra = [p for p in want if p not in have]
        print(f"{distro}: {len(want)} baseline packages, {len(have)} names in the default desktop, "
              f"not in it: {' '.join(extra) or 'none'}", flush=True)
        bad += bool(extra)
    return bad


if __name__ == "__main__":
    baseline = load()
    if sys.argv[1:2] == ["dockerfile"] and len(sys.argv) == 3 and sys.argv[2] in baseline["distros"]:
        print(dockerfile(baseline, sys.argv[2]), end="")
    elif sys.argv[1:2] == ["verify"]:
        sys.exit(verify(baseline, sys.argv[2:] or list(baseline["distros"])))
    else:
        sys.exit(__doc__)
