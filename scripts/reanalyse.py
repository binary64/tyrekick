#!/usr/bin/env python3
"""Re-run the static and evidence checks on an old test, without running the app.

  reanalyse.py <slug> [--version V] [--history PATH] [--out record.json] [--append] [--compare]

Takes the newest record for <slug> (optionally of app version V) that has an evidence
bundle, downloads that bundle from the `evidence-<slug>` release and the AppImage from
the record's source_url (refusing it unless the sha256 matches), unpacks the squashfs
without executing anything, and runs every static and evidence check from checks/ with
the current code. The result is a new record with this checkout's analyser_version and
environment "reanalysis". The evidence bundle and the AppImage are untrusted data: the
bundle is extracted with tarfile's "data" filter (no links out, no devices, no absolute
paths) and size limits.

--compare prints a diff of each check's data against the original record.
--append adds the new record to the history file.
"""
import argparse
import difflib
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
from tyrekick.canonical import line, pretty  # noqa: E402
from tyrekick.context import Context  # noqa: E402
from tyrekick.record import build, read_history, validate  # noqa: E402
from tyrekick.registry import discover, envelope, ordered  # noqa: E402
from tyrekick.source import download  # noqa: E402

GITHUB_REPO = os.environ.get("GITHUB_REPOSITORY", "binary64/tyrekick")
MAX_BUNDLE = 1024 ** 3
MAX_UNPACKED = 4 * 1024 ** 3
TIMING = {"observed_seconds", "tested_at"}     # fields that legitimately differ between runs


def pick(history, version):
    for r in reversed(history):
        if r.get("evidence") and r.get("environment") != "reanalysis" and (version is None or r["app_version"] == version):
            return r
    sys.exit(f"no record with an evidence bundle{' for version ' + version if version else ''}")


def fetch(url, dest, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "tyrekick"})
    size = 0
    with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as f:
        for chunk in iter(lambda: r.read(1 << 20), b""):
            size += len(chunk)
            if size > limit:
                sys.exit(f"{url}: larger than {limit} bytes")
            f.write(chunk)


def extract_bundle(bundle, dest):
    tar_path = bundle + ".tar"
    with open(tar_path, "wb") as out:
        subprocess.run(["zstd", "-dcq", "--", bundle], stdout=out, check=True)
    if os.path.getsize(tar_path) > MAX_UNPACKED:
        sys.exit("evidence bundle unpacks too large")
    with tarfile.open(tar_path) as tf:
        tf.extractall(dest, filter="data")


def git(*args):
    return subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=True).stdout.strip()


def strip_timing(value):
    if isinstance(value, dict):
        return {k: strip_timing(v) for k, v in value.items() if k not in TIMING}
    if isinstance(value, list):
        return [strip_timing(v) for v in value]
    return value


def compare(old, new):
    same = True
    for name in sorted(new["checks"]):
        a, b = old["checks"].get(name), new["checks"][name]
        if a is None:
            print(f"{name}: not in the original record")
            continue
        ta, tb = pretty(strip_timing(a)).splitlines(), pretty(strip_timing(b)).splitlines()
        if ta == tb:
            print(f"{name}: identical (ignoring {', '.join(sorted(TIMING))})")
        else:
            same = False
            print(f"{name}: DIFFERS")
            print("\n".join(difflib.unified_diff(ta, tb, "original", "reanalysis", lineterm="")))
    print("verdict:", old["verdict"], "->", new["verdict"])
    return same and old["verdict"] == new["verdict"]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("slug")
    p.add_argument("--version")
    p.add_argument("--history")
    p.add_argument("--out")
    p.add_argument("--append", action="store_true")
    p.add_argument("--compare", action="store_true")
    a = p.parse_args(argv)
    hist_path = a.history or os.path.join(REPO, "results", a.slug, "history.jsonl")
    old = pick(read_history(hist_path), a.version)
    print(f"reanalysing {a.slug} {old['app_version']} (record from run {old['run_id']}, "
          f"analyser {old['analyser_version'][:7]})", flush=True)

    with tempfile.TemporaryDirectory(prefix="tyrekick-reanalyse.") as work:
        ev = old["evidence"]
        bundle = os.path.join(work, ev["asset"])
        fetch(f"https://github.com/{GITHUB_REPO}/releases/download/{ev['release']}/{ev['asset']}", bundle, MAX_BUNDLE)
        evidence = os.path.join(work, "evidence")
        os.makedirs(evidence)
        extract_bundle(bundle, evidence)

        app = os.path.join(work, "app.AppImage")
        got = download(old["source_url"], app)
        if got["sha256"] != old["sha256"]:
            sys.exit(f"AppImage at source_url changed: sha256 {got['sha256']}, record has {old['sha256']}")
        root = os.path.join(work, "squashfs-root")
        offset = subprocess.run([sys.executable, os.path.join(HERE, "elf_end.py"), app],
                                capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["unsquashfs", "-q", "-n", "-o", offset, "-d", root, app],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        registry = discover()
        names = {n for n, m in registry.items() if m.PHASE in ("static", "evidence")}
        ctx = Context(app=app, root=root, evidence=evidence,
                      meta={k: old[k] for k in ("app", "app_version", "source_url", "sha256")})
        checks = {}
        for name in ordered(registry, names):
            checks[name] = envelope(registry[name], ctx)
            ctx.results[name] = checks[name]
            print(f"{name}: {checks[name]['status']}", flush=True)

    identity = {k: old.get(k) for k in ("app", "app_version", "release_tag", "release_published_at",
                                         "source_url", "sha256", "size_bytes", "arch")}
    image = " ".join(x for x in (os.environ.get("ImageOS"), os.environ.get("ImageVersion")) if x)
    run = {
        "analyser_version": git("rev-parse", "HEAD"),
        "analyser_ref": git("rev-parse", "--abbrev-ref", "HEAD") or "local",
        "runner_image": image or "local",
        "environment": "reanalysis",
        "tested_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": os.environ.get("GITHUB_RUN_ID") or "local",
        "run_url": None,
        "trigger": "reanalysis",
        "reanalysis_of": {"analyser_version": old["analyser_version"], "run_id": old["run_id"],
                          "tested_at": old["tested_at"]},
    }
    new = build(identity, run, checks, registry, evidence=False)
    new["evidence"] = old["evidence"]          # the bundle these results were computed from
    errors = validate(new)
    if errors:
        sys.exit("reanalysed record failed validation:\n  " + "\n  ".join(errors))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(pretty(new))
    if a.append:
        with open(hist_path, "a", encoding="utf-8") as f:
            f.write(line(new) + "\n")
        print(f"appended to {hist_path}")
    ok = True
    if a.compare:
        ok = compare(old, new)
        print("RESULT:", "matches the original" if ok else "differs from the original")
    if not (a.out or a.append):
        print(pretty(new))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
