#!/usr/bin/env python3
"""Decide what to test. Never runs or unpacks an AppImage.

  plan.py prepare --app apps/x.yml [--version V]
      resolve one version (default: latest release), download and hash it, and write the
      identity of the file under test to $GITHUB_OUTPUT (slug, key, url, sha256, identity, ctx)
  plan.py backfill --app apps/x.yml --count N [--retest]
      the N newest releases (1..10) not yet recorded for this analyser major -> versions JSON
  plan.py watch [--limit 10]
      for every apps/*.yml with a GitHub source: is the latest release recorded for this
      analyser major? If not -> matrix JSON of {app, version}

"Recorded" means results/<slug>/history.jsonl has a line with the same app_version and
sha256, the current ANALYSER_MAJOR and the sandbox environment.
"""
import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tyrekick import ANALYSER_MAJOR, ENVIRONMENT  # noqa: E402
from tyrekick.record import read_history, safe_version  # noqa: E402
from tyrekick.source import download, load_app, releases, resolve  # noqa: E402

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
MAX_BACKFILL = 10


def output(**kv):
    for k, v in kv.items():
        v = v if isinstance(v, str) else json.dumps(v, separators=(",", ":"))
        assert "\n" not in v
        print(f"{k}={v}")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                f.write(f"{k}={v}\n")


def slug_of(path):
    slug = os.path.basename(path)[:-4] if path.endswith(".yml") else ""
    if not SLUG.match(slug):
        sys.exit(f"bad app path {path!r}")
    return slug


def recorded(slug, version, sha256, results="results"):
    for r in read_history(os.path.join(results, slug, "history.jsonl")):
        if (r.get("app_version") == safe_version(version) and r.get("analyser_major") == ANALYSER_MAJOR
                and r.get("environment") == ENVIRONMENT and (sha256 is None or r.get("sha256") == sha256)):
            return True
    return False


def aarch64_build(app, version):
    """{url, sha256, size_bytes} of the same version's ARM AppImage, or {reason}. Never fatal."""
    if not app.get("asset_aarch64"):
        return {"reason": "the app config names no aarch64 asset"}
    try:
        rel = resolve({**app, "asset": app["asset_aarch64"]}, version)
        got = download(rel["url"])
    except Exception as ex:  # noqa: BLE001 - the main test must still run
        return {"reason": f"no aarch64 build found for {version}: {ex}"[:300].replace("\n", " ")}
    if rel["sha256"] and rel["sha256"] != got["sha256"]:
        return {"reason": "the aarch64 download doesn't match the sha256 in the release metadata"}
    if got["arch"] != "aarch64":
        return {"reason": f"asset_aarch64 matched a file for {got['arch']}: {rel['asset']}"[:300]}
    return {"url": rel["url"], "sha256": got["sha256"], "size_bytes": got["size_bytes"]}


def cmd_prepare(a):
    slug = slug_of(a.app)
    app = load_app(a.app)
    rel = resolve(app, a.version or None)
    got = download(rel["url"])
    if rel["sha256"] and rel["sha256"] != got["sha256"]:
        sys.exit(f"sha256 mismatch: release metadata says {rel['sha256']}, download is {got['sha256']}")
    version = safe_version(rel["version"])
    identity = {"app": slug, "app_version": version, "release_tag": rel["tag"],
                "release_published_at": rel["published_at"], "source_url": rel["url"],
                "sha256": got["sha256"], "size_bytes": got["size_bytes"], "arch": got["arch"]}
    key = re.sub(r"[^A-Za-z0-9._-]", "_", f"{slug}-{version}")[:80]
    ctx = {"key": key, "slug": slug, "app_version": version, "source_url": rel["url"],
           "sha256": got["sha256"], "release_published_at": rel["published_at"], "result_artifact": f"{key}-result",
           "aarch64": aarch64_build(app, rel["version"])}
    print(f"Testing {slug} {version}: {rel['url']} ({got['size_bytes']} bytes, {got['arch']}, sha256 {got['sha256']})")
    output(slug=slug, key=key, version=version, url=rel["url"], sha256=got["sha256"],
           identity=identity, ctx=ctx)


def cmd_backfill(a):
    slug = slug_of(a.app)
    if not 1 <= a.count <= MAX_BACKFILL:
        sys.exit(f"count must be 1..{MAX_BACKFILL}")
    versions = []
    for rel in releases(load_app(a.app), a.count):
        if not a.retest and recorded(slug, rel["version"], rel["sha256"]):
            print(f"{rel['version']}: already recorded for analyser major {ANALYSER_MAJOR}, skipping")
            continue
        versions.append(rel["version"])
    print(f"backfill {slug}: {versions}")
    output(versions=versions, count=str(len(versions)))


def cmd_watch(a):
    todo = []
    for path in sorted(glob.glob("apps/*.yml")):
        slug = slug_of(path)
        try:
            app = load_app(path)
            if not app.get("github"):
                continue
            rel = resolve(app)
            sha = rel["sha256"] or download(rel["url"])["sha256"]
        except Exception as ex:  # noqa: BLE001 - one broken app must not stop the watch
            print(f"{slug}: skipped ({ex})")
            continue
        if recorded(slug, rel["version"], sha):
            print(f"{slug} {rel['version']}: up to date")
        else:
            print(f"{slug} {rel['version']}: new, will test")
            todo.append({"app": path, "version": rel["version"]})
    todo = todo[:a.limit]
    output(matrix={"include": todo}, count=str(len(todo)))


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["prepare", "backfill", "watch"])
    p.add_argument("--app")
    p.add_argument("--version", default="")
    p.add_argument("--count", type=int, default=5)
    p.add_argument("--retest", action="store_true")
    p.add_argument("--limit", type=int, default=10)
    a = p.parse_args(argv)
    {"prepare": cmd_prepare, "backfill": cmd_backfill, "watch": cmd_watch}[a.cmd](a)


if __name__ == "__main__":
    main()
