"""Does it run on Debian, Ubuntu, Fedora, Arch and openSUSE?

A `job` check (.github/workflows/check-distros.yml): the app runs once in a clean container
per distro, holding only packages that distro's default GNOME desktop also has
(data/desktop-baseline.json). This file reads the evidence scripts/compat/distro.sh captured:
one directory per distro, in the same layout as the sandbox's.
"""
import json
import os

from checks._strace import libraries_not_found, loader_errors, logs
from tyrekick.context import Context
from tyrekick.registry import REPO, Skip, discover

NAME = "distros"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-distros.yml"
ORDER = 1

ICONS = {"launched": "✅", "not-tested": "➖", "running-no-window": "⚠️", "exited-cleanly-no-window": "⚠️"}


def baseline():
    with open(os.path.join(REPO, "data", "desktop-baseline.json"), encoding="utf-8") as f:
        return json.load(f)["distros"]


def judge(ctx, dynamic):
    info = ctx.run_info
    if not info or info.get("not_tested"):
        return {"verdict": "not-tested", "reason": str(info.get("not_tested") or "the job produced no evidence")[:200]}
    seen = dynamic.run(ctx)
    paths = logs(ctx)
    missing, too_old = loader_errors(paths, seen["stderr_tail"])
    verdict = dynamic.verdict(seen)
    if verdict != "launched":
        verdict = "missing-libs" if missing else "system-too-old" if too_old else verdict
    error = [f"error while loading shared libraries: {so}: cannot open shared object file" for so in sorted(missing)]
    error += [f"version `{v}' not found" for v in sorted(too_old)]
    return {
        "verdict": verdict,
        "loader_error": "; ".join(error)[:1000] or None,
        "missing_libs": sorted(missing),
        "libs_not_found": libraries_not_found(paths)[:50],
        "windows": [w["title"] for w in seen["windows"]][:5],
        "exit_code": seen["exit_code"],
        "stderr_tail": "" if verdict == "launched" else seen["stderr_tail"][-600:],
        "os": str(info.get("os", ""))[:100],
        "glibc": str(info.get("glibc", ""))[:20],
        "image": str(info.get("image", ""))[:200],
    }


def run(ctx):
    if not ctx.evidence or not os.path.isdir(ctx.evidence):
        raise Skip("no distro evidence")
    dynamic = discover()["dynamic"]
    return {"distros": {d: judge(Context(evidence=os.path.join(ctx.evidence, d)), dynamic) for d in baseline()}}


def render(data, md, record):
    labels = {d: info["label"] for d, info in baseline().items()}
    rows = [(labels.get(d, d), r) for d, r in sorted(data["distros"].items(), key=lambda kv: list(labels).index(kv[0])
                                                    if kv[0] in labels else 99)]
    out = ["## Will it run on my distro?", "",
           "| " + " | ".join(md.e(label) for label, _ in rows) + " |", "|" + " :-: |" * len(rows),
           "| " + " | ".join(ICONS.get(r["verdict"], "❌") for _, r in rows) + " |", ""]
    for label, r in rows:
        why = r.get("loader_error") or r.get("reason") or ", ".join(r.get("windows") or [])
        out.append(f"- **{md.e(label)}**: {md.e(r['verdict'])}{' (' + md.e(why) + ')' if why else ''}")
    out += ["", "<sub>Run once per distro in a clean container with a like-for-like set of desktop libraries, all of "
            "which that distro's default GNOME desktop installs ([exact packages](../../data/desktop-baseline.json)). "
            "Unpacked first, so FUSE plays no part here.</sub>", ""]
    return out
