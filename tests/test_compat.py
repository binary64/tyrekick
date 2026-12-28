"""Compatibility checks: python3 -m unittest discover -s tests -v"""
import json
import os
import re
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [REPO, os.path.join(REPO, "scripts"), os.path.join(REPO, "scripts", "compat")]

import baseline  # noqa: E402
import resolve  # noqa: E402
from checks import _strace  # noqa: E402
from tyrekick import md  # noqa: E402
from tyrekick.context import Context  # noqa: E402
from tyrekick.jsonschema import validate as schema_validate  # noqa: E402
from tyrekick.registry import discover, envelope  # noqa: E402

CHECKS = discover()
LOADER = ('200 06:00:01.0 writev(2, [{iov_base="/x/xournalpp", iov_len=12}, {iov_base=": ", iov_len=2}, '
          '{iov_base="error while loading shared libraries", iov_len=36}, {iov_base=": ", iov_len=2}, '
          '{iov_base="libjack.so.0", iov_len=12}, {iov_base=": ", iov_len=2}, '
          '{iov_base="cannot open shared object file", iov_len=30}], 10) = 120\n')


def write(root, files):
    for name, text in files.items():
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text if isinstance(text, str) else json.dumps(text))


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def check(self, name, **ctx):
        """Run a check for real, validate its data against its schema, and render it."""
        env = envelope(CHECKS[name], Context(evidence=self.dir, **ctx))
        self.assertEqual(env["status"], "ok", env["data"])
        with open(os.path.join(REPO, "schema", "checks", f"{name}.schema.json"), encoding="utf-8") as f:
            self.assertEqual(list(schema_validate(env["data"], json.load(f))), [])
        return env["data"], "\n".join(CHECKS[name].render(env["data"], md, {}))


class Strace(Base):
    def test_only_searches_that_finally_failed(self):
        miss = '-1 ENOENT (No such file or directory)'
        write(self.dir, {"trace/strace": "".join(f"{pid} 06:00:01.0 {call}\n" for pid, call in [
            (1, f'openat(AT_FDCWD, "/app/lib/libgone.so.1", O_RDONLY|O_CLOEXEC) = {miss}'),
            (1, f'openat(AT_FDCWD, "/usr/lib/libgone.so.1", O_RDONLY|O_CLOEXEC) = {miss}'),
            (1, f'openat(AT_FDCWD, "/usr/lib/liblater.so.2", O_RDONLY|O_CLOEXEC) = {miss}'),
            (2, 'openat(AT_FDCWD, "/opt/liblater.so.2", O_RDONLY|O_CLOEXEC) = 3'),
            (1, f'openat(AT_FDCWD, "/app/plugins/libprobe.so", O_RDONLY) = {miss}'),
            (3, 'openat(AT_FDCWD, "/lib/x86_64-linux-gnu/libsplit.so.4", O_RDONLY|O_CLOEXEC <unfinished ...>'),
            (4, 'openat(AT_FDCWD, "/etc/passwd", O_RDONLY) = 5'),
            (3, f'<... openat resumed>) = {miss}')])})
        data, _ = self.check("runtime_libs", results={
            "static": {"status": "ok", "data": {"needed_unbundled": {"libgone.so.1": ["x"]}}}})
        self.assertEqual(data["not_found"], [{"soname": "libgone.so.1", "how": "linked"},
                                             {"soname": "libsplit.so.4", "how": "dlopen"}])

    def test_loader_errors(self):
        write(self.dir, {"trace/strace": LOADER})
        text = "x: /lib/libc.so.6: version `GLIBC_2.38' not found (required by /x/app)"
        self.assertEqual(_strace.loader_errors([os.path.join(self.dir, "trace/strace")], text),
                         ({"libjack.so.0"}, {"GLIBC_2.38"}))


class Distros(Base):
    def test_verdicts(self):
        run = {"exit_code": None, "elapsed": 40, "os": "Some Linux", "glibc": "2.36", "image": "x@sha256:1"}
        window = "1\t{}\tWIDTH=800 HEIGHT=600 \n"
        write(self.dir, {
            "debian-12/run.json": run, "debian-12/windows.tsv": window.format("Untitled - Xournal++"),
            "ubuntu-24.04/run.json": run, "ubuntu-24.04/windows.tsv": window.format("Error"),
            "ubuntu-24.04/trace/strace": LOADER,
            "ubuntu-22.04/run.json": {**run, "exit_code": 1},
            "ubuntu-22.04/trace/stderr": "a: libc.so.6: version `GLIBC_2.38' not found (required by a)\n",
            "fedora/run.json": {**run, "exit_code": 139},
            "arch/run.json": {"not_tested": "the container could not be built"}})
        data, page = self.check("distros")
        self.assertEqual({d: r["verdict"] for d, r in data["distros"].items()},
                         {"debian-12": "launched", "ubuntu-24.04": "missing-libs", "ubuntu-22.04": "system-too-old",
                          "fedora": "crashed", "arch": "not-tested", "opensuse-tumbleweed": "not-tested"})
        self.assertEqual(data["distros"]["ubuntu-24.04"]["missing_libs"], ["libjack.so.0"])
        self.assertIn("| ✅ | ❌ | ❌ | ❌ | ➖ | ➖ |", page)

    def test_baseline_is_complete_and_matches_the_workflow(self):
        data = baseline.load()
        with open(os.path.join(REPO, ".github", "workflows", "check-distros.yml"), encoding="utf-8") as f:
            matrix = re.search(r"distro: \[(.+)\]", f.read()).group(1).split(", ")
        self.assertEqual(matrix, list(data["distros"]))
        for component in data["components"]:
            self.assertEqual(set(component["packages"]), set(matrix), component["id"])
        self.assertNotIn("libjack", baseline.dockerfile(data, "ubuntu-24.04"))
        for distro in ("ubuntu-22.04", "ubuntu-24.04"):
            # Ubuntu's GTK defaults to the Yaru icons and aborts some apps when they are absent
            self.assertIn("yaru-theme-icon", baseline.packages(data, distro))


class Oldest(unittest.TestCase):
    mod = CHECKS["oldest"]

    def test_only_the_needs_section_counts(self):
        out = ("Version definition section '.gnu.version_d' contains 2 entries:\n  Name: GLIBC_2.99  Flags: none\n"
               "Version needs section '.gnu.version_r' contains 1 entry:\n"
               "  0x0010:   Name: GLIBC_2.34  Flags: none  Version: 2\n  0x0020:   Name: GLIBC_ABI_DT_RELR  Flags: none\n")
        self.assertEqual(self.mod.needs(out), [("GLIBC", "2.34"), ("GLIBC", "2.36")])

    def test_mapping(self):
        with open(self.mod.TABLE, encoding="utf-8") as f:
            rel = json.load(f)["releases"]
        self.assertEqual(self.mod.oldest(rel, {"GLIBC": "2.35", "GLIBCXX": "3.4.30"}, []),
                         {"debian": "12", "ubuntu": "22.04", "fedora": "36", "rhel": "10"})
        self.assertEqual(self.mod.oldest(rel, {"GLIBC": "2.4"}, [("qt", 6)])["rhel"], "10")
        self.assertIsNone(self.mod.oldest(rel, {"GLIBC": "2.99"}, [])["fedora"])

    def test_table_is_ordered(self):
        with open(self.mod.TABLE, encoding="utf-8") as f:
            rel = json.load(f)["releases"]
        for family in self.mod.FAMILIES:
            rows = [self.mod.key(r["version"]) for r in rel if r["family"] == family]
            self.assertTrue(rows and rows == sorted(rows), family)


class Wayland(Base):
    LOG = ("[1.0]  -> xdg_wm_base#12.get_xdg_surface(new id xdg_surface#20, wl_surface#18)\n"
           "[1.1]  -> xdg_surface#20.get_toplevel(new id xdg_toplevel#21)\n"
           '[1.2]  -> xdg_toplevel#21.set_title("Obsidian")\n')

    def test_a_window_needs_a_picture(self):
        attach = "[1.3]  -> wl_surface#18.attach(wl_buffer#30, 0, 0)\n"
        native = CHECKS["wayland"].native_windows
        self.assertEqual(native(self.LOG.splitlines()), [])
        self.assertEqual(native((self.LOG + attach).splitlines()), [{"title": "Obsidian", "app_id": None}])
        self.assertEqual(native((self.LOG + attach).replace("#", "@").splitlines())[0]["title"], "Obsidian")

    def test_falls_back_to_xwayland(self):
        write(self.dir, {"native/run.json": {"exit_code": 1}, "native/protocol": "", "compositor": "weston 13.0.0\n",
                         "xwayland/run.json": {"exit_code": None},
                         "xwayland/windows.tsv": "1\tApp\tWIDTH=800 HEIGHT=600 \n"})
        data, page = self.check("wayland", params={"apt": "libjack0"})
        self.assertEqual((data["result"], data["packages"]), ("needs-xwayland", ["libjack0"]))
        self.assertIn("Needs XWayland", page)


class Arm(Base):
    def test_skipped_without_an_asset(self):
        env = envelope(CHECKS["arm"], Context(evidence=self.dir, params={"sha256": "", "why": "no asset"}))
        self.assertEqual((env["status"], env["data"]["reason"]), ("skipped", "no asset"))

    def test_result(self):
        write(self.dir, {"run.json": {"exit_code": None}, "windows.tsv": "1\tApp\tWIDTH=800 HEIGHT=600 \n"})
        data, _ = self.check("arm", params={"sha256": "a" * 64, "url": "https://x/y.AppImage", "runner_image": "arm"})
        self.assertEqual(data["verdict"], "launched")


class Resolve(Base):
    def test_runtime_misses_reads_untrusted_names(self):
        write(self.dir, {"runtime_libs.json": {"data": {"not_found": [
            {"soname": "libva.so.2"}, {"soname": "x; rm -rf /"}, {"soname": "libjack.so.0"}, "junk"]}}})
        self.assertEqual(resolve.runtime_misses(os.path.join(self.dir, "static.json"), {"libjack.so.0": []}), ["libva.so.2"])

    def test_libraries_nobody_ships_are_listed_once(self):
        lib = {"soname": "libodd.so.1", "providers": {"arch": [], "fedora": []}}
        remedies = [{"id": "arch", "label": "Arch", "command": None, "notes": ["no arch package ships libodd.so.1"]}]
        render = CHECKS["deps"].render_optional
        self.assertNotIn("Arch", "\n".join(render({"libraries": [lib], "remedies": remedies}, md)))
        both = [lib, {"soname": "libva.so.2", "providers": {"arch": ["libva"]}}]
        remedies[0]["command"] = "sudo pacman -S --needed libva"
        page = "\n".join(render({"libraries": both, "remedies": remedies}, md))
        self.assertEqual((page.count("libodd.so.1"), page.count("pacman")), (2, 1))


if __name__ == "__main__":
    unittest.main()
