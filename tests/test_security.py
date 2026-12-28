"""Unit tests for the security checks."""
import base64
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "scripts"))

import publish  # noqa: E402
from checks import _electron  # noqa: E402
from tyrekick import md  # noqa: E402
from tyrekick.context import Context  # noqa: E402
from tyrekick.jsonschema import validate as schema_validate  # noqa: E402
from tyrekick.record import load_schema  # noqa: E402
from tyrekick.registry import Skip, discover, envelope  # noqa: E402

CHECKS = discover()
SECURITY = [n for n, m in CHECKS.items() if getattr(m, "SECTION", None) == "Security"]
HOME = "/home/kicker"


def evidence(d, trace, before="", after="", canaries=""):
    os.makedirs(os.path.join(d, "trace"), exist_ok=True)
    for name, text in (("run.json", json.dumps({"home": HOME, "appdir": "/tmp/x"})), ("trace/strace", trace),
                       ("persistence-before.txt", before), ("persistence-after.txt", after), ("canaries.txt", canaries)):
        with open(os.path.join(d, name), "w") as f:
            f.write(text)
    return Context(evidence=d)


class Behaviour(unittest.TestCase):
    def go(self, trace, **kw):
        with tempfile.TemporaryDirectory() as d:
            data = CHECKS["behaviour"].run(evidence(d, trace, **kw))
        self.assertEqual(schema_validate(data, load_schema("checks/behaviour")), [])
        return data

    def test_flags(self):
        data = self.go(
            f'7 10:00:00.1 openat(AT_FDCWD, "{HOME}/.ssh/id_ed25519", O_RDONLY) = 3\n'
            f'7 10:00:00.1 openat(AT_FDCWD, "{HOME}/.config/autostart/x.desktop", O_WRONLY|O_CREAT, 0644 <unfinished ...>\n'
            f'8 10:00:00.1 openat(AT_FDCWD, "{HOME}/.mozilla/firefox/p/cookies.sqlite", O_RDONLY) = -1 ENOENT (No such file or directory)\n'
            '7 10:00:00.2 <... openat resumed>) = 4\n'
            f'7 10:00:00.3 rename("{HOME}/tmp1", "{HOME}/.bashrc") = 0\n'
            '7 10:00:00.3 execve("/usr/bin/pkexec", ["pkexec"], 0x1 /* 9 vars */) = -1 ENOENT (No such file or directory)\n'
            '7 10:00:00.4 bind(5, {sa_family=AF_INET, sin_port=htons(8080), sin_addr=inet_addr("0.0.0.0")}, 16) = 0\n'
            '7 10:00:00.5 listen(5, 128) = 0\n'
            '7 10:00:00.6 bind(6, {sa_family=AF_UNIX, sun_path="/tmp/s"}, 110) = 0\n7 10:00:00.7 listen(6, 1) = 0\n',
            canaries=f"{'a' * 64}  {HOME}/.ssh/id_ed25519\n")
        self.assertEqual(data["flagged"], ["autostart_write", "browser_read", "listening", "privilege_exec",
                                           "shell_startup_write", "ssh_read"])
        self.assertEqual(data["canaries_opened"], ["~/.ssh/id_ed25519"])
        self.assertEqual(data["categories"]["browser_read"]["items"], ["~/.mozilla/firefox/p/cookies.sqlite (tried, failed)"])
        self.assertEqual(data["listening"], [{"address": "0.0.0.0", "port": 8080, "scope": "the network"}])

    def test_ordinary_app_is_not_flagged(self):
        data = self.go(
            f'7 10:00:00.1 openat(AT_FDCWD, "{HOME}/.bashrc", O_RDONLY) = 3\n'
            f'7 10:00:00.1 openat(AT_FDCWD, "{HOME}/.config/app/a", O_RDWR|O_CREAT, 0600) = 3\n'
            f'7 10:00:00.1 openat(AT_FDCWD, "{HOME}/.config/autostart/x.desktop", O_WRONLY) = -1 ENOENT (No such file)\n'
            f'7 10:00:00.1 openat(AT_FDCWD, "{HOME}/.local/share/applications/a.desktop", O_WRONLY|O_CREAT, 0600) = 3\n'
            '7 10:00:00.4 bind(5, {sa_family=AF_INET, sin_port=htons(0), sin_addr=inet_addr("127.0.0.1")}, 16) = 0\n'
            '7 10:00:00.5 listen(5, 128) = 0\n')
        self.assertEqual(data["flagged"], [])
        self.assertTrue(data["categories"]["applications_write"]["seen"])
        self.assertTrue(data["categories"]["listening"]["seen"])

    def test_change_on_disk_is_seen_without_a_trace(self):
        rc = f"{HOME}/.profile\n"
        data = self.go('7 10:00:00.1 execve("/tmp/x/AppRun", ["x"], 0x1) = 0\n', before="a" * 64 + "  " + rc,
                       after="b" * 64 + "  " + rc + "c" * 64 + f"  {HOME}/.config/systemd/user/a.service\n")
        self.assertEqual(data["flagged"], ["shell_startup_write", "systemd_user_write"])
        self.assertEqual(data["categories"]["shell_startup_write"]["items"], ["~/.profile (changed on disk)"])


@unittest.skipUnless(shutil.which("gpg") and shutil.which("objcopy"), "needs gpg and binutils")
class Signature(unittest.TestCase):
    """Signs the way appimagetool does: a detached signature over the hex sha256 of the file
    with empty signature sections."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tk.")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.app = os.path.join(self.tmp, "app")
        args = []
        for name, size in ((".digest_md5", 16), (".sha256_sig", 1024), (".sig_key", 8192)):
            blank = os.path.join(self.tmp, "blank" + name)
            with open(blank, "wb") as f:
                f.write(bytes(size))
            args += ["--add-section", f"{name}={blank}"]
        subprocess.run(["objcopy", *args, "/bin/true", self.app], check=True)
        with open(self.app, "ab") as f:
            f.write(b"hsqs" + b"payload" * 1000)

    def sign(self):
        home = os.path.join(self.tmp, "g")
        os.mkdir(home, 0o700)
        gpg = ["gpg", "--homedir", home, "--batch", "--passphrase", "", "--armor"]
        subprocess.run([*gpg, "--quick-gen-key", "test", "ed25519", "sign", "never"], check=True, capture_output=True)
        with open(self.app, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest().encode()
        sig = subprocess.run([*gpg, "--detach-sign"], input=digest, check=True, capture_output=True).stdout
        key = subprocess.run([*gpg, "--export"], check=True, capture_output=True).stdout
        found = CHECKS["signature"].sections(self.app, (".sha256_sig", ".sig_key"))
        with open(self.app, "r+b") as f:
            for name, blob in ((".sha256_sig", sig), (".sig_key", key)):
                f.seek(found[name][0])
                f.write(blob)
        subprocess.run(["gpgconf", "--homedir", home, "--kill", "all"], capture_output=True)

    def test_unsigned(self):
        self.assertEqual(CHECKS["signature"].embedded(self.app)["signed"], False)

    def test_signed_then_changed(self):
        self.sign()
        got = CHECKS["signature"].embedded(self.app)
        self.assertEqual((got["signed"], got["valid"], got["note"]), (True, True, None))
        self.assertRegex(got["fingerprint"], r"^[0-9A-F]{40}$")
        with open(self.app, "ab") as f:
            f.write(b"!")
        got = CHECKS["signature"].embedded(self.app)
        self.assertEqual((got["signed"], got["valid"], got["fingerprint"]), (True, False, None))


class KeyHistoryAndChecksums(unittest.TestCase):
    def test_key_history(self):
        def rec(version, day, fingerprint):
            return {"app_version": version, "sha256": version, "release_published_at": day, "checks": {"signature": {
                "status": "ok", "data": {"embedded": {"signed": bool(fingerprint), "fingerprint": fingerprint}}}}}
        f = CHECKS["signature"].key_history
        # tested out of order (backfill): the newest *earlier release* counts
        hist = [rec("3", "2026-03-01T00:00:00Z", "C"), rec("1", "2026-01-01T00:00:00Z", "A")]
        now = {"signed": True, "fingerprint": "B"}
        self.assertEqual(f(now, hist, "2", "2026-02-01T00:00:00Z"),
                         {"status": "key-changed", "previous_version": "1", "previous_fingerprint": "A"})
        self.assertEqual(f(now, hist, "4", "2026-04-01T00:00:00Z")["previous_version"], "3")
        unsigned = {"signed": False, "fingerprint": None}
        self.assertEqual(f(unsigned, hist, "2", "2026-02-01T00:00:00Z")["status"], "signature-dropped")
        self.assertEqual(f(unsigned, [], "2", None)["status"], "no-earlier-version")

    def test_checksum_formats(self):
        f, h, name = CHECKS["signature"].claims, "a" * 64, "App-1.AppImage"
        self.assertEqual(f(f"{h}  {name}\n{'b' * 64}  {name}.zsync\n", name), [("sha256", h)])
        self.assertEqual(f(f"SHA256 ({name}) = {h.upper()}\n", name), [("sha256", h)])
        self.assertEqual(f(h + "\n", name, dedicated=True), [("sha256", h)])
        self.assertEqual(f(h + "\n", name), [])
        self.assertEqual(f(f"{h}  Other.dmg\n", name), [])
        b64 = base64.b64encode(b"\x01" * 64).decode()
        self.assertEqual(f(f"files:\n  - url: {name}\n    sha512: {b64}\n    size: 5\n", name), [("sha512", "01" * 64)])

    def test_published(self):
        url, h = "https://github.com/o/r/releases/download/v1/App-1.AppImage", "a" * 64
        rel = {"body": "", "assets": [{"name": "SHA256SUMS", "size": 99, "browser_download_url": "https://x/s"},
                                      {"name": "App-1.AppImage.asc", "size": 9, "browser_download_url": "https://x/a"}]}

        def get(u, limit=0):
            return json.dumps(rel).encode() if "api.github.com" in u else f"{h}  App-1.AppImage\n".encode()
        got, detached = CHECKS["signature"].published(url, {"sha256": h, "sha512": ""}, get)
        self.assertEqual((got["published"], got["matches"], detached), (True, True, ["App-1.AppImage.asc"]))
        got, _ = CHECKS["signature"].published(url, {"sha256": "b" * 64, "sha512": ""}, get)
        self.assertEqual((got["published"], got["matches"]), (True, False))
        self.assertIsNone(CHECKS["signature"].published("https://example.org/a.AppImage", {}, get)[0]["published"])


class Electron(unittest.TestCase):
    def test_fuses(self):
        version, fuses = _electron.fuse_wire(b"xx" + _electron.SENTINEL + b"\x01\x0301r" + b"zz")
        self.assertEqual((version, fuses), (1, {"RunAsNode": "off", "EnableCookieEncryption": "on",
                                                "EnableNodeOptionsEnvironmentVariable": "removed"}))
        self.assertIsNone(_electron.fuse_wire(b"nothing"))

    def test_window_options_from_asar(self):
        js = b"new BrowserWindow({webPreferences:{nodeIntegration:!0,contextIsolation: false, sandbox : true}})"
        index = json.dumps({"files": {"main.js": {"size": len(js), "offset": "0"}, "node_modules": {"files": {
            "x.js": {"size": len(js), "offset": "0"}}}, "bad.js": {"size": 10 ** 9, "offset": "0"}}}).encode()
        padded = index + bytes(-len(index) % 4)
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "app.asar"), "wb") as f:
                f.write(struct.pack("<4I", 4, len(padded) + 8, len(padded) + 4, len(index)) + padded + js)
            with open(os.path.join(d, "broken.asar"), "wb") as f:
                f.write(b"\xff" * 64)
            options, scripts, bad = CHECKS["electron"].window_options(d)
        self.assertEqual(scripts, 1)                         # not node_modules, not the lying size
        self.assertEqual({k: (v["true"], v["false"]) for k, v in options.items()},
                         {"nodeIntegration": (1, 0), "contextIsolation": (0, 1), "sandbox": (1, 0)})
        self.assertEqual(bad, ["broken.asar: ValueError"])


class Parsers(unittest.TestCase):
    def test_grype(self):
        def match(ident, severity, risk, fix, package="p"):
            return {"vulnerability": {"id": ident, "severity": severity, "risk": risk, "fix": {"versions": fix}},
                    "relatedVulnerabilities": [{"id": "CVE-2026-1"}], "artifact": {"name": package, "version": "1"}}
        got = CHECKS["vulnerabilities"].summarise({"matches": [match("GHSA-a", "Low", 9, []), match("GHSA-b", "High", 1, ["2"]),
                                                               match("GHSA-c", "High", 5, ["3"]), match("GHSA-c", "High", 5, ["3"])]})
        self.assertEqual([r["id"] for r in got["top"]], ["GHSA-c", "GHSA-b", "GHSA-a"])
        self.assertEqual((got["total"], got["with_fix"], got["severities"]["high"], got["top"][0]["cve"]), (3, 2, 2, "CVE-2026-1"))

    def test_clamscan(self):
        log = ("/tmp/security/squashfs-root/usr/a b: Eicar-Test-Signature FOUND\n\n----------- SCAN SUMMARY -----------\n"
               "Known viruses: 8700000\nScanned directories: 3\nScanned files: 12\nInfected files: 1\n")
        got = CHECKS["malware"].parse(log, "ClamAV 1.4.3/27860/Mon Dec 28 08:00:00 2026\n")
        self.assertEqual((got["engine"], got["database"], got["files_scanned"]), ("ClamAV 1.4.3", "27860", 12))
        self.assertEqual(got["matches"], [{"file": "usr/a b", "signature": "Eicar-Test-Signature"}])

    def test_setuid_listing(self):
        got = CHECKS["privileges"].parse_listing(
            "drwxrwsr-x 0/0   33 2026-12-28 14:12 squashfs-root/dir\n-rwsr-xr-x 0/0  26936 2026-12-28 14:12 squashfs-root/a b\n"
            "-rwxr-xr-x 0/0  26936 2026-12-28 14:12 squashfs-root/c\n")
        self.assertEqual([(x["path"], x["kind"]) for x in got], [("a b", "setuid")])

    def test_virustotal(self):
        mod = CHECKS["virustotal"]
        old = os.environ.pop("VT_API_KEY", None)
        try:
            with self.assertRaises(Skip):
                mod.run(Context(meta={"sha256": "a" * 64}))
        finally:
            if old is not None:
                os.environ["VT_API_KEY"] = old
        got = mod.summarise({"data": {"attributes": {"last_analysis_stats": {"malicious": 1, "undetected": 60}, "first_submission_date": 0,
                                                     "last_analysis_results": {"E": {"category": "malicious", "result": "X"}, "F": {"category": "undetected"}}}}})
        self.assertEqual((got["detections"], got["first_submitted"]), ([{"engine": "E", "result": "X"}], "1970-01-01"))

    @unittest.skipUnless(shutil.which("readelf"), "needs readelf")
    def test_hardening_of_a_system_binary(self):
        text = subprocess.run(["readelf", "-hldW", "--dyn-syms", "/bin/true"], capture_output=True, text=True).stdout
        got = CHECKS["hardening"].inspect(text, "/bin/true")
        self.assertEqual((got["pie"], got["nx"]), (True, True))
        self.assertIn(got["relro"], ("full", "partial"))


SAMPLES = {
    "signature": {"embedded": {"signed": True, "valid": True, "fingerprint": "A" * 40, "note": None},
                  "key_history": {"status": "key-changed", "previous_version": "1", "previous_fingerprint": "B" * 40},
                  "checksum": {"published": True, "matches": False, "sources": [{"source": "S", "algorithm": "sha256"}]},
                  "detached_signature_files": ["x.asc"]},
    "sbom": {"tool": "syft 1", "package_count": 1, "kinds": {"npm": 1}, "packages": [{"name": "a|b`<i>", "version": "1", "kind": "npm"}]},
    "vulnerabilities": {"tool": "grype 1", "database_built": "2026-12-28T00:00:00Z", "packages_checked": 1, "total": 1, "with_fix": 0,
                        "severities": {"high": 1}, "top": [{"rank": 1, "id": "GHSA-aaaa-bbbb-cccc", "cve": None, "severity": "high",
                                                            "package": "p", "version": "1", "fixed_in": None}]},
    "malware": {"engine": "ClamAV 1", "database": "1", "database_date": "d", "files_scanned": 3, "match_count": 0, "matches": []},
    "virustotal": {"known": True, "stats": {"malicious": 0, "undetected": 60}, "detections": [], "last_analysed": "2026-12-28"},
    "electron": {"electron": "45.0.0", "chromium": "156.0.0.0", "chromium_stable": {"version": "159.0.0.0", "major": 159},
                 "chromium_majors_behind": 3, "fuses": {"RunAsNode": "on"}, "window_options": {"sandbox": {"true": 0, "false": 1}}, "scripts_read": 1},
    "privileges": {"setuid_setgid": [{"path": "a", "mode": "-rwsr-xr-x", "uid": 0, "kind": "setuid"}], "setuid_setgid_count": 1, "capabilities": []},
    "hardening": {"elf_files": 1, **{k: {"yes": 0, "of": 1} for k in ("pie", "nx", "canary", "fortify")},
                  "relro": {"full": 0, "partial": 0, "none": 1}, "worst": [{"rank": 1, "file": "a", "missing": ["PIE"]}]},
}


class Page(unittest.TestCase):
    RECORD = {"app": "demo", "app_version": "1", "tested_at": "t", "run_url": "https://x", "analyser_version": "0" * 40, "analyser_major": 1,
              "environment": "e", "sha256": "a" * 64, "verdict": "launched"}

    def page(self, checks):
        return publish.render_page({**self.RECORD, "checks": checks}, CHECKS, False, 1)

    def test_every_item_is_shown_and_nothing_is_called_safe(self):
        with tempfile.TemporaryDirectory() as d:
            behaviour = CHECKS["behaviour"].run(evidence(d, '7 10:00:00.1 execve("/a", ["a"], 0x1) = 0\n'))
        good = {n: {"schema": 1, "status": "ok", "data": d} for n, d in {**SAMPLES, "behaviour": behaviour}.items()}
        self.assertEqual(set(good), set(SECURITY))
        empty = envelope(CHECKS["behaviour"], Context())
        self.assertEqual(empty["status"], "skipped")
        pages = [self.page(good), self.page({n: {"schema": 1, "status": s, "data": {"reason": "why"}} for n in SECURITY
                                             for s in ["skipped"]})]
        for text in pages:
            self.assertEqual(text.count("## Security\n"), 1)
            for n in SECURITY:
                self.assertIn(f"### {CHECKS[n].TITLE}\n", text)
            self.assertIsNone(re.search(r"(?i)\b(safe|clean|secure|harmless app|trusted)\b", text), text)
        self.assertEqual(pages[1].count("_Skipped: why_"), len(SECURITY))
        self.assertNotIn("<i>", pages[0])


@unittest.skipUnless(shutil.which("yq"), "yq not installed")
class Secrets(unittest.TestCase):
    def test_only_the_hash_lookup_job_reads_the_secret(self):
        wf_dir, readers = os.path.join(REPO, ".github", "workflows"), []
        for fn in sorted(os.listdir(wf_dir)):
            wf = json.loads(subprocess.run(["yq", "-o=json", ".", os.path.join(wf_dir, fn)], capture_output=True, text=True, check=True).stdout)
            for name, job in (wf.get("jobs") or {}).items():
                if "secrets." in json.dumps(job.get("steps") or []) + json.dumps(job.get("env") or {}):
                    readers.append((fn, name))
                    self.assertEqual(job["permissions"], {"contents": "read"})
                    text = json.dumps(job)
                    for word in ("kick.sh", "unpack.sh", "download-artifact", "curl"):
                        self.assertNotIn(word, text)
        self.assertEqual(readers, [("check-virustotal.yml", "virustotal")])


if __name__ == "__main__":
    unittest.main()
