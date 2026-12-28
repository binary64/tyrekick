"""Unit tests for the history views: diffs, first broken version, trends, badges, feeds, site."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "scripts"))

import build_site  # noqa: E402
import views  # noqa: E402
from checks import bundled_libs  # noqa: E402
from tyrekick import history as H  # noqa: E402
from tyrekick.canonical import line  # noqa: E402
from tyrekick.charts import line_chart, nice_top  # noqa: E402
from tyrekick.context import Context  # noqa: E402
from tyrekick.links import BADGES  # noqa: E402
from tyrekick.registry import discover  # noqa: E402

DEFS = H.Fields()
ATOM = "{http://www.w3.org/2005/Atom}"


def record(version, day, analyser="a", major=2, missing=(), verdict="launched", size=1000, schema=1, sha=None, **checks):
    data = {"static": {"desktop_entry": {"Name": "Demo"}, "min_glibc": "2.35", "needed_unbundled": {}},
            "deps": {"missing": [{"soname": s} for s in missing]}, **checks}
    return {"app": "demo", "app_version": version, "release_published_at": f"2026-01-{day:02d}T00:00:00Z",
            "sha256": (sha or version).encode().hex().ljust(64, "0"), "size_bytes": size, "analyser_version": analyser * 40,
            "analyser_major": major, "environment": "ubuntu-24.04-xvfb", "tested_at": f"2026-02-{day:02d}T00:00:00Z",
            "run_id": str(day), "run_url": "https://github.com/x/y/actions/runs/1", "verdict": verdict,
            "checks": {n: {"schema": schema, "status": "ok", "data": d} for n, d in data.items() if d is not None}}


def diff(*records, old=None, new=None):
    vs = H.versions(records)
    names = [v.name for v in vs]
    return H.diff(vs, vs[names.index(old)] if old else vs[-2], vs[names.index(new)] if new else vs[-1], DEFS)


def found(changes):
    return {c["label"]: c for c in changes}


class Definitions(unittest.TestCase):
    def test_every_listed_check_exists(self):
        known = set(discover()) | {"record"}
        self.assertEqual({f.check for f in DEFS.fields} - known, set())
        self.assertEqual({p.split(".")[0] for t in DEFS.trends for p in t["from"]} - known, set())
        self.assertEqual(set(DEFS.ignore) - known, set())


class Diff(unittest.TestCase):
    def test_sets_versions_scalars(self):
        a = record("1", 1, missing=["libx.so.1"], size=1000,
                   network={"destinations": [{"host": "a.example"}, {"host": "rr2---sn-p5qlsn6z.gvt1.com"}]},
                   bundled_libs={"libraries": [{"name": "libqt", "version": "5.1"}, {"name": "libold", "version": None}]})
        b = record("2", 2, size=3000,
                   network={"destinations": [{"host": "b.example"}, {"host": "rr5---sn-abc.gvt1.com"}]},
                   bundled_libs={"libraries": [{"name": "libqt", "version": "5.2"}, {"name": "libnew", "version": "1"}]})
        d = diff(a, b)
        app = found(d["app"])
        self.assertEqual(app["Libraries missing on stock Ubuntu 24.04"]["removed"], ["libx.so.1"])
        self.assertEqual(app["Network destinations"], {**app["Network destinations"], "added": ["b.example"], "removed": ["a.example"]})
        self.assertEqual(H.describe(app["Bundled libraries"]), "added libnew 1; removed libold ?; changed libqt 5.1 → 5.2")
        self.assertEqual(H.describe(app["Download size"]), "1.0 kB → 3.0 kB (+2.0 kB, +200.0%)")
        self.assertEqual(d["bases"]["differs"], [])

    def test_small_changes_in_noisy_numbers_are_left_out(self):
        a, b, c = (record(v, i, startup={"first_window_ms": ms}) for i, (v, ms) in enumerate((("1", 400), ("2", 500), ("3", 2000)), 1))
        self.assertNotIn("Time to first window", found(diff(a, b)["app"]))
        self.assertIn("Time to first window", found(diff(b, c)["app"]))

    def test_unlisted_checks_are_compared_generically(self):
        a = record("1", 1, brandnew={"colour": "red", "n": {"x": 1}, "things": [{"id": "q", "v": 1}, {"id": "r", "v": 1}]})
        b = record("2", 2, brandnew={"colour": "blue", "n": {"x": 1}, "things": [{"id": "q", "v": 2}, {"id": "s", "v": 1}]})
        other = found(diff(a, b)["other"])
        self.assertEqual(H.describe(other["brandnew.colour"]), "red → blue")
        self.assertEqual(H.describe(other["brandnew.things"]), "added s; removed r; details differ for q")
        self.assertNotIn("brandnew.n.x", other)

    def test_check_absent_in_the_older_record(self):
        d = diff(record("1", 1), record("2", 2, network={"destinations": [{"host": "a.example"}]}))
        self.assertIn("network", d["not_compared"])
        self.assertEqual(d["app"], [])

    def test_failed_check_is_not_a_change(self):
        bad = record("2", 2)
        bad["checks"]["deps"] = {"schema": 1, "status": "error", "data": {"error": "x"}}
        d = diff(record("1", 1, missing=["libx.so.1"]), bad)
        self.assertEqual((d["app"], "deps" in d["not_compared"]), ([], True))

    def test_prefers_records_of_the_same_analyser(self):
        # 2 was tested by a and b; a's record is the one to compare with 1
        d = diff(record("1", 1, "a", missing=["liba.so"]), record("2", 2, "a", missing=["liba.so"]),
                 record("2", 3, "b", missing=["liba.so", "libb.so"]))
        self.assertEqual((d["app"], d["bases"]["major"]), ([], []))

    def test_analyser_change_is_told_apart_with_a_file_tested_by_both(self):
        # the new analyser also sees libnew.so in the unchanged file of version 1
        d = diff(record("0", 1, "a", 1, missing=["liba.so"]), record("0", 1, "b", 2, missing=["liba.so", "libnew.so"]),
                 record("1", 2, "a", 1, missing=["liba.so"]), record("2", 3, "b", 2, missing=["liba.so", "libnew.so"]))
        self.assertEqual((d["from"], d["to"]), ("1", "2"))
        self.assertIn("Libraries missing on stock Ubuntu 24.04", found(d["analyser"]))
        self.assertEqual(d["app"], [])

    def test_unclear_without_such_a_file(self):
        d = diff(record("1", 1, "a", 1, missing=[]), record("2", 2, "b", 2, missing=["libnew.so"], size=5))
        self.assertEqual(list(found(d["unclear"])), ["Libraries missing on stock Ubuntu 24.04"])
        self.assertEqual(list(found(d["app"])), ["Download size"])          # the file itself, whatever the analyser

    def test_versions_are_ordered_by_release_date(self):
        self.assertEqual([v.name for v in H.versions([record("1.10", 3), record("1.2", 1), record("1.9", 2)])], ["1.2", "1.9", "1.10"])

    def test_rerun_of_the_same_run_counts_once(self):
        vs = H.versions([record("1", 1, missing=["liba.so"]), record("1", 1)])
        self.assertEqual(len(vs[0].records), 1)
        self.assertEqual(vs[0].records[0]["checks"]["deps"]["data"]["missing"], [])      # the later one
        ids = [e["id"] for e in views.entries("demo", vs, DEFS)]
        self.assertEqual(len(ids), len(set(ids)))

    def test_replaced_file(self):
        v = H.versions([record("1", 1, sha="x"), record("1", 2, sha="y")])[0]
        self.assertTrue(v.replaced)
        self.assertEqual(len(v.records), 1)


class Bisect(unittest.TestCase):
    def results(self, *records):
        return {b["label"]: H.explain(b) for b in H.bisect(H.versions(records), DEFS)}

    def test_flip_and_fix(self):
        lib = "libjack.so.0 on stock Ubuntu 24.04"
        rs = [record("1", 1), record("2", 2), record("3", 3, missing=["libjack.so.0"]), record("4", 4, missing=["libjack.so.0"])]
        self.assertEqual(self.results(*rs)[lib], "missing since 3 (last good 2)")
        self.assertEqual(self.results(*rs, record("5", 5))[lib], "fixed in 5 (last bad 4; missing since 3, last good 2)")
        self.assertEqual(self.results(*rs[2:])[lib], "missing in all 2 versions measured (3 to 4), no good version on record")
        self.assertEqual(self.results(*rs[3:])[lib], "missing in 4, the only version measured")
        self.assertEqual(self.results(*rs[:2]), {})

    def test_unmeasured_version_is_named(self):
        gap = record("2", 2, deps=None)
        out = self.results(record("1", 1), gap, record("3", 3, missing=["liba.so"]))
        self.assertEqual(out["liba.so on stock Ubuntu 24.04"], "missing since 3 (last good 1); not measured in between: 2")

    def test_wildcard_and_skip(self):
        def distros(f, a):
            return {"distros": {"fedora": {"verdict": f}, "arch": {"verdict": a}}}
        out = self.results(record("1", 1, distros=distros("launched", "launched")), record("2", 2, distros=distros("crashed", "not-tested")))
        self.assertEqual(out, {"Launches on fedora (container)": "broken since 2 (last good 1)"})


class Views(unittest.TestCase):
    EVIL = "x`</title><script>alert(1)</script>](http://e) | {{ site.github }} {% include x %}\n# Hi \x07"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = tmp.name
        rs = [record("1", 1, vulnerabilities={"total": 1, "packages_checked": 3, "severities": {"high": 1}}),
              record("2", 2, missing=["libjack.so.0"], verdict="crashed", remedy={"verdict": "launched", "packages": ["libjack0"]},
                     distros={"distros": {"a": {"verdict": "launched"}, "b": {"verdict": "crashed"}, "c": {"verdict": "not-tested"}}},
                     vulnerabilities={"total": 0, "packages_checked": 3, "severities": {}},
                     dynamic={"files_written": [self.EVIL], "windows": []})]
        rs[0]["checks"]["dynamic"] = {"schema": 1, "status": "ok", "data": {"files_written": [], "windows": []}}
        rs.append(copy.deepcopy(rs[1]) | {"tested_at": "2026-03-01T00:00:00Z", "analyser_version": "b" * 40})
        os.makedirs(os.path.join(self.repo, "results", "demo"))
        with open(os.path.join(self.repo, "results", "demo", "history.jsonl"), "w") as f:
            f.writelines(line(r) + "\n" for r in rs)
        self.run_views()

    def run_views(self):
        p = subprocess.run([sys.executable, os.path.join(REPO, "scripts", "views.py"), "--repo", self.repo, "--root-feed"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)

    def tree(self):
        out = {}
        for d, _, files in os.walk(self.repo):
            for fn in files:
                with open(os.path.join(d, fn), encoding="utf-8") as f:
                    out[os.path.relpath(os.path.join(d, fn), self.repo)] = f.read()
        return out

    def test_files_and_repeatable(self):
        before = self.tree()
        self.assertEqual(set(before), {"feed.xml", *(f"badges/demo/{b}.json" for b in BADGES), "results/demo/history.jsonl",
                                       "results/demo/HISTORY.md", "results/demo/feed.xml", "results/demo/charts/size.svg", "results/demo/charts/cves.svg"})
        self.run_views()
        self.assertEqual(self.tree(), before)

    def test_page(self):
        page = self.tree()["results/demo/HISTORY.md"]
        self.assertIn("**libjack.so.0 on stock Ubuntu 24.04**: missing since 2 (last good 1)", page)
        self.assertLess(page.index("### 2"), page.index("### 1"))
        self.assertNotIn("<script", page)
        self.assertNotIn("\n# Hi", page)

    def test_badges(self):
        got = {b: json.loads(self.tree()[f"badges/demo/{b}.json"]) for b in BADGES}
        for b in got.values():
            self.assertEqual((set(b), b["schemaVersion"]), ({"schemaVersion", "label", "message", "color"}, 1))
        self.assertEqual({k: v["message"] for k, v in got.items()},
                         {"launches": "launches with libjack0", "distros": "1 of 2 distros", "cves": "0 in 3 packages", "size": "1.0 kB"})

    def test_feeds(self):
        for name in ("feed.xml", "results/demo/feed.xml"):
            root = ET.fromstring(self.tree()[name])
            for el in ("title", "id", "updated", "author"):
                self.assertIsNotNone(root.find(ATOM + el))
            items = root.findall(ATOM + "entry")
            self.assertEqual(len({e.findtext(ATOM + "id") for e in items}), 3)
            self.assertTrue(all(e.findtext(ATOM + t) for e in items for t in ("title", "id", "updated", "summary")))
            times = [e.findtext(ATOM + "updated") for e in items]
            self.assertEqual(times, sorted(times, reverse=True))
            self.assertIn("Same file, tested again with a newer analyser", items[0].findtext(ATOM + "summary"))
            self.assertIn("added libjack.so.0", items[1].findtext(ATOM + "summary"))

    def test_charts(self):
        ET.fromstring(self.tree()["results/demo/charts/size.svg"])
        ET.fromstring(line_chart("<&", [("<b>", 0), ("2", 0)], "count"))
        self.assertEqual([nice_top(v) for v in (0, 1, 7, 45, 101, 40e6)], [1, 1, 8, 50, 200, 40e6])

    def test_missing_checks_give_grey_badges(self):
        got = views.badges(H.versions([record("1", 1)]))
        self.assertEqual((got["distros"]["color"], got["cves"]["message"]), ("lightgrey", "not checked"))

    def test_site(self):
        with tempfile.TemporaryDirectory() as out:
            files = build_site.build(out, self.repo)
            with open(os.path.join(out, "results", "demo", "HISTORY.md"), encoding="utf-8") as f:
                page = f.read()
        self.assertIn("feed.xml", files)
        self.assertNotIn("results/demo/history.jsonl", files)
        self.assertNotIn("{{ site.github }}", page)
        self.assertNotIn("{% include", page)
        self.assertIn('{{ "{{" }} site.github', page)
        self.assertIn("(https://github.com/binary64/tyrekick/blob/main/results/demo/history.jsonl)", page)
        self.assertIn("(charts/size.svg)", page)


class BundledLibs(unittest.TestCase):
    def test_names(self):
        self.assertEqual(bundled_libs.split("libpango-1.0.so.0.5000.6"), ("libpango-1.0", "0.5000.6"))
        self.assertEqual(bundled_libs.split("libicuuc.so.70"), ("libicuuc", "70"))
        self.assertEqual(bundled_libs.split("libffmpeg.so"), ("libffmpeg", None))
        self.assertEqual(bundled_libs.split("libcrypto-3a1b.so.3"), ("libcrypto-3a1b", "3"))
        self.assertIsNone(bundled_libs.split("binding.node"))

    def test_longest_version_per_abi(self):
        with tempfile.TemporaryDirectory() as d:
            for f in ("liba.so", "liba.so.1", "liba.so.1.2.3", "liba.so.2", "libb.so", "readme.txt"):
                open(os.path.join(d, f), "w").close()
            data = bundled_libs.run(Context(root=d))
        self.assertEqual(data, {"count": 2, "libraries": [{"name": "liba", "version": "1.2.3"}, {"name": "liba", "version": "2"},
                                                          {"name": "libb", "version": None}]})


if __name__ == "__main__":
    unittest.main()
