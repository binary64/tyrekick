"""Does the ARM (aarch64) build launch?

A `job` check (.github/workflows/check-arm.yml) for apps whose yaml has `asset_aarch64`. The
same sandbox as the main test (scripts/kick.sh), on an ubuntu-24.04-arm runner.
"""
import os

from checks._strace import libraries_not_found, logs
from tyrekick.registry import Skip, discover

NAME = "arm"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-arm.yml"
ORDER = 5


def run(ctx):
    if not ctx.params.get("sha256"):
        raise Skip(ctx.params.get("why") or "the app config names no aarch64 asset")
    if not ctx.has("run.json"):
        raise RuntimeError("the ARM sandbox produced no evidence")
    dynamic = discover()["dynamic"]
    seen = dynamic.run(ctx)
    return {
        "verdict": dynamic.verdict(seen),
        "windows": [w["title"] for w in seen["windows"]][:5],
        "exit_code": seen["exit_code"],
        "libs_not_found": libraries_not_found(logs(ctx))[:50],
        "stderr_tail": seen["stderr_tail"][-600:],
        "source_url": ctx.params.get("url"),
        "sha256": ctx.params["sha256"],
        "runner_image": ctx.params.get("runner_image"),
        "screenshot": ctx.has("screenshot.png") and os.path.getsize(ctx.path("screenshot.png")) > 0,
        "tested_at": ctx.run_info.get("tested_at"),
    }


def render(data, md, record):
    icon = {"launched": "✅", "crashed": "❌", "error-dialog": "❌"}.get(data["verdict"], "⚠️")
    out = ["## ARM (aarch64)", "", f"{icon} {md.e(data['verdict'])}"
           + (f": {md.e(', '.join(data['windows']))}" if data["windows"] else ""), ""]
    if data["verdict"] != "launched" and data["libs_not_found"]:
        out += ["Libraries it looked for and didn't find: " + ", ".join(f"`{md.html(x)}`" for x in data["libs_not_found"]), ""]
    if data["screenshot"]:
        out += ["![on ARM](arm-screenshot.png)", ""]
    return out + [f"<sub>`{md.html(data['source_url'])}`, sha256 `{md.e(data['sha256'])}`, on {md.e(data['runner_image'])}.</sub>", ""]
