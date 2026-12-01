#!/usr/bin/env python3
"""Turn the raw sandbox evidence into report.json (runs in the sandbox job)."""
import argparse
import configparser
import glob
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone

p = argparse.ArgumentParser()
for a in ("slug", "url", "app", "root", "trace", "windows", "net", "exit-code",
          "elapsed", "run-seconds", "extra", "out"):
    p.add_argument("--" + a, default="")
A = p.parse_args()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def appimage_type(path):
    with open(path, "rb") as f:
        head = f.read(11)
    if head[8:10] == b"AI":
        return int(head[10])
    return None



def unbundled_needs(root, files):
    """Every DT_NEEDED soname of every bundled x86-64 ELF that the AppImage does not
    itself ship. Read with readelf, so nothing in the AppImage is executed. The
    resolve job decides which of these a stock desktop is actually missing."""
    shipped = {os.path.basename(f) for f in files}
    shipped |= {os.path.basename(os.path.join(d, x)) for d, ds, _ in os.walk(root) for x in ds}
    needs = {}
    for f in files:
        try:
            if os.path.islink(f) or not os.path.isfile(f) or os.path.getsize(f) > 300 * 1024 * 1024:
                continue
            with open(f, "rb") as fh:
                h = fh.read(20)
            # ELF, 64-bit, little-endian, e_machine == EM_X86_64 (62)
            if h[:4] != b"\x7fELF" or h[4] != 2 or h[5] != 1 or int.from_bytes(h[18:20], "little") != 62:
                continue
            out = subprocess.run(["readelf", "-dW", f], capture_output=True, text=True, timeout=20).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        for so in re.findall(r"\(NEEDED\)\s+Shared library: \[([^\]]+)\]", out):
            if so not in shipped:
                needs.setdefault(so, set()).add(os.path.relpath(f, root))
    return {so: sorted(by)[:5] for so, by in sorted(needs.items())[:300]}


# ------------------------------------------------------------------ static
static = {}
static["size_bytes"] = os.path.getsize(A.app)
static["sha256"] = sha256(A.app)
static["appimage_type"] = appimage_type(A.app)
static["unpacked"] = os.path.isdir(A.root)

desktop = {}
if static["unpacked"]:
    files = [os.path.join(d, f) for d, _, fs in os.walk(A.root) for f in fs]
    static["file_count"] = len(files)
    static["unpacked_bytes"] = sum(os.path.getsize(f) for f in files if os.path.isfile(f) and not os.path.islink(f))
    dfs = glob.glob(os.path.join(A.root, "*.desktop"))
    if dfs:
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            cp.read(dfs[0], encoding="utf-8")
            e = cp["Desktop Entry"]
            desktop = {k: e.get(k) for k in ("Name", "Comment", "Exec", "Categories", "Icon") if e.get(k)}
        except Exception as ex:  # noqa: BLE001
            desktop = {"error": str(ex)[:200]}
    static["desktop_entry"] = desktop
    static["appstream"] = bool(glob.glob(os.path.join(A.root, "usr/share/metainfo/*.xml"))
                               or glob.glob(os.path.join(A.root, "usr/share/appdata/*.xml")))
    static["electron"] = bool(glob.glob(os.path.join(A.root, "**/resources/app.asar"), recursive=True)
                              or os.path.exists(os.path.join(A.root, "chrome-sandbox")))
    apprun = os.path.join(A.root, "AppRun")
    if os.path.islink(apprun):
        static["apprun"] = "symlink -> " + os.readlink(apprun)
    elif os.path.exists(apprun):
        with open(apprun, "rb") as f:
            static["apprun"] = "ELF binary" if f.read(4) == b"\x7fELF" else "script"
    # newest glibc symbol version referenced anywhere = oldest distro it can run on
    best = (0, 0)
    for f in files:
        try:
            if os.path.islink(f) or os.path.getsize(f) > 300 * 1024 * 1024:
                continue
            with open(f, "rb") as fh:
                if fh.read(4) != b"\x7fELF":
                    continue
                fh.seek(0)
                for m in re.finditer(rb"GLIBC_2\.(\d+)", fh.read()):
                    best = max(best, (2, int(m.group(1))))
        except OSError:
            continue
    static["min_glibc"] = f"{best[0]}.{best[1]}" if best != (0, 0) else None
    # best-effort icon for the report
    icon = os.path.join(A.root, ".DirIcon")
    static["has_icon"] = os.path.exists(icon)
    static["needed_unbundled"] = unbundled_needs(A.root, files)


# ------------------------------------------------------------------ dynamic
windows = []
if os.path.exists(A.windows):
    for line in open(A.windows, encoding="utf-8", errors="replace"):
        parts = line.rstrip("\n").split("\t")
        if len(parts) >= 2 and parts[1].strip():
            g = dict(re.findall(r"(WIDTH|HEIGHT)=(\d+)", parts[2] if len(parts) > 2 else ""))
            w, h = int(g.get("WIDTH", 0)), int(g.get("HEIGHT", 0))
            if w * h >= 100 * 100:
                windows.append({"title": parts[1][:200], "width": w, "height": h})

execs, connects, writes, deleted = set(), set(), set(), set()
home = "/home/kicker"
for path in glob.glob(os.path.join(A.trace, "strace*")):
    for line in open(path, encoding="utf-8", errors="replace"):
        if "execve(" in line and "= 0" in line:
            m = re.search(r'execve\("([^"]+)"', line)
            if m:
                execs.add(m.group(1).replace(A.root, "$APPDIR"))
        elif "connect(" in line:
            m = re.search(r'sin6?_addr=inet_pton\(AF_INET6?, "([^"]+)"\)', line) or \
                re.search(r'inet_addr\("([^"]+)"\)', line)
            port = re.search(r"sin6?_port=htons\((\d+)\)", line)
            if m:
                addr = m.group(1)
                if addr not in ("127.0.0.1", "::1", "127.0.0.53"):
                    connects.add(f"{addr}:{port.group(1) if port else '?'}")
        elif "openat(" in line and re.search(r"O_(WRONLY|RDWR|CREAT)", line) and "= -1" not in line:
            m = re.search(r'openat\([^,]+, "([^"]+)"', line)
            if m:
                f = m.group(1)
                if f.startswith(home):
                    writes.add("~" + f[len(home):])
                elif not f.startswith(("/dev/", "/proc/", "/tmp/", "/run/", "/sys/", A.root)):
                    writes.add(f)
        elif re.search(r"unlink(at)?\(", line) and "= 0" in line:
            m = re.search(r'"([^"]+)"', line)
            if m and m.group(1).startswith(home):
                deleted.add("~" + m.group(1)[len(home):])


def collapse(paths, limit=40):
    """Group to folder level: ~/.cache/fontconfig/abc.cache -> ~/.cache/fontconfig/ (n files)."""
    groups = {}
    for x in paths:
        parts = x.split("/")
        key = "/".join(parts[:3]) if x.startswith("~") else "/".join(parts[:4])
        groups.setdefault(key, set()).add(x)
    out = []
    for key in sorted(groups):
        n = len(groups[key])
        out.append(key if n == 1 and key in groups[key] else f"{key}/ ({n} file{'s' if n > 1 else ''})")
    return out[:limit]


dns = set()
if os.path.exists(A.net):
    for line in open(A.net, encoding="utf-8", errors="replace"):
        m = re.search(r" (A|AAAA)\? ([^ ]+?)\.? \(", line)
        if m:
            dns.add(m.group(2))

stderr_tail = ""
se = os.path.join(A.trace, "stderr")
if os.path.exists(se):
    with open(se, "rb") as f:
        data = f.read()
    stderr_tail = data[-3000:].decode("utf-8", "replace")

exit_code = int(A.exit_code) if A.exit_code not in ("", None) else None
crash_words = re.compile(r"(?i)crash|fatal|error|exception|failed")
if windows and all(crash_words.search(w["title"]) for w in windows):
    verdict = "error-dialog"
elif windows:
    verdict = "launched"
elif exit_code is None:
    verdict = "running-no-window"
elif exit_code == 0:
    verdict = "exited-cleanly-no-window"
else:
    verdict = "crashed"

report = {
    "schema": 1,
    "slug": A.slug,
    "tested_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "source_url": A.url,
    "runner": {"image": os.environ.get("ImageOS", "") + " " + os.environ.get("ImageVersion", ""),
               "run_url": f"{os.environ.get('GITHUB_SERVER_URL','')}/{os.environ.get('GITHUB_REPOSITORY','')}/actions/runs/{os.environ.get('GITHUB_RUN_ID','')}"},
    "verdict": verdict,
    "static": static,
    "dynamic": {
        "observed_seconds": int(A.elapsed or 0),
        "exit_code": exit_code,
        "extra_args": A.extra or None,
        "windows": windows[:10],
        "processes_started": sorted(execs)[:40],
        "dns_lookups": sorted(dns)[:60],
        "outbound_connections": sorted(connects)[:60],
        "files_written": collapse(writes),
        "files_deleted": collapse(deleted),
        "stderr_tail": stderr_tail,
    },
}
with open(A.out, "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)
