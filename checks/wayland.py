"""Does it open a native Wayland window, or does it need XWayland?

A `job` check (.github/workflows/check-wayland.yml, scripts/compat/wayland.sh): the app runs
under headless weston with WAYLAND_DISPLAY and no DISPLAY. A native window is an
xdg_toplevel whose surface got a picture attached, read from the compositor's protocol log.
If there is none, a second run with XWayland shows whether X11 is the fallback.
"""
import re

from tyrekick.context import Context
from tyrekick.registry import Skip, discover

NAME = "wayland"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-wayland.yml"
REQUIRES = ["deps"]
ORDER = 4

SURFACE = re.compile(r"get_xdg_surface\(new id xdg_surface[@#](\d+), wl_surface[@#](\d+)\)")
TOPLEVEL = re.compile(r"xdg_surface[@#](\d+)\.get_toplevel\(new id xdg_toplevel[@#](\d+)\)")
ATTACH = re.compile(r"wl_surface[@#](\d+)\.attach\(wl_buffer[@#]\d+")
NAMED = re.compile(r'xdg_toplevel[@#](\d+)\.set_(title|app_id)\("((?:[^"\\]|\\.)*)"\)')


def native_windows(lines):
    """[{title, app_id}] of toplevels that were given a buffer."""
    surface_of, windows, shown = {}, {}, set()
    for line in lines:
        if m := SURFACE.search(line):
            surface_of[m.group(1)] = m.group(2)
        elif m := TOPLEVEL.search(line):
            windows[m.group(2)] = {"surface": surface_of.get(m.group(1)), "title": None, "app_id": None}
        elif m := NAMED.search(line):
            if m.group(1) in windows:
                windows[m.group(1)][m.group(2)] = m.group(3)[:200]
        elif m := ATTACH.search(line):
            shown.add(m.group(1))
    return [{"title": w["title"], "app_id": w["app_id"]} for w in windows.values() if w["surface"] in shown]


def run(ctx):
    if not ctx.has("native", "run.json"):
        raise Skip("the app was not run under Wayland")
    dynamic = discover()["dynamic"]
    windows = []
    if ctx.has("native", "protocol"):
        with open(ctx.path("native", "protocol"), encoding="utf-8", errors="replace") as f:
            windows = native_windows(f)[:10]
    first = dynamic.run(Context(evidence=ctx.path("native")))
    second = None
    if ctx.has("xwayland", "run.json"):
        seen = dynamic.run(Context(evidence=ctx.path("xwayland")))
        second = {"verdict": dynamic.verdict(seen), "windows": [w["title"] for w in seen["windows"]][:5],
                  "exit_code": seen["exit_code"]}
    # The usual verdict rules (an error dialog is not a launch) on the Wayland windows
    shown = dynamic.verdict({"windows": [{"title": w["title"] or ""} for w in windows], "exit_code": first["exit_code"]})
    if windows:
        result = "native" if shown == "launched" else "error-dialog"
    else:
        result = "needs-xwayland" if second and second["verdict"] == "launched" else "failed"
    compositor = ""
    if ctx.has("compositor"):
        with open(ctx.path("compositor"), encoding="utf-8", errors="replace") as f:
            compositor = f.read(100).strip()
    return {"result": result, "windows": windows, "exit_code": first["exit_code"],
            "stderr_tail": first["stderr_tail"][-600:], "xwayland": second, "compositor": compositor,
            "packages": sorted(set((ctx.params.get("apt") or "").split()))}


def render(data, md, record):
    text = {"native": "✅ Opens a native Wayland window",
            "needs-xwayland": "⚠️ Needs XWayland: no window on pure Wayland, launches through X11",
            "error-dialog": "❌ Shows an error window on Wayland",
            "failed": "❌ No window on Wayland, with or without XWayland"}[data["result"]]
    titles = ", ".join(str(w["title"] or w["app_id"] or "untitled") for w in data["windows"])
    out = ["## Wayland", "", text + (f": {md.e(titles)}" if titles else ""), ""]
    note = f"Tested under {md.e(data['compositor'])}, headless"
    if data["packages"]:
        note += f", with the missing libraries installed first ({md.e(' '.join(data['packages']))})"
    return out + [f"<sub>{note}.</sub>", ""]
