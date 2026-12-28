# Xournal++: what changed between versions

3 versions, 5 tests, newest first. Generated from [history.jsonl](history.jsonl) · [feed](feed.xml) · [how to read this](../../docs/history.md)

## Since when?

Things that were not right in at least one version. Only tested versions count.

- ❌ **Launches on stock Ubuntu 24.04**: broken in all 3 versions measured (1.3.6 to 1.3.8), no good version on record
- ❌ **Launches on ubuntu-24.04 (container)**: broken in all 2 versions measured (1.3.7 to 1.3.8), no good version on record
- ❌ **ARM build launches**: broken in all 2 versions measured (1.3.7 to 1.3.8), no good version on record
- ❌ **Native Wayland window**: not there in all 2 versions measured (1.3.7 to 1.3.8), no good version on record
- ❌ **libjack.so.0 on stock Ubuntu 24.04**: missing in all 3 versions measured (1.3.6 to 1.3.8), no good version on record
- ❌ **Embedded signature**: missing in all 2 versions measured (1.3.7 to 1.3.8), no good version on record
- ❌ **Published checksum**: missing in all 2 versions measured (1.3.7 to 1.3.8), no good version on record

## Trends

![Download size](charts/size.svg)
![Time to first window](charts/startup.svg)
![Peak memory](charts/memory.svg)
![Network destinations](charts/destinations.svg)

## Versions

### 1.3.8

released 2026-09-26 · [newest run](https://github.com/binary64/tyrekick/actions/runs/52347893957)

Compared with 1.3.7. Both versions were tested by the same analyser version.

- **Download size**: `40.0 MB` → `40.1 MB` (+32.8 kB, +0.1%)
- **Unpacked size**: `144.6 MB` → `144.7 MB` (+89.9 kB, +0.1%)
- **Size of component locales**: `2.5 MB` → `2.6 MB` (+78.7 kB, +3.1%)
- **Programs started**: added `/usr/bin/dbus-send`

<details><summary>Other recorded changes (2)</summary>

- **desktop.appstream\_validation.messages**: added `{&quot;level&quot;: &quot;info&quot;, &quot;text&quot;: &quot;com.github.xournalpp.xournalpp:47: developer-name-tag-deprecated&quot;}`; removed `{&quot;level&quot;: &quot;info&quot;, &quot;text&quot;: &quot;com.github.xournalpp.xournalpp:45: developer-name-tag-deprecated&quot;}`
- **size.savings.locales**: `2499278` → `2577986`

</details>

<sub>Not compared, no result for both versions: electron, virustotal, vulnerabilities</sub>

### 1.3.7

released 2026-08-09 · [newest run](https://github.com/binary64/tyrekick/actions/runs/52347893957)

Compared with 1.3.6. Both versions were tested by the same analyser version.

- **Download size**: `40.0 MB` → `40.0 MB` (+12.3 kB, +0.0%)
- **Programs started**: removed `/usr/bin/dbus-send`

<sub>Not compared, no result for both versions: accessibility, arm, behaviour, bundled\_libs, clutter, desktop, distros, electron, fuse, hardening, leftovers, licences, malware, network, offline, oldest, packager, privileges, runtime\_libs, sbom, screenshot, signature, size, startup, updates, virustotal, vulnerabilities, wayland</sub>

### 1.3.6

released 2026-07-14 · [newest run](https://github.com/binary64/tyrekick/actions/runs/46597951233)

The oldest version on record, so there is nothing to compare it with.
