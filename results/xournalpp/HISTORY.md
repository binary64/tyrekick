# Xournal++: what changed between versions

3 versions, 4 tests, newest first. Generated from [history.jsonl](history.jsonl) · [feed](feed.xml) · [how to read this](../../docs/history.md)

## Since when?

Things that were not right in at least one version. Only tested versions count.

- ❌ **Launches on stock Ubuntu 24.04**: broken in all 3 versions measured (1.3.6 to 1.3.8), no good version on record
- ❌ **Launches on ubuntu-24.04 (container)**: broken in 1.3.7, the only version measured
- ❌ **ARM build launches**: broken in 1.3.7, the only version measured
- ❌ **Native Wayland window**: not there in 1.3.7, the only version measured
- ❌ **libjack.so.0 on stock Ubuntu 24.04**: missing in all 3 versions measured (1.3.6 to 1.3.8), no good version on record
- ❌ **Embedded signature**: missing in 1.3.7, the only version measured
- ❌ **Published checksum**: missing in 1.3.7, the only version measured

## Trends

![Download size](charts/size.svg)

## Versions

### 1.3.8

released 2026-09-26 · [newest run](https://github.com/binary64/tyrekick/actions/runs/46597951233)

Compared with 1.3.7. Both versions were tested by the same analyser version.

- **Download size**: `40.0 MB` → `40.1 MB` (+32.8 kB, +0.1%)
- **Programs started**: added `/usr/bin/dbus-send`

<sub>Not compared, no result for both versions: accessibility, arm, behaviour, bundled\_libs, clutter, desktop, distros, electron, fuse, hardening, leftovers, licences, malware, network, offline, oldest, packager, privileges, runtime\_libs, sbom, screenshot, signature, size, startup, updates, virustotal, vulnerabilities, wayland</sub>

### 1.3.7

released 2026-08-09 · [newest run](https://github.com/binary64/tyrekick/actions/runs/52347893957)

Compared with 1.3.6. Both versions were tested by the same analyser version.

- **Download size**: `40.0 MB` → `40.0 MB` (+12.3 kB, +0.0%)
- **Programs started**: removed `/usr/bin/dbus-send`

<sub>Not compared, no result for both versions: accessibility, arm, behaviour, bundled\_libs, clutter, desktop, distros, electron, fuse, hardening, leftovers, licences, malware, network, offline, oldest, packager, privileges, runtime\_libs, sbom, screenshot, signature, size, startup, updates, virustotal, vulnerabilities, wayland</sub>

### 1.3.6

released 2026-07-14 · [newest run](https://github.com/binary64/tyrekick/actions/runs/46597951233)

The oldest version on record, so there is nothing to compare it with.
