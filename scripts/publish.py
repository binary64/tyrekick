#!/usr/bin/env python3
"""Turn one test run's artifacts into a history record and the app's page.

Runs in the `publish` job, which has write access but never executes anything from the
sandbox. Every artifact is untrusted DATA: only known file names are read, sizes and
formats are checked, check envelopes must belong to a registered check of the right
phase, the assembled record must validate against schema/record.schema.json, and every
string is escaped before it lands in Markdown.

  publish.py stage-evidence --artifacts DIR --key KEY --identity ID.json --out DIR
      validate evidence.tar.zst and copy it to DIR/<asset name>; prints the asset name
  publish.py write --artifacts DIR --key KEY --identity ID.json --repo DATA [--history-only] [--evidence]
      append the record to DATA/results/<slug>/history.jsonl; unless --history-only also
      write report.json (latest record), README.md and screenshots

Run facts come from the environment, set by the workflow from its own context:
ANALYSER_VERSION, ANALYSER_REF, RUNNER_IMAGE, TESTED_AT, RUN_ID, RUN_URL, TRIGGER.

Artifact layout (from actions/download-artifact with pattern "<key>-*"):
  <key>-result/checks/<name>.json    static + evidence checks, run in the sandbox
  <key>-result/screenshot.png
  <key>-result/evidence.tar.zst
  <key>-check-<name>/<name>.json     one per job check, plus optional *.png
"""
import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tyrekick import ENVIRONMENT, md  # noqa: E402
from tyrekick.canonical import line, pretty  # noqa: E402
from tyrekick.links import badge_section  # noqa: E402
from tyrekick.record import build, evidence_asset, read_history, safe_version, validate  # noqa: E402
from tyrekick.registry import discover  # noqa: E402

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
CHECK_FILE = re.compile(r"^([a-z][a-z0-9_]{0,40})\.json$")
PNG_FILE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}\.png$")
MAX_CHECK = 1024 * 1024
MAX_PNG = 8 * 1024 * 1024
MAX_EVIDENCE = 1024 ** 3
ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"


def is_png(path):
    if not os.path.isfile(path) or os.path.islink(path) or os.path.getsize(path) > MAX_PNG:
        return False
    with open(path, "rb") as f:
        return f.read(8) == b"\x89PNG\r\n\x1a\n"


def load_json(path, limit):
    if os.path.islink(path) or os.path.getsize(path) > limit:
        sys.exit(f"{path}: too large or a symlink")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def collect_checks(artifacts, key, registry):
    """{name: envelope} from the artifacts, refusing anything unexpected."""
    checks, pngs = {}, {}
    result = os.path.join(artifacts, f"{key}-result")
    cdir = os.path.join(result, "checks")
    sandbox_ran = os.path.isdir(cdir)
    if sandbox_ran:
        for fn in sorted(os.listdir(cdir)):
            m = CHECK_FILE.match(fn)
            if not m or m.group(1) not in registry or registry[m.group(1)].PHASE == "job":
                sys.exit(f"unexpected file in sandbox checks: {fn!r}")
            checks[m.group(1)] = load_json(os.path.join(cdir, fn), MAX_CHECK)
    if is_png(os.path.join(result, "screenshot.png")):
        pngs["screenshot.png"] = os.path.join(result, "screenshot.png")

    for name, mod in registry.items():
        if mod.PHASE != "job":
            continue
        d = os.path.join(artifacts, f"{key}-check-{name}")
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            p = os.path.join(d, fn)
            if fn == f"{name}.json":
                checks[name] = load_json(p, MAX_CHECK)
            elif PNG_FILE.match(fn) and is_png(p):
                pngs[f"{name}-{fn}"] = p
            else:
                print(f"ignoring {name} artifact file {fn!r}")

    for name, mod in registry.items():
        if name not in checks:
            why = ("the job produced no output" if mod.PHASE == "job"
                   else "the sandbox produced no output" if sandbox_ran else "the sandbox did not finish")
            checks[name] = {"schema": mod.SCHEMA, "status": "error", "data": {"error": why}}
    return checks, pngs


def evidence_bundle(artifacts, key):
    p = os.path.join(artifacts, f"{key}-result", "evidence.tar.zst")
    if not os.path.isfile(p) or os.path.islink(p) or os.path.getsize(p) > MAX_EVIDENCE:
        return None
    with open(p, "rb") as f:
        return p if f.read(4) == ZSTD_MAGIC else None


def run_info():
    """Facts about this run, from the trusted workflow context (see kick.yml publish job)."""
    env = os.environ
    run = {
        "analyser_version": env["ANALYSER_VERSION"],
        "analyser_ref": env.get("ANALYSER_REF", ""),
        "runner_image": env.get("RUNNER_IMAGE", ""),
        "environment": ENVIRONMENT,
        "tested_at": env.get("TESTED_AT") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": env["RUN_ID"],
        "run_url": env.get("RUN_URL") or None,
        "trigger": env["TRIGGER"],
    }
    return run


def make_record(a, registry):
    identity = load_json(a.identity, 64 * 1024)
    run = run_info()
    if not SLUG.match(identity.get("app", "")):
        sys.exit("bad slug")
    checks, pngs = collect_checks(a.artifacts, a.key, registry)
    st = checks.get("static", {})
    if st.get("status") == "ok" and st["data"].get("sha256") != identity["sha256"]:
        sys.exit("the sandbox tested a different file than prepare resolved (sha256 mismatch)")
    record = build(identity, run, checks, registry, evidence=a.evidence)
    errors = validate(record)
    if errors:
        sys.exit("record failed schema validation:\n  " + "\n  ".join(errors[:30]))
    return record, pngs


SECTIONS = {
    "Security": "What was observed in one short run and in the files, and what was not checked. Not a verdict.",
    "Behaviour": "Measured in short runs nobody touched, on a machine without a GPU.",
    "Packaging": "How the AppImage is put together, read from the file without running it.",
}


def render_page(record, registry, has_shot, history_count):
    st = (record["checks"].get("static") or {}).get("data") or {}
    name = (st.get("desktop_entry") or {}).get("Name") or record["app"]
    icon = {"launched": "✅", "crashed": "❌", "error-dialog": "❌"}.get(record["verdict"], "⚠️")
    lines = [
        f"# {md.e(name)}",
        "",
        f"**Verdict:** {icon} `{md.e(record['verdict'])}` · version {md.e(record['app_version'])} · "
        f"tested {md.e(record['tested_at'])} · [run log]({record.get('run_url') or ''})",
        "",
        f"<sub>Analyser {record['analyser_version'][:7]} (major {record['analyser_major']}) · "
        f"{md.e(record['environment'])} · {history_count} record{'s' if history_count != 1 else ''} in "
        f"[history.jsonl](history.jsonl) · [changes between versions](HISTORY.md)"
        + (f" · [raw evidence](../../releases/tag/{record['evidence']['release']})" if record.get("evidence") else "")
        + "</sub>",
        "",
    ]
    if has_shot:
        lines += ["![screenshot](screenshot.png)", ""]
    section = None
    for cname in sorted(registry, key=lambda n: (getattr(registry[n], "ORDER", 50), n)):
        env = record["checks"].get(cname)
        if not env:
            continue
        # checks with SECTION share one "##" heading and get a "###" heading each
        if getattr(registry[cname], "SECTION", None) != section:
            section = getattr(registry[cname], "SECTION", None)
            if section:
                lines += [f"## {section}", "", SECTIONS.get(section, ""), ""]
        if section:
            lines += [f"### {getattr(registry[cname], 'TITLE', cname)}", ""]
        if env["status"] != "ok":
            why = env["data"].get("reason") or env["data"].get("error") or ""
            if section:
                lines += [f"_{'Skipped' if env['status'] == 'skipped' else 'Not checked, the check failed'}: {md.e(why)}_", ""]
                continue
            lines += [f"<sub>Check `{md.e(cname)}`: {md.e(env['status'])}{': ' + md.e(why) if why else ''}</sub>", ""]
            continue
        renderer = getattr(registry[cname], "render", None)
        lines += renderer(env["data"], md, record) if renderer else md.json_details(cname, env["data"])
    return "\n".join(lines + badge_section(record["app"]))


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["stage-evidence", "write"])
    p.add_argument("--artifacts", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--identity", required=True)
    p.add_argument("--repo", default=".")
    p.add_argument("--out")
    p.add_argument("--history-only", action="store_true")
    p.add_argument("--evidence", action="store_true", help="the evidence bundle was uploaded")
    a = p.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", a.key):
        sys.exit("bad key")
    registry = discover()

    if a.cmd == "stage-evidence":
        identity = load_json(a.identity, 64 * 1024)
        run = run_info()
        src = evidence_bundle(a.artifacts, a.key)
        if not src:
            print("no valid evidence bundle", file=sys.stderr)
            return
        name = evidence_asset(safe_version(identity["app_version"]), identity["sha256"], run["analyser_version"])
        os.makedirs(a.out, exist_ok=True)
        shutil.copyfile(src, os.path.join(a.out, name))
        print(name)
        return

    record, pngs = make_record(a, registry)
    slug = record["app"]
    dest = os.path.join(a.repo, "results", slug)
    os.makedirs(dest, exist_ok=True)
    hist = os.path.join(dest, "history.jsonl")
    with open(hist, "a", encoding="utf-8") as f:
        f.write(line(record) + "\n")
    count = len(read_history(hist))
    print(f"appended record {count} to {hist}")
    if a.history_only:
        return
    for fname, src in pngs.items():
        shutil.copyfile(src, os.path.join(dest, fname))
    with open(os.path.join(dest, "report.json"), "w", encoding="utf-8") as f:
        f.write(pretty(record))
    with open(os.path.join(dest, "README.md"), "w", encoding="utf-8") as f:
        f.write(render_page(record, registry, "screenshot.png" in pngs, count))
    print(f"published {dest}")


if __name__ == "__main__":
    main()
