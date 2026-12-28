"""Files that help developers and do nothing for users.

A file can count in more than one category (a header inside a test folder, say), so the
numbers are not meant to be added up. Archives such as Electron's asar are not opened.
"""
import os
import re

from checks._files import debug_and_symbols, read, regular
from tyrekick.registry import Skip

NAME = "clutter"
SCHEMA = 1
PHASE = "static"
SECTION = "Packaging"
TITLE = "Development leftovers"
ORDER = 56
WHAT = {
    "debug_info": "Programs and libraries with debug information",
    "symbol_tables": "Programs and libraries with a symbol table (not stripped)",
    "static_archives": "Static libraries (`.a`)",
    "headers": "C and C++ headers",
    "python_cache": "Python bytecode (`.pyc`)",
    "tests": "Test folders",
    "git": "Git data",
}
TESTS = re.compile(r"(^|/)(tests?|__tests__|testsuite)/")
GIT = re.compile(r"(^|/)\.git(/|$)")
HEADER = re.compile(r"\.(h|hh|hpp|hxx)$")


def categories(path, rel):
    """[(category, bytes)] for one file; for ELF files only the removable part counts."""
    size, out = os.path.getsize(path), []
    magic = read(path, 8)
    if magic[:4] == b"\x7fELF":
        debug, symbols = debug_and_symbols(path)
        out += [("debug_info", debug)] if debug else []
        out += [("symbol_tables", symbols)] if symbols else []
    if rel.endswith(".a") and magic in (b"!<arch>\n", b"!<thin>\n"):
        out.append(("static_archives", size))
    if HEADER.search(rel):
        out.append(("headers", size))
    if rel.endswith((".pyc", ".pyo")):
        out.append(("python_cache", size))
    if TESTS.search(rel):
        out.append(("tests", size))
    if GIT.search(rel):
        out.append(("git", size))
    return out


def run(ctx):
    if ctx.root is None:
        raise Skip("the squashfs could not be unpacked")
    found = {k: {"files": 0, "bytes": 0} for k in WHAT}
    examples = {k: [] for k in WHAT}
    for path, rel, _ in regular(ctx.root):
        for kind, size in categories(path, rel):
            found[kind]["files"] += 1
            found[kind]["bytes"] += size
            examples[kind].append((-size, rel[:300]))
    return {"categories": {k: {**found[k], "largest": [rel for _, rel in sorted(examples[k])[:5]]} for k in WHAT}}


def render(data, md, record):
    rows = [(k, v) for k, v in data["categories"].items() if v["files"]]
    absent = [WHAT[k] for k in WHAT if not (data["categories"].get(k) or {}).get("files")]
    out = []
    if rows:
        out += ["| Leftover | Files | Size | For example |", "| --- | ---: | ---: | --- |"]
        for k, v in sorted(rows, key=lambda r: (-r[1]["bytes"], r[0])):
            size = f"{v['bytes'] / 1e6:.1f} MB" if v["bytes"] >= 50_000 else f"{v['bytes'] / 1e3:.1f} kB"
            example = md.html(sorted(v["largest"])[0]).replace("|", "&#124;") if v["largest"] else ""
            out.append(f"| {WHAT.get(k, md.e(k))} | {v['files']} | {size} | `{example}` |")
        out.append("")
    if absent:
        out += [f"None found: {'; '.join(a[0].lower() + a[1:] if not a.startswith(('C ', 'Python', 'Git')) else a for a in absent)}.", ""]
    return out
