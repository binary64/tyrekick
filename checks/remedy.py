"""Does the apt remedy from the deps check actually work?

A `job` check (.github/workflows/check-remedy.yml): a fresh read-only sandbox installs
exactly the packages the deps check suggested for Ubuntu 24.04, runs the app again the
same way, and records what happened. Its page output is folded into the deps section, and
the network and leftovers sections show this run if the app only works with the fix.
"""
import os

from tyrekick.registry import Skip, discover, envelope

NAME = "remedy"
SCHEMA = 2
PHASE = "job"
WORKFLOW = "check-remedy.yml"
REQUIRES = ["deps"]
ORDER = 31


def run(ctx):
    packages = sorted(set((ctx.params.get("apt") or "").split()))
    if not packages:
        raise Skip("the deps check suggested no apt packages")
    if not ctx.has("run.json"):
        raise RuntimeError("the remedy run produced no evidence")
    checks = discover()
    dynamic = checks["dynamic"]
    seen = {n: envelope(checks[n], ctx) for n in ("network", "leftovers")}
    data = dynamic.run(ctx)
    return {
        "packages": packages,
        "verdict": dynamic.verdict(data),
        "windows": [w.get("title") for w in data.get("windows", [])][:5],
        "screenshot": ctx.has("screenshot.png") and os.path.getsize(ctx.path("screenshot.png")) > 0,
        **{n: e["data"] if e["status"] == "ok" else None for n, e in seen.items()},
        "tested_at": ctx.run_info.get("tested_at"),
    }


def render(data, md, record):
    return []   # shown inside the deps section
