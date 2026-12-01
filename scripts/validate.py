#!/usr/bin/env python3
"""Validate every record in results/*/history.jsonl and results/*/report.json.

  validate.py [files...]            default: all history.jsonl and record-shaped report.json
  validate.py --split DIR [files]   also write each record to DIR/<n>.json (for check-jsonschema)

Also checks that history lines are canonical (sorted keys, sorted de-duplicated lists),
so that line diffs stay clean. Exit 1 on any problem.
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tyrekick.canonical import line  # noqa: E402
from tyrekick.record import validate  # noqa: E402


def records(path):
    if path.endswith(".jsonl"):
        with open(path, encoding="utf-8") as f:
            for n, raw in enumerate(f, 1):
                if raw.strip():
                    yield f"{path}:{n}", raw.rstrip("\n"), json.loads(raw)
    else:
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        if "checks" in rec:                     # skip pre-history report.json files
            yield path, None, rec


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("files", nargs="*")
    p.add_argument("--split")
    a = p.parse_args(argv)
    files = a.files or sorted(glob.glob("results/*/history.jsonl") + glob.glob("results/*/report.json"))
    bad = total = 0
    for path in files:
        for where, raw, rec in records(path):
            total += 1
            errs = validate(rec)
            if raw is not None and raw != line(rec):
                errs.append("line is not canonical (keys/lists must be sorted, compact separators)")
            for e in errs:
                print(f"{where}: {e}")
            bad += bool(errs)
            if a.split:
                os.makedirs(a.split, exist_ok=True)
                with open(os.path.join(a.split, f"{total:05d}.json"), "w", encoding="utf-8") as f:
                    json.dump(rec, f)
    print(f"{total} records, {bad} invalid")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
