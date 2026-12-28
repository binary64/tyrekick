"""One of the extra launches made by scripts/compat/launches.sh (helper, not a check)."""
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
