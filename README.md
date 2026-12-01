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
| App | Verdict | Size | glibc ≥ | DNS lookups | Paths written | Missing libs | Tested |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [Xournal++](results/xournalpp/) | ❌ error-dialog | 40 MB | 2.35 | 4 | 0 | libjack.so.0 (fix works ✅) | 2026-12-01 |
<!-- results:end -->

## Add an app

Open a PR adding one file, `apps/<slug>.yml`:

```yaml
name: Xournal++
github: xournalpp/xournalpp      # latest release asset matching `asset`
asset: x86_64\.AppImage$         # optional (this is the default)
homepage: https://xournalpp.github.io
```

or with a fixed file: `url: https://…/Some.AppImage`.

Or run the **submit** workflow (Actions → submit → Run workflow), which writes the yaml,
opens the PR and starts the test for you.

## How a test works

1. **sandbox job** (read-only token, no secrets)
   - downloads the AppImage and records its size, sha256 and AppImage type
   - unpacks it with `unsquashfs` at the ELF end offset, so the app's own runtime is never
     executed to unpack it
   - static checks: desktop entry, AppStream metadata, Electron or not, AppRun kind, oldest
     glibc it can run on, and every library each bundled ELF links against (`readelf`, never
     executed) that the AppImage doesn't ship
   - runs `AppRun` for 40 s as a separate unprivileged user (no sudo, clean environment),
     on Xvfb with openbox, under `strace` and `tcpdump`
   - takes a screenshot, lists the windows, then kills everything
2. **resolve job** (clean VM, never runs the app) takes those library names and works out
   which ones a stock Ubuntu 24.04 desktop lacks (official desktop manifest plus the archive
   Contents index), then the fix for each distro: apt, Nix (`appimage-run`, checked against
   its real closure, plus a NixOS snippet), dnf and pacman (queried in Fedora and Arch
   containers). Result: `deps.json` with `missing[]` and `remedies[]`, one entry per distro,
   each with `packages`, a ready-to-paste `command` or `snippet`, `notes` and how it was checked.
3. **retest job**: if apt packages were suggested, a fresh sandbox installs exactly those and
   runs the app again, so the page can say whether the fix actually works.
4. **publish job** (write access) treats the artifact as untrusted data: it accepts only
   `report.json` and a real PNG, escapes every string, writes `results/<slug>/` and the
   table above, and commits to the PR branch. It never runs anything from the sandbox.

Fork PRs get the sandbox run and the artifact, but no write-back.

## Licence

MIT
