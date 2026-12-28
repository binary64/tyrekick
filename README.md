# Tyre Kicker

**We kick the tyres on AppImages so you don't have to.**

Every app here was downloaded, unpacked and launched in a throwaway GitHub Actions VM.
Each one gets a screenshot plus a record of what it did in its first 40 seconds: windows
it opened, DNS lookups, outbound connections, processes it started, and files it wrote
or deleted in your home directory.

> Spike. Results are evidence, not a security verdict. "No connections seen in 40 s" does
> not mean an app is safe.

## Results

<!-- results:start -->
| App | Version | Verdict | Size | glibc ≥ | DNS lookups | Paths written | Missing libs | Tested |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [Xournal++](results/xournalpp/) | 1.3.8 | ❌ error-dialog | 40 MB | 2.35 | 0 | 0 | libjack.so.0 (fix works ✅) | 2026-12-28 |
<!-- results:end -->

## Add an app

Open a PR adding one file, `apps/<slug>.yml`:

```yaml
name: Xournal++
github: xournalpp/xournalpp      # latest release asset matching `asset`
asset: x86_64\.AppImage$         # optional (this is the default)
homepage: https://xournalpp.github.io
```

or with a fixed file: `url: https://…/Some.AppImage` plus `version: 1.2.3`. Other optional
keys: `prereleases: true`, `tag_regex` (a regex with one group that extracts the version
from the release tag), `asset_aarch64` (a regex for the ARM build; it is then tested on an
ARM runner too). See `tyrekick/source.py`.

Or run the **submit** workflow (Actions → submit → Run workflow), which writes the yaml,
opens the PR and starts the test for you.

## How a test works

The chain is `.github/workflows/kick.yml`, one run per app version:

1. **prepare** (never runs the app) resolves the version (latest release by default) and
   downloads and hashes the file, so the sha256 in the record comes from a clean job.
2. **sandbox** (read-only token, no secrets)
   - downloads the AppImage again and refuses it unless the sha256 matches
   - unpacks it with `unsquashfs` at the ELF end offset, so the app's own runtime is never
     executed to unpack it
   - runs `AppRun` for 40 s as a separate unprivileged user (no sudo, clean environment),
     on Xvfb with openbox, under `strace` and `tcpdump`
   - takes a screenshot, lists the windows, then kills everything
   - runs the **static** checks (desktop entry, AppStream, Electron, AppRun kind, oldest
     Debian/Ubuntu/Fedora/RHEL that has the symbol versions it needs, every library a
     bundled ELF links against that the AppImage doesn't ship, package list, setuid files,
     binary hardening, desktop file and icons, sizes, licences, packaging tool) and the **evidence** checks (windows, processes, DNS, connections,
     files written/deleted, libraries it looked for and didn't find, risky behaviour)
   - packs the raw evidence (strace, pcap, window list, file list, readelf output,
     screenshot) into `evidence.tar.zst`
3. **job checks** (`job-checks.yml`), each on its own VM:
   - **deps** (clean VM, never runs the app) works out which of those libraries a stock
     Ubuntu 24.04 desktop lacks and the fix per distro: apt, Nix (`appimage-run`, checked
     against its real closure, plus a NixOS snippet), dnf and pacman (queried in Fedora and
     Arch containers)
   - **remedy**: if apt packages were suggested, a fresh read-only sandbox installs exactly
     those and runs the app again, so the page can say whether the fix actually works
   - **distros**: runs the app in clean Debian, Ubuntu, Fedora, Arch and openSUSE containers,
     three at a time. Each gets the same set of desktop libraries, limited to what that
     distro's default GNOME desktop installs ([packages and reasons](data/desktop-baseline.json))
   - **fuse**: starts the AppImage file itself without libfuse2, with
     `--appimage-extract-and-run`, and if needed again with libfuse2
   - **wayland**: runs it under headless weston, with XWayland only if no native window appears
   - **launches**: four more launches, each with an empty home folder: untraced for start-up time,
     memory and CPU; without a network; with accessibility on; on a 2x screen
   - **arm**: the same sandbox on an ARM runner, if the yaml has `asset_aarch64`
   - **security** (never runs the app): signature and published checksum, known
     vulnerabilities (grype), ClamAV, Electron versions and settings
   - **updates** (never runs the app): does the `.zsync` file named in the update information exist?
   - **virustotal**: looks up the file's sha256, never uploads it. The only job with a
     secret (`VT_API_KEY`); it doesn't touch the AppImage. Without the secret it's skipped
4. **publish** (write access, never runs anything from the sandbox) treats the artifacts as
   untrusted data: only known check names, size and format limits, the record must pass the
   JSON Schema, every string is escaped. It uploads the evidence bundle, appends the record
   and updates the page and the table above.

Fork PRs get the sandbox run and the artifact, but no write-back.

## Security checks

Each page has a **Security** section that says what was observed and what wasn't checked. It
never gives a verdict: finding nothing in 40 seconds and a few databases proves little.

| Check | Looks at | Limits |
| --- | --- | --- |
| Behaviour | autostart, shell startup files, systemd units, crontab, `~/.ssh`, browser profiles, listening sockets, sudo/pkexec. Fake SSH keys and browser profiles are planted so snooping shows | one short unattended run |
| Signature and checksum | the embedded AppImage signature, whether the signing key changed since the previous version, checksums published with the release | the key comes from the file itself, so it doesn't prove who signed |
| Packages and known vulnerabilities | syft builds a package list (also from inside Electron's asar), grype matches it | bundled `.so` files without package metadata can't be identified |
| ClamAV, VirusTotal | signature scan of every file; hash lookup | miss new malware, can be wrong |
| Electron | Electron and Chromium version against current stable, fuses, window options in the JavaScript | text matches only |
| setuid, capabilities, hardening | file modes, PIE, RELRO, NX, stack canary, FORTIFY | a missing canary can be normal |

`tests/canary/` holds a fixture that does the bad things on purpose. CI runs it through the
real sandbox script and fails unless every one of them is reported.

## Behaviour checks

| Check | Looks at | Limits |
| --- | --- | --- |
| Start-up, memory and CPU | time to the first window, peak memory, CPU time | a shared runner without a GPU; numbers vary |
| Network | servers by TLS name, HTTP host or DNS, plain-HTTP requests, a [pinned tracker list](data/trackers.json) | encrypted contents aren't read |
| Without a network | does it still open its window? | first start only |
| What it leaves behind | new files in the home folder and `/tmp`, with a delete list | use may create more |
| Accessibility | does it register with AT-SPI, and do its controls have names? | first screen only |
| 2x screen | a second screenshot at twice the scale | nobody judges it but you |

## Packaging checks

The **Packaging** section answers "is it well made?" from the file alone:

| Check | Looks at | Limits |
| --- | --- | --- |
| Packaging tool | runtime version; traces of linuxdeploy, appimagetool, electron-builder, appimage-builder, go-appimage | most tools leave no version, some leave nothing |
| Desktop integration | `desktop-file-validate`, icon sizes, `.DirIcon`, `appstreamcli validate --no-net` | |
| Update information | the `.upd_info` section, and whether the `.zsync` file it points to exists | an app's own updater isn't tested |
| Size | bytes per component (Chromium, Qt, GTK, ICU...), duplicate files, what `strip` and fewer translations would save | sorted by file name and place; unpacked sizes |
| Licences | licence files, Debian copyright files, the package list; GPL parts in a closed app are marked "worth a check" | recognised by wording, not legal advice |
| Bundled libraries | every `.so` and the version in its file name | that is the library's ABI number, not always its release |
| Development leftovers | debug information, static libraries, headers, bytecode, tests, `.git` | archives such as asar aren't opened |

## Records, history and evidence

Every test is one **record**: an immutable JSON line in `results/<slug>/history.jsonl`,
keyed by app, app version, the AppImage's sha256, the analyser version (the tyrekick commit
that ran the checks) and the environment. Lines are canonical (sorted keys, lists sorted
and de-duplicated) so two tests of the same file diff cleanly. `report.json` is the newest
record and drives the page. Each record holds one entry per **check**:
`{"schema": n, "status": "ok|skipped|error", "data": {...}}`. Checks are plug-ins in
`checks/` ([how to write one](docs/checks.md)); fields are documented in
[docs/record-schema.md](docs/record-schema.md).

The **raw evidence** of each run is kept as a release asset on `evidence-<slug>`, so new or
fixed checks can be re-run on old runs without running the app again:
`python3 scripts/reanalyse.py <slug> [--version V] --compare`. The AppImage itself is not
stored; it is re-downloaded from `source_url` and must match `sha256`.

More data over time:

- **backfill** (Actions → backfill): test the last N releases of an app (max 10, two at a
  time); results are appended to `main`'s history.
- **watch** runs daily and tests any app whose latest release has no record for the current
  `ANALYSER_MAJOR` (bumped in `tyrekick/__init__.py` when a check's output changes meaning).
- A manual **test** run on `main` appends to `main`'s history too. Parallel runs retry their
  push on top of the newest `main`, so none are lost.

## Changes between versions

Each app has a `HISTORY.md` next to its page: what changed from release to release (libraries,
network destinations, files, size, glibc, results), since which version something is broken,
and charts. There are also README badges for maintainers and [Atom feeds](https://binary64.github.io/tyrekick/feed.xml).
[docs/history.md](docs/history.md) explains how app changes are kept apart from changes in our
own checks. Website: <https://binary64.github.io/tyrekick/>.

## Licence

MIT
