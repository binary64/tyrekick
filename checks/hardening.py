"""Compiler and linker hardening of every ELF file in the AppImage, read with readelf.

  PIE      executables only: can be loaded at a random address
  RELRO    full = GNU_RELRO and bind-now, partial = GNU_RELRO alone
  NX       the stack is not executable
  canary   the file refers to __stack_chk_fail
  FORTIFY  of the files that call functions glibc can fortify, those using a __*_chk version

A missing canary or FORTIFY can be normal: small libraries may have nothing to protect, and
Rust and Go code doesn't use them.
"""
import os
import re
import subprocess

from tyrekick.registry import Skip

NAME = "hardening"
SCHEMA = 1
PHASE = "static"
SECTION = "Security"
TITLE = "Binary hardening"
ORDER = 48
MAX_FILES = 5000

FORTIFIABLE = {
    "memcpy", "memmove", "memset", "mempcpy", "strcpy", "strncpy", "strcat", "strncat", "stpcpy", "stpncpy", "sprintf",
    "snprintf", "vsprintf", "vsnprintf", "printf", "fprintf", "vprintf", "vfprintf", "dprintf", "vdprintf", "asprintf",
    "vasprintf", "syslog", "vsyslog", "fgets", "fread", "read", "pread", "pread64", "recv", "recvfrom", "readlink",
    "readlinkat", "realpath", "getcwd", "gethostname", "getgroups", "poll", "ppoll", "wcscpy", "wcsncpy", "wcscat",
    "wmemcpy", "wmemmove", "wmemset", "swprintf", "vswprintf", "mbstowcs", "wcstombs", "confstr", "longjmp", "explicit_bzero",
}
IMPORT = re.compile(r"\sUND\s+([A-Za-z_][A-Za-z0-9_]*)")


def elf_files(root):
    for d, dirs, files in os.walk(root):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(d, f)
            try:
                if os.path.islink(p) or not os.path.isfile(p):
                    continue
                with open(p, "rb") as fh:
                    if fh.read(4) == b"\x7fELF":
                        yield p
            except OSError:
                continue


def inspect(text, name=""):
    """readelf -hldW --dyn-syms output -> properties, or None for object files and data-only ELFs."""
    kind = re.search(r"^\s*Type:\s+(\w+)", text, re.M)
    if not kind or kind.group(1) not in ("EXEC", "DYN") or not re.search(r"^\s+LOAD\s", text, re.M):
        return None
    dynamic = "Dynamic section at offset" in text
    library = ".so" in os.path.basename(name)
    executable = kind.group(1) == "EXEC" or bool(re.search(r"\(FLAGS_1\).*\bPIE\b", text)) \
        or (not library and bool(re.search(r"^\s+INTERP\s", text, re.M)))
    stack = re.search(r"^\s+GNU_STACK\s+(?:0x\w+\s+){5}([RWE ]{3})", text, re.M)
    now = bool(re.search(r"\(BIND_NOW\)|\(FLAGS\).*\bBIND_NOW\b|\(FLAGS_1\).*\bNOW\b", text))
    relro = bool(re.search(r"^\s+GNU_RELRO\s", text, re.M))
    imports = set(IMPORT.findall(text))
    checked = {i for i in imports if i.startswith("__") and i.endswith("_chk")}
    plain = imports & FORTIFIABLE
    return {
        "pie": kind.group(1) == "DYN" if executable else None,
        "nx": bool(stack) and "E" not in stack.group(1),
        "relro": ("full" if now or not dynamic else "partial") if relro else "none",
        # a static binary has no dynamic symbols to read this from
        "canary": bool(re.search(r"\b__stack_chk_(fail|guard)\b", text)) if dynamic else None,
        "fortify": bool(checked) if dynamic and (checked or plain) else None,
    }


def missing(p):
    out = []
    if p["nx"] is False:
        out.append("NX (executable stack)")
    if p["pie"] is False:
        out.append("PIE")
    if p["relro"] == "none":
        out.append("RELRO")
    if p["canary"] is False:
        out.append("canary")
    if p["fortify"] is False:
        out.append("FORTIFY")
    return out


def tally(rows, key):
    values = [r[key] for r in rows if r[key] is not None]
    return {"yes": sum(values), "of": len(values)}


def summarise(props):
    """{relative path: properties} -> the check's data."""
    rows = list(props.values())
    ranked = sorted(((missing(p), f) for f, p in props.items()),
                    key=lambda x: (-(len(x[0]) + 2 * any(m.startswith("NX") for m in x[0])), x[1]))
    return {
        "elf_files": len(rows),
        "pie": tally(rows, "pie"), "nx": tally(rows, "nx"), "canary": tally(rows, "canary"),
        "fortify": tally(rows, "fortify"),
        "relro": {k: sum(r["relro"] == k for r in rows) for k in ("full", "partial", "none")},
        "worst": [{"rank": i, "file": f[:300], "missing": m} for i, (m, f) in enumerate(ranked[:10], 1) if m],
    }


def run(ctx):
    if ctx.root is None:
        raise Skip("the squashfs could not be unpacked")
    props, unread = {}, 0
    for n, path in enumerate(elf_files(ctx.root)):
        if n >= MAX_FILES:
            break
        try:
            text = subprocess.run(["readelf", "-hldW", "--dyn-syms", path], capture_output=True, text=True,
                                  errors="replace", timeout=60).stdout
        except subprocess.SubprocessError:
            unread += 1
            continue
        got = inspect(text, path)
        if got:
            props[os.path.relpath(path, ctx.root)] = got
    if not props:
        raise Skip("no ELF programs or libraries in the AppImage")
    return {**summarise(props), "unreadable": unread}


def render(data, md, record):
    def share(t):
        t = t or {}
        return f"{100 * t['yes'] // t['of']}% ({t['yes']} of {t['of']})" if t.get("of") else "does not apply"
    r, total = data.get("relro") or {}, data.get("elf_files") or 0
    pct = lambda k: f"{100 * (r.get(k) or 0) // total if total else 0}% ({r.get(k) or 0})"  # noqa: E731
    out = [f"{md.e(total)} ELF files read.", "", "| Protection | Files that have it |", "| --- | --- |",
           f"| PIE (executables) | {share(data.get('pie'))} |",
           f"| RELRO | full {pct('full')}, partial {pct('partial')}, none {pct('none')} |",
           f"| Non-executable stack (NX) | {share(data.get('nx'))} |",
           f"| Stack canary | {share(data.get('canary'))} |",
           f"| FORTIFY (files that call fortifiable functions) | {share(data.get('fortify'))} |", ""]
    worst = sorted(data.get("worst") or [], key=lambda w: w.get("rank") or 0)
    if worst:
        out += ["<details><summary>Files missing the most</summary>", ""]
        out += [f"- `{md.html(w.get('file'))}`: no {md.e(', '.join(w.get('missing') or []))}" for w in worst]
        out += ["", "</details>", ""]
    return out + ["<sub>A missing canary or FORTIFY can be normal: a small library may have nothing to protect, "
                  "and Rust and Go code doesn't use them.</sub>", ""]
