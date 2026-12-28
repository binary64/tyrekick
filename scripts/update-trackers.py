#!/usr/bin/env python3
"""Refresh data/trackers.txt.gz from a tagged release of The Block List Project.

usage: update-trackers.py <tag>        e.g. v2026.10.26

Keeps only the shortest listed domains (a.example.com is dropped if example.com is listed),
because checks/network.py also matches subdomains.
"""
import gzip
import hashlib
import json
import os
import re
import sys
import urllib.request

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
tag = sys.argv[1] if len(sys.argv) == 2 else ""
if not re.fullmatch(r"v[0-9.]+", tag):
    sys.exit(__doc__)
url = f"https://raw.githubusercontent.com/blocklistproject/Lists/{tag}/alt-version/tracking-nl.txt"
with urllib.request.urlopen(url, timeout=60) as r:
    raw = r.read()
domains = {d for d in raw.decode("ascii").split("\n") if re.fullmatch(r"[a-z0-9_-]+(\.[a-z0-9_-]+)+", d)}


def parent_listed(domain):
    parts = domain.split(".")
    return any(".".join(parts[i:]) in domains for i in range(1, len(parts) - 1))


kept = sorted((d for d in domains if not parent_listed(d)), key=lambda d: d.split(".")[::-1])
with open(os.path.join(DATA, "trackers.txt.gz"), "wb") as f:
    f.write(gzip.compress(("\n".join(kept) + "\n").encode(), 9, mtime=0))
with open(os.path.join(DATA, "trackers.json"), "w", encoding="utf-8") as f:
    json.dump({"name": "The Block List Project, tracking", "version": tag, "url": url,
               "sha256": hashlib.sha256(raw).hexdigest(), "licence": "Unlicense",
               "listed": len(domains), "kept": len(kept)}, f, indent=2)
    f.write("\n")
print(f"{tag}: {len(domains)} domains, {len(kept)} kept")
