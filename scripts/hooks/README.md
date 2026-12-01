# Sandbox hooks

`scripts/kick.sh` runs every executable file in

- `pre-run.d/` just before the app starts, and
- `post-run.d/` just after it has been stopped,

as the runner user (never as the app's user). Environment: `EVIDENCE` (the evidence
directory, bundled afterwards), `APP`, `ROOT` (extracted squashfs), `DISPLAY=:99`,
`SANDBOX_USER`, and in post-run `APPPID`. Use them to capture new raw evidence, for
example a background sampler started in pre-run that writes `$EVIDENCE/samples.tsv` and
is stopped in post-run. Then read that file from an `evidence` check. Hooks run in the job
that executes the untrusted app, so they get no token and no secrets either.
