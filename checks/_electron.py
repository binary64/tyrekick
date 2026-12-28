"""Reading Electron apps without running them (helper, not a check)."""
import json
import mmap
import os
import re
import struct

SENTINEL = b"dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX"
USER_AGENT = re.compile(rb"Chrome/(\d{1,4}\.\d+\.\d+\.\d+) Electron/(\d{1,4}\.\d+\.\d+[0-9A-Za-z.-]{0,30})")
# @electron/fuses, FuseV1Options, in wire order
FUSES = ["RunAsNode", "EnableCookieEncryption", "EnableNodeOptionsEnvironmentVariable", "EnableNodeCliInspectArguments",
         "EnableEmbeddedAsarIntegrityValidation", "OnlyLoadAppFromAsar", "LoadBrowserProcessSpecificV8Snapshot",
         "GrantFileProtocolExtraPrivileges", "WasmTrapHandlers"]
STATES = {ord("0"): "off", ord("1"): "on", ord("r"): "removed", 0x90: "inherit"}
MAX_HEADER = 64 * 1024 * 1024


def fuse_wire(data):
    """Fuses from a buffer holding an Electron binary: (version, {name: state}) or None."""
    at = data.find(SENTINEL)
    if at < 0:
        return None
    at += len(SENTINEL)
    version, count = data[at], data[at + 1]
    wire = data[at + 2:at + 2 + min(count, 64)]
    return version, {(FUSES[i] if version == 1 and i < len(FUSES) else f"fuse{i}"): STATES.get(b, "unknown")
                     for i, b in enumerate(wire)}


def binary_info(root):
    """{path, electron, chromium, fuse_version, fuses} of the Electron executable, or None."""
    for d, dirs, files in os.walk(root):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(d, f)
            if os.path.islink(p) or not os.path.isfile(p) or os.path.getsize(p) < 20 * 1024 * 1024:
                continue
            with open(p, "rb") as fh:
                if fh.read(4) != b"\x7fELF":
                    continue
                with mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as m:
                    ua = USER_AGENT.search(m)
                    if not ua:
                        continue
                    fuses = fuse_wire(m)
                    return {"path": os.path.relpath(p, root), "chromium": ua.group(1).decode(),
                            "electron": ua.group(2).decode(), "fuse_version": fuses[0] if fuses else None,
                            "fuses": fuses[1] if fuses else None}
    return None


def asars(root):
    return sorted(os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs
                  if f.endswith(".asar") and not os.path.islink(os.path.join(d, f)))


def asar_files(path, wanted, max_file=32 * 1024 * 1024, max_total=512 * 1024 * 1024):
    """Yield (name, bytes) of the packed files for which wanted(name) is true.

    asar = 4 little-endian uint32 (4, header size, header size, JSON size), JSON, file data."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(16)
        if len(head) < 16:
            raise ValueError("not an asar archive")
        four, pickled, _, length = struct.unpack("<4I", head)
        if four != 4 or length > min(MAX_HEADER, size):
            raise ValueError("not an asar archive")
        index = json.loads(f.read(length))
        base, total = 8 + pickled, 0
        stack = [("", index)]
        while stack:
            prefix, node = stack.pop()
            for name, entry in sorted((node.get("files") or {}).items(), reverse=True):
                full = prefix + name
                if "files" in entry:
                    stack.append((full + "/", entry))
                elif "offset" in entry and wanted(full):
                    start, n = base + int(entry["offset"]), int(entry.get("size") or 0)
                    if n < 0 or n > max_file or start < base or start + n > size or total + n > max_total:
                        continue
                    total += n
                    f.seek(start)
                    yield full, f.read(n)
