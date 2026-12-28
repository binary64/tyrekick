"""Can a screen reader see the app, and do its controls have names?

A `job` check (check-launches.yml): a launch with accessibility switched on, after which
scripts/compat/a11y-dump.py walks the AT-SPI tree and counts nodes, interactive controls,
and how many of those have a name a screen reader could say. Only the first screen is seen.
"""
import json

from checks._launch import launch, with_packages

NAME = "accessibility"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-launches.yml"
REQUIRES = ["deps"]
SECTION = "Behaviour"
TITLE = "Accessibility"
ORDER = 25


def run(ctx):
    facts, _, here = launch(ctx, "accessibility")
    if facts["verdict"] in ("crashed", "exited-cleanly-no-window"):
        tree = {"applications": [], "nodes": 0, "truncated": False, "unreadable": 0, "roles": {}}
    else:
        with open(here.path("tree.json"), encoding="utf-8") as f:
            tree = json.load(f)
    roles = {r: {"total": c["total"], "named": c["named"]} for r, c in tree["roles"].items()}
    total, named = (sum(c[k] for c in roles.values()) for k in ("total", "named"))
    return {**facts, "registered": bool(tree["applications"]),
            "applications": [{"name": a["name"][:200], "toolkit": a["toolkit"][:100]} for a in tree["applications"][:10]],
            "nodes": tree["nodes"], "unreadable": tree["unreadable"], "truncated": tree["truncated"], "roles": roles,
            "interactive": total, "interactive_named": named,
            "named_percent": round(100 * named / total, 1) if total else None}


def render(data, md, record):
    if not data["registered"]:
        out = ["❌ Invisible to screen readers: it didn't register with the accessibility bus."
               if data["verdict"] in ("launched", "error-dialog") else "The app didn't open a window in this launch."]
    else:
        kits = ", ".join(sorted({a["toolkit"] for a in data["applications"] if a["toolkit"]}))
        out = [f"- Registers with the accessibility bus{f' ({md.e(kits)})' if kits else ''}: "
               f"{int(data['nodes'])}{'+' if data['truncated'] else ''} elements"]
        if data["interactive"]:
            out += [f"- **{data['named_percent']:.0f}%** of buttons, menu items, fields and other controls have a name "
                    f"({int(data['interactive_named'])} of {int(data['interactive'])})"]
            out += ["", "| Control | With a name |", "| --- | --- |"]
            out += [f"| {md.e(r)} | {int(c['named'])} of {int(c['total'])} |" for r, c in sorted(data["roles"].items())]
        else:
            out += ["- No buttons, menus or fields were found in it"]
    return [*out, "", f"<sub>First screen only, read over AT-SPI. A name can still be a bad name.{with_packages(data, md)}</sub>", ""]
