# Record schema

Every test of an AppImage produces one **record**: an immutable JSON object appended as
one line to `results/<slug>/history.jsonl`. `results/<slug>/report.json` is a pretty copy
of the newest record that drives the app's page and the README table.

A record is identified by (app, app_version, sha256, analyser_version, environment).
Machine-checkable definition: [`schema/record.schema.json`](https://github.com/binary64/tyrekick/blob/main/schema/record.schema.json)
(JSON Schema 2020-12). CI validates every record with `scripts/validate.py` (stdlib) and
cross-checks with the pinned `check-jsonschema`.

## Canonical form

History lines are written by `tyrekick.canonical.line()`:

- object keys sorted, compact separators, UTF-8, one record per line, `\n` terminated
- **every list is sorted and de-duplicated** (lists of objects are ordered by their own
  canonical JSON). Lists are sets. If order matters to a check, encode it in the data
  (`{"rank": 1, ...}`, or a separate `"first"` field).
- append-only: lines are never edited or removed. A wrong record is superseded by a newer
  one (for example a reanalysis), never rewritten.

## Top-level fields

| Field | Type | Meaning |
| --- | --- | --- |
| `record_schema` | int, `1` | Version of this top-level shape. Bumped when a field is added as required, renamed or removed. |
| `app` | string | The slug: `apps/<slug>.yml`, `results/<slug>/`. `^[a-z0-9][a-z0-9-]{0,63}$` |
| `app_version` | string | Version under test: the release tag without a leading `v` (or `tag_regex` group), or `version:` from the yaml for fixed URLs. Characters outside `A-Za-z0-9._+~-` become `_`. |
| `release_tag` | string or null | The GitHub release tag it came from (null for fixed URLs). Optional. |
| `release_published_at` | timestamp or null | When that release was published. Optional. |
| `source_url` | string | The https URL the AppImage was downloaded from. Re-download it and compare `sha256` to get the exact file. |
| `sha256` | hex string | SHA-256 of the AppImage file, computed by the `prepare` job (never by the sandbox). |
| `size_bytes` | int | Size of the AppImage file. |
| `arch` | enum | CPU architecture of the AppImage runtime ELF: `x86_64`, `aarch64`, `i386`, `armhf`, `unknown`. |
| `analyser_version` | 40-hex string | The tyrekick git commit whose checks produced this record (`github.sha` of the run; for a pull request this is the PR's merge commit). |
| `analyser_major` | int | `ANALYSER_MAJOR` from `tyrekick/__init__.py`. Bumped whenever any check's output changes *meaning*. Records with the same major are comparable field by field; the release watcher re-tests a release that has no record for the current major. |
| `analyser_ref` | string | Git ref the analyser ran from, e.g. `refs/heads/main`, `refs/pull/1/merge`. |
| `runner_image` | string | `$ImageOS $ImageVersion` of the sandbox runner, e.g. `ubuntu24 20261122.23.1`; `local` for reanalyses run outside Actions. |
| `environment` | string | Where the app ran: `ubuntu-24.04-xvfb` (the sandbox: Ubuntu 24.04 runner, Xvfb + openbox, unprivileged user, strace + tcpdump), or `reanalysis` (checks re-run on a stored evidence bundle, nothing executed). |
| `tested_at` | `YYYY-MM-DDTHH:MM:SSZ` | When the sandbox started (UTC). For reanalyses: when the reanalysis ran. |
| `run_id` | string | GitHub Actions run id (digits), or `local`. |
| `run_url` | string or null | Link to the run log. |
| `trigger` | enum | Why it ran: `pr` (submission), `dispatch` (manual test), `backfill`, `watch` (new release), `reanalysis`. |
| `evidence` | object or null | `{release, asset}`: the raw evidence bundle, attached to GitHub release `release` (`evidence-<slug>`) as `asset` (`<app_version>-<sha256[:12]>-<analyser_version[:7]>.tar.zst`). Null if no bundle was stored. A reanalysis points at the bundle it was computed from. |
| `reanalysis_of` | object | Only on reanalyses: `{analyser_version, run_id, tested_at}` of the record whose evidence was reused. |
| `checks` | object | `{check_name: envelope}`, one per check in `checks/` (see below). |
| `verdict` | enum | Headline result: `launched`, `error-dialog`, `running-no-window`, `exited-cleanly-no-window`, `crashed`, or `unknown` (no check could decide). Decided by the first check, by `ORDER`, that defines `verdict(data)` and ran ok: currently `dynamic`. |

## Check envelopes

```json
"checks": {
  "static": {"schema": 1, "status": "ok", "data": {...}}
}
```

| Field | Meaning |
| --- | --- |
| `schema` | Version of *this check's* `data` shape (`SCHEMA` in `checks/<name>.py`). Bump it when the check's data changes shape; bump `ANALYSER_MAJOR` too if existing fields change meaning. |
| `status` | `ok`; `skipped` (does not apply, `data.reason` says why); `error` (the check failed or its job produced nothing: `data.error`, maybe `data.traceback`). |
| `data` | The check's own object. Optional per-check schema: `schema/checks/<name>.schema.json`, validated when status is `ok`. |

A record has an envelope for every check registered when it was made. Older records may
lack checks added later: consumers must treat a missing check as "not measured".

### Built-in checks (schema 1)

These carry the fields of the old `report.json` (schema 1) unchanged.

**`static`** (phase `static`, reads the file and the extracted squashfs; never executes):
`size_bytes`, `sha256`, `appimage_type` (1, 2 or null), `unpacked`, `file_count`,
`unpacked_bytes`, `desktop_entry` {Name, Comment, Exec, Categories, Icon}, `appstream`,
`electron`, `apprun` (`ELF binary` / `script` / `symlink -> x`), `min_glibc` (newest
`GLIBC_2.x` symbol version referenced), `has_icon`, `needed_unbundled`
{soname: [up to 5 bundled files that need it]} (DT_NEEDED via readelf, minus what the
AppImage ships).

**`dynamic`** (phase `evidence`, reads the sandbox evidence): `observed_seconds`,
`exit_code` (null = still running when stopped), `extra_args`, `windows`
[{title, width, height}] (≥ 100×100, up to 10), `processes_started`, `dns_lookups`
(the app's own; before analyser major 2 they were runner-wide), `outbound_connections`, `files_written` and
`files_deleted` (grouped by folder, `~` = the sandbox home), `stderr_tail` (last 3 KB).

**`deps`** (phase `job`, `check-deps.yml`, clean VM): `missing` [{soname, needed_by,
appimage_excludelist, providers {ubuntu-24.04, nix, fedora, arch}}], `nix_only_missing`,
`remedies` [{id, label, packages, command, snippet?, snippet_lang?, notes, checked}],
`baseline` (Ubuntu desktop manifest), `method`, `nix_check`. Commands are restricted to a
safe character set by `schema/checks/deps.schema.json`.

Schema 2 adds `optional_at_runtime` {libraries, remedies}: the same lookups for the libraries
`runtime_libs` reports that are not already in `missing`.

**`runtime_libs`** (phase `evidence`): `not_found` [{soname, how}], libraries the loader searched for
all the way to the system directories without any process finding them. `how` is `linked` (an ELF
names it in DT_NEEDED) or `dlopen`.

**`oldest`** (phase `static`): `symbols` {GLIBC, GLIBCXX, CXXABI: {version, bundled, needed_by (max 5),
files}}, `toolkits` [{toolkit, major, bundled}], `oldest` {debian, ubuntu, fedora, rhel: release or
null}, `table` (the date `data/distro-versions.json` was measured). Covers every bundled ELF,
side tools included.

**`distros`** (phase `job`, `check-distros.yml`, one container per distro): `distros` {id: {verdict,
loader_error, missing_libs, libs_not_found, windows, exit_code,
stderr_tail (empty if launched), os, glibc, image}}. `verdict` is one
of the `dynamic` verdicts, or `missing-libs` / `system-too-old` when the loader said so, or
`not-tested` with a `reason`. `image` is the exact container digest.

**`fuse`** (phase `job`, `check-fuse.yml`): `runtime` {type: static | dynamic-libfuse2 | dynamic, needed,
loads_libfuse2, size_bytes, supports_extract_and_run, commit}, and three attempts at starting the file
itself: `without_libfuse2`, `extract_and_run`, `with_libfuse2` (null if the first one mounted).
Each has `mounted`, `started`, `verdict`, `exit_code`, `windows`, `error`.

**`wayland`** (phase `job`, `check-wayland.yml`): `result` native | needs-xwayland | error-dialog |
failed, `windows` [{title, app_id}] seen by the compositor, `xwayland` (the second run, or null),
`exit_code`, `stderr_tail`, `compositor`, `packages` (installed first, from the deps check).

**`arm`** (phase `job`, `check-arm.yml`): the `dynamic` verdict for the aarch64 build, with its own
`source_url` and `sha256`. Skipped unless the app yaml has `asset_aarch64`.

**`remedy`** (phase `job`, `check-remedy.yml`, a second read-only sandbox): `packages`
(the apt packages installed), `verdict`, `windows` (titles), `screenshot` (bool; the
file is `results/<slug>/remedy-screenshot.png`), `tested_at`. Schema 2 adds `network` and `leftovers`:
the data of those checks for this run (null = could not be read). Skipped when the deps check
suggested no apt packages.

### Security checks (schema 1)

**`behaviour`** (phase `evidence`): `categories` {id: {seen, level `flag`/`info`, what, count,
items}} with every category always present (`autostart_write`, `shell_startup_write`,
`systemd_user_write`, `crontab`, `applications_write`, `ssh_read`, `browser_read`,
`privilege_exec`, `listening`), `flagged` (ids seen with level `flag`), `listening`
[{address, port (0 = picked by the system), scope}], `bound_without_listening` (mostly UDP),
`canaries_planted`, `canaries_opened`, `disk_compared`, `syscalls_read`, `not_covered`.

**`signature`** (phase `job`): `embedded` {signed, valid (null = could not be checked),
fingerprint, note}, `key_history` {status, previous_version, previous_fingerprint} where
status is `no-earlier-version`, `same-key`, `still-unsigned`, `newly-signed`,
`signature-dropped`, `key-changed` or `unknown`, `checksum` {published (null = not checked),
matches, sources [{source, algorithm, matches}], note}, `detached_signature_files`.

**`sbom`** (phase `static`): `tool`, `package_count`, `kinds` {npm, deb, ...: count},
`packages` [{name, version, kind}] (up to 300), `file` (in the evidence bundle).

**`vulnerabilities`** (phase `job`): `tool`, `database_built`, `packages_checked`, `total`,
`with_fix`, `severities` {critical, high, medium, low, negligible, unknown}, `top` (25)
[{rank, id, cve, severity, package, version, fixed_in}]. Skipped when no package was recognised.
Results change as the database grows, so compare them together with `database_built`.

**`malware`** (phase `job`): `engine`, `database`, `database_date`, `signatures`,
`files_scanned`, `errors`, `match_count`, `matches` [{file, signature}].

**`virustotal`** (phase `job`): `known`; if known also `stats`, `detections`
[{engine, result}], `first_submitted`, `last_analysed`.

**`electron`** (phase `job`): `binary`, `electron`, `chromium`, `chromium_stable`
{version, major} on the day of the test, `chromium_majors_behind`, `fuse_version`, `fuses`
{name: on, off, removed, inherit}, `window_options` {option: {true, false (how often each is
written in the JavaScript), files}}, `scripts_read`, `archives`, `archives_unreadable`.

**`privileges`** (phase `static`): `setuid_setgid` [{path, mode, uid, gid, kind}],
`setuid_setgid_count`, `capabilities` [{path, capabilities}] (null = present but not readable).

**`hardening`** (phase `static`): `elf_files`; `pie`, `nx`, `canary`, `fortify` as {yes, of}
(`of` counts only files the protection applies to); `relro` {full, partial, none}; `worst`
[{rank, file, missing}].

### Behaviour checks (schema 1)

`startup`, `offline`, `accessibility` and `screenshot` are `job` checks that share one VM
(`check-launches.yml`). Each is a launch of its own with an empty home folder, and has `verdict`
(as in `dynamic`), `window` {title, width, height} (the largest, or null), `exit_code`,
`extra_args` and `packages` (installed first, from the deps check).

**`startup`**: `first_window_ms` (from exec of AppRun to the first visible window of at least 100×100;
null = none), `windows` (10) [{ms, title, width, height}], `peak_rss_bytes` (sum over all processes, counts
shared memory once per process), `peak_pss_bytes` (shared memory counted once, sampled every second),
`peak_processes`, `cpu_seconds` (from the cgroup), `cpus`, `observed_seconds`, `poll_ms`. The numbers
vary between runs.

**`network`** (phase `evidence`): `attribution` `uid` (packets sent by the app's user) or `strace` (older
evidence: the machine's capture matched with the app's connect() calls), `destinations` (100) [{host, address
(only without a host), name_from: `sni` | `http` | `dns` | null, port, transport, protocol: `tls` | `http` | `quic` |
`dns` | `tcp` | `udp`, scope, tracker (the list entry that matches, or null), connections}], `destination_count`,
`http_requests` (50) [{method, host, path}] (plain HTTP, without the query), `dns_names`, `trackers`,
`tracker_list` {name, version}. The list is `data/trackers.txt.gz`; `scripts/update-trackers.py` replaces it.

**`offline`**: the common fields and `stderr_tail` (empty if it launched). Only a loopback interface.

**`leftovers`** (phase `evidence`): `files`, `folders`, `bytes` (all that is new in the home folder and `/tmp`),
`groups` (60) [{path, files, folders, bytes}], `group_count`, `changed` (files that existed before), `remove`
(paths for the delete list: new, inside the home folder, not shared with other programs), `shared` (left out
of it for that reason), `not_listed` (left out because of unusual names or the limit).

**`accessibility`**: `registered`, `applications` [{name, toolkit}], `nodes`, `unreadable`, `truncated`, `roles`
{role: {total, named}} for interactive roles, `interactive`, `interactive_named`, `named_percent` (null if
there are none).

**`screenshot`**: `scale` (2), `screen`, `saved` (the file is `results/<slug>/screenshot-2x.png`).

### Packaging checks (schema 1)

**`packager`** (phase `static`): `runtime` {kind: `AppImageKit` | `type2-runtime` | `uruntime` | `unknown`,
version (the commit or build the runtime names, or null)}, `tools` [{tool, version (null if the tool
left none), evidence (the trace that gave it away)}], `desktop_keys` {X-AppImage-*: value}.

**`desktop`** (phase `static`): `desktop_file` (top level, or null), `desktop_files` (how many),
`desktop_validation` and `appstream_validation` {tool, errors, warnings, notes, messages (5 most
serious) [{rank, level, text}]} (null = no such file, or the validator wasn't installed),
`appstream_file`, `appstream_files`, `icon` {name (`Icon=`), sizes (widths of the PNGs with that name in
hicolor, read from the images), svg, wrong_size [{folder, width, height}], at_root, dir_icon
{format, width, height} or null, dir_icon_broken}.

**`updates`** (phase `job`, `check-updates.yml`): `info` (the `.upd_info` section, or null), `type`,
`status` `none` (no update information) | `works` | `broken` (the `.zsync` file or its release doesn't
exist) | `not-checked`, `zsync_url`, `http_status`, `release_tag`, `note`. Depends on the publisher's
server on the day of the test.

**`size`** (phase `static`, unpacked bytes): `total_bytes`, `files`, `components` {chromium, qt, gtk, python,
icu, locales, libraries, shared_data, app: {bytes, files}} (every file is in exactly one), `largest`
(10) [{rank, file, bytes}], `duplicate_groups`, `duplicates` (10) [{rank, bytes_each, copies, files}],
`duplicates_stored_once` (the squashfs already stores identical files once; null = unknown), `savings`
{duplicates, strip, locales}: estimated bytes, not overlapping.

**`licences`** (phase `static`): `app` {licence, kind: `stated` | `proprietary` | `unknown`, source},
`component_count`, `licences` {name: components}, `components` (up to 400) [{name, licences, source,
strength}], `check` (purely GPL or AGPL parts, only filled if the app's own licence is proprietary or
unknown), `mixed` (names where GPL or AGPL comes with
an exception or is one of several, same condition), `not_recognised`,
`not_recognised_count`. Names are SPDX where known. Recognised by wording, so not legal advice.

**`clutter`** (phase `static`): `categories` {debug_info, symbol_tables, static_archives, headers,
python_cache, tests, git: {files, bytes, largest (5)}}. For debug_info and symbol_tables, `bytes` is
what `strip` would remove. Categories can overlap.

**`bundled_libs`** (phase `static`): `count`, `libraries` (up to 1500) [{name, version}] for every
`lib*.so*` in the AppImage, version as in the file name (`libpango-1.0.so.0.5000.6` is 0.5000.6), null if it has none.

## Evidence bundle

`evidence.tar.zst`, made in the sandbox after the app has been stopped, uploaded by the
publish job to the rolling release `evidence-<slug>`. It holds everything an `evidence`
check reads, and never the AppImage or its extracted files (re-download from
`source_url`, verify `sha256`, unpack with `unsquashfs`, as `scripts/reanalyse.py` does).

| Path | What |
| --- | --- |
| `run.json` | exit_code, elapsed, run_seconds, extra_args, appdir (the squashfs path used in the run, for path rewriting), home, tested_at, unpacked |
| `trace/strace` | `strace -f -tt` of execve, connect, bind, listen, open*, creat, unlink*, rename*, link*, symlink* |
| `trace/stdout`, `trace/stderr` | the app's output |
| `net.pcap`, `net.txt` | tcpdump capture (all interfaces, runner-wide) and its text rendering |
| `app.pcap` | only the packets sent by the app's user (iptables owner match, NFLOG) |
| `tree-before.txt`, `tree-after.txt` | everything in the home folder and the app user's files in `/tmp`, before and after: type, size, mtime, path, NUL-terminated |
| `windows.tsv` | xdotool: window id, title, geometry |
| `home-files.tsv` | every file left in the sandbox home: path, size, mtime, type |
| `readelf-dynamic.txt` | `readelf -dW` of every bundled x86-64 ELF (written by the `static` check) |
| `canaries.txt` | sha256 and path of the fake private files planted before the run (they also appear in `home-files.tsv`; they are not the app's) |
| `persistence-before.txt`, `persistence-after.txt` | sha256 and path of autostart, shell startup, systemd user, menu entry and crontab files |
| `sbom.cdx.json` | CycloneDX package list (written by the `sbom` check) |
| `screenshot.png` | the screen after the run |
| … | anything a hook (`scripts/hooks/*-run.d/`) or a check (`ctx.add_evidence()`) adds |

Asset names repeat for a re-test of the same version with the same analyser commit; the
newer upload replaces the older one (`--clobber`).

## Where records land

- **Pull requests** (`trigger: pr`): committed to the PR branch, so the submission shows its
  own result. Merging the PR brings the history to `main`.
- **Manual runs, backfill, watch** on `main`: appended to `main`'s history.
- Parallel runs race to push. The publish job uses a **retry loop**: each attempt fetches
  the branch tip, regenerates the change from the artifact (append one line, rewrite the
  page and the table) and pushes; on rejection it waits a few seconds and starts over.
  This was chosen over a `publish-main` concurrency group because GitHub keeps only one
  pending job per group and cancels the rest, which would silently drop records during a
  backfill. Regenerating instead of `git rebase` means two appends to the same
  `history.jsonl` never conflict.
- Backfills and explicit-version tests are `--history-only`: they add history lines but
  don't replace the page, which keeps showing the latest version.
