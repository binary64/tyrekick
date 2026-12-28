#!/usr/bin/env python3
"""Write everything derived from an app's history: page, charts, badges and feeds.

  views.py [slug...] [--repo DIR] [--root-feed]        default: every app with a history

  results/<slug>/HISTORY.md        changes per version, first broken version, trends
  results/<slug>/charts/*.svg
  results/<slug>/feed.xml          Atom, this app
  badges/<slug>/*.json             shields.io endpoint badges
  feed.xml                         Atom, all apps (--root-feed; only written on main, so that
                                   open pull requests don't conflict over it)

Runs in the publish job, after publish.py. Reads only history.jsonl; every string in it came
from an untrusted app and is escaped here. The output depends on nothing else, so running it
twice changes nothing.
"""
import argparse
import glob
import json
import os
import re
import sys
from xml.sax.saxutils import escape, quoteattr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from diff import basis_note  # noqa: E402
from tyrekick import history as H, md  # noqa: E402
from tyrekick.charts import line_chart  # noqa: E402
from tyrekick.links import NAME, OWNER, PAGES  # noqa: E402
from tyrekick.record import read_history  # noqa: E402

STARTED = "2026-12-01"                  # fixed date for the feed ids (RFC 4151 tag URIs)
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
FEED_LIMIT = 50


def code(s):
    return f"`{md.html(s)}`"


def write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ------------------------------------------------------------------ HISTORY.md

def change_lines(changes):
    return [f"- **{md.e(H.plain(c['label']))}**: {H.describe(c, code)}" for c in changes]


def details(summary, lines):
    return [f"<details><summary>{summary}</summary>", "", *lines, "", "</details>", ""]


def version_section(slug, vs, i, defs):
    v = vs[i]
    out = [f"### {md.e(v.name)}", ""]
    facts = [f"released {v.published[:10]}" if v.published else f"first tested {v.first_tested[:10]}"]
    if v.newest.get("run_url"):
        facts.append(f"[newest run]({v.newest['run_url']})")
    if v.replaced:
        facts.append("⚠️ the file was replaced under the same version number; the newest file is shown")
    out += [" · ".join(facts), ""]
    if i == 0:
        out += ["The oldest version on record, so there is nothing to compare it with.", ""]
    else:
        d = H.diff(vs, vs[i - 1], v, defs)
        out += [f"Compared with {md.e(vs[i - 1].name)}. {md.e(basis_note(d))}", ""]
        if d["app"]:
            out += [*change_lines(d["app"]), ""]
        elif not d["unclear"]:
            out += ["No differences in what we track.", ""]
        if d["unclear"]:
            out += ["App or analyser changed; no file was tested by both, so they can't be told apart:", "", *change_lines(d["unclear"]), ""]
        if d["analyser"]:
            out += details("Analyser changed, not the app: the same file also gave different results", change_lines(d["analyser"]))
        if d["other"]:
            shown = change_lines(d["other"][:60])
            if len(d["other"]) > 60:
                shown.append(f"- and {len(d['other']) - 60} more: `python3 scripts/diff.py {slug} {vs[i - 1].name} {v.name} --all`")
            out += details(f"Other recorded changes ({len(d['other'])})", shown)
        if d["not_compared"]:
            out += [f"<sub>Not compared, no result for both versions: {md.e(', '.join(d['not_compared']))}</sub>", ""]
    again = H.retest(v, defs)
    if again and again["changes"]:
        out += details(f"Same file, tested {again['tests']} times: what differs between the first and the last test "
                       "(analyser changes and chance)", change_lines(again["changes"]))
    return out


def history_page(slug, vs, defs, charts):
    records = sum(len(v.records) for v in vs)
    out = [f"# {md.e(H.app_name(vs, slug))}: what changed between versions", "",
           f"{len(vs)} version{'s' if len(vs) != 1 else ''}, {records} test{'s' if records != 1 else ''}, newest first. "
           f"Generated from [history.jsonl](history.jsonl) · [feed](feed.xml) · [how to read this](../../docs/history.md)", ""]
    found = H.bisect(vs, defs)
    if found:
        out += ["## Since when?", "", "Things that were not right in at least one version. Only tested versions count.", ""]
        out += [f"- {'❌' if b['state'] == 'bad' else '✅'} **{md.e(H.plain(b['label']))}**: {md.e(H.explain(b))}" for b in found] + [""]
    if charts:
        out += ["## Trends", ""] + [f"![{md.e(title)}](charts/{name}.svg)" for name, title in charts] + [""]
    out += ["## Versions", ""]
    for i in reversed(range(len(vs))):
        out += version_section(slug, vs, i, defs)
    return "\n".join(out)


def write_charts(folder, vs, defs):
    """[(id, title)] of the charts with at least two points; a chart that no longer has them is removed."""
    out = []
    for spec in defs.trends:
        path, points = os.path.join(folder, f"{spec['id']}.svg"), H.trend(vs, spec)
        if len(points) >= 2:
            write(path, line_chart(spec["title"], points, spec["unit"]))
            out.append((spec["id"], spec["title"]))
        elif os.path.exists(path):
            os.remove(path)
    return out


# ------------------------------------------------------------------ badges

def newest_data(v, check):
    have = v.having(check)
    return H.data_of(have[-1], check) if have else None


def badges(vs):
    """{name: shields.io endpoint JSON} for the newest version."""
    v = vs[-1]

    def badge(label, message, color):
        return {"schemaVersion": 1, "label": label, "message": H.plain(message, 60), "color": color}
    out = {}
    verdict, remedy = v.newest["verdict"], newest_data(v, "remedy") or {}
    if verdict == "launched":
        out["launches"] = badge("Ubuntu 24.04", "launches", "brightgreen")
    elif remedy.get("verdict") == "launched":
        out["launches"] = badge("Ubuntu 24.04", "launches with " + ", ".join(map(str, remedy.get("packages") or ["extra packages"])), "yellow")
    elif verdict == "unknown":
        out["launches"] = badge("Ubuntu 24.04", "not tested", "lightgrey")
    else:
        out["launches"] = badge("Ubuntu 24.04", verdict.replace("-", " "), "red")
    tested = [d for d in ((newest_data(v, "distros") or {}).get("distros") or {}).values() if d.get("verdict") != "not-tested"]
    good = sum(d.get("verdict") == "launched" for d in tested)
    out["distros"] = (badge("launches on", f"{good} of {len(tested)} distros", "brightgreen" if good == len(tested) else "yellow" if good else "red")
                      if tested else badge("launches on", "not tested", "lightgrey"))
    cves = newest_data(v, "vulnerabilities")
    if cves is None:
        out["cves"] = badge("known vulnerabilities", "not checked", "lightgrey")
    else:
        s = cves.get("severities") or {}
        color = "red" if s.get("critical") or s.get("high") else "yellow" if cves["total"] else "brightgreen"
        out["cves"] = badge("known vulnerabilities", f"{cves['total']} in {cves['packages_checked']} packages", color)
    out["size"] = badge("AppImage", H.amount(v.newest["size_bytes"], "bytes"), "blue")
    return out


# ------------------------------------------------------------------ feeds

def paragraph(vs, record, defs):
    """What a record adds, in one paragraph of plain text."""
    i = next(i for i, v in enumerate(vs) if v.name == record["app_version"])
    v = vs[i]
    if record["sha256"] != v.sha256:
        return "This file has since been replaced under the same version number."
    at = v.records.index(record)
    if at:
        # the same file again: say what the newer test found that the one before it didn't
        before = v.records[at - 1]
        changes = [c for check in ["record", *H.checks_in(v)] if H.data_of(before, check) is not None and H.data_of(record, check) is not None
                   for c in H.compare_fields(before, record, check, defs).values()]
        start = "Same file, tested again" + (" with a newer analyser" if before["analyser_version"] != record["analyser_version"] else "") + ". "
        new = [c for c in sorted(record["checks"]) if H.data_of(before, c) is None and H.data_of(record, c) is not None]
        start += f"New results from: {', '.join(new)}. " if new else ""
        rest = "Different this time: " if changes else "Nothing we track came out differently."
    elif i == 0:
        return f"First version on record. Result on stock Ubuntu 24.04: {record['verdict']}. Size {H.amount(record['size_bytes'], 'bytes')}."
    else:
        d = H.diff(vs, vs[i - 1], v, defs)
        changes = d["app"] + d["unclear"]
        start = f"Result on stock Ubuntu 24.04: {record['verdict']}. "
        rest = f"Changed since {vs[i - 1].name}: " if changes else f"No differences from {vs[i - 1].name} in what we track."
    text = "; ".join(f"{H.plain(c['label'])}: {H.describe(c, limit=4)}" for c in changes[:8])
    more = f"; and {len(changes) - 8} more" if len(changes) > 8 else ""
    return start + rest + (text + more + "." if changes else "")


def entries(slug, vs, defs):
    name, out = H.app_name(vs, slug), []
    for v in vs:
        for r in v.records:
            out.append({"id": f"tag:{OWNER}.github.io,{STARTED}:{NAME}/{slug}/{r['app_version']}/{r['sha256'][:12]}/{r['run_id']}/{r['tested_at']}",
                        "title": f"{name} {r['app_version']}: {r['verdict']}", "updated": r["tested_at"], "app": slug,
                        "link": f"{PAGES}/results/{slug}/HISTORY.html", "record": r, "versions": vs})
    return out


def feed(title, address, page, items, defs):
    """An Atom feed (RFC 4287) of the newest items."""
    items = sorted(items, key=lambda e: (e["updated"], e["id"]), reverse=True)[:FEED_LIMIT]

    def tag(name, text):
        return f"<{name}>{escape(H.plain(text, 4000))}</{name}>"
    out = ['<?xml version="1.0" encoding="utf-8"?>', '<feed xmlns="http://www.w3.org/2005/Atom">',
           "  " + tag("title", title), "  " + tag("id", address), f'  <link rel="self" type="application/atom+xml" href={quoteattr(address)}/>',
           f'  <link rel="alternate" type="text/html" href={quoteattr(page)}/>', "  " + tag("updated", items[0]["updated"]),
           "  <author><name>Tyre Kicker</name></author>"]
    for e in items:
        out += ["  <entry>", "    " + tag("title", e["title"]), "    " + tag("id", e["id"]), "    " + tag("updated", e["updated"]),
                f'    <link rel="alternate" type="text/html" href={quoteattr(e["link"])}/>', f'    <category term={quoteattr(e["app"])}/>',
                "    " + tag("summary", paragraph(e["versions"], e["record"], defs)), "  </entry>"]
    return "\n".join(out + ["</feed>", ""])


# ------------------------------------------------------------------

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("slugs", nargs="*")
    p.add_argument("--repo", default=".")
    p.add_argument("--root-feed", action="store_true")
    a = p.parse_args(argv)
    defs, everything = H.Fields(), []
    found = {os.path.basename(os.path.dirname(f)): f for f in sorted(glob.glob(os.path.join(a.repo, "results", "*", "history.jsonl")))}
    for slug in a.slugs:
        if slug not in found:
            sys.exit(f"no history for {slug!r}")
    for slug, path in found.items():
        wanted = not a.slugs or slug in a.slugs
        if not SLUG.match(slug) or not (wanted or a.root_feed):
            continue
        vs = H.versions(read_history(path))
        if not vs:
            continue
        items = entries(slug, vs, defs)
        everything += items
        if not wanted:
            continue
        folder = os.path.dirname(path)
        write(os.path.join(folder, "HISTORY.md"), history_page(slug, vs, defs, write_charts(os.path.join(folder, "charts"), vs, defs)))
        for name, badge in badges(vs).items():
            write(os.path.join(a.repo, "badges", slug, f"{name}.json"), json.dumps(badge, indent=2, ensure_ascii=False) + "\n")
        write(os.path.join(folder, "feed.xml"), feed(f"Tyre Kicker: {H.app_name(vs, slug)}", f"{PAGES}/results/{slug}/feed.xml",
                                                     f"{PAGES}/results/{slug}/HISTORY.html", items, defs))
        print(f"{slug}: {len(vs)} versions, {len(items)} records")
    if a.root_feed and everything:
        write(os.path.join(a.repo, "feed.xml"), feed("Tyre Kicker: AppImage test results", f"{PAGES}/feed.xml", f"{PAGES}/", everything, defs))
        print(f"feed.xml: {min(len(everything), FEED_LIMIT)} entries")


if __name__ == "__main__":
    main()
