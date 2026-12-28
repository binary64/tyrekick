"""What does the app leave behind in the home folder and /tmp, and how do you remove it?

Compares the file listings taken just before and just after the run (scripts/hooks/tree.sh).
The delete list is built to be safe to paste: only things that did not exist before, only
inside the home folder, never a folder other programs use too, and only plain file names.
The listing comes from the job that ran the app, so render() checks every line again.
"""
import re

from checks._launch import at_work
from checks.dynamic import group_key
from tyrekick.registry import Skip

NAME = "leftovers"
SCHEMA = 1
PHASE = "evidence"
SECTION = "Behaviour"
TITLE = "What it leaves behind"
ORDER = 24
LIMIT = 60

# Folders every program shares. What an app puts in them can be its own; they never are.
CONTAINERS = re.compile(
    r"^(\.cache|\.config|\.local|\.local/(bin|share|state|lib)|\.config/(autostart|systemd|systemd/user|environment\.d)|"
    r"\.local/share/(applications|desktop-directories|metainfo|man|man/man\d|systemd|systemd/user|fonts|themes|sounds|"
    r"icons(/[^/]+){0,3}|bash-completion(/completions)?))$")
# Things that belong to the desktop, a toolkit, another program or you. Never in the delete list.
SHARED = re.compile(
    r"^(\.cache/(fontconfig|mesa_shader_cache[^/]*|nvidia|gstreamer-1\.0|thumbnails|dconf|ibus|gtk-4\.0|glycin|qtshadercache[^/]*|"
    r"radv_builtin_shaders[^/]*|QtProject|webkitgtk|pip|yarn|go-build)|"
    r"\.config/(dconf|gtk-[234]\.0|gtkrc[^/]*|ibus|fcitx5?|pulse|menus|enchant|QtProject\.conf|Trolltech\.conf|kdeglobals|"
    r"mimeapps\.list|user-dirs\.[^/]+|google-chrome[^/]*|chromium|BraveSoftware|microsoft-edge[^/]*|"
    r"git|gh|qt[56]ct|Kvantum|containers|flatpak|vlc)|"
    r"\.local/share/(pki|mime|flatpak|containers|webkitgtk|vulkan|QtProject|Steam|gnupg|kwalletd|gvfs-metadata|keyrings|Trash|dbus-1|"
    r"recently-used\.xbel[^/]*|applications/mimeinfo\.cache|"
    r"applications/mimeapps\.list)|"
    r"\.fontconfig|\.nv|\.pki|\.ssh|\.gnupg|\.mozilla|\.thunderbird|\.java|\.dbus|\.gvfs|\.pulse[^/]*|"
    r"\.cargo|\.rustup|\.npm|\.wine|\.steam|\.docker|\.kube|\.aws|\.gitconfig|\.var|\.local/state/wireplumber|snap|"
    r"\.(bash|zsh|z?profile|z?login|xprofile|xsession|xinitrc|pam_environment|gtkrc|ICEauthority|Xauthority)[^/]*|"
    r"Desktop|Documents|Downloads|Music|Pictures|Public|Templates|Videos)(?=/|$)")
PLAIN = re.compile(r"^~(/[\w .+@%=,:()\[\]{}&#!-]+)+$")
RANDOM = re.compile(r"([._-]|scoped_dir)(?=[A-Za-z0-9]{6}(/|$))(?=[a-zA-Z]*[A-Z0-9])(?=[A-Z0-9]*[a-z])[A-Za-z0-9]{6}(?=/|$)")


def listing(path):
    """{path: (type, size, mtime)}"""
    out = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for entry in f.read().split("\0"):
            parts = entry.split("\t", 3)
            if len(parts) == 4 and parts[1].isdigit():
                out[parts[3]] = (parts[0], int(parts[1]), parts[2])
    return out


def removable(path):
    """True if `path` ("~/...") may appear in a command people paste."""
    rel = path[2:]
    return bool(path.startswith("~/") and len(path) <= 300 and PLAIN.match(path) and path.isprintable()
                and not any(p.strip() in ("", ".", "..") for p in rel.split("/"))
                and not CONTAINERS.match(rel) and not SHARED.match(rel))


def command(path):
    return f"rm -rf -- ~/'{path[2:]}'"


def owner(rel, before):
    """(kind, path) for one new entry: the topmost thing that is only there because of the app."""
    shared = SHARED.match(rel)
    if shared:
        return "shared", shared.group(0)
    parts = rel.split("/")
    for i in range(1, len(parts) + 1):
        top = "/".join(parts[:i])
        if top not in before and not CONTAINERS.match(top):
            return "own", top
    return "container", rel


def run(ctx):
    if not (ctx.has("tree-before.txt") and ctx.has("tree-after.txt")):
        raise Skip("this run has no listing from before the app started")
    home = (ctx.run_info.get("home") or "/home/kicker") + "/"
    before, after = listing(ctx.path("tree-before.txt")), listing(ctx.path("tree-after.txt"))
    if not before:
        raise Skip("the listing from before the app started is empty")

    def short(p):
        return "~/" + p[len(home):] if p.startswith(home) else p

    known = {short(p)[2:] for p in before if p.startswith(home)}
    created = {short(p): v for p, v in after.items() if p not in before}
    groups, own, shared = {}, set(), set()
    for path, (kind, size, _) in created.items():
        g = groups.setdefault(RANDOM.sub(r"\1XXXXXX", group_key(path)), {"files": 0, "folders": 0, "bytes": 0})
        g["folders" if kind == "d" else "files"] += 1
        g["bytes"] += 0 if kind == "d" else size
        if path.startswith("~/"):
            what, top = owner(path[2:], known)
            if what != "container":
                (own if what == "own" else shared).add("~/" + top)
    changed = {short(p) for p, v in after.items() if p in before and v[0] != "d" and v != before[p]}
    # A shared folder that only gained sub-folders is not worth a line
    rows = [{"path": p[:300], **g} for p, g in groups.items() if g["files"] or not CONTAINERS.match(p[2:])]
    rows.sort(key=lambda r: (-r["bytes"], r["path"]))
    remove = sorted(p for p in own if removable(p))
    return {
        "files": sum(v[0] != "d" for v in created.values()),
        "folders": sum(v[0] == "d" for v in created.values()),
        "bytes": sum(v[1] for v in created.values() if v[0] != "d"),
        "groups": rows[:LIMIT],
        "group_count": len(rows),
        "changed": sorted(p[:300] for p in changed)[:LIMIT],
        "remove": remove[:LIMIT],
        "shared": sorted(p[:300] for p in shared)[:LIMIT],
        "not_listed": len(own) - len(remove[:LIMIT]),
    }


def size(n):
    return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{n / 1e3:.1f} kB" if n >= 1000 else f"{n} bytes"


def render(data, md, record):
    data, about = at_work(NAME, data, record, md)
    out = [about, ""] if about else []
    if not data["files"] and not data["folders"]:
        return [*out, "Nothing new in the home folder or `/tmp`.", ""]
    n, d = int(data["files"]), int(data["folders"])
    out += [f"{n} new file{'s' * (n != 1)} in {d} new folder{'s' * (d != 1)}, {size(data['bytes'])}.", "",
           "| Where | Files | Size |", "| --- | --: | --: |"]
    for g in sorted(data["groups"], key=lambda g: (-g["bytes"], g["path"])):
        out.append(f"| `{md.html(g['path']).replace('|', '¦')}` | {int(g['files'])} | {size(g['bytes'])} |")
    if data["group_count"] > len(data["groups"]):
        out.append(f"| and {int(data['group_count']) - len(data['groups'])} more | | |")
    if data["changed"]:
        out += ["", "Changed files that were already there: " + ", ".join(f"`{md.html(p)}`" for p in data["changed"])]
    remove = [p for p in data["remove"] if removable(p)]
    if remove:
        out += ["", "To remove it all, **including your settings and anything the app keeps there**, "
                "close the app, leave out anything another program of yours also uses, and run:", "",
                *md.fence("\n".join(command(p) for p in remove), "bash")]
    if data["shared"]:
        out += ["", "Not in that list, because other programs or you use them too: "
                + ", ".join(f"`{md.html(p)}`" for p in data["shared"])]
    if data["not_listed"] > 0:
        out += ["", f"{int(data['not_listed'])} more left out of the list (unusual names, or too many)."]
    return out + ["", "<sub>From one short run nobody touched, ended by force, so temporary files it would tidy up on a normal "
                  "exit are included. Use may create more.</sub>", ""]
