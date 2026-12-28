"""Unit tests (stdlib unittest): python3 -m unittest discover -s tests -v"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "scripts"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from pcaps import dns_answer, pcap  # noqa: E402
from tyrekick import ANALYSER_MAJOR, ENVIRONMENT  # noqa: E402
from tyrekick.canonical import canonical, line  # noqa: E402
from tyrekick.context import Context  # noqa: E402
from tyrekick.jsonschema import validate as schema_validate  # noqa: E402
from tyrekick.record import build, read_history, validate  # noqa: E402
from tyrekick.registry import discover, envelope, ordered  # noqa: E402
from tyrekick.source import load_app, version_of  # noqa: E402

SHA = "fda3587ace5504275a227d4013ba5da0988bac52be281d04a4040e5e1abd5682"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
RUN_ENV = {"ANALYSER_VERSION": COMMIT, "ANALYSER_REF": "refs/heads/main", "RUNNER_IMAGE": "ubuntu24 20261122.23.1",
           "TESTED_AT": "2026-12-01T06:03:47Z", "RUN_ID": "123", "RUN_URL": "https://github.com/x/y/actions/runs/123",
           "TRIGGER": "dispatch"}


def make_evidence(d, appdir="/tmp/tyrekick.abc/squashfs-root"):
    os.makedirs(os.path.join(d, "trace"), exist_ok=True)
    with open(os.path.join(d, "run.json"), "w") as f:
        json.dump({"exit_code": None, "elapsed": 40, "run_seconds": 40, "extra_args": None, "appdir": appdir,
                   "home": "/home/kicker", "tested_at": "2026-12-01T06:03:47Z", "unpacked": True}, f)
    with open(os.path.join(d, "trace", "strace"), "w") as f:
        f.write(f'100 06:00:01.000 execve("{appdir}/AppRun", ["x"], 0x0 /* 1 var */) = 0\n'
                '100 06:00:02.000 execve("/usr/bin/bash", ["bash"], 0x0) = 0\n'
                '101 06:00:03.000 connect(5, {sa_family=AF_INET, sin_port=htons(443), sin_addr=inet_addr("1.2.3.4")}, 16) = 0\n'
                '101 06:00:03.000 connect(5, {sa_family=AF_INET, sin_port=htons(53), sin_addr=inet_addr("127.0.0.53")}, 16) = 0\n'
                '102 06:00:04.000 openat(AT_FDCWD, "/home/kicker/.config/app/a.json", O_WRONLY|O_CREAT, 0644) = 7\n'
                '102 06:00:04.000 openat(AT_FDCWD, "/home/kicker/.config/app/b.json", O_WRONLY|O_CREAT, 0644) = 7\n'
                '102 06:00:05.000 unlinkat(AT_FDCWD, "/home/kicker/.cache/x", 0) = 0\n')
    with open(os.path.join(d, "trace", "stderr"), "w") as f:
        f.write("Gtk-WARNING: something\n")
    with open(os.path.join(d, "windows.tsv"), "w") as f:
        f.write("123\tCrash report\tWINDOW=1 X=0 Y=0 WIDTH=600 HEIGHT=400 \n456\t\tWIDTH=10 HEIGHT=10\n")
    pcap(os.path.join(d, "net.pcap"),
         (17, "127.0.0.53", 53, "10.1.0.4", 5555, 0, 0, dns_answer("example.org", "1.2.3.4")),
         (17, "127.0.0.53", 53, "10.1.0.4", 5556, 0, 0, dns_answer("runner.example", "9.9.9.9")))


class Canonical(unittest.TestCase):
    def test_sorted_and_deduplicated(self):
        self.assertEqual(canonical({"b": [3, 1, 3], "a": [{"y": 1}, {"x": 2}, {"y": 1}]}),
                         {"a": [{"x": 2}, {"y": 1}], "b": [1, 3]})

    def test_line_is_stable(self):
        self.assertEqual(line({"b": 1, "a": [2, 1]}), '{"a":[1,2],"b":1}')


class Schema(unittest.TestCase):
    def test_validator_basics(self):
        s = {"type": "object", "required": ["a"], "additionalProperties": False,
             "properties": {"a": {"type": "string", "pattern": "^x"}}}
        self.assertEqual(schema_validate({"a": "xy"}, s), [])
        self.assertTrue(schema_validate({"a": "y"}, s))
        self.assertTrue(schema_validate({"a": "x", "b": 1}, s))
        self.assertTrue(schema_validate({}, s))

    def test_unknown_keyword_refused(self):
        with self.assertRaises(ValueError):
            schema_validate(1, {"multipleOf": 2})


class Registry(unittest.TestCase):
    def test_builtin_checks(self):
        checks = discover()
        phases = {n: m.PHASE for n, m in checks.items() if not getattr(m, "SECTION", None)}
        self.assertEqual(phases,
                         {"static": "static", "oldest": "static", "dynamic": "evidence", "runtime_libs": "evidence",
                          "deps": "job", "remedy": "job", "distros": "job", "fuse": "job", "wayland": "job",
                          "arm": "job"})

    def test_new_check_is_one_new_file(self):
        with tempfile.TemporaryDirectory() as d:
            for fn in os.listdir(os.path.join(REPO, "checks")):
                if fn.endswith(".py"):
                    shutil.copy(os.path.join(REPO, "checks", fn), d)
            with open(os.path.join(d, "hello.py"), "w") as f:
                f.write('NAME = "hello"\nSCHEMA = 1\nPHASE = "evidence"\nREQUIRES = ["dynamic"]\n'
                        'def run(ctx):\n    return {"windows": len(ctx.result("dynamic")["windows"])}\n')
            checks = discover(d)
            self.assertIn("hello", checks)
            names = {"dynamic", "hello"}
            self.assertEqual(ordered(checks, names), ["dynamic", "hello"])
            ev = os.path.join(d, "ev")
            make_evidence(ev)
            ctx = Context(evidence=ev)
            for n in ordered(checks, names):
                ctx.results[n] = envelope(checks[n], ctx)
            self.assertEqual(ctx.results["hello"], {"schema": 1, "status": "ok", "data": {"windows": 1}})

    def test_broken_check_is_an_error_not_a_crash(self):
        class Mod:
            SCHEMA = 3

            @staticmethod
            def run(ctx):
                raise ValueError("boom")
        env = envelope(Mod, Context())
        self.assertEqual((env["status"], env["schema"]), ("error", 3))
        self.assertIn("boom", env["data"]["error"])


class Dynamic(unittest.TestCase):
    def test_port_of_the_old_analyser(self):
        with tempfile.TemporaryDirectory() as d:
            make_evidence(d)
            data = discover()["dynamic"].run(Context(evidence=d))
        self.assertEqual(data["processes_started"], ["$APPDIR/AppRun", "/usr/bin/bash"])
        self.assertEqual(data["outbound_connections"], ["1.2.3.4:443"])
        self.assertEqual(data["files_written"], ["~/.config/app/ (2 files)"])
        self.assertEqual(data["files_deleted"], ["~/.cache/x"])
        self.assertEqual(data["dns_lookups"], ["example.org"])
        self.assertEqual(data["windows"], [{"title": "Crash report", "width": 600, "height": 400}])
        self.assertEqual(discover()["dynamic"].verdict(data), "error-dialog")

    def test_skipped_without_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            env = envelope(discover()["dynamic"], Context(evidence=d))
        self.assertEqual(env["status"], "skipped")


def write_artifacts(root, key="demo-1.0", sha=SHA, extra_check=None):
    res = os.path.join(root, f"{key}-result", "checks")
    os.makedirs(res)
    static = {"schema": 1, "status": "ok", "data": {"sha256": sha, "size_bytes": 10, "desktop_entry": {"Name": "Demo"},
                                                     "needed_unbundled": {}, "min_glibc": "2.35"}}
    with tempfile.TemporaryDirectory() as ev:
        make_evidence(ev)
        dyn = envelope(discover()["dynamic"], Context(evidence=ev))
    for name, env in (("static", static), ("dynamic", dyn)) + ((extra_check,) if extra_check else ()):
        with open(os.path.join(res, f"{name}.json"), "w") as f:
            json.dump(env, f)
    with open(os.path.join(root, f"{key}-result", "evidence.tar.zst"), "wb") as f:
        f.write(b"\x28\xb5\x2f\xfd" + b"\0" * 10)
    deps = os.path.join(root, f"{key}-check-deps")
    os.makedirs(deps)
    with open(os.path.join(deps, "deps.json"), "w") as f:
        json.dump({"schema": 1, "status": "ok", "data": {"missing": [], "remedies": [], "baseline": "x"}}, f)


class Publish(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.art = os.path.join(self.tmp, "art")
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        with open(os.path.join(self.repo, "README.md"), "w") as f:
            f.write("x\n<!-- results:start -->\n<!-- results:end -->\n")
        self.identity = os.path.join(self.tmp, "identity.json")
        with open(self.identity, "w") as f:
            json.dump({"app": "demo", "app_version": "1.0", "release_tag": "v1.0", "release_published_at": None,
                       "source_url": "https://example.org/demo.AppImage", "sha256": SHA, "size_bytes": 10,
                       "arch": "x86_64"}, f)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def publish(self, *extra):
        env = dict(os.environ, **RUN_ENV)
        return subprocess.run([sys.executable, os.path.join(REPO, "scripts", "publish.py"), "write",
                               "--artifacts", self.art, "--key", "demo-1.0", "--identity", self.identity,
                               "--repo", self.repo, "--evidence", *extra], capture_output=True, text=True, env=env)

    def test_two_runs_append_two_canonical_valid_lines(self):
        write_artifacts(self.art)
        for _ in range(2):
            p = self.publish()
            self.assertEqual(p.returncode, 0, p.stderr)
        hist = os.path.join(self.repo, "results", "demo", "history.jsonl")
        recs = read_history(hist)
        self.assertEqual(len(recs), 2)
        with open(hist) as f:
            for raw, rec in zip(f, recs):
                self.assertEqual(raw.rstrip("\n"), line(rec))
                self.assertEqual(validate(rec), [])
        r = recs[0]
        self.assertEqual((r["verdict"], r["environment"], r["analyser_major"]), ("error-dialog", ENVIRONMENT, ANALYSER_MAJOR))
        self.assertEqual(r["checks"]["remedy"]["status"], "error")       # job produced nothing
        self.assertEqual(r["evidence"]["asset"], f"1.0-{SHA[:12]}-{COMMIT[:7]}.tar.zst")
        self.assertTrue(os.path.exists(os.path.join(self.repo, "results", "demo", "README.md")))

    def test_history_only_leaves_the_page_alone(self):
        write_artifacts(self.art)
        self.assertEqual(self.publish("--history-only").returncode, 0)
        self.assertEqual(sorted(os.listdir(os.path.join(self.repo, "results", "demo"))), ["history.jsonl"])

    def test_refuses_unknown_check_from_sandbox(self):
        write_artifacts(self.art, extra_check=("evil", {"schema": 1, "status": "ok", "data": {}}))
        p = self.publish()
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("unexpected file", p.stderr)

    def test_refuses_job_check_claimed_by_sandbox(self):
        write_artifacts(self.art, extra_check=("deps", {"schema": 1, "status": "ok", "data": {}}))
        self.assertNotEqual(self.publish().returncode, 0)

    def test_refuses_a_different_file(self):
        write_artifacts(self.art, sha="0" * 64)
        p = self.publish()
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("sha256 mismatch", p.stderr)

    def test_refuses_unsafe_remedy_command(self):
        write_artifacts(self.art)
        with open(os.path.join(self.art, "demo-1.0-check-deps", "deps.json"), "w") as f:
            json.dump({"schema": 1, "status": "ok", "data": {"missing": [], "remedies": [
                {"id": "ubuntu-24.04", "command": "sudo apt install x```\n<script>"}]}}, f)
        p = self.publish()
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("schema validation", p.stderr)


class Record(unittest.TestCase):
    def test_build_minimal(self):
        rec = build({"app": "demo", "app_version": "1.0/beta", "source_url": "https://e.org/a", "sha256": SHA,
                     "size_bytes": 1},
                    {"analyser_version": COMMIT, "environment": ENVIRONMENT, "tested_at": "2026-12-01T00:00:00Z",
                     "run_id": "1", "trigger": "watch"}, {})
        self.assertEqual(rec["app_version"], "1.0_beta")
        self.assertEqual(rec["verdict"], "unknown")
        self.assertEqual(validate(rec), [])


class Source(unittest.TestCase):
    def test_flat_yaml(self):
        with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False) as f:
            f.write("name: Obsidian\ngithub: obsidianmd/obsidian-releases   # comment\n"
                    "asset: ^Obsidian-[0-9.]+\\.AppImage$\nasset_aarch64: \"arm64\\\\.AppImage$\"\n")
        try:
            app = load_app(f.name)
        finally:
            os.unlink(f.name)
        self.assertEqual(app["github"], "obsidianmd/obsidian-releases")
        self.assertEqual(app["asset"], r"^Obsidian-[0-9.]+\.AppImage$")
        self.assertEqual(app["asset_aarch64"], r"arm64\.AppImage$")

    def test_version_of(self):
        self.assertEqual(version_of({}, "v1.3.8"), "1.3.8")
        self.assertEqual(version_of({}, "nightly"), "nightly")
        self.assertEqual(version_of({"tag_regex": r"^release-(.+)$"}, "release-2.0"), "2.0")


@unittest.skipUnless(shutil.which("yq"), "yq not installed")
class WorkflowSafety(unittest.TestCase):
    """The AppImage only runs in jobs with a read-only token, no persisted credentials, no secrets."""

    def load(self, fn):
        out = subprocess.run(["yq", "-o=json", ".", fn], capture_output=True, text=True, check=True).stdout
        return json.loads(out)

    def test_app_running_jobs_are_locked_down(self):
        wf_dir = os.path.join(REPO, ".github", "workflows")
        runners = 0
        for fn in sorted(os.listdir(wf_dir)):
            path = os.path.join(wf_dir, fn)
            wf = self.load(path)
            with open(path) as f:
                text = f.read()
            for name, job in (wf.get("jobs") or {}).items():
                steps = job.get("steps") or []
                if not any(re.search(r"kick\.sh|scripts/compat/", s.get("run") or "") for s in steps):
                    continue
                runners += 1
                where = f"{fn}:{name}"
                self.assertEqual(job.get("permissions"), {"contents": "read"}, where)
                self.assertIsNone(re.search(r"secrets\.[A-Za-z_]|secrets\[", text),
                                  f"{fn} runs the app and must not reference secrets")
                self.assertNotIn("GH_TOKEN", json.dumps(job), where)
                self.assertNotIn("github.token", json.dumps(job), where)
                for s in steps:
                    if str(s.get("uses", "")).startswith("actions/checkout"):
                        self.assertIs((s.get("with") or {}).get("persist-credentials"), False, where)
        self.assertGreaterEqual(runners, 7)     # kick.yml sandbox, remedy, distros, fuse, wayland, arm, launches

    def test_release_upload_only_in_publish(self):
        wf_dir = os.path.join(REPO, ".github", "workflows")
        for fn in sorted(os.listdir(wf_dir)):
            wf = self.load(os.path.join(wf_dir, fn))
            for name, job in (wf.get("jobs") or {}).items():
                if "gh release" in json.dumps(job):
                    self.assertEqual((fn, name), ("kick.yml", "publish"))
                    self.assertNotIn("kick.sh", json.dumps(job))


if __name__ == "__main__":
    unittest.main()
