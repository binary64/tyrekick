"""Libraries the app tried to load while running and never found.

Reads the strace log. DT_NEEDED (the static check) only shows libraries an ELF links
against; apps also dlopen() optional ones by name. A soname counts as not found when the
loader searched all the way to the system library directories without success and no
process found it anywhere else during the run. The deps check looks up packages for them.
"""
from checks._strace import libraries_not_found, logs
from tyrekick.registry import Skip

NAME = "runtime_libs"
SCHEMA = 1
PHASE = "evidence"
REQUIRES = ["static"]
ORDER = 32


def run(ctx):
    paths = logs(ctx)
    if not paths:
        raise Skip("no strace log (the app was not run)")
    linked = (ctx.result("static") or {}).get("needed_unbundled") or {}
    return {"not_found": [{"soname": so, "how": "linked" if so in linked else "dlopen"}
                          for so in libraries_not_found(paths)[:100]]}


def render(data, md, record):
    return []   # shown inside the deps section, together with the packages that provide them
