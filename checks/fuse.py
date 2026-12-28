"""Can the AppImage mount itself, and what if it can't?

A `job` check (.github/workflows/check-fuse.yml). Type-2 AppImages start by mounting
themselves with FUSE. Old runtimes need the host's libfuse.so.2, which current distros don't
install; newer static ones bring their own. run() reads the runtime (the ELF in front of the
squashfs) and the evidence of scripts/compat/fuse.sh, which starts the file for real.

The old runtime loads libfuse.so.2 with dlopen(), so it is absent from DT_NEEDED: the
runtime counts as static only if DT_NEEDED is empty, and as needing libfuse2 if it is
dynamic and names libfuse.so.2 in either place.
"""
import os
import re
import subprocess
import sys
import tempfile

from tyrekick.context import Context
from tyrekick.registry import REPO, Skip, discover

NAME = "fuse"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-fuse.yml"
ORDER = 3


def runtime(path):
    offset = int(subprocess.run([sys.executable, os.path.join(REPO, "scripts", "elf_end.py"), path],
                                capture_output=True, text=True, check=True).stdout)
    if not 0 < offset < 64 * 1024 * 1024:
        raise ValueError(f"implausible runtime size {offset}")
    with open(path, "rb") as f:
        blob = f.read(offset)
    with tempfile.NamedTemporaryFile() as tmp:
        tmp.write(blob)
        tmp.flush()
        dynamic = subprocess.run(["readelf", "-dW", tmp.name], capture_output=True, text=True, errors="replace").stdout
    needed = sorted(set(re.findall(r"\(NEEDED\)\s+Shared library: \[([^\]]+)\]", dynamic)))
    libfuse2 = "libfuse.so.2" in needed or (bool(needed) and b"libfuse.so.2" in blob)
    commit = re.search(rb"type2-runtime/commit/([0-9a-f]{7,40})", blob)
    return {"type": "static" if not needed else "dynamic-libfuse2" if libfuse2 else "dynamic",
            "needed": needed, "loads_libfuse2": libfuse2, "size_bytes": offset,
            "supports_extract_and_run": b"appimage-extract-and-run" in blob,
            "commit": commit.group(1).decode() if commit else None}


def attempt(ctx, name, dynamic):
    sub = Context(evidence=ctx.path(name))
    if not sub.has("run.json"):
        return None
    seen = dynamic.run(sub)
    lines = [ln.strip() for ln in seen["stderr_tail"].splitlines()
             if re.search(r"(?i)fuse|cannot mount|failed to extract", ln)]
    return {"mounted": sub.run_info.get("mounted") == "yes", "started": sub.run_info.get("started") == "yes",
            "verdict": dynamic.verdict(seen), "exit_code": seen["exit_code"],
            "windows": [w["title"] for w in seen["windows"]][:5], "error": lines[0][:300] if lines else None}


def run(ctx):
    if not ctx.has("plain", "run.json"):
        raise Skip("the AppImage was not started")
    dynamic = discover()["dynamic"]
    return {"runtime": runtime(ctx.app),
            "without_libfuse2": attempt(ctx, "plain", dynamic),
            "extract_and_run": attempt(ctx, "extract", dynamic),
            "with_libfuse2": attempt(ctx, "libfuse2", dynamic)}


def render(data, md, record):
    rt, plain, extract, fixed = (data["runtime"], data["without_libfuse2"], data["extract_and_run"], data["with_libfuse2"])
    kind = {"static": "static, brings its own FUSE code",
            "dynamic-libfuse2": "old dynamic runtime, needs `libfuse.so.2` from the system",
            "dynamic": "dynamic"}.get(rt["type"], "unknown")
    works = plain["mounted"] and plain["started"]

    def line(ok, text, error=None):
        return f"- {'✅' if ok else '❌'} {text}" + (f": `{md.html(error)}`" if error and not ok else "")

    out = ["## Double-click test (FUSE)", "", f"Runtime: {kind}.", "",
           line(works, "Starts without libfuse2 installed" if works else "Doesn't start without libfuse2 installed", plain["error"])]
    if extract:
        out.append(line(extract["started"], "`--appimage-extract-and-run` works, no FUSE needed" if extract["started"]
                        else "`--appimage-extract-and-run` doesn't start it", extract["error"]))
    if fixed:
        ok = fixed["mounted"] and fixed["started"]
        out.append(line(ok, "Starts after `sudo apt install libfuse2t64`" if ok
                        else "Still doesn't start with libfuse2t64 installed", fixed["error"]))
    out += ["", "<sub>Ubuntu 24.04 with fuse3. \"Starts\" means the runtime mounted or unpacked the app and began "
            "running it; whether a window appears is tested above.</sub>", ""]
    return out
