"""Static facts about the AppImage, read from the file and the extracted squashfs.

Never executes anything from the AppImage: ELF files are inspected with readelf and by
reading bytes. The raw `readelf -dW` output of every bundled x86-64 ELF is saved as
evidence (readelf-dynamic.txt) so later checks can reuse it without the squashfs.
"""
import configparser
import glob
import hashlib
import os
import re
import subprocess

NAME = "static"
SCHEMA = 1
PHASE = "static"
ORDER = 10


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def appimage_type(path):
    with open(path, "rb") as f:
        head = f.read(11)
    if head[8:10] == b"AI":
        return int(head[10])
    return None


def unbundled_needs(root, files, dump=None):
    """Every DT_NEEDED soname of every bundled x86-64 ELF that the AppImage does not
    itself ship. Read with readelf, so nothing in the AppImage is executed. The deps
    check decides which of these a stock desktop is actually missing."""
    shipped = {os.path.basename(f) for f in files}
    shipped |= {os.path.basename(os.path.join(d, x)) for d, ds, _ in os.walk(root) for x in ds}
    needs = {}
    for f in sorted(files):
        try:
            if os.path.islink(f) or not os.path.isfile(f) or os.path.getsize(f) > 300 * 1024 * 1024:
                continue
            with open(f, "rb") as fh:
                h = fh.read(20)
            # ELF, 64-bit, little-endian, e_machine == EM_X86_64 (62)
            if h[:4] != b"\x7fELF" or h[4] != 2 or h[5] != 1 or int.from_bytes(h[18:20], "little") != 62:
                continue
            out = subprocess.run(["readelf", "-dW", f], capture_output=True, text=True, timeout=20).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        if dump is not None:
            dump.write(f"=== {os.path.relpath(f, root)}\n{out}\n")
        for so in re.findall(r"\(NEEDED\)\s+Shared library: \[([^\]]+)\]", out):
            if so not in shipped:
                needs.setdefault(so, set()).add(os.path.relpath(f, root))
    return {so: sorted(by)[:5] for so, by in sorted(needs.items())[:300]}


def run(ctx):
    static = {}
    static["size_bytes"] = os.path.getsize(ctx.app)
    static["sha256"] = sha256(ctx.app)
    static["appimage_type"] = appimage_type(ctx.app)
    root = ctx.root
    static["unpacked"] = root is not None
    if root is None:
        return static

    files = [os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs]
    static["file_count"] = len(files)
    static["unpacked_bytes"] = sum(os.path.getsize(f) for f in files if os.path.isfile(f) and not os.path.islink(f))
    desktop = {}
    dfs = sorted(glob.glob(os.path.join(root, "*.desktop")))
    if dfs:
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            cp.read(dfs[0], encoding="utf-8")
            e = cp["Desktop Entry"]
            desktop = {k: e.get(k) for k in ("Name", "Comment", "Exec", "Categories", "Icon") if e.get(k)}
        except Exception as ex:  # noqa: BLE001
            desktop = {"error": str(ex)[:200]}
    static["desktop_entry"] = desktop
    static["appstream"] = bool(glob.glob(os.path.join(root, "usr/share/metainfo/*.xml"))
                               or glob.glob(os.path.join(root, "usr/share/appdata/*.xml")))
    static["electron"] = bool(glob.glob(os.path.join(root, "**/resources/app.asar"), recursive=True)
                              or os.path.exists(os.path.join(root, "chrome-sandbox")))
    apprun = os.path.join(root, "AppRun")
    if os.path.islink(apprun):
        static["apprun"] = "symlink -> " + os.readlink(apprun)
    elif os.path.exists(apprun):
        with open(apprun, "rb") as f:
            static["apprun"] = "ELF binary" if f.read(4) == b"\x7fELF" else "script"
    # newest glibc symbol version referenced anywhere = oldest distro it can run on
    best = (0, 0)
    for f in files:
        try:
            if os.path.islink(f) or os.path.getsize(f) > 300 * 1024 * 1024:
                continue
            with open(f, "rb") as fh:
                if fh.read(4) != b"\x7fELF":
                    continue
                fh.seek(0)
                for m in re.finditer(rb"GLIBC_2\.(\d+)", fh.read()):
                    best = max(best, (2, int(m.group(1))))
        except OSError:
            continue
    static["min_glibc"] = f"{best[0]}.{best[1]}" if best != (0, 0) else None
    static["has_icon"] = os.path.exists(os.path.join(root, ".DirIcon"))
    if ctx.evidence:
        with open(ctx.add_evidence("readelf-dynamic.txt"), "w", encoding="utf-8") as dump:
            static["needed_unbundled"] = unbundled_needs(root, files, dump)
    else:
        static["needed_unbundled"] = unbundled_needs(root, files)
    return static


def render(data, md, record):
    st = data
    de = st.get("desktop_entry") or {}
    return [
        "## The file",
        "",
        f"- Source: `{md.html(record.get('source_url'))}` (version {md.e(record.get('app_version'))})",
        f"- Size: {(st.get('size_bytes') or 0) / 1e6:.1f} MB · AppImage type {md.e(st.get('appimage_type'))} · sha256 `{md.e(st.get('sha256'))}`",
        f"- Unpacked: {md.e(st.get('file_count'))} files, {(st.get('unpacked_bytes') or 0) / 1e6:.1f} MB",
        f"- AppRun: {md.e(st.get('apprun'))} · Electron: {md.e(st.get('electron'))} · AppStream metadata: {md.e(st.get('appstream'))}",
        f"- Needs glibc ≥ {md.e(st.get('min_glibc'))}",
        f"- Desktop entry: {md.e(' · '.join(str(v) for k, v in de.items() if k in ('Name', 'Comment', 'Categories')))}",
        "",
    ]
