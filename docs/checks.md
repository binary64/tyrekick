# Writing a check

A check is a plug-in that turns evidence into one entry of `record["checks"]`. Pick the
phase by what it needs:

| Phase | Reads | Runs in | Add it by |
| --- | --- | --- | --- |
| `static` | the AppImage file (`ctx.app`) and its extracted squashfs (`ctx.root`). Never executes anything from them. | the sandbox job, after the run; also `scripts/reanalyse.py` | one new file `checks/<name>.py` |
| `evidence` | raw sandbox evidence (`ctx.path("trace", "strace")`, `ctx.run_info`, …) | the sandbox job, after the run; also `scripts/reanalyse.py` | one new file `checks/<name>.py` (plus a hook in `scripts/hooks/` if it needs new raw evidence) |
| `job` | whatever its own runner does (another distro, ARM, a network lookup) | its own reusable workflow | `checks/<name>.py` + `.github/workflows/check-<name>.yml` + one line in `job-checks.yml` |

Nothing else changes: `scripts/run_checks.py` discovers checks by listing `checks/*.py`,
publish accepts and records every registered check, the page renders it (with its
`render()` or as collapsed JSON), and the schema accepts any check name.

## The file

```python
"""One paragraph: what it measures and from what."""
NAME = "example"            # == file name; the key in record["checks"]
SCHEMA = 1                  # version of `data`; bump on any shape change
PHASE = "static"            # "static" | "evidence" | "job"
REQUIRES = ["static"]       # optional: other checks this reads via ctx.result(name)
ORDER = 50                  # optional: position on the page (static 10, dynamic 20, deps 30)
WORKFLOW = "check-x.yml"    # job checks only (several checks may share a workflow)
SECTION = "Security"        # optional: group neighbours (by ORDER) under one "##" heading;
TITLE = "ClamAV scan"       # render() then writes only what goes below this "###" heading

from tyrekick.registry import Skip


def run(ctx):
    if ctx.root is None:
        raise Skip("the squashfs could not be unpacked")      # -> status "skipped"
    return {"files": 123}                                      # -> status "ok", data
    # any exception -> status "error" with the message; other checks still run


def render(data, md, record):                                 # optional
    return ["## Example", "", f"- files: {md.e(data['files'])}", ""]
```

Rules:

- `data` must be JSON. Lists are stored as sorted sets (see
  [record-schema.md](record-schema.md#canonical-form)).
- Results must be deterministic for the same input, so re-tests diff cleanly and
  reanalysis matches. Keep timestamps and durations in clearly named fields.
- Everything in `data` came from an untrusted app. `render()` must escape every string
  with `md.e()` / `md.html()` / `md.fence()`.
- A check may store raw evidence for later checks: `ctx.add_evidence("sbom.cdx.json")`
  returns a path that ends up in the evidence bundle.
- Optional data schema: `schema/checks/<name>.schema.json`, enforced at publish time.
- To have a field named properly on the history page, add it to `data/history-fields.json`
  ([history.md](history.md#adding-fields-for-a-check)). Without that it is still compared.
- If you change what an existing field *means*, bump `ANALYSER_MAJOR` in
  `tyrekick/__init__.py`.

## Job checks

The workflow receives `ctx` (JSON: `key`, `slug`, `app_version`, `source_url`, `sha256`,
`result_artifact`, `aarch64`) and must upload an artifact `<key>-check-<name>` containing
`<name>.json` made by:

```bash
python3 scripts/run_checks.py --only <name> [--results "$RUNNER_TEMP/result/checks"] \
  [--evidence DIR] [--param key=value] --out check-out
```

The sandbox's artifact (`fromJSON(inputs.ctx).result_artifact`) has `checks/*.json`,
`screenshot.png` and `evidence.tar.zst`. PNG files in the check's artifact are published
as `results/<slug>/<name>-<file>.png`.

If the job **runs the app**: `permissions: contents: read`, `persist-credentials: false`
on every checkout, and no `secrets.` anywhere in the file. `tests/test_core.py` fails the
build otherwise. If it **needs a secret**, it must never run the app or unpack it; pass that
one secret by name on its line in `job-checks.yml` (see `virustotal`). `tests/test_security.py`
fails if any other job reads a secret.

## Trying it locally

```bash
python3 scripts/run_checks.py --phase static --app X.AppImage --root squashfs-root --evidence ev --out out
python3 scripts/reanalyse.py xournalpp --compare      # all static + evidence checks on stored evidence
python3 -m unittest discover -s tests
```
