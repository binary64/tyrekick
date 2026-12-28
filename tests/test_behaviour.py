"""Tests of the behaviour checks: network, leftovers and the extra launches."""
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from checks import _net  # noqa: E402
from pcaps import client_hello, dns_answer, dns_question, pcap  # noqa: E402
from tyrekick import md  # noqa: E402
from tyrekick.canonical import canonical  # noqa: E402
from tyrekick.context import Context  # noqa: E402
from tyrekick.jsonschema import validate  # noqa: E402
from tyrekick.registry import Skip, discover  # noqa: E402

CHECKS = discover()
ME, DNS = "10.1.0.4", "127.0.0.53"
SYN, ACK = 2, 16


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.run_json("run.json")

    def run_json(self, *path, **extra):
        self.write(os.path.join(*path), json.dumps({"exit_code": None, "elapsed": 40, "run_seconds": 40, "home": "/home/kicker",
                                                    "extra_args": None, "appdir": "/tmp/x/squashfs-root", **extra}))

    def write(self, path, text):
        p = os.path.join(self.d, path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)

    def check(self, name, **params):
        """Run it, validate its data as publish does, and render it."""
        data = canonical(CHECKS[name].run(Context(evidence=self.d, params=params)))
        with open(os.path.join(REPO, "schema", "checks", f"{name}.schema.json"), encoding="utf-8") as f:
            self.assertEqual(validate(data, json.load(f)), [])
        return data, "\n".join(CHECKS[name].render(data, md, {"checks": {}}))


class Network(Base):
    def capture(self, link=239):
        hello = client_hello("releases.example.org")
        http = b"GET /ping?user=me HTTP/1.1\r\nHost: Plain.Example:80\r\nCookie: x\r\n\r\n"
        pcap(os.path.join(self.d, "net.pcap"),
             (17, DNS, 53, ME, 1, 0, 0, dns_answer("releases.example.org", "1.2.3.4")),
             (17, DNS, 53, ME, 2, 0, 0, dns_answer("t.google-analytics.com", "5.6.7.8")),
             (17, DNS, 53, ME, 3, 0, 0, dns_answer("github.example", "9.9.9.9")),
             (6, ME, 70, "9.9.9.9", 443, 1, SYN, b""), (6, ME, 70, "9.9.9.9", 443, 2, ACK, client_hello("github.example")),
             link=101)
        pcap(os.path.join(self.d, "app.pcap"),
             (17, ME, 1, DNS, 53, 0, 0, dns_question("releases.example.org")),
             (17, ME, 2, DNS, 53, 0, 0, dns_question("t.google-analytics.com")),
             (17, ME, 4, DNS, 53, 0, 0, dns_question("x.abc.internal.cloudapp.net")),
             (6, ME, 50, "1.2.3.4", 443, 0xFFFFFFF0, SYN, b""),
             (6, ME, 50, "1.2.3.4", 443, (0xFFFFFFF1 + 30) & 0xFFFFFFFF, ACK, hello[30:]),     # out of order, and wraps
             (6, ME, 50, "1.2.3.4", 443, 0xFFFFFFF1, ACK, hello[:30]),
             (17, ME, 60, "5.6.7.8", 443, 0, 0, b"\xc3" + b"q" * 50),
             (6, ME, 51, "4.4.4.4", 80, 9, SYN, b""), (6, ME, 51, "4.4.4.4", 80, 10, ACK, http),
             (6, ME, 8080, "10.1.0.9", 5000, 7, ACK, b"HTTP/1.1 200 OK\r\n\r\n"),              # the app answering
             link=link)

    def test_only_the_app_and_by_name(self):
        self.capture()
        data, page = self.check("network")
        self.assertEqual({(d["host"], d["protocol"], d["name_from"], bool(d["tracker"])) for d in data["destinations"]},
                         {("releases.example.org", "tls", "sni", False), ("t.google-analytics.com", "quic", "dns", True),
                          ("plain.example", "http", "http", False)})
        self.assertEqual(data["http_requests"], [{"method": "GET", "host": "plain.example", "path": "/ping"}])
        self.assertEqual(data["dns_names"], ["releases.example.org", "t.google-analytics.com"])
        self.assertEqual((data["attribution"], data["trackers"]), ("uid", ["t.google-analytics.com"]))
        self.assertNotIn("github", json.dumps(data))
        self.assertNotIn("user=me", page)

    def test_older_evidence_uses_the_strace_log(self):
        self.capture()
        os.remove(os.path.join(self.d, "app.pcap"))
        self.write("trace/strace", '1 06:00:00.0 connect(5, {sa_family=AF_INET, sin_port=htons(443), '
                   'sin_addr=inet_addr("9.9.9.9")}, 16) = -1 EINPROGRESS (Operation now in progress)\n')
        data, _ = self.check("network")
        self.assertEqual(([d["host"] for d in data["destinations"]], data["attribution"], data["dns_names"]),
                         (["github.example"], "strace", ["github.example"]))

    def test_garbage_is_not_a_name(self):
        self.assertIsNone(_net.sni(client_hello("a<b>.example")))
        for n in range(0, 80, 3):
            self.assertIsNone(_net.sni(client_hello("host.example")[:n]))
            _net.dns(dns_answer("host.example", "1.1.1.1")[:n])
        self.assertEqual(_net.dns(b"\0\1\0\0\0\1\0\0\0\0\0\0\xc0\x0c"), (None, set()))       # points at itself
        self.assertEqual(_net.http_requests(b"\x16\x03GET / HTTP/1.1\r\n\r\n"), [])

    def test_nobody(self):
        pcap(os.path.join(self.d, "app.pcap"), link=239)
        self.assertIn("contacted nobody", self.check("network")[1])


class Leftovers(Base):
    def tree(self, name, *entries):
        self.write(name, "".join(f"{k}\t{size}\t1.5\t{path}\0" for k, size, path in entries))

    def test_groups_and_delete_list(self):
        h = "/home/kicker/"
        old = [("d", 1, h + ".config"), ("f", 5, h + ".bashrc"), ("d", 1, h + ".config/google-chrome")]
        self.tree("tree-before.txt", *old)
        self.tree("tree-after.txt", old[0], ("f", 9, h + ".bashrc"), old[2],
                  ("d", 1, h + ".config/My App"), ("f", 2000, h + ".config/My App/a"), ("f", 3000, h + ".config/My App/b/c"),
                  ("d", 1, h + ".cache"), ("d", 1, h + ".cache/fontconfig"), ("f", 7, h + ".cache/fontconfig/x"),
                  ("f", 1, h + ".config/google-chrome/evil"), ("d", 1, h + ".local"), ("d", 1, h + ".local/share"),
                  ("d", 1, h + ".local/share/applications"), ("f", 3, h + ".local/share/applications/app.desktop"),
                  ("f", 4, h + "it's; echo"), ("f", 4, h + "two\nlines"), ("d", 1, h + "Documents"), ("f", 1, h + "Documents/x"),
                  ("f", 8, "/tmp/.org.app.Xy12Zw/sock"))
        data, page = self.check("leftovers")
        self.assertEqual(data["remove"], ["~/.config/My App", "~/.local/share/applications/app.desktop"])
        self.assertEqual(data["shared"], ["~/.cache/fontconfig", "~/.config/google-chrome", "~/Documents"])
        self.assertEqual((data["changed"], data["not_listed"]), (["~/.bashrc"], 2))
        self.assertIn({"path": "~/.config/My App", "files": 2, "folders": 1, "bytes": 5000}, data["groups"])
        self.assertIn("/tmp/.org.app.XXXXXX", [g["path"] for g in data["groups"]])
        command = CHECKS["leftovers"].command
        self.assertIn("\n".join(command(p) for p in data["remove"]), page)
        self.assertEqual(len(re.findall(r"^rm ", page, re.M)), 2)

    def test_delete_list_is_checked_again_when_rendered(self):
        bad = ["~", "~/", "~/.config", "~/..", "~/a/../..", "~/.ssh", "~/.local/share", "/etc", "~root/x", "~/a'b", "~/$(id)",
               "~/`id`", "~/a\nb", "~/a\n", "~/.config/autostart", "~/Documents/x", "~/.local/share/pki", "~/.pki/nssdb", "~/.local/share/keyrings", "~/.config/git", "~//", "~/./x", "~/a\\b", "~/ "]
        self.assertEqual([p for p in bad if CHECKS["leftovers"].removable(p)], [])
        self.tree("tree-before.txt", ("f", 1, "/home/kicker/.bashrc"))
        self.tree("tree-after.txt", ("f", 1, "/home/kicker/.bashrc"), ("f", 1, "/home/kicker/.app"))
        data, _ = self.check("leftovers")
        page = "\n".join(CHECKS["leftovers"].render({**data, "remove": bad}, md, {}))
        self.assertIsNone(re.search(r"^rm ", page, re.M))

    def test_the_shell_reads_the_command_as_one_path(self):
        """`rm` is replaced by a function that prints its arguments, so nothing is deleted."""
        cmd = 'rm() { printf "%s\\n" "$@"; }\n' + CHECKS["leftovers"].command("~/My App (1)")
        out = subprocess.run(["bash", "-c", cmd], env={"HOME": self.d, "PATH": ""}, executable=shutil.which("bash"),
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.splitlines()[1:], ["--", f"{self.d}/My App (1)"])

    def test_skipped_for_older_evidence(self):
        with self.assertRaises(Skip):
            self.check("leftovers")


class AfterTheFix(Base):
    """An app that needs a library: the main run shows nothing, the re-test shows the app at work."""

    def test_the_run_that_worked_is_shown(self):
        idle = {"files": 0, "folders": 0, "bytes": 0, "groups": [], "group_count": 0, "changed": [], "remove": [], "shared": [],
                "not_listed": 0}
        self.write("windows.tsv", "1\tApp\tWIDTH=600 HEIGHT=400\n")
        self.write("tree-before.txt", "f\t1\t1\t/home/kicker/.bashrc\0")
        self.write("tree-after.txt", "f\t1\t1\t/home/kicker/.bashrc\0f\t1\t1\t/home/kicker/.app\0")
        pcap(os.path.join(self.d, "app.pcap"), (6, ME, 9, "1.2.3.4", 443, 1, SYN, b""), link=239)
        fixed, _ = self.check("remedy", apt="libjack0")
        self.assertEqual((fixed["leftovers"]["remove"], fixed["network"]["destination_count"]), (["~/.app"], 1))
        record = {"verdict": "error-dialog", "checks": {"remedy": {"status": "ok", "data": fixed}}}
        for name, expected in (("leftovers", "~/.app"), ("network", "1.2.3.4")):
            empty = idle if name == "leftovers" else {**fixed["network"], "destinations": [], "destination_count": 0}
            page = "\n".join(CHECKS[name].render(empty, md, record))
            self.assertIn(expected, page)
            self.assertIn("re-test with libjack0", page)
            self.assertIn("says little", "\n".join(CHECKS[name].render(empty, md, {**record, "checks": {}})))

    def test_the_schema_copies_are_in_step(self):
        def load(n):
            with open(os.path.join(REPO, "schema", "checks", f"{n}.schema.json"), encoding="utf-8") as f:
                return json.load(f)
        for name in ("network", "leftovers"):
            for key, value in load("remedy")["$defs"][name].items():
                self.assertEqual(value, load(name)[key])


class Launches(Base):
    def launch(self, name, window="1\tMy | App\tWIDTH=600 HEIGHT=400\n", **run):
        self.run_json(name, "run.json", **run)
        self.write(f"{name}/windows.tsv", window)
        self.write(f"{name}/trace/stderr", "no network\n")

    def test_startup(self):
        self.launch("startup")
        windows = [{"ms": 800, "title": "Splash", "width": 300, "height": 200},
                   {"ms": 2100, "title": "Main", "width": 600, "height": 400},
                   {"ms": 99999999, "title": "?", "width": 300, "height": 200}]
        self.write("startup/startup.json", json.dumps({
            "started": True, "windows": windows, "peak_rss_bytes": 250_000_000, "peak_pss_bytes": 120_000_000,
            "peak_processes": 5, "cpu_seconds": 3.5, "cpus": 4, "samples": 9}))
        data, page = self.check("startup", apt="libjack0")
        self.assertEqual((data["first_window_ms"], len(data["windows"]), data["packages"]), (800, 2, ["libjack0"]))
        self.assertIn("**0.8 s** (Splash, the first of 2)", page)
        self.assertIn("**250 MB**", page)

    def test_offline(self):
        self.launch("offline", interfaces="lo")
        self.assertIn("✅ Starts offline", self.check("offline")[1])
        self.launch("offline", window="", exit_code=1, interfaces="lo")
        data, page = self.check("offline")
        self.assertEqual((data["verdict"], data["stderr_tail"]), ("crashed", "no network\n"))
        self.assertIn("❌", page)
        self.launch("offline", interfaces="lo eth0")
        with self.assertRaises(RuntimeError):
            self.check("offline")

    def test_accessibility(self):
        self.launch("accessibility")
        tree = {"applications": [{"name": "app", "toolkit": "gtk"}], "nodes": 50, "unreadable": 0, "truncated": False,
                "roles": {"push button": {"total": 3, "named": 2}, "menu": {"total": 5, "named": 5}}}
        self.write("accessibility/tree.json", json.dumps(tree))
        data, page = self.check("accessibility")
        self.assertEqual((data["interactive"], data["named_percent"]), (8, 87.5))
        self.assertIn("(7 of 8)", page)
        self.write("accessibility/tree.json", json.dumps({**tree, "applications": [], "nodes": 0, "roles": {}}))
        self.assertIn("Invisible to screen readers", self.check("accessibility")[1])

    def test_screenshot(self):
        self.launch("hidpi")
        self.assertIn("No screenshot", self.check("screenshot")[1])
        self.write("hidpi/2x.png", "x")
        self.assertIn("(screenshot-2x.png)", self.check("screenshot")[1])

    def test_skipped_when_it_did_not_run(self):
        for name in ("startup", "offline", "accessibility", "screenshot"):
            with self.assertRaises(Skip):
                self.check(name)


if __name__ == "__main__":
    unittest.main()
