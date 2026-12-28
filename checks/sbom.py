"""Software bill of materials: which packages can be recognised inside the AppImage.

syft reads the unpacked files (nothing is executed) and writes CycloneDX JSON, kept in the
evidence bundle as sbom.cdx.json. Two things syft can't see are added: npm packages inside
Electron's asar archives, and the Electron runtime itself. A bundled .so without package
metadata can't be identified, so for many AppImages the list is short or empty.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile

from checks._electron import asar_files, asars, binary_info
from tyrekick.registry import Skip

NAME = "sbom"
SCHEMA = 1
PHASE = "static"
SECTION = "Security"
TITLE = "Recognised packages (SBOM)"
ORDER = 42
FILE = "sbom.cdx.json"
MAX_LISTED = 300


def syft(folder):
    env = dict(os.environ, SYFT_CHECK_FOR_APP_UPDATE="false")
    # "image" catalogers look for installed packages; the default for folders is lock files
    p = subprocess.run(["syft", "scan", f"dir:{folder}", "-q", "--override-default-catalogers", "image",
                        "-o", "cyclonedx-json"], capture_output=True, text=True, timeout=900, env=env)
    if p.returncode:
        raise RuntimeError(f"syft failed: {p.stderr.strip()[-300:]}")
    return json.loads(p.stdout)


def unpack_manifests(root, dest):
    """Copy the package.json of every bundled npm package out of the asar archives into
    dest/<n>/... The top-level one describes the app itself, not a package from npm, and could
    be mistaken for an unrelated npm package of the same name."""
    count = 0
    for n, path in enumerate(asars(root)):
        try:
            for name, blob in asar_files(path, lambda x: x.endswith("/package.json"), max_file=1024 * 1024):
                target = os.path.normpath(os.path.join(dest, str(n), name))
                if not target.startswith(os.path.join(dest, str(n)) + os.sep):
                    continue                                   # "../" in an archive member
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "wb") as f:
                    f.write(blob)
                count += 1
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            continue
    return count


def packages(bom):
    """Components that are packages (syft also lists plain files)."""
    return [c for c in bom.get("components") or [] if c.get("type") != "file" and c.get("name")]


def is_the_app(component):
    """An unpacked Electron app's own manifest (resources/app/package.json)."""
    places = [p.get("value") or "" for p in component.get("properties") or []
              if re.fullmatch(r"syft:location:\d+:path", str(p.get("name")))]
    return any(p.endswith("resources/app/package.json") for p in places)


def build(root):
    bom = syft(root)
    bom["components"] = [c for c in bom.get("components") or [] if not is_the_app(c)]
    have = {c.get("purl") or (c.get("name"), c.get("version")) for c in packages(bom)}
    extra = []
    with tempfile.TemporaryDirectory(prefix="tyrekick-asar.") as tmp:
        if unpack_manifests(root, tmp):
            extra += packages(syft(tmp))
    electron = binary_info(root)
    if electron:
        purl = f"pkg:npm/electron@{electron['electron']}"
        extra.append({"type": "framework", "bom-ref": purl, "name": "electron", "version": electron["electron"], "purl": purl})
    for c in extra:
        key = c.get("purl") or (c.get("name"), c.get("version"))
        if key not in have:
            have.add(key)
            bom.setdefault("components", []).append(c)
    return bom


def kind(component):
    purl = component.get("purl") or ""
    return purl[4:].split("/")[0][:30] if purl.startswith("pkg:") else "other"


def run(ctx):
    if ctx.root is not None and shutil.which("syft"):
        bom = build(ctx.root)
        if ctx.evidence:
            with open(ctx.add_evidence(FILE), "w", encoding="utf-8") as f:
                json.dump(bom, f, sort_keys=True)
    elif ctx.has(FILE):                                         # reanalysis without syft
        with open(ctx.path(FILE), encoding="utf-8") as f:
            bom = json.load(f)
    else:
        raise Skip("the squashfs could not be unpacked" if ctx.root is None else "syft is not installed")
    found = packages(bom)
    kinds = {}
    for c in found:
        kinds[kind(c)] = kinds.get(kind(c), 0) + 1
    tools = ((bom.get("metadata") or {}).get("tools") or {}).get("components") or [{}]
    return {
        "tool": f"syft {tools[0].get('version') or '?'}",
        "package_count": len(found),
        "kinds": kinds,
        "packages": sorted(({"name": str(c["name"])[:200], "version": str(c.get("version") or "")[:100], "kind": kind(c)}
                            for c in found), key=lambda c: (c["kind"], c["name"], c["version"]))[:MAX_LISTED],
        "file": FILE if ctx.evidence else None,
    }


def render(data, md, record):
    n = data.get("package_count") or 0
    if not n:
        return [f"{md.e(data.get('tool'))} recognised no packages. Bundled libraries that carry no package metadata "
                "can't be identified, so they can't be matched against vulnerability databases either.", ""]
    kinds = ", ".join(f"{md.e(v)} {md.e(k)}" for k, v in sorted((data.get("kinds") or {}).items()))
    rows = [f"`{md.html(p.get('name'))} {md.html(p.get('version'))}`" for p in (data.get("packages") or [])[:40]]
    return [f"{md.e(data.get('tool'))} recognised {md.e(n)} package{'' if n == 1 else 's'} ({kinds}). Bundled libraries "
            "without package metadata are not in this list.", "",
            "<details><summary>Packages</summary>", "", ", ".join(rows) + (f" and {n - 40} more" if n > 40 else ""), "",
            "</details>", "", f"<sub>Full list: `{md.html(data.get('file') or FILE)}` in the evidence bundle.</sub>", ""]
