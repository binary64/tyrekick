#!/usr/bin/env python3
"""Regenerate the results table in README.md from results/*/report.json (latest records).

usage: index.py [repo-dir]
"""
import glob
import json
import os
import re
import sys

root = sys.argv[1] if len(sys.argv) > 1 else "."


def data(record, name):
    env = (record.get("checks") or {}).get(name) or {}
    return (env.get("data") or {}) if env.get("status") == "ok" else {}


rows = []
for rp in sorted(glob.glob(os.path.join(root, "results/*/report.json"))):
    with open(rp, encoding="utf-8") as f:
        r = json.load(f)
    if "checks" not in r:
        continue                                  # pre-history report format
    slug = os.path.basename(os.path.dirname(rp))
    st, dy, deps, remedy = data(r, "static"), data(r, "dynamic"), data(r, "deps"), data(r, "remedy")
    name = (st.get("desktop_entry") or {}).get("Name") or slug
    name = re.sub(r"[|\[\]<>`]", "", str(name))[:60]
    version = re.sub(r"[^A-Za-z0-9._+~-]", "", str(r.get("app_version")))[:30]
    icon = {"launched": "✅", "crashed": "❌", "error-dialog": "❌"}.get(r.get("verdict"), "⚠️")
    miss = sorted(str(m.get("soname", "")) for m in (deps.get("missing") or []))
    fixed = remedy.get("verdict") == "launched"
    libs = (", ".join(re.sub(r"[^A-Za-z0-9._+-]", "", x) for x in miss[:3]) + (" (fix works ✅)" if fixed else "")) if miss else "none"
    rows.append(
        f"| [{name}](results/{slug}/) | {version} | {icon} {r.get('verdict')} | "
        f"{(r.get('size_bytes') or 0) / 1e6:.0f} MB | {st.get('min_glibc') or '?'} | "
        f"{len(dy.get('dns_lookups') or [])} | {len(dy.get('files_written') or [])} | {libs if deps else '?'} | "
        f"{str(r.get('tested_at', ''))[:10]} |"
    )
table = "\n".join(
    ["| App | Version | Verdict | Size | glibc ≥ | DNS lookups | Paths written | Missing libs | Tested |",
     "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"] + rows
) if rows else "_Nothing tested yet._"

readme_path = os.path.join(root, "README.md")
with open(readme_path, encoding="utf-8") as f:
    readme = f.read()
start, end = "<!-- results:start -->", "<!-- results:end -->"
new = re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: f"{start}\n{table}\n{end}", readme, flags=re.S)
with open(readme_path, "w", encoding="utf-8") as f:
    f.write(new)
print(f"{len(rows)} rows")
