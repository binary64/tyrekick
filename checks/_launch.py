"""Helpers for checks about the app at work (not a check).

launch() reads one of the extra launches made by scripts/compat/launches.sh. at_work() picks,
for checks on the main sandbox run, the run that shows the app really working.
"""
from tyrekick.context import Context
from tyrekick.registry import Skip, discover


def launch(ctx, name):
    """(facts every launch check records, the `dynamic` data of that launch, its folder's context)."""
    if not ctx.has(name, "run.json"):
        raise Skip("this launch did not take place")
    dynamic = discover()["dynamic"]
    here = Context(evidence=ctx.path(name))
    data = dynamic.run(here)
    windows = sorted([{**w, "title": w["title"][:200]} for w in data["windows"]], key=lambda w: -(w["width"] * w["height"]))
    return {"verdict": dynamic.verdict(data), "window": windows[0] if windows else None,
            "exit_code": data["exit_code"], "extra_args": data["extra_args"],
            "packages": sorted(set((ctx.params.get("apt") or "").split()))}, data, here


def with_packages(data, md):
    """Sentence for the small print when missing libraries were installed first."""
    if not data["packages"]:
        return ""
    return f" The missing libraries were installed first ({md.e(' '.join(data['packages']))})."


def at_work(name, data, record, md):
    """(data to show, sentence about it) for a check on the main sandbox run.

    An app that stops at a missing library contacts nobody and leaves nothing behind, which
    says nothing about the app. If the re-test with the libraries installed worked, use that."""
    if record.get("verdict", "launched") == "launched":
        return data, ""
    remedy = (record.get("checks") or {}).get("remedy") or {}
    fixed = remedy.get("data") if remedy.get("status") == "ok" else None
    if fixed and fixed.get("verdict") == "launched" and fixed.get(name):
        return fixed[name], (f"From the re-test with {md.e(' '.join(fixed['packages']))} installed, "
                             "because the app didn't start properly without.")
    return data, "⚠️ The app didn't start properly in this test, so this says little about normal use."
