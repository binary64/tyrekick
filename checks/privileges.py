"""setuid/setgid files and file capabilities inside the AppImage.

Modes come from the squashfs listing, because unpacking as a normal user drops the setuid
bit. Capabilities live in extended attributes: the superblock says whether the image has any
at all. If it does, reading them needs root, which is only done on a throwaway CI runner.
"""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from tyrekick.registry import REPO, Skip

NAME = "privileges"
SCHEMA = 1
PHASE = "static"
SECTION = "Security"
TITLE = "setuid files and capabilities"
ORDER = 47
LIMIT = 50
NO_XATTRS = 0xFFFFFFFFFFFFFFFF
LISTING = re.compile(r"^(-[rwxsStT-]{9})\s+(\d+)/(\d+)\s+\d+\s+\S+\s+\S+\s+squashfs-root/(.*)$")


def squashfs_offset(app):
    p = subprocess.run([sys.executable, os.path.join(REPO, "scripts", "elf_end.py"), app],
                       capture_output=True, text=True, timeout=30)
    if p.returncode:
        raise Skip("no squashfs found in the file")
    return int(p.stdout)


def has_xattrs(app, offset):
    with open(app, "rb") as f:
        f.seek(offset)
        sb = f.read(96)
    if len(sb) < 96 or sb[:4] != b"hsqs":
        raise Skip("the file has no squashfs image (type 1 AppImages are ISO files)")
    return struct.unpack("<Q", sb[56:64])[0] != NO_XATTRS


def parse_listing(text):
    found = []
    for raw in text.splitlines():
        m = LISTING.match(raw)
        if not m:
            continue
        mode, uid, gid, path = m.groups()
        kinds = [k for k, i in (("setuid", 3), ("setgid", 6)) if mode[i] in "sS"]
        if kinds:
            found.append({"path": path[:300], "mode": mode, "uid": int(uid), "gid": int(gid), "kind": "+".join(kinds)})
    return found


def capabilities(app, offset):
    """[{path, capabilities}], or None if they could not be read here."""
    if os.environ.get("GITHUB_ACTIONS") != "true" or not shutil.which("getcap"):
        return None
    work = tempfile.mkdtemp(prefix="tyrekick-caps.")
    dest = os.path.join(work, "root")
    try:
        p = subprocess.run(["sudo", "-n", "unsquashfs", "-q", "-n", "-xattrs-include", r"^security\.capability$",
                            "-o", str(offset), "-d", dest, app], capture_output=True, timeout=600)
        if p.returncode:
            return None
        out = subprocess.run(["sudo", "-n", "getcap", "-r", dest], capture_output=True, text=True, timeout=120).stdout
    finally:
        subprocess.run(["sudo", "-n", "rm", "-rf", work], capture_output=True)
    found = []
    for raw in out.splitlines():
        path, _, caps = raw.rpartition(" ")
        if path.startswith(dest + "/") and caps:
            found.append({"path": path[len(dest) + 1:][:300], "capabilities": caps[:200]})
    return found


def run(ctx):
    offset = squashfs_offset(ctx.app)
    xattrs = has_xattrs(ctx.app, offset)
    p = subprocess.run(["unsquashfs", "-lln", "-o", str(offset), ctx.app],
                       capture_output=True, text=True, errors="replace", timeout=300)
    if p.returncode:
        raise RuntimeError(f"unsquashfs could not list the image: {p.stderr.strip()[:200]}")
    suid = parse_listing(p.stdout)
    caps = capabilities(ctx.app, offset) if xattrs else []
    return {
        "setuid_setgid": suid[:LIMIT],
        "setuid_setgid_count": len(suid),
        "capabilities": None if caps is None else caps[:LIMIT],
        "capabilities_note": "the image has extended attributes, but reading capabilities needs root" if caps is None else None,
    }


def render(data, md, record):
    suid, caps = data.get("setuid_setgid") or [], data.get("capabilities")
    out = [f"- setuid/setgid files: {md.e(data.get('setuid_setgid_count') or 'none found')}"]
    out += [f"  - `{md.html(x.get('path'))}` ({md.e(x.get('kind'))}, owner {md.e(x.get('uid'))}, `{md.html(x.get('mode'))}`)"
            for x in suid[:10]]
    if caps is None:
        out.append(f"- File capabilities: not checked, {md.e(data.get('capabilities_note'))}")
    else:
        out.append(f"- Files with capabilities: {len(caps) or 'none found'}")
        out += [f"  - `{md.html(x.get('path'))}`: `{md.html(x.get('capabilities'))}`" for x in caps[:10]]
    if suid or caps:
        out += ["", "<sub>These have no effect while the AppImage is mounted the usual way (user FUSE mounts ignore them). "
                    "They matter if someone unpacks it as root.</sub>"]
    return out + [""]
