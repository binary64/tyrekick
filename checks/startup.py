"""How long until a window appears, and how much memory and CPU does the app take?

A `job` check (check-launches.yml, scripts/compat/startup.py). It has a launch of its own
because strace, attached in the main sandbox, slows an app down several times over.
Every number is a measurement of one run on a shared machine and differs between runs.
"""
import json

from checks._launch import launch, with_packages

NAME = "startup"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-launches.yml"
REQUIRES = ["deps"]
SECTION = "Behaviour"
TITLE = "Start-up, memory and CPU"
ORDER = 21


def run(ctx):
    facts, seen, here = launch(ctx, "startup")
    with open(here.path("startup.json"), encoding="utf-8") as f:
        m = json.load(f)
    if not m["started"]:
        raise RuntimeError("the time of the launch was not recorded")
    limit = (int(here.run_info.get("run_seconds") or 40) + 5) * 1000
    windows = [w for w in m["windows"] if 0 <= w["ms"] <= limit]
    return {**facts,
            "first_window_ms": windows[0]["ms"] if windows else None,
            "windows": [{"ms": w["ms"], "title": w["title"], "width": w["width"], "height": w["height"]} for w in windows[:10]],
            "peak_rss_bytes": m["peak_rss_bytes"], "peak_pss_bytes": m["peak_pss_bytes"],
            "peak_processes": m["peak_processes"], "cpu_seconds": m["cpu_seconds"], "cpus": m["cpus"],
            "observed_seconds": seen["observed_seconds"], "poll_ms": 100}


def render(data, md, record):
    first = data["first_window_ms"]
    title = f" ({md.e(data['windows'][0]['title'])})" if data["windows"] else ""
    if len(data["windows"]) > 1:
        title = f" ({md.e(min(data['windows'], key=lambda w: w['ms'])['title'])}, the first of {len(data['windows'])})"
    shown = f"**{first / 1000:.1f} s**{title}" if first is not None else "no window appeared"
    return [
        "| | |", "| --- | --- |",
        f"| First window after | {shown.replace('|', '¦')} |",
        f"| Peak memory | **{data['peak_rss_bytes'] / 1e6:.0f} MB** resident, {data['peak_pss_bytes'] / 1e6:.0f} MB with shared "
        f"memory counted once |",
        f"| CPU time | {data['cpu_seconds']:.1f} s in {int(data['observed_seconds'])} s |",
        f"| Processes | up to {int(data['peak_processes'])} |",
        "", f"<sub>One launch of the unpacked app with an empty home folder, on a {int(data['cpus'])}-core GitHub runner without a GPU, "
        f"checked every {int(data['poll_ms'])} ms. Unpacking or mounting the AppImage is not included, and its files were already in the disk cache.{with_packages(data, md)}</sub>", ""]
