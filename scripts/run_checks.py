#!/usr/bin/env python3
"""Discover the check plug-ins in checks/ and run them, one JSON envelope per check.

  run_checks.py --phase static --phase evidence --app F.AppImage --root squashfs-root \
                --evidence EVIDENCE_DIR --meta meta.json --out OUT_DIR
  run_checks.py --only remedy --evidence EVIDENCE_DIR --param apt="libjack0" --out OUT_DIR

Writes OUT_DIR/<check>.json = {"schema": int, "status": "ok|skipped|error", "data": {...}}.
--results DIR loads envelopes of earlier checks (e.g. a job check reading `static`).
A failing check is recorded as status "error"; it never stops the other checks.
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tyrekick.canonical import pretty  # noqa: E402
from tyrekick.context import Context  # noqa: E402
from tyrekick.registry import discover, envelope, ordered  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--phase", action="append", default=[], choices=["static", "evidence", "job"])
    p.add_argument("--only", action="append", default=[], help="run just these checks")
    p.add_argument("--app")
    p.add_argument("--root")
    p.add_argument("--evidence")
    p.add_argument("--meta")
    p.add_argument("--results", help="directory of earlier check envelopes")
    p.add_argument("--param", action="append", default=[], help="key=value for job checks")
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)

    checks = discover()
    names = set(a.only) | {n for n, m in checks.items() if m.PHASE in a.phase}
    unknown = names - set(checks)
    if unknown or not names:
        sys.exit(f"nothing to run (unknown: {sorted(unknown)})")

    results = {}
    if a.results:
        for f in glob.glob(os.path.join(a.results, "*.json")):
            with open(f, encoding="utf-8") as fh:
                results[os.path.basename(f)[:-5]] = json.load(fh)
    meta = {}
    if a.meta:
        with open(a.meta, encoding="utf-8") as fh:
            meta = json.load(fh)
    params = dict(kv.split("=", 1) for kv in a.param)
    ctx = Context(app=a.app, root=a.root, evidence=a.evidence, meta=meta, params=params, results=results)

    os.makedirs(a.out, exist_ok=True)
    for name in ordered(checks, names):
        env = envelope(checks[name], ctx)
        results[name] = env
        with open(os.path.join(a.out, f"{name}.json"), "w", encoding="utf-8") as fh:
            fh.write(pretty(env))
        print(f"{name}: {env['status']}" + (f" ({env['data'].get('error') or env['data'].get('reason')})"
                                             if env["status"] != "ok" else ""), flush=True)
    return results


if __name__ == "__main__":
    main()
