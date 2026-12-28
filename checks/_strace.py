"""Reading strace logs (helper for checks, not a check).

Handles `strace -f -tt -o FILE` output, where a call interrupted by another process is
split into "<unfinished ...>" and "<... name resumed>" lines.
"""
import glob
import os
import re

SONAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.+-]{0,100}\.so(\.[0-9A-Za-z_]+)*$")
# The loader's last resort: it only looks here once every other place has failed.
SYSTEM_DIRS = re.compile(r"^(/usr)?/lib(64)?(/[a-z0-9_]+-linux-gnu)?$")
LINE = re.compile(r"^(\d+)\s+[\d:.]+\s+(.*)$")
STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')


def calls(paths, *names):
    """Yield (pid, complete call text) for the named syscalls."""
    pending = {}
    starts = tuple(n + "(" for n in names)
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as f:
            for raw in f:
                m = LINE.match(raw.rstrip("\n"))
                if not m:
                    continue
                pid, text = m.groups()
                if text.startswith(starts):
                    if text.endswith("<unfinished ...>"):
                        pending[pid] = text[:-len("<unfinished ...>")]
                    else:
                        yield pid, text
                elif text.startswith("<... ") and pid in pending:
                    _, sep, rest = text.partition(" resumed>")
                    if sep:
                        yield pid, pending.pop(pid) + rest


def logs(ctx):
    return sorted(glob.glob(ctx.path("trace", "strace*")))


def libraries_not_found(paths):
    """Sonames the loader looked for all the way to the system directories and never found,
    in any process. Probing one path (a plug-in directory, say) is not enough to count."""
    failed, found = set(), set()
    for _, text in calls(paths, "openat"):
        m = STRING.search(text)
        if not m:
            continue
        folder, base = os.path.split(m.group(1))
        if not SONAME.match(base):
            continue
        if "= -1" not in text:
            found.add(base)
        elif "ENOENT" in text and SYSTEM_DIRS.match(os.path.normpath(folder)):
            failed.add(base)
    return sorted(failed - found)


MISSING = re.compile(r"error while loading shared libraries: ([^\s:]+): cannot open shared object file")
TOO_OLD = re.compile(r"version `([A-Za-z0-9_.]{1,40})' not found \(required by ([^)]{1,300})\)")


def loader_errors(paths, text=""):
    """What the dynamic loader itself complained about: ({missing sonames}, {symbol versions}).

    The loader writes its message with writev(2, ...). Reading that from the trace works even
    when the app captures its child's stderr (Xournal++'s wrapper does) and shows a dialog.
    `text` is extra output to search, e.g. the app's stderr."""
    messages = [text]
    for _, call in calls(paths, "writev"):
        if call.startswith("writev(2,"):
            messages.append("".join(re.findall(r'iov_base="((?:[^"\\]|\\.)*)"', call)).replace("\\n", "\n"))
    blob = "\n".join(messages)
    missing = {s for s in MISSING.findall(blob) if SONAME.match(s)}
    return missing, {v for v, _ in TOO_OLD.findall(blob)}
