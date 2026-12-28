"""Will the app show up properly in a menu? Desktop file, icons and AppStream metadata.

The desktop file goes through desktop-file-validate and the metadata through
`appstreamcli validate --no-net`. Without those programs (a local reanalysis, say) the
counts are null, which means "not validated", not "no problems".
"""
import glob
import os
import re
import shutil
import struct
import subprocess

from checks._files import inside, read
from tyrekick.registry import Skip

NAME = "desktop"
SCHEMA = 1
PHASE = "static"
SECTION = "Packaging"
TITLE = "Desktop integration"
ORDER = 52
MAX_MESSAGES = 5
DESKTOP_LINE = re.compile(r"\b(error|warning|hint): (.*)$")
APPSTREAM_LINE = re.compile(r"^([EWIP]): (.*)$")
LEVELS = {"E": "error", "W": "warning", "I": "info", "P": "pedantic"}
SEVERITY = ["error", "warning", "hint", "info", "pedantic"]


def find(root, pattern):
    return sorted(glob.glob(os.path.join(glob.escape(root), pattern)))


def summary(tool, found):
    """[(level, text)] -> counts and the most serious messages, first ones first."""
    ranked = sorted(found, key=lambda m: SEVERITY.index(m[0]))[:MAX_MESSAGES]
    return {"tool": tool, "errors": sum(lv == "error" for lv, _ in found), "warnings": sum(lv == "warning" for lv, _ in found),
            "notes": sum(lv not in ("error", "warning") for lv, _ in found),
            "messages": [{"rank": i, "level": lv, "text": text[:300]} for i, (lv, text) in enumerate(ranked, 1)]}


def tool_output(*cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=60,
                       env={"PATH": os.environ.get("PATH", ""), "LC_ALL": "C.UTF-8", "HOME": "/nonexistent"})
    return p.returncode, p.stdout + p.stderr


def validate_desktop(path):
    if not shutil.which("desktop-file-validate"):
        return None
    code, text = tool_output("desktop-file-validate", path)
    found = [m.groups() for m in map(DESKTOP_LINE.search, text.replace(path, "").splitlines()) if m]
    if code and not found:
        raise RuntimeError(f"desktop-file-validate failed: {text.strip()[:200]}")
    return summary("desktop-file-validate", found)


def validate_appstream(path):
    if not shutil.which("appstreamcli"):
        return None
    code, text = tool_output("appstreamcli", "validate", "--no-net", "--no-color", path)
    found = [(LEVELS[m.group(1)], m.group(2)) for m in map(APPSTREAM_LINE.match, text.splitlines()) if m]
    if code and not found:
        raise RuntimeError(f"appstreamcli failed: {text.strip()[:200]}")
    return summary("appstreamcli", found)


def image(path):
    """{format, width, height} from the first bytes; no size for formats other than PNG."""
    head = read(path, 4096)
    if head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) >= 24:
        width, height = struct.unpack(">II", head[16:24])
        return {"format": "png", "width": width, "height": height}
    kind = "svg" if b"<svg" in head or path.endswith(".svg") else "xpm" if b"XPM" in head[:40] else "unknown"
    return {"format": kind, "width": None, "height": None}


def icons(root, name):
    """The app's own icon (Icon= in the desktop file) in the hicolor theme, and .DirIcon."""
    sizes, svg, mismatched = set(), False, []
    stem = re.sub(r"\.(png|svg|xpm)$", "", os.path.basename(name or ""))
    for p in find(root, "usr/share/icons/hicolor/*/apps/*") if stem else []:
        real = inside(root, p)
        if os.path.splitext(os.path.basename(p))[0] != stem or not real:
            continue
        got, folder = image(real), p.split(os.sep)[-3]
        if got["format"] == "svg":
            svg = True
        elif got["width"]:
            sizes.add(got["width"])
            m = re.fullmatch(r"(\d{1,4})x\d{1,4}(?:@(\d))?", folder)
            if m and int(m.group(1)) * int(m.group(2) or 1) != got["width"]:
                mismatched.append({"folder": folder[:20], "width": got["width"], "height": got["height"]})
    dir_icon, link = None, os.path.join(root, ".DirIcon")
    if inside(root, link):
        dir_icon = image(inside(root, link))
    at_root = bool(stem) and any(inside(root, os.path.join(root, stem + ext)) for ext in (".png", ".svg", ".xpm", ""))
    return {"name": (name or "")[:200] or None, "sizes": sorted(sizes), "svg": svg, "wrong_size": mismatched[:20], "at_root": at_root,
            "dir_icon": dir_icon, "dir_icon_broken": dir_icon is None and os.path.lexists(link)}


def run(ctx):
    root = ctx.root
    if root is None:
        raise Skip("the squashfs could not be unpacked")
    entries = find(root, "*.desktop")
    entry = inside(root, entries[0]) if entries else None
    m = re.search(r"^Icon\s*=\s*(.+)$", read(entry).decode("utf-8", "replace"), re.M) if entry else None
    metas = [p for folder in ("metainfo", "appdata") for p in find(root, f"usr/share/{folder}/*.xml")]
    meta = inside(root, metas[0]) if metas else None
    return {
        "desktop_file": os.path.basename(entries[0])[:200] if entry else None,
        "desktop_files": len(entries),
        "desktop_validation": validate_desktop(entry) if entry else None,
        "icon": icons(root, m.group(1).strip() if m else None),
        "appstream_file": os.path.relpath(metas[0], root)[:300] if meta else None,
        "appstream_files": len(metas),
        "appstream_validation": validate_appstream(meta) if meta else None,
    }


def render(data, md, record):
    def verdict(v):
        if v is None:
            return ["not validated (the validator wasn't available)"]
        n = [f"{v[k]} {k if v[k] != 1 else k[:-1]}" for k in ("errors", "warnings", "notes") if v[k]]
        lines = [f"{'❌' if v['errors'] else '⚠️' if v['warnings'] else '✅'} {md.e(v['tool'])}: {', '.join(n) or 'no problems'}"]
        return lines + [f"  - {md.e(x['level'])}: {md.e(x['text'])}" for x in sorted(v["messages"], key=lambda x: x["rank"])]
    out = []
    if data["desktop_file"]:
        first, *rest = verdict(data["desktop_validation"])
        out += [f"- Desktop file `{md.html(data['desktop_file'])}`: {first}", *rest]
        if data["desktop_files"] > 1:
            out.append(f"- ⚠️ {data['desktop_files']} desktop files at the top level, there should be one")
    else:
        out.append("- ❌ No desktop file at the top level")
    ic = data["icon"]
    have = ([", ".join(str(s) for s in sorted(ic["sizes"])) + " px PNG"] if ic["sizes"] else []) + (["SVG"] if ic["svg"] else [])
    out.append(f"- {'✅' if have else '⚠️'} Icon `{md.html(ic['name'])}` in the hicolor theme: {' and '.join(have) or 'none'}"
               if ic["name"] else "- ❌ The desktop file names no icon")
    out += [f"  - ⚠️ the one in `{md.html(w['folder'])}` is really {w['width']}x{w['height']}" for w in ic["wrong_size"]]
    d = ic["dir_icon"]
    if d:
        size = f", {d['width']}x{d['height']}" if d["width"] else ""
        out.append(f"- ✅ `.DirIcon` (the file manager thumbnail): {md.e(d['format'].upper())}{size}")
    else:
        out.append(f"- ⚠️ `.DirIcon` (the file manager thumbnail): {'a broken link' if ic['dir_icon_broken'] else 'missing'}")
    if data["appstream_file"]:
        first, *rest = verdict(data["appstream_validation"])
        out += [f"- AppStream metadata `{md.html(data['appstream_file'])}`: {first}", *rest]
    else:
        out.append("- ⚠️ No AppStream metadata, so software centres have no description or licence to show")
    return out + [""]
