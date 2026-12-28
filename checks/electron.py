"""Electron apps: versions, how old the bundled Chromium is, fuses, window options.

A `job` check (check-security.yml, never runs the app) because it needs the current Chromium
version from chromiumdash.appspot.com. Everything else is read from the unpacked files: the
version strings and fuse wire in the Electron binary, and the JavaScript in the asar archives.
Window options are text matches, so options computed at run time are not seen, and a match
doesn't say which window uses it.
"""
import json
import os
import re

from checks._electron import asar_files, asars, binary_info
from tyrekick.registry import Skip

NAME = "electron"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-security.yml"
SECTION = "Security"
TITLE = "Electron"
ORDER = 46

# option: the value that weakens isolation between web content and the computer
OPTIONS = {"nodeIntegration": True, "nodeIntegrationInWorker": True, "nodeIntegrationInSubFrames": True,
           "contextIsolation": False, "sandbox": False, "webSecurity": False, "allowRunningInsecureContent": True,
           "enableRemoteModule": True, "webviewTag": True}
OPTION = re.compile(r"[\"']?\b(" + "|".join(OPTIONS) + r")\b[\"']?\s*:\s*(true|false|!0|!1)(?![\w$])")
FUSE_NOTES = {
    "RunAsNode": ("on", "the app binary can be used as a plain Node.js interpreter"),
    "EnableNodeOptionsEnvironmentVariable": ("on", "NODE_OPTIONS is honoured"),
    "EnableNodeCliInspectArguments": ("on", "--inspect can attach a debugger"),
    "EnableEmbeddedAsarIntegrityValidation": ("off", "the app code archive is not integrity-checked"),
    "OnlyLoadAppFromAsar": ("off", "app code can be loaded from outside the archive"),
}


def window_options(root):
    """({option: {"true": n, "false": n, "files": [...]}}, scripts read, unreadable archives)."""
    found, scripts, bad = {}, 0, []
    wanted = lambda n: n.endswith((".js", ".cjs", ".mjs")) and "node_modules/" not in n  # noqa: E731
    for path in asars(root):
        rel = os.path.relpath(path, root)
        try:
            for name, blob in asar_files(path, wanted):
                scripts += 1
                for option, value in OPTION.findall(blob.decode("utf-8", "replace")):
                    e = found.setdefault(option, {"true": 0, "false": 0, "files": set()})
                    e["true" if value in ("true", "!0") else "false"] += 1
                    e["files"].add(f"{rel}: {name}"[:200])
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as ex:
            bad.append(f"{rel}: {type(ex).__name__}")
    for e in found.values():
        e["files"] = sorted(e["files"])[:5]
    return found, scripts, bad


def current_chromium(path):
    try:
        with open(path, encoding="utf-8") as f:
            rel = json.load(f)[0]
        version = str(rel["version"])
        return {"version": version, "major": int(rel["milestone"])} if re.fullmatch(r"\d+(\.\d+){3}", version) else None
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None


def run(ctx):
    if ctx.root is None:
        raise Skip("the squashfs could not be unpacked")
    info = binary_info(ctx.root)
    if not info:
        raise Skip("not an Electron app (no Electron binary found)")
    options, scripts, bad = window_options(ctx.root)
    stable = current_chromium(ctx.params.get("chromium_json", ""))
    major = int(info["chromium"].split(".")[0])
    return {
        "binary": info["path"], "electron": info["electron"], "chromium": info["chromium"],
        "chromium_stable": stable, "chromium_majors_behind": stable["major"] - major if stable else None,
        "fuse_version": info["fuse_version"], "fuses": info["fuses"],
        "window_options": options, "scripts_read": scripts,
        "archives": [os.path.relpath(p, ctx.root) for p in asars(ctx.root)][:20], "archives_unreadable": bad[:20],
    }


def render(data, md, record):
    stable, behind = data.get("chromium_stable"), data.get("chromium_majors_behind")
    if stable:
        age = (f"{md.e(behind)} major version{'' if behind == 1 else 's'} behind the stable release at test time "
               f"({md.e(stable.get('version'))})" if behind and behind > 0
               else f"same major version as, or newer than, the stable release at test time ({md.e(stable.get('version'))})")
    else:
        age = "current stable version could not be fetched, so its age was not checked"
    out = [f"- Electron {md.e(data.get('electron'))}, Chromium {md.e(data.get('chromium'))}: {age}"]
    options = data.get("window_options") or {}
    if options:
        out += ["- Window options found in the app's JavaScript:", "", "| Option | `true` | `false` | Weaker setting |",
                "| --- | --- | --- | --- |"]
        for name in OPTIONS:
            o = options.get(name)
            if o:
                weak = "true" if OPTIONS[name] else "false"
                out.append(f"| `{name}` | {md.e(o.get('true'))} | {md.e(o.get('false'))} | "
                           f"{'⚠️ `' + weak + '`, found' if o.get(weak) else '`' + weak + '`, not found'} |")
        out.append("")
    else:
        out.append(f"- Window options: none written out in the {md.e(data.get('scripts_read'))} scripts read")
    fuses = data.get("fuses")
    if fuses:
        out += ["<details><summary>Electron fuses</summary>", ""]
        for name, state in sorted(fuses.items()):
            weak, why = FUSE_NOTES.get(name, (None, ""))
            out.append(f"- `{md.html(name)}`: {md.e(state)}" + (f" ({why})" if state == weak else ""))
        out += ["", "</details>", ""]
    else:
        out += ["- Fuses: no fuse wire found in the binary", ""]
    return out + ["<sub>Text matches only: options set at run time are not seen, and a match doesn't show which window "
                  "uses it. Electron backports some Chromium fixes, so the version gap alone doesn't show what is unpatched.</sub>", ""]
