"""Build, validate and name test records (one line of results/<slug>/history.jsonl)."""
import json
import os
import re

from . import ANALYSER_MAJOR, RECORD_SCHEMA
from .jsonschema import validate as _validate
from .registry import REPO, discover

SCHEMA_DIR = os.path.join(REPO, "schema")
SAFE = re.compile(r"[^A-Za-z0-9._+~-]")


def load_schema(name="record"):
    with open(os.path.join(SCHEMA_DIR, f"{name}.schema.json"), encoding="utf-8") as f:
        return json.load(f)


def validate(record):
    """Errors for the record schema plus any per-check schema/checks/<name>.schema.json."""
    errors = _validate(record, load_schema())
    for name, env in (record.get("checks") or {}).items():
        path = os.path.join(SCHEMA_DIR, "checks", f"{name}.schema.json")
        if env.get("status") == "ok" and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                errors += _validate(env.get("data"), json.load(f), path=f"$.checks.{name}.data")
    return errors


def verdict(checks, registry=None):
    """The first check (by ORDER) that defines verdict(data) and ran ok decides."""
    registry = registry or discover()
    for name in sorted(registry, key=lambda n: (getattr(registry[n], "ORDER", 50), n)):
        fn = getattr(registry[name], "verdict", None)
        env = checks.get(name)
        if fn and env and env.get("status") == "ok":
            return fn(env["data"])
    return "unknown"


def safe_version(v):
    return SAFE.sub("_", str(v))[:100] or "unversioned"


def evidence_asset(app_version, sha256, analyser_version):
    return f"{safe_version(app_version)}-{sha256[:12]}-{analyser_version[:7]}.tar.zst"


def build(identity, run, checks, registry=None, evidence=True):
    """identity: app, app_version, source_url, sha256, size_bytes, arch, release_tag?, release_published_at?
    run: analyser_version, analyser_ref, runner_image, environment, tested_at, run_id, run_url, trigger."""
    record = {
        "record_schema": RECORD_SCHEMA,
        "analyser_major": ANALYSER_MAJOR,
        "app": identity["app"],
        "app_version": safe_version(identity["app_version"]),
        "release_tag": identity.get("release_tag"),
        "release_published_at": identity.get("release_published_at"),
        "source_url": identity["source_url"],
        "sha256": identity["sha256"],
        "size_bytes": int(identity["size_bytes"]),
        "arch": identity.get("arch") or "unknown",
        "analyser_version": run["analyser_version"],
        "analyser_ref": run.get("analyser_ref") or "",
        "runner_image": run.get("runner_image") or "",
        "environment": run["environment"],
        "tested_at": run["tested_at"],
        "run_id": str(run["run_id"]),
        "run_url": run.get("run_url"),
        "trigger": run["trigger"],
        "evidence": None,
        "checks": checks,
    }
    if evidence:
        record["evidence"] = {"release": f"evidence-{identity['app']}",
                              "asset": evidence_asset(record["app_version"], record["sha256"], record["analyser_version"])}
    if run.get("reanalysis_of"):
        record["reanalysis_of"] = run["reanalysis_of"]
    record["verdict"] = verdict(checks, registry)
    return record


def read_history(path):
    out = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    out.append(json.loads(line))
    return out
