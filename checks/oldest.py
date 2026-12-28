"""The oldest Debian, Ubuntu, Fedora and RHEL release that satisfies every bundled ELF.

Reads the version-needs table (`readelf -V`) of every bundled ELF for the AppImage's own CPU
and takes the newest GLIBC_, GLIBCXX_ and CXXABI_ version anything asks for, plus the GTK/Qt
major it links against. A requirement only limits the distro if the AppImage doesn't ship the
library that satisfies it (libstdc++.so.6, GTK, Qt). data/distro-versions.json says what each
release offers. A side tool counts as much as the main program, so the page names the files that
drove the answer. Other missing libraries are the deps check's business.
"""
import json
import os
import re
import subprocess

from tyrekick.registry import REPO, Skip

NAME = "oldest"
SCHEMA = 1
PHASE = "static"
ORDER = 2

TABLE = os.path.join(REPO, "data", "distro-versions.json")
FAMILIES = {"debian": "Debian", "ubuntu": "Ubuntu", "fedora": "Fedora", "rhel": "RHEL"}
PROVIDER = {"GLIBC": "libc.so.6", "GLIBCXX": "libstdc++.so.6", "CXXABI": "libstdc++.so.6"}
VERSION = re.compile(r"Name: (GLIBC|GLIBCXX|CXXABI)_(\d+(?:\.\d+)+|ABI_DT_RELR)\s")
TOOLKITS = [("gtk", 2, re.compile(r"^libgtk-x11-2\.0\.so")), ("gtk", 3, re.compile(r"^libgtk-3\.so")),
            ("gtk", 4, re.compile(r"^libgtk-4\.so")), ("qt", 5, re.compile(r"^libQt5Core\.so")),
            ("qt", 6, re.compile(r"^libQt6Core\.so"))]


def key(version):
    return tuple(int(x) for x in version.split("."))


def elf_machine(path):
    """e_machine of a little-endian ELF, else None."""
    with open(path, "rb") as f:
        h = f.read(20)
    return int.from_bytes(h[18:20], "little") if h[:4] == b"\x7fELF" and len(h) == 20 and h[5] == 1 else None


def needs(readelf_output):
    """[(family, version)] from `readelf -VW`. Only the needs section, not what a library defines."""
    out = []
    in_needs = False
    for line in readelf_output.splitlines():
        if line.startswith("Version "):
            in_needs = line.startswith("Version needs section")
        m = VERSION.search(line + " ") if in_needs else None
        if m:
            # DT_RELR support arrived in glibc 2.36
            out.append((m.group(1), "2.36" if m.group(2) == "ABI_DT_RELR" else m.group(2)))
    return out


def oldest(releases, required, toolkits):
    """{family: first release that satisfies everything, or None}."""
    result = {}
    for family in FAMILIES:
        result[family] = next((r["version"] for r in releases if r["family"] == family
                               and all(key(r[f]) >= key(v) for f, v in required.items())
                               and all(major in r[kind] for kind, major in toolkits)), None)
    return result


def run(ctx):
    if ctx.root is None:
        raise Skip("the squashfs could not be unpacked")
    machine = elf_machine(ctx.app)
    names, best, linked = set(), {}, {}
    for folder, dirs, files in sorted(os.walk(ctx.root)):
        names |= set(files) | set(dirs)
        for fn in sorted(files):
            path = os.path.join(folder, fn)
            if os.path.islink(path) or not os.path.isfile(path) or elf_machine(path) != machine:
                continue
            rel = os.path.relpath(path, ctx.root)
            try:
                out = subprocess.run(["readelf", "-dVW", path], capture_output=True, text=True,
                                     errors="replace", timeout=60).stdout
            except subprocess.SubprocessError:
                continue
            for family, version in needs(out):
                have = best.get(family)
                if have is None or key(version) > key(have[0]):
                    best[family] = (version, {rel})
                elif version == have[0]:
                    have[1].add(rel)
            for so in re.findall(r"\(NEEDED\)\s+Shared library: \[([^\]]+)\]", out):
                for kind, major, rx in TOOLKITS:
                    if rx.match(so):
                        linked.setdefault((kind, major), so)
    if not best:
        raise Skip("no bundled ELF asks for a glibc or libstdc++ version")

    symbols = {f: {"version": v, "bundled": PROVIDER[f] in names, "needed_by": sorted(by)[:5], "files": len(by)}
               for f, (v, by) in best.items()}
    toolkits = [{"toolkit": kind, "major": major, "bundled": so in names} for (kind, major), so in linked.items()]
    with open(TABLE, encoding="utf-8") as f:
        table = json.load(f)
    required = {f: s["version"] for f, s in symbols.items() if not s["bundled"]}
    return {"symbols": symbols, "toolkits": toolkits, "table": table["measured"],
            "oldest": oldest(table["releases"], required,
                             [(t["toolkit"], t["major"]) for t in toolkits if not t["bundled"]])}


def render(data, md, record):
    def cell(text):
        return md.html(text).replace("|", "\\|")

    names = [f"{label} {md.e(data['oldest'][f])}" if data["oldest"].get(f) else f"{label}: none yet"
             for f, label in FAMILIES.items()]
    out = ["## Oldest system that has what it needs", "", f"**{' · '.join(names)}**", "",
           "| Needs | Newest version asked for | Asked for by |", "| --- | --- | --- |"]
    for family in PROVIDER:
        s = data["symbols"].get(family)
        if s:
            more = f" and {s['files'] - 1} more" if s["files"] > 1 else ""
            out.append(f"| {PROVIDER[family]}{' (bundled, so no limit)' if s['bundled'] else ''} | "
                       f"`{family}_{md.html(s['version'])}` | `{cell(s['needed_by'][0])}`{more} |")
    toolkits = [f"{ {'gtk': 'GTK', 'qt': 'Qt'}.get(t['toolkit'], '') } {md.e(t['major'])}".strip()
                + (" (bundled, so no limit)" if t["bundled"] else "")
                for t in sorted(data["toolkits"], key=lambda t: (t["toolkit"], t["major"]))]
    if toolkits:
        out += ["", f"Links against {', '.join(toolkits)}."]
    out += ["", f"<sub>From the symbol versions of every bundled ELF, against what each release ships "
            f"([table](../../data/distro-versions.json), measured {md.e(data['table'])}, starting at Debian 10, "
            "Ubuntu 18.04, Fedora 36 and RHEL 8). If only a side tool needs the newest version, the main program may start on something older; "
            "other missing libraries can still stop it.</sub>", ""]
    return out
