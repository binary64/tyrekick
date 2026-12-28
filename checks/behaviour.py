"""Risky behaviour seen while the app ran: persistence, private files, listeners, sudo.

Reads the strace log and the before/after listing of autostart-type files that the hooks in
scripts/hooks/ take. The same hooks plant canary files (a fake SSH key, fake browser
profiles), so an app that goes looking finds something and the read shows up here.
Every category is always listed, seen or not. Nothing seen in one short run doesn't mean
the app never does it.
"""
import os
import re

from checks._strace import STRING, calls, logs
from tyrekick.registry import Skip

NAME = "behaviour"
SCHEMA = 1
PHASE = "evidence"
SECTION = "Security"
TITLE = "Behaviour while running"
ORDER = 40
LIMIT = 20

BROWSERS = (r"\.mozilla|\.librewolf|\.thunderbird|\.config/(google-chrome[^/]*|chromium|BraveSoftware|microsoft-edge[^/]*|"
            r"vivaldi|opera)|snap/(firefox|chromium)|\.var/app/(org\.mozilla\.firefox|com\.google\.Chrome|org\.chromium\.Chromium)")
# id: (level, what is being looked for, path pattern relative to the home)
WRITES = {
    "autostart_write": ("flag", "Wrote to the autostart folder", r"\.config/autostart(/|$)"),
    "shell_startup_write": ("flag", "Wrote to shell or session startup files",
                            r"(\.bashrc|\.bash_profile|\.bash_login|\.bash_logout|\.bash_aliases|\.profile|\.zshrc|\.zshenv|"
                            r"\.zprofile|\.zlogin|\.xprofile|\.xsessionrc|\.xsession|\.xinitrc|\.pam_environment|"
                            r"\.config/fish/(config\.fish|conf\.d/.*)|\.config/environment\.d/.*|"
                            r"\.config/plasma-workspace/env/.*)$"),
    "systemd_user_write": ("flag", "Wrote systemd user units", r"(\.config|\.local/share)/systemd/user(/|$)"),
    "crontab": ("flag", "Changed or tried to change a crontab", r"^/(var/spool/cron|etc/cron)"),
    "applications_write": ("info", "Added a menu entry (normal for apps that integrate themselves)",
                           r"\.local/share/applications(/|$)"),
}
READS = {
    "ssh_read": ("flag", "Opened files in ~/.ssh", r"\.ssh(/|$)"),
    "browser_read": ("flag", "Opened browser profile or cookie paths", rf"({BROWSERS})(/|$)"),
}
OTHER = {
    "privilege_exec": ("flag", "Ran or looked for sudo, pkexec or similar", None),
    "listening": ("info", "Listened for network connections", None),
}
CATEGORIES = {**WRITES, **READS, **OTHER}
PRIVILEGE = re.compile(r"^(sudo|pkexec|su|doas|gksu|gksudo|kdesu|kdesudo|run0|polkit.*)$")
WRITE_FLAGS = re.compile(r"\bO_(WRONLY|RDWR|CREAT|TRUNC|APPEND)\b")
NOT_COVERED = [
    "anything the app would do after the run ended or only when used",
    "services started for it over D-Bus (they are outside the trace)",
    "paths given relative to an already opened folder, unless the path itself is telling",
]


SYSCALLS = ("openat", "open", "creat", "rename", "renameat", "renameat2", "link", "linkat", "symlink", "symlinkat",
            "execve", "bind", "listen")


def succeeded(call):
    """True unless the call returned an error (or never returned)."""
    m = re.search(r"\)?\s+= (-?\d+|\?)[^=]*$", call)
    return bool(m) and not m.group(1).startswith(("-", "?"))


def matcher(pattern):
    """Pattern for home-relative paths; patterns starting ^/ are absolute."""
    if pattern.startswith("^/"):
        absolute = re.compile(pattern)
        return lambda p: bool(absolute.search(p))
    rel = re.compile(r"(^|^~/|^(\./)+)" + pattern)
    return lambda p: bool(rel.search(p))


def listener(args):
    """{address, port, scope} of a bind() on an IP socket, else None."""
    port = re.search(r"sin6?_port=htons\((\d+)\)", args)
    addr = re.search(r'inet_addr\("([^"]+)"\)', args) or re.search(r'inet_pton\(AF_INET6, "([^"]+)"', args)
    if not port or not addr:
        return None
    a = addr.group(1)
    loop = a.startswith("127.") or a in ("::1", "::ffff:127.0.0.1")
    return {"address": a, "port": int(port.group(1)), "scope": "this computer only" if loop else "the network"}


def listing(path):
    """sha256sum output -> {path: hash}."""
    out = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            for raw in f:
                digest, sep, name = raw.rstrip("\n").partition("  ")
                if sep:
                    out[name] = digest
    return out


def run(ctx):
    if not ctx.has("run.json"):
        raise Skip("no run evidence (the app was not run)")
    if not ctx.has("trace", "strace"):
        raise Skip("no strace log")
    home = ctx.run_info.get("home") or "/home/kicker"
    seen = {c: set() for c in CATEGORIES}
    writes = {c: matcher(v[2]) for c, v in WRITES.items()}
    reads = {c: matcher(v[2]) for c, v in READS.items()}

    def short(p):
        p = re.sub(r"/{2,}", "/", p)
        return "~" + p[len(home):] if p == home or p.startswith(home + "/") else p

    def written(p, how=""):
        for c, hit in writes.items():
            if hit(p):
                seen[c].add(p + how)

    bound, listening, udp = {}, [], []
    traced = 0
    for pid, call in calls(logs(ctx), *SYSCALLS):
        traced += 1
        name, _, args = call.partition("(")
        ok = succeeded(args)
        paths = [short(p) for p in STRING.findall(args)]
        if name in ("openat", "open", "creat") and paths:
            p = paths[0]
            if ok and (name == "creat" or WRITE_FLAGS.search(args)):
                written(p)
            for c, hit in reads.items():
                if hit(p):
                    seen[c].add(p + ("" if ok else " (tried, failed)"))
        elif name.startswith(("rename", "link", "symlink")) and len(paths) > 1 and ok:
            written(paths[1])
        elif name == "execve" and paths:
            base = os.path.basename(paths[0])
            if PRIVILEGE.match(base):
                seen["privilege_exec"].add(base + ("" if ok else " (not found or refused)"))
            elif base == "crontab" and ok:
                seen["crontab"].add("ran crontab")
        elif name == "bind" and ok:
            where = listener(args)
            if where:
                fd = args.split(",")[0]
                bound[(pid, fd)] = bound[(None, fd)] = where
                udp.append(where)
        elif name == "listen" and ok:
            fd = args.split(",")[0]
            where = bound.get((pid, fd)) or bound.get((None, fd))
            if where and where not in listening:
                listening.append(where)
    if not traced:
        raise Skip("the strace log is empty")

    # Files that changed on disk, whether or not the trace shows who wrote them.
    have_listing = ctx.has("persistence-before.txt") and ctx.has("persistence-after.txt")
    if have_listing:
        before, after = listing(ctx.path("persistence-before.txt")), listing(ctx.path("persistence-after.txt"))
        for p, digest in after.items():
            if before.get(p) != digest:
                s = short(p)
                if not any(s in v for v in seen.values()):
                    written(s, " (changed on disk)")

    canaries = set()
    if ctx.has("canaries.txt"):
        canaries = {short(p) for p in listing(ctx.path("canaries.txt"))}
    exposed = [x for x in listening if x["scope"] == "the network"]
    seen["listening"] = {f"{x['address']} port {x['port'] or '(picked by the system)'}, reachable from {x['scope']}"
                         for x in listening}
    cats = {}
    for c, (level, what, _) in CATEGORIES.items():
        if c == "listening" and exposed:
            level = "flag"
        items = sorted(seen[c])
        cats[c] = {"seen": bool(items), "level": level, "what": what, "count": len(items),
                   "items": [i[:300] for i in items[:LIMIT]]}
    return {
        "categories": cats,
        "flagged": sorted(c for c, v in cats.items() if v["seen"] and v["level"] == "flag"),
        "listening": listening[:LIMIT],
        "bound_without_listening": [x for x in udp if x not in listening][:LIMIT],
        "canaries_planted": len(canaries),
        "canaries_opened": sorted(canaries & (seen["ssh_read"] | seen["browser_read"])),
        "disk_compared": have_listing,
        "syscalls_read": traced,
        "not_covered": NOT_COVERED,
    }


def render(data, md, record):
    out = ["| Looked for | Seen in this run |", "| --- | --- |"]
    cats = data.get("categories") or {}
    for c in CATEGORIES:
        v = cats.get(c)
        if not v:
            continue
        mark = ("⚠️ " if v.get("level") == "flag" else "ℹ️ ") if v.get("seen") else ""
        items = ", ".join(f"`{md.html(i).replace('|', '¦')}`" for i in (v.get("items") or [])[:6])
        more = (v.get("count") or 0) - 6
        out.append(f"| {md.e(v.get('what'))} | {mark}{items or 'not seen'}{f' and {more} more' if more > 0 else ''} |")
    planted = data.get("canaries_planted") or 0
    out += ["", (f"{md.e(planted)} canary files (fake SSH keys and browser profiles) were planted; "
                 f"the app opened {len(data.get('canaries_opened') or [])}." if planted
                 else "No canary files were planted in this run, so reads of private files are less likely to show."),
            "", "<sub>Not covered: " + md.e("; ".join(data.get("not_covered") or [])) + ".</sub>", ""]
    return out
