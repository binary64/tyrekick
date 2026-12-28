"""What the app did while it ran: windows, processes, DNS, connections, files.

Reads only the raw evidence captured in the sandbox (strace log, packet captures, window
list, stderr), so it can be re-run later from an evidence bundle without the app.
"""
import glob
import os
import re

from checks import _net
from tyrekick.registry import Skip

NAME = "dynamic"
SCHEMA = 1
PHASE = "evidence"
ORDER = 20


def read_lines(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        yield from f


def group_key(path):
    """The folder a path is reported under: ~/.cache/x, ~/.local/share/x, /tmp/x, /var/cache/x."""
    depth = 4 if path.startswith("~/.local/") or not path.startswith(("~", "/tmp/")) else 3
    return "/".join(path.split("/")[:depth])


def collapse(paths, limit=40):
    """Group to folder level: ~/.cache/fontconfig/abc.cache -> ~/.cache/fontconfig/ (n files)."""
    groups = {}
    for x in paths:
        groups.setdefault(group_key(x), set()).add(x)
    out = []
    for key in sorted(groups):
        n = len(groups[key])
        out.append(key if n == 1 and key in groups[key] else f"{key}/ ({n} file{'s' if n > 1 else ''})")
    return out[:limit]


def run(ctx):
    if not ctx.has("run.json"):
        raise Skip("no run evidence (the app was not run)")
    info = ctx.run_info
    appdir = info.get("appdir") or "/nonexistent-appdir"
    home = info.get("home") or "/home/kicker"

    windows = []
    if ctx.has("windows.tsv"):
        for line in read_lines(ctx.path("windows.tsv")):
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1].strip():
                g = dict(re.findall(r"(WIDTH|HEIGHT)=(\d+)", parts[2] if len(parts) > 2 else ""))
                w, h = int(g.get("WIDTH", 0)), int(g.get("HEIGHT", 0))
                if w * h >= 100 * 100:
                    windows.append({"title": parts[1][:200], "width": w, "height": h})

    execs, connects, writes, deleted = set(), set(), set(), set()
    for path in sorted(glob.glob(ctx.path("trace", "strace*"))):
        for line in read_lines(path):
            if "execve(" in line and "= 0" in line:
                m = re.search(r'execve\("([^"]+)"', line)
                if m:
                    execs.add(m.group(1).replace(appdir, "$APPDIR"))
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
                    elif not f.startswith(("/dev/", "/proc/", "/tmp/", "/run/", "/sys/", appdir)):
                        writes.add(f)
            elif re.search(r"unlink(at)?\(", line) and "= 0" in line:
                m = re.search(r'"([^"]+)"', line)
                if m and m.group(1).startswith(home):
                    deleted.add("~" + m.group(1)[len(home):])

    try:
        dns = (_net.app_traffic(ctx) or {}).get("dns_names", [])
    except ValueError:               # a damaged capture must not cost us the verdict; `network` reports it
        dns = []

    stderr_tail = ""
    if ctx.has("trace", "stderr"):
        with open(ctx.path("trace", "stderr"), "rb") as f:
            stderr_tail = f.read()[-3000:].decode("utf-8", "replace")

    return {
        "observed_seconds": int(info.get("elapsed") or 0),
        "exit_code": info.get("exit_code"),
        "extra_args": info.get("extra_args") or None,
        "windows": windows[:10],
        "processes_started": sorted(execs)[:40],
        "dns_lookups": sorted(dns)[:60],
        "outbound_connections": sorted(connects)[:60],
        "files_written": collapse(writes),
        "files_deleted": collapse(deleted),
        "stderr_tail": stderr_tail,
    }


def verdict(data):
    """The record's headline verdict (a check may define verdict(data); the first by ORDER wins).

    launched | error-dialog | running-no-window | exited-cleanly-no-window | crashed."""
    windows = data.get("windows") or []
    exit_code = data.get("exit_code")
    crash_words = re.compile(r"(?i)crash|fatal|error|exception|failed")
    if windows and all(crash_words.search(w["title"]) for w in windows):
        return "error-dialog"
    if windows:
        return "launched"
    if exit_code is None:
        return "running-no-window"
    if exit_code == 0:
        return "exited-cleanly-no-window"
    return "crashed"


def render(data, md, record):
    dy = data
    windows = sorted(dy.get("windows") or [], key=lambda w: -(w.get("width", 0) * w.get("height", 0)))
    network = []
    if ((record.get("checks") or {}).get("network") or {}).get("status") != "ok":     # it has a section of its own
        network = ["**DNS lookups**", "", md.bullets(dy.get("dns_lookups")), "",
                   "**Outbound connections**", "", md.bullets(dy.get("outbound_connections")), ""]
    return [
        f"## What it did in {md.e(dy.get('observed_seconds'))} seconds",
        "",
        f"Exit code: `{md.e(dy.get('exit_code'))}` (empty = still running when stopped)"
        + (f" · launched with `{md.e(dy.get('extra_args'))}`" if dy.get("extra_args") else ""),
        "",
        "**Windows**",
        "",
        "\n".join(f"- {md.e(w['title'])} ({w['width']}×{w['height']})" for w in windows) or "_no window appeared_",
        "",
        *network,
        "**Processes started**", "", md.bullets(dy.get("processes_started")), "",
        "**Files written outside the app**", "", md.bullets(dy.get("files_written")), "",
        "**Files deleted in home**", "", md.bullets(dy.get("files_deleted")), "",
        "<details><summary>stderr (last 3 KB)</summary>", "", *md.fence(dy.get("stderr_tail") or ""), "</details>", "",
    ]
