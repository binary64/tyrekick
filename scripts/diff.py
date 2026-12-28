#!/usr/bin/env python3
"""What changed between two versions of an app, from results/<slug>/history.jsonl.

  diff.py <slug>                 newest version against the one before it
  diff.py <slug> 1.3.6           1.3.6 against the newest
  diff.py <slug> 1.3.6 1.3.8
  diff.py <slug> --bisect        since which version is something broken?

  --all        also list changes outside data/history-fields.json
  --json       machine-readable
  --repo DIR   where results/ is (default: this checkout)
"""
import argparse
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from tyrekick.history import Fields, bisect, describe, diff, explain, versions  # noqa: E402
from tyrekick.record import read_history  # noqa: E402


def basis_note(d):
    """Which analysers the comparison rests on, in one sentence."""
    if not d["bases"]["major"] and not d["bases"]["differs"]:
        return "Both versions were tested by the same analyser version."
    text = "The analyser versions differ"
    if d["bases"]["same"]:
        text += f" for {len(d['bases']['major'] + d['bases']['differs'])} of {sum(map(len, d['bases'].values()))} checks"
    text += ("; their results are comparable (same analyser major and check schema)" if d["bases"]["major"] else "")
    if d["bases"]["differs"]:
        text += f"{', except' if d['bases']['major'] else '; not directly comparable:'} {', '.join(d['bases']['differs'])}"
    return text + "."


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("slug")
    p.add_argument("old", nargs="?")
    p.add_argument("new", nargs="?")
    p.add_argument("--bisect", action="store_true")
    p.add_argument("--all", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--repo", default=REPO)
    a = p.parse_args(argv)
    path = os.path.join(a.repo, "results", a.slug, "history.jsonl")
    defs, vs = Fields(), versions(read_history(path))
    if not vs:
        sys.exit(f"no records in {path}")
    if a.bisect:
        found = bisect(vs, defs)
        if a.json:
            print(json.dumps(found, indent=2))
        else:
            print("\n".join(f"{b['label']}: {explain(b)}" for b in found) or "nothing was broken in any version measured")
        return
    names = [v.name for v in vs]
    for wanted in (a.old, a.new):
        if wanted and wanted not in names:
            sys.exit(f"no record of version {wanted}; there are: {', '.join(names)}")
    if not a.old and len(vs) < 2:
        sys.exit(f"only one version on record ({names[0]})")
    old, new = vs[names.index(a.old)] if a.old else vs[-2], vs[names.index(a.new)] if a.new else vs[-1]
    d = diff(vs, old, new, defs)
    if a.json:
        print(json.dumps(d, indent=2, default=sorted))
        return
    print(f"{a.slug} {old.name} -> {new.name}\n{basis_note(d)}")
    for title, changes in (("App changed", d["app"]), ("Analyser changed (the same file gave different results)", d["analyser"]),
                           ("App or analyser changed (no file was tested by both)", d["unclear"]),
                           ("Other recorded changes", d["other"] if a.all else [])):
        if changes:
            print(f"\n{title}:")
            for c in changes:
                print(f"  {c['label']}: {describe(c, limit=1000 if a.all else 12)}")
    if not any(d[k] for k in ("app", "analyser", "unclear")):
        print("\nNo differences in the listed fields.")
    if d["other"] and not a.all:
        print(f"\n{len(d['other'])} other recorded changes (--all)")
    if d["not_compared"]:
        print(f"\nNot compared, no result for both versions: {', '.join(d['not_compared'])}")


if __name__ == "__main__":
    main()
