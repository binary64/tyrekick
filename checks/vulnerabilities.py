"""Known vulnerabilities in the packages the sbom check recognised, matched by grype.

A `job` check (check-security.yml, never runs the app): grype needs its vulnerability
database, which the workflow caches. It reads the SBOM from the evidence bundle, so it can
only speak about packages in that list.
"""
import json
import os
import re

from tyrekick.registry import Skip

NAME = "vulnerabilities"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-security.yml"
REQUIRES = ["sbom"]
SECTION = "Security"
TITLE = "Known vulnerabilities"
ORDER = 43
SEVERITIES = ["critical", "high", "medium", "low", "negligible", "unknown"]
TOP = 25


def summarise(report):
    rows = {}
    for m in report.get("matches") or []:
        v, a = m["vulnerability"], m["artifact"]
        severity = str(v.get("severity") or "unknown").lower()
        aliases = sorted({r["id"] for r in m.get("relatedVulnerabilities") or []
                          if re.fullmatch(r"CVE-\d{4}-\d+", str(r.get("id"))) and r["id"] != v["id"]})
        rows[(v["id"], a["name"], a.get("version"))] = {
            "id": str(v["id"])[:60], "cve": aliases[0] if aliases else None,
            "severity": severity if severity in SEVERITIES else "unknown",
            "package": str(a["name"])[:200], "version": str(a.get("version") or "")[:100],
            "fixed_in": ", ".join(str(x) for x in (v.get("fix") or {}).get("versions") or [])[:100] or None,
            "_risk": float(v.get("risk") or 0)}
    ranked = sorted(rows.values(), key=lambda r: (SEVERITIES.index(r["severity"]), -r["_risk"], r["package"], r["id"]))
    counts = {s: sum(r["severity"] == s for r in ranked) for s in SEVERITIES}
    top = [{"rank": i, **{k: v for k, v in r.items() if k != "_risk"}} for i, r in enumerate(ranked[:TOP], 1)]
    return {"total": len(ranked), "with_fix": sum(bool(r["fixed_in"]) for r in ranked), "severities": counts, "top": top}


def run(ctx):
    sbom = ctx.result("sbom")
    if sbom is None:
        raise Skip("there is no package list (see the SBOM check)")
    if not sbom.get("package_count"):
        raise Skip("no packages were recognised in this AppImage, so there was nothing to look up")
    path = ctx.params.get("grype_json", "")
    if not os.path.exists(path) or not os.path.getsize(path):
        raise RuntimeError("grype produced no report")
    with open(path, encoding="utf-8") as f:
        report = json.load(f)
    tool = report.get("descriptor") or {}
    db = tool.get("db") or {}
    built = (db.get("status") or db).get("built")
    return {"tool": f"grype {tool.get('version')}", "database_built": built, "packages_checked": sbom["package_count"],
            **summarise(report)}


def link(ident):
    if re.fullmatch(r"GHSA(-[0-9a-z]{4}){3}", str(ident)):
        return f"[{ident}](https://github.com/advisories/{ident})"
    if re.fullmatch(r"CVE-\d{4}-\d{4,10}", str(ident)):
        return f"[{ident}](https://nvd.nist.gov/vuln/detail/{ident})"
    return None


def render(data, md, record):
    n, checked = data.get("total") or 0, data.get("packages_checked") or 0
    scope = (f"{md.e(data.get('tool'))}, database of {md.e(str(data.get('database_built'))[:10])}, looked up the "
             f"{md.e(checked)} recognised package{'' if checked == 1 else 's'}.")
    if not n:
        out = [f"{scope} No known vulnerabilities were listed for them.", ""]
    else:
        counts = ", ".join(f"{md.e(v)} {k}" for k in SEVERITIES if (v := (data.get("severities") or {}).get(k)))
        out = [f"{scope} {md.e(n)} known {'vulnerability' if n == 1 else 'vulnerabilities'} listed: {counts}. "
               f"{md.e(data.get('with_fix'))} fixed in a newer package version.", "",
               "| Severity | Package | Vulnerability | Fixed in |", "| --- | --- | --- | --- |"]
        for r in sorted(data.get("top") or [], key=lambda r: r.get("rank") or 0)[:10]:
            ids = " / ".join(link(i) or md.e(i) for i in (r.get("id"), r.get("cve")) if i)
            out.append(f"| {md.e(r.get('severity'))} | {md.e(r.get('package'))} {md.e(r.get('version'))} | {ids} | "
                       f"{md.e(r.get('fixed_in') or 'no fix listed')} |")
        out.append("")
        if n > 10:
            out += [f"<sub>Showing 10 of {md.e(n)}; more in report.json.</sub>", ""]
    return out + ["<sub>A listed vulnerability is in the bundled version of a package. Whether this app can be attacked "
                  "through it was not checked. Bundled libraries that could not be identified were not looked up.</sub>", ""]
