#!/usr/bin/env python3
"""Regenerate the results table in README.md from results/*/report.json."""
import glob
import json
import os
import re

rows = []
for rp in sorted(glob.glob("results/*/report.json")):
    r = json.load(open(rp, encoding="utf-8"))
    slug = os.path.basename(os.path.dirname(rp))
    st, dy = r.get("static", {}), r.get("dynamic", {})
    name = (st.get("desktop_entry") or {}).get("Name") or slug
    name = re.sub(r"[|\[\]<>`]", "", str(name))[:60]
    icon = {"launched": "✅", "crashed": "❌", "error-dialog": "❌"}.get(r.get("verdict"), "⚠️")
    miss = [m.get("soname", "") for m in ((r.get("deps") or {}).get("missing") or [])]
    fixed = any((x.get("verified") or {}).get("verdict") == "launched" for x in ((r.get("deps") or {}).get("remedies") or []))
    libs = (", ".join(re.sub(r"[^A-Za-z0-9._+-]", "", x) for x in miss[:3]) + (" (fix works ✅)" if fixed else "")) if miss else "none"
    rows.append(
        f"| [{name}](results/{slug}/) | {icon} {r.get('verdict')} | "
        f"{(st.get('size_bytes') or 0) / 1e6:.0f} MB | {st.get('min_glibc') or '?'} | "
        f"{len(dy.get('dns_lookups') or [])} | {len(dy.get('files_written') or [])} | {libs if r.get("deps") else "?"} | {r.get('tested_at', '')[:10]} |"
    )
table = "\n".join(
    ["| App | Verdict | Size | glibc ≥ | DNS lookups | Paths written | Missing libs | Tested |",
     "| --- | --- | --- | --- | --- | --- | --- | --- |"] + rows
) if rows else "_Nothing tested yet._"

readme = open("README.md", encoding="utf-8").read()
start, end = "<!-- results:start -->", "<!-- results:end -->"
new = re.sub(re.escape(start) + r".*?" + re.escape(end), f"{start}\n{table}\n{end}", readme, flags=re.S)
open("README.md", "w", encoding="utf-8").write(new)
print(f"{len(rows)} rows")
