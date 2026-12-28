"""What VirusTotal already knows about this exact file: a lookup of its sha256, never an upload.

A `job` check in its own workflow (check-virustotal.yml), the only one that gets the
VT_API_KEY secret. That job never downloads, unpacks or runs the AppImage.
"""
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

from tyrekick.registry import Skip

NAME = "virustotal"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-virustotal.yml"
SECTION = "Security"
TITLE = "VirusTotal"
ORDER = 45


def day(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d") if isinstance(ts, int) else None


def summarise(report):
    a = report["data"]["attributes"]
    stats = {k: int(v) for k, v in (a.get("last_analysis_stats") or {}).items() if re.fullmatch(r"[a-z-]{1,30}", k)}
    hits = [{"engine": str(e)[:60], "result": str(r.get("result"))[:120]}
            for e, r in (a.get("last_analysis_results") or {}).items() if r.get("category") in ("malicious", "suspicious")]
    return {"known": True, "stats": stats, "detections": hits[:50],
            "first_submitted": day(a.get("first_submission_date")), "last_analysed": day(a.get("last_analysis_date"))}


def run(ctx):
    key = os.environ.get("VT_API_KEY")
    if not key:
        raise Skip("no VT_API_KEY secret is available to this run, so VirusTotal was not asked")
    sha256 = ctx.meta["sha256"]
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("bad sha256")
    req = urllib.request.Request(f"https://www.virustotal.com/api/v3/files/{sha256}", headers={"User-Agent": "tyrekick"})
    req.add_unredirected_header("x-apikey", key)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return summarise(json.load(r))
    except urllib.error.HTTPError as ex:
        if ex.code == 404:
            return {"known": False}
        if ex.code == 429:
            raise Skip("VirusTotal's request limit was reached") from None
        raise RuntimeError(f"VirusTotal answered HTTP {ex.code}") from None


def render(data, md, record):
    sha = record.get("sha256")
    if not data.get("known"):
        return ["VirusTotal has never seen this file. Only its sha256 was looked up; nothing was uploaded.", ""]
    s = data.get("stats") or {}
    bad, total = (s.get("malicious") or 0) + (s.get("suspicious") or 0), sum(s.get(k) or 0 for k in ("malicious", "suspicious", "undetected", "harmless"))
    out = [f"{'⚠️ ' if bad else ''}{md.e(bad)} of {md.e(total)} engines flagged this file, last analysed {md.e(data.get('last_analysed'))} "
           f"([report](https://www.virustotal.com/gui/file/{md.e(sha)})). Only the sha256 was looked up; nothing was uploaded.", ""]
    hits = data.get("detections") or []
    return out + [f"- {md.e(x.get('engine'))}: {md.e(x.get('result'))}" for x in hits[:15]] + ([""] if hits else [])
