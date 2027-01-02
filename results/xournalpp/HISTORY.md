# Xournal++: what changed between versions

6 versions, 9 tests, newest first. Generated from [history.jsonl](https://github.com/binary64/tyrekick/blob/main/results/xournalpp/history.jsonl) · [feed](feed.xml) · [how to read this](../../docs/history.md)

## Since when?

Things that were not right in at least one version. Only tested versions count.

- ❌ **Launches on stock Ubuntu 24.04**: broken in all 6 versions measured (1.3.3 to 1.3.8), no good version on record
- ❌ **Launches on ubuntu-24.04 (container)**: broken in all 6 versions measured (1.3.3 to 1.3.8), no good version on record
- ❌ **ARM build launches**: broken in all 6 versions measured (1.3.3 to 1.3.8), no good version on record
- ❌ **Native Wayland window**: not there in all 6 versions measured (1.3.3 to 1.3.8), no good version on record
- ❌ **libjack.so.0 on stock Ubuntu 24.04**: missing in all 6 versions measured (1.3.3 to 1.3.8), no good version on record
- ❌ **Embedded signature**: missing in all 6 versions measured (1.3.3 to 1.3.8), no good version on record
- ❌ **Published checksum**: missing in all 6 versions measured (1.3.3 to 1.3.8), no good version on record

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
- **Unpacked size**: `144.3 MB` → `144.6 MB` (+300.4 kB, +0.2%)
- **Programs started**: removed `/usr/bin/dbus-send`, `/usr/bin/tail`

<details><summary>Other recorded changes (2)</summary>

- **size.savings.duplicates**: `28961742` → `28987100`
- **size.savings.locales**: `2498675` → `2499278`

</details>

<sub>Not compared, no result for both versions: electron, virustotal, vulnerabilities</sub>

### 1.3.6

released 2026-07-14 · [newest run](https://github.com/binary64/tyrekick/actions/runs/52347893957)

Compared with 1.3.5. Both versions were tested by the same analyser version.

- **Unpacked size**: `144.3 MB` → `144.3 MB` (+15.3 kB, +0.0%)
- **AppImage runtime build**: `3d17002` → `75849dc`
- **Programs started**: added `/usr/bin/tail`

<details><summary>Other recorded changes (2)</summary>

- **fuse.runtime.commit**: `3d17002` → `75849dc`
- **size.savings.locales**: `2495950` → `2498675`

</details>

<sub>Not compared, no result for both versions: electron, virustotal, vulnerabilities</sub>

<details><summary>Same file, tested 2 times: what differs between the first and the last test (analyser changes and chance)</summary>

- **Programs started**: added `/usr/bin/tail`

</details>

### 1.3.5

released 2026-06-08 · [newest run](https://github.com/binary64/tyrekick/actions/runs/52347893957)

Compared with 1.3.4. Both versions were tested by the same analyser version.

- **Download size**: `40.0 MB` → `40.0 MB` (+24.6 kB, +0.1%)
- **Unpacked size**: `144.2 MB` → `144.3 MB` (+83.8 kB, +0.1%)
- **Size of component locales**: `2.4 MB` → `2.5 MB` (+63.7 kB, +2.6%)

<details><summary>Other recorded changes (7)</summary>

- **desktop.appstream\_validation.messages**: added `{&quot;level&quot;: &quot;info&quot;, &quot;text&quot;: &quot;com.github.xournalpp.xournalpp:45: developer-name-tag-deprecated&quot;}`; removed `{&quot;level&quot;: &quot;info&quot;, &quot;text&quot;: &quot;com.github.xournalpp.xournalpp:43: developer-name-tag-deprecated&quot;}`
- **malware.files\_scanned**: `738` → `739`
- **oldest.symbols.GLIBC.files**: `3` → `4`
- **oldest.symbols.GLIBC.needed\_by**: added `usr/lib/libcairo.so.2`
- **size.files**: `738` → `739`
- **size.savings.locales**: `2432206` → `2495950`
- **static.file\_count**: `776` → `777`

</details>

<sub>Not compared, no result for both versions: electron, virustotal, vulnerabilities</sub>

### 1.3.4

released 2026-03-29 · [newest run](https://github.com/binary64/tyrekick/actions/runs/52347893957)

Compared with 1.3.3. Both versions were tested by the same analyser version.

- **Unpacked size**: `144.2 MB` → `144.2 MB` (-435 bytes, -0.0%)
- **AppImage runtime build**: `caf24f9` → `3d17002`

<details><summary>Other recorded changes (2)</summary>

- **fuse.runtime.commit**: `caf24f9` → `3d17002`
- **size.savings.locales**: `2436157` → `2432206`

</details>

<sub>Not compared, no result for both versions: electron, virustotal, vulnerabilities</sub>

### 1.3.3

released 2026-02-28 · [newest run](https://github.com/binary64/tyrekick/actions/runs/52347893957)

The oldest version on record, so there is nothing to compare it with.
