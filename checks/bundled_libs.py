"""Shared libraries the AppImage ships, with the version their file names carry.

Most bundled .so files have no package metadata, so the sbom check can't name them. The file
name usually can: libpango-1.0.so.0.5000.6 is libpango-1.0, version 0.5000.6. That is the
library's own ABI numbering, not always its release number, but it changes when the library does,
which is what the history page needs.
"""
import os
import re

from tyrekick.registry import Skip

NAME = "bundled_libs"
SCHEMA = 1
PHASE = "static"
SECTION = "Packaging"
TITLE = "Bundled libraries"
ORDER = 57
LIMIT = 1500
SONAME = re.compile(r"^(lib[A-Za-z0-9_+.-]{1,100}?)(?:-(\d+(?:\.\d+)+))?\.so(?:\.(\d+(?:\.\d+)*))?$")


def split(filename):
    """("libpango-1.0", "0.5000.6") or None. libfoo-1.2.3.so.4 keeps 1.2.3 only if nothing follows .so."""
    m = SONAME.match(filename)
    if not m:
        return None
    name, dashed, version = m.groups()
    if dashed and version:
        name += "-" + dashed
    return name, version or dashed


def number(version):
    return [int(x) for x in version.split(".")]


def run(ctx):
    if ctx.root is None:
        raise Skip("the squashfs could not be unpacked")
    found = {}
    for _, dirs, files in os.walk(ctx.root):
        dirs.sort()
        for f in files:                          # links too: libfoo.so.1 often points at libfoo.so.1.2.3
            hit = split(f)
            if hit:
                found.setdefault(hit[0], set())
                if hit[1]:
                    found[hit[0]].add(hit[1])
    out = []
    for name, versions in sorted(found.items()):
        # one row per ABI number, with the longest version seen for it
        best = {}
        for v in versions:
            major = v.split(".")[0]
            best[major] = max(best.get(major, v), v, key=lambda x: (len(number(x)), number(x)))
        out += [{"name": name, "version": v} for v in sorted(best.values())] or [{"name": name, "version": None}]
    return {"count": len(found), "libraries": out[:LIMIT]}


def render(data, md, record):
    if not data["libraries"]:
        return ["None found.", ""]
    out = [f"{md.e(data['count'])} libraries, versions as in their file names.", "", "<details><summary>List</summary>", ""]
    out += [f"- `{md.html(x['name'])}` {md.e(x['version'] or '')}".rstrip()
            for x in sorted(data["libraries"], key=lambda x: (x["name"], x["version"] or ""))]
    return out + ["", "</details>", ""]
