"""Discover check plug-ins and run them.

A check is one file `checks/<name>.py` defining:

    NAME = "<name>"             # must equal the file name; becomes the key in record["checks"]
    SCHEMA = 1                  # version of this check's `data` shape; bump on any change
    PHASE = "static"            # "static" | "evidence" | "job"
    REQUIRES = ["static"]       # optional: checks whose output this one reads (ctx.result(name))
    WORKFLOW = "check-x.yml"    # job checks only: the reusable workflow that runs it
    def run(ctx) -> dict        # returns the check's `data`; raise Skip("why") to skip
    def render(data, md, record) -> list[str]   # optional: Markdown lines for the app page
                                # (md = tyrekick.md escape helpers; data is untrusted text)
    ORDER = 50                  # optional: position on the app page (lower = higher up)
    SECTION = "Security"        # optional: group checks with neighbouring ORDERs under one heading...
    TITLE = "ClamAV scan"       # ...with this sub-heading each

Files starting with "_" are helpers, not checks. No registry file to edit: dropping a
new file into checks/ is enough for static and evidence checks.
"""
import importlib.util
import os
import traceback

PHASES = ("static", "evidence", "job")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKS_DIR = os.path.join(REPO, "checks")


class Skip(Exception):
    """Raise from run() when the check does not apply (status "skipped")."""


def discover(checks_dir=CHECKS_DIR):
    found = {}
    for fn in sorted(os.listdir(checks_dir)):
        if not fn.endswith(".py") or fn.startswith("_"):
            continue
        stem = fn[:-3]
        spec = importlib.util.spec_from_file_location(f"tyrekick_check_{stem}", os.path.join(checks_dir, fn))
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        problems = []
        if getattr(mod, "NAME", None) != stem:
            problems.append(f"NAME must be {stem!r}")
        if not isinstance(getattr(mod, "SCHEMA", None), int):
            problems.append("SCHEMA must be an int")
        if getattr(mod, "PHASE", None) not in PHASES:
            problems.append(f"PHASE must be one of {PHASES}")
        if not callable(getattr(mod, "run", None)):
            problems.append("run(ctx) missing")
        if getattr(mod, "PHASE", None) == "job" and not getattr(mod, "WORKFLOW", None):
            problems.append("job checks need WORKFLOW")
        if problems:
            raise ValueError(f"checks/{fn}: " + "; ".join(problems))
        found[stem] = mod
    return found


def ordered(checks, names):
    """Topological order of `names` honouring REQUIRES (within the selection)."""
    out, seen = [], set()

    def visit(n, stack=()):
        if n in seen:
            return
        if n in stack:
            raise ValueError(f"check dependency cycle: {' -> '.join(stack + (n,))}")
        for dep in getattr(checks[n], "REQUIRES", []):
            if dep in names:
                visit(dep, stack + (n,))
        seen.add(n)
        out.append(n)

    for n in sorted(names):
        visit(n)
    return out


def envelope(mod, ctx):
    """Run one check and wrap its result: {"schema", "status", "data"}."""
    try:
        data = mod.run(ctx)
        if not isinstance(data, dict):
            raise TypeError(f"run() returned {type(data).__name__}, expected dict")
        return {"schema": mod.SCHEMA, "status": "ok", "data": data}
    except Skip as s:
        return {"schema": mod.SCHEMA, "status": "skipped", "data": {"reason": str(s)[:500]}}
    except Exception as ex:  # noqa: BLE001 - a broken check must not sink the others
        tb = traceback.format_exc(limit=3)
        return {"schema": mod.SCHEMA, "status": "error",
                "data": {"error": f"{type(ex).__name__}: {ex}"[:500], "traceback": tb[-1500:]}}
