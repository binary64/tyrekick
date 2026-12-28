# Obsidian: what changed between versions

2 versions, 7 tests, newest first. Generated from [history.jsonl](history.jsonl) · [feed](feed.xml) · [how to read this](../../docs/history.md)

## Since when?

Things that were not right in at least one version. Only tested versions count.

- ❌ **Starts without libfuse2**: broken in 1.16.2, the only version measured
- ❌ **libdbusmenu-gtk.so.4 on stock Ubuntu 24.04**: missing in all 2 versions measured (1.15.1 to 1.16.2), no good version on record
- ❌ **Embedded signature**: missing in 1.16.2, the only version measured
- ❌ **Published checksum**: missing in 1.16.2, the only version measured
- ❌ **Update information**: missing or broken in 1.16.2, the only version measured

## Trends

![Download size](charts/size.svg)

## Versions

### 1.16.2

released 2026-12-22 · [newest run](https://github.com/binary64/tyrekick/actions/runs/52353603676)

Compared with 1.15.1. The analyser versions differ; their results are comparable (same analyser major and check schema), except deps.

- **Download size**: `138.2 MB` → `134.8 MB` (-3.4 MB, -2.5%)
- **Paths written**: added `/var/cache/fontconfig/`, `~/.fontconfig/*-le64.cache-12`
- **Paths deleted**: removed `~/.config/obsidian/`

<details><summary>Other recorded changes (1)</summary>

- **static.file\_count**: `101` → `99`

</details>

<sub>Not compared, no result for both versions: accessibility, arm, behaviour, bundled\_libs, clutter, desktop, distros, electron, fuse, hardening, leftovers, licences, malware, network, offline, oldest, packager, privileges, remedy, runtime\_libs, sbom, screenshot, signature, size, startup, updates, virustotal, vulnerabilities, wayland</sub>

<details><summary>Same file, tested 6 times: what differs between the first and the last test (analyser changes and chance)</summary>

- **Paths written**: added `~/.local/share/pki/`; removed `~/.local/share/`
- **Paths deleted**: added `~/.local/share/pki/`; removed `~/.local/share/`
- **Programs started**: added `/proc/self/exe`
- **Time to first window**: `797 ms` → `2.0 s`

</details>

### 1.15.1

released 2026-11-12 · [newest run](https://github.com/binary64/tyrekick/actions/runs/46598162938)

The oldest version on record, so there is nothing to compare it with.
