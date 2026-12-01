"""What a check gets to look at."""
import json
import os


class Context:
    """Inputs for one check run.

    app       path to the AppImage file (static checks; None if not available)
    root      extracted squashfs-root (None if unpacking failed)
    evidence  directory of raw sandbox evidence (see docs/record-schema.md#evidence-bundle)
    meta      identity of the file under test: slug, app_version, source_url, sha256
    params    free-form string parameters given on the command line (job checks)
    results   envelopes of checks already run, readable via result(name)

    Checks may add raw evidence of their own (e.g. an SBOM) with add_evidence(); in the
    sandbox those files go into the evidence bundle, so later checks can reuse them.
    """

    def __init__(self, app=None, root=None, evidence=None, meta=None, params=None, results=None):
        self.app = app
        self.root = root if root and os.path.isdir(root) else None
        self.evidence = evidence
        self.meta = meta or {}
        self.params = params or {}
        self.results = results if results is not None else {}
        self._run = None

    def path(self, *parts):
        """Path inside the evidence directory (may not exist)."""
        return os.path.join(self.evidence or "", *parts)

    def has(self, *parts):
        return bool(self.evidence) and os.path.exists(self.path(*parts))

    @property
    def run_info(self):
        """evidence/run.json: how the app was run (exit code, seconds, appdir, home...)."""
        if self._run is None:
            self._run = {}
            if self.has("run.json"):
                with open(self.path("run.json"), encoding="utf-8") as f:
                    self._run = json.load(f)
        return self._run

    def result(self, name):
        """data of another check's result, or None if it did not run / was not ok."""
        env = self.results.get(name)
        return env["data"] if env and env.get("status") == "ok" else None

    def add_evidence(self, name):
        """Writable path for a new evidence file, e.g. ctx.add_evidence("sbom.cdx.json")."""
        if not self.evidence:
            raise RuntimeError("no evidence directory")
        p = self.path(name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p
