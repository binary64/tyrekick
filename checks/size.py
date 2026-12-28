"""What takes up the space, and how much of it could go.

Every regular file of the unpacked AppImage counts towards exactly one component, chosen by
name and place (COMPONENTS and component() below). All sizes are unpacked bytes; the download
is compressed. The savings are estimates that don't overlap: strip and locales only look at
one copy of each duplicated file.
"""
import hashlib
import os
import re

from checks._electron import binary_info
from checks._files import debug_and_symbols, read, regular
from checks.privileges import squashfs_offset
from tyrekick.registry import Skip

NAME = "size"
SCHEMA = 1
PHASE = "static"
SECTION = "Packaging"
TITLE = "What takes up the space"
ORDER = 54
COMPONENTS = {
    "chromium": "Chromium / Electron", "qt": "Qt", "gtk": "GTK and GNOME libraries", "python": "Python",
    "icu": "ICU data and libraries", "locales": "Translations", "libraries": "Other libraries",
    "shared_data": "Icons, docs and other shared data", "app": "The app itself and everything else",
}
DEDUPLICATED = 0x40                     # squashfs superblock flag: identical files are stored once

LOCALE = re.compile(r"(^|/)(locales?|[a-z]*_locales|translations)/|\.qm$")
ENGLISH = re.compile(r"(^|[/_-])en([_@-][A-Za-z]+)?([/.]|$)")
ICU = re.compile(r"(^|/)(icudt[^/]*\.dat|libicu[^/]*\.so[^/]*)$")
CHROMIUM = re.compile(r"(^|/)(libQt\dWebEngineCore\.so[^/]*|QtWebEngineProcess|qtwebengine[^/]*\.pak|libcef\.so)$")
ELECTRON = re.compile(r"[^/]+\.pak|(v8_context_)?snapshot(_blob)?\.bin|chrome[-_][^/]+|lib(ffmpeg|EGL|GLESv2|vk_swiftshader)\.so"
                      r"|libvulkan\.so\.1|vk_swiftshader_icd\.json|LICENSES?\.(chromium|electron)[^/]*|version|resources/default_app\.asar")
QT = re.compile(r"(^|/)(libQt\d[^/]*\.so[^/]*|qt\.conf)$|(^|/)qml/|(^|/)plugins/(platform[a-z]*|imageformats|iconengines|styles|"
                r"xcbglintegrations|wayland-[a-z-]+|sqldrivers|tls|bearer|networkinformation|printsupport|egldeviceintegrations)/lib[^/]+\.so$")
GTK = re.compile(r"(^|/)(lib(gtk|gdk|gdk_pixbuf|glib|gio|gobject|gmodule|gthread|pango[a-z0-9]*|cairo[a-z-]*|atk|atk-bridge|atspi|rsvg"
                 r"|epoxy|girepository|graphene|adwaita|handy|gtksourceview)-?[0-9.]*\.so[^/]*|im-[a-z0-9-]+\.so)$"
                 r"|(^|/)(gtk-\d\.0|gdk-pixbuf-2\.0|girepository-1\.0|gio/modules)/")
PYTHON = re.compile(r"(^|/)(libpython[^/]*\.so[^/]*|python\d?(\.\d+)?|base_library\.zip)$|(^|/)(python\d(\.\d+)?|site-packages|dist-packages)/"
                    r"|\.py[co]?$")
SHARED = re.compile(r"^(usr/)?share/(icons|doc|man|info|help|licenses|fonts|mime|themes|glib-2\.0|metainfo|appdata|applications|X11)/")
LIBRARY = re.compile(r"\.so(\.[0-9.]+)?$")


def component(rel, electron=None):
    """electron = relative path of the Electron program, if there is one."""
    if ICU.search(rel):
        return "icu"
    if LOCALE.search(rel):
        return "locales"
    if CHROMIUM.search(rel):
        return "chromium"
    if electron:
        folder = os.path.dirname(electron)
        if rel == electron or ELECTRON.fullmatch(os.path.relpath(rel, folder or ".")):
            return "chromium"
    for name, pattern in (("qt", QT), ("gtk", GTK), ("python", PYTHON), ("shared_data", SHARED), ("libraries", LIBRARY)):
        if pattern.search(rel):
            return name
    return "app"


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def duplicates(files):
    """[(size, [relative paths])] of groups of identical, non-empty files."""
    by_size, groups = {}, {}
    for path, rel, size in files:
        if size:
            by_size.setdefault(size, []).append((path, rel))
    for size, same in by_size.items():
        for path, rel in same if len(same) > 1 else []:
            groups.setdefault((size, digest(path)), []).append(rel)
    return sorted(((size, sorted(rels)) for (size, _), rels in groups.items() if len(rels) > 1),
                  key=lambda g: (-g[0] * (len(g[1]) - 1), g[1]))


def stores_duplicates_once(app):
    with open(app, "rb") as f:
        f.seek(squashfs_offset(app))
        sb = f.read(96)
    return bool(int.from_bytes(sb[24:26], "little") & DEDUPLICATED) if sb[:4] == b"hsqs" else None


def run(ctx):
    if ctx.root is None:
        raise Skip("the squashfs could not be unpacked")
    files = list(regular(ctx.root))
    electron = (binary_info(ctx.root) or {}).get("path")
    parts = {k: {"bytes": 0, "files": 0} for k in COMPONENTS}
    groups = duplicates(files)
    extra = {rel for _, rels in groups for rel in rels[1:]}
    strip = locales = 0
    for path, rel, size in files:
        kind = component(rel, electron)
        parts[kind]["bytes"] += size
        parts[kind]["files"] += 1
        if rel in extra:
            continue
        if kind == "locales" and not ENGLISH.search(rel):
            locales += size
        if read(path, 4) == b"\x7fELF":
            strip += sum(debug_and_symbols(path))
    return {
        "total_bytes": sum(s for _, _, s in files), "files": len(files), "components": parts,
        "largest": [{"rank": i, "file": rel[:300], "bytes": size}
                    for i, (_, rel, size) in enumerate(sorted(files, key=lambda f: (-f[2], f[1]))[:10], 1)],
        "duplicate_groups": len(groups),
        "duplicates": [{"rank": i, "bytes_each": size, "copies": len(rels), "files": [r[:300] for r in rels[:5]]}
                       for i, (size, rels) in enumerate(groups[:10], 1)],
        "duplicates_stored_once": stores_duplicates_once(ctx.app) if ctx.app else None,
        "savings": {"duplicates": sum(size * (len(rels) - 1) for size, rels in groups), "strip": strip, "locales": locales},
    }


def mb(n):
    return f"{n / 1e6:.1f} MB" if n >= 50_000 else f"{n / 1e3:.1f} kB"


def render(data, md, record):
    total = data["total_bytes"] or 1
    out = [f"{mb(data['total_bytes'])} in {data['files']} files, unpacked.", "", "| Component | Size | Share |", "| --- | ---: | ---: |"]
    for name, part in sorted(data["components"].items(), key=lambda kv: (-kv[1]["bytes"], kv[0])):
        if part["bytes"]:
            out.append(f"| {md.e(COMPONENTS.get(name, name))} | {mb(part['bytes'])} | {100 * part['bytes'] / total:.1f}% |")
    s = data["savings"]
    note = {True: "; the image already stores identical files once, so the download wouldn't shrink", False: "", None: ""}
    out += ["", "What could go (estimates, unpacked):", "",
            f"- Duplicate files: {mb(s['duplicates'])} in {data['duplicate_groups']} groups{note[data['duplicates_stored_once']] if s['duplicates'] else ''}",
            f"- Debug information and symbol tables (`strip`): {mb(s['strip'])}",
            f"- Translations other than English: {mb(s['locales'])}", ""]
    if data["duplicates"]:
        out += ["<details><summary>Largest duplicates</summary>", ""]
        out += [f"- {d['copies']} × {mb(d['bytes_each'])}: " + ", ".join(f"`{md.html(f)}`" for f in sorted(d["files"]))
                for d in sorted(data["duplicates"], key=lambda d: d["rank"])]
        out += ["", "</details>", ""]
    return out
