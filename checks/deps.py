"""Missing libraries and per-distro remedies (apt, Nix, NixOS, dnf, pacman).

A `job` check: it needs its own clean VM (Nix, Fedora/Arch containers), so it runs in
.github/workflows/check-deps.yml, which never executes the AppImage. scripts/resolve.py
does the lookups step by step; run() just takes its assembled deps.json.
"""
import json
import os

NAME = "deps"
SCHEMA = 2          # 2: added optional_at_runtime
PHASE = "job"
WORKFLOW = "check-deps.yml"
REQUIRES = ["static", "runtime_libs"]
ORDER = 30

ORDER_IDS = ["ubuntu-24.04", "nix", "nixos", "fedora", "arch"]


def run(ctx):
    path = ctx.params.get("deps_json", "")
    if not path or not os.path.exists(path):
        raise FileNotFoundError("resolve.py produced no deps.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def render_optional(section, md):
    """Libraries the app dlopen()ed in vain, and the packages that have them."""
    libs = sorted(section.get("libraries") or [], key=lambda m: str(m.get("soname")))
    if not libs:
        return []
    out = ["## Optional at runtime", "",
           "While running, it also tried to load " + ", ".join(f"`{md.html(m.get('soname'))}`" for m in libs)
           + " and didn't find it anywhere. If the app works, you only need these for optional features.", ""]
    nowhere = {str(m.get("soname")) for m in libs if not any((m.get("providers") or {}).values())}
    if nowhere:
        out += ["No distro we look at packages " + ", ".join(f"`{md.html(so)}`" for so in sorted(nowhere)) + ".", ""]
    if len(nowhere) == len(libs):
        return out
    remedies = sorted(section.get("remedies") or [],
                      key=lambda r: ORDER_IDS.index(r.get("id")) if r.get("id") in ORDER_IDS else 99)
    for r in remedies:
        notes = "; ".join(n for n in r.get("notes") or [] if not any(n.endswith(f" {so}") for so in nowhere))
        out.append(f"- {md.e(r.get('label'))}: " + (f"`{md.html(r['command'])}`" if r.get("command") else "nothing to install")
                   + (f" ({md.e(notes)})" if notes else ""))
    return out + [""]


def render(data, md, record):
    deps = data
    miss = sorted(deps.get("missing") or [], key=lambda m: str(m.get("soname")))
    launched = record.get("verdict") == "launched"
    remedy = (record.get("checks", {}).get("remedy") or {})
    verified = remedy.get("data") if remedy.get("status") == "ok" else None
    out = ["## Missing libraries", ""]
    if not miss:
        out += [f"_None: everything it links against is bundled or on a stock {md.e(deps.get('baseline'))} desktop._", ""]
    else:
        out += ["| Library | Needed by | On AppImage excludelist |", "| --- | --- | --- |"]
        for m in miss:
            out.append(f"| `{md.e(m.get('soname'))}` | {md.e(', '.join(m.get('needed_by') or []))} | "
                       f"{'yes, so the host must supply it' if m.get('appimage_excludelist') else 'no, it should be bundled'} |")
        out.append("")
        if launched:
            out += ["It launched without these, so they're optional: something like a tray icon or a "
                    "plugin may not work. Install them only if you miss a feature.", ""]
    if deps.get("nix_only_missing"):
        out += ["On Nix, appimage-run's environment also lacks: " + ", ".join(f"`{md.e(x)}`" for x in deps["nix_only_missing"])
                + (" (optional too, since it launched without them on Ubuntu)" if launched else ""), ""]
    rem = [r for r in deps.get("remedies", []) if r.get("command") or r.get("snippet")]
    rem.sort(key=lambda r: ORDER_IDS.index(r.get("id")) if r.get("id") in ORDER_IDS else 99)
    if rem and (miss or deps.get("nix_only_missing")):
        out += ["## How to run it", ""]
    elif rem:
        out += ["## Running it on Nix", ""]
    for r in rem:
        if not (miss or r.get("id") in ("nix", "nixos")):
            continue
        out += [f"**{md.e(r.get('label'))}**", ""]
        if r.get("command"):
            out += ["```bash", r["command"], "```"]
        if r.get("snippet"):
            out += [f"```{r.get('snippet_lang') or ''}", r["snippet"], "```"]
        v = verified if r.get("id") == "ubuntu-24.04" else None
        if v:
            ok = v.get("verdict") == "launched"
            out.append(f"{'✅' if ok else '❌'} Re-tested with this installed: `{md.e(v.get('verdict'))}`"
                       + (f", window {md.e(v['windows'][0])}" if v.get("windows") else ""))
        for n in r.get("notes") or []:
            out.append(f"- {md.e(n)}")
        out += [f"<sub>{md.e(r.get('checked'))}</sub>", ""]
        if v and v.get("screenshot"):
            out += ["![with the fix](remedy-screenshot.png)", ""]
    out += render_optional(deps.get("optional_at_runtime") or {}, md)
    out += [f"<sub>{md.e(deps.get('method'))}</sub>", ""]
    return out
