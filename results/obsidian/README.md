# Obsidian

**Verdict:** ✅ `launched` · version 1.16.2 · tested 2026-12-28T17:29:53Z · [run log](https://github.com/binary64/tyrekick/actions/runs/52347903571)

<sub>Analyser 87c1307 (major 2) · ubuntu-24.04-xvfb · 7 records in [history.jsonl](history.jsonl) · [changes between versions](HISTORY.md) · [raw evidence](../../releases/tag/evidence-obsidian)</sub>

![screenshot](screenshot.png)

## Will it run on my distro?

| Debian 12 | Ubuntu 22.04 | Ubuntu 24.04 | Fedora | Arch | openSUSE TW |
| :-: | :-: | :-: | :-: | :-: | :-: |
| ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

- **Debian 12**: launched (Obsidian)
- **Ubuntu 22.04**: launched (Obsidian)
- **Ubuntu 24.04**: launched (Obsidian)
- **Fedora**: launched (Obsidian)
- **Arch**: launched (Obsidian)
- **openSUSE TW**: launched (Obsidian)

<sub>Run once per distro in a clean container with a like-for-like set of desktop libraries, all of which that distro's default GNOME desktop installs ([exact packages](../../data/desktop-baseline.json)). Unpacked first, so FUSE plays no part here.</sub>

## Oldest system that has what it needs

**Debian 12 · Ubuntu 22.04 · Fedora 36 · RHEL 9**

| Needs | Newest version asked for | Asked for by |
| --- | --- | --- |
| libc.so.6 | `GLIBC_2.34` | `obsidian-cli` |
| libstdc++.so.6 | `GLIBCXX_3.4` | `resources/app.asar.unpacked/node_modules/btime/binding.node` and 1 more |
| libstdc++.so.6 | `CXXABI_1.3.9` | `resources/app.asar.unpacked/node_modules/btime/binding.node` and 1 more |

Links against GTK 2, GTK 3.

<sub>From the symbol versions of every bundled ELF, against what each release ships ([table](../../data/distro-versions.json), measured 2026-12-28, starting at Debian 10, Ubuntu 18.04, Fedora 36 and RHEL 8). If only a side tool needs the newest version, the main program may start on something older; other missing libraries can still stop it.</sub>

## Double-click test (FUSE)

Runtime: old dynamic runtime, needs `libfuse.so.2` from the system.

- ❌ Doesn't start without libfuse2 installed: `dlopen(): error loading libfuse.so.2`
- ✅ `--appimage-extract-and-run` works, no FUSE needed
- ✅ Starts after `sudo apt install libfuse2t64`

<sub>Ubuntu 24.04 with fuse3. "Starts" means the runtime mounted or unpacked the app and began running it; whether a window appears is tested above.</sub>

## Wayland

✅ Opens a native Wayland window: Obsidian

<sub>Tested under weston 13.0.0, headless.</sub>

## ARM (aarch64)

✅ launched: Obsidian

![on ARM](arm-screenshot.png)

<sub>`https://github.com/obsidianmd/obsidian-releases/releases/download/v1.16.2/Obsidian-1.16.2-arm64.AppImage`, sha256 `c51b0cc379c66987be663c8fd0e6bb6a7555cabe9051f290dc7a6b2e2cf5975d`, on ubuntu24-arm64 20261213.212.1 aarch64.</sub>

## The file

- Source: `https://github.com/obsidianmd/obsidian-releases/releases/download/v1.16.2/Obsidian-1.16.2.AppImage` (version 1.16.2)
- Size: 134.8 MB · AppImage type 2 · sha256 `f864abc0c82497b1487ba764f1b5332beb1673cd37ceb76c948f4d71fc73b8b5`
- Unpacked: 99 files, 313.2 MB
- AppRun: script · Electron: True · AppStream metadata: False
- Needs glibc ≥ 2.34
- Desktop entry: Obsidian · Obsidian · Office;

## What it did in 41 seconds

Exit code: `None` (empty = still running when stopped) · launched with `--no-sandbox`

**Windows**

- Obsidian (800×650)

**Processes started**

- `$APPDIR/AppRun`
- `$APPDIR/obsidian`
- `/usr/bin/bash`

**Files written outside the app**

- `/var/cache/fontconfig/ (5 files)`
- `~/.cache/fontconfig/ (51 files)`
- `~/.cache/mesa_shader_cache/ (7 files)`
- `~/.config/obsidian/ (71 files)`
- `~/.fontconfig/3830d5c3ddfd5cd38a049b759396e72e-le64.cache-12`
- `~/.fontconfig/c855463f699352c367813e37f3f70ea7-le64.cache-12`
- `~/.local/share/pki/ (5 files)`

**Files deleted in home**

- `~/.cache/fontconfig/ (39 files)`
- `~/.config/obsidian/ (1 file)`
- `~/.local/share/pki/ (2 files)`

<details><summary>stderr (last 3 KB)</summary>

```

```
</details>

## Behaviour

Measured in short runs nobody touched, on a machine without a GPU.

### Start-up, memory and CPU

| | |
| --- | --- |
| First window after | **1.4 s** (Obsidian) |
| Peak memory | **815 MB** resident, 347 MB with shared memory counted once |
| CPU time | 1.0 s in 40 s |
| Processes | up to 7 |

<sub>One launch of the unpacked app with an empty home folder, on a 4-core GitHub runner without a GPU, checked every 100 ms. Unpacking or mounting the AppImage is not included, and its files were already in the disk cache.</sub>

### Network

| Server | Port | Protocol | On the tracker list |
| --- | --- | --- | --- |
| `raw.githubusercontent.com` | 443 | tls | no |
| `redirector.gvt1.com` | 443 | tls | no |
| `releases.obsidian.md` | 443 | tls | no |
| `rr1---sn-q4fzenlz.gvt1.com` | 443 | quic | no |
| `rr1---sn-q4fzenlz.gvt1.com` | 443 | tls | no |

<sub>Packets sent by the app's own user account; the test machine's traffic is not included. Names come from TLS, HTTP or DNS; for QUIC only from DNS. Tracker list: The Block List Project, tracking v2026.10.26. A server on it isn't proof of tracking.</sub>

### Without a network

✅ Starts offline: Obsidian

<sub>First start with an empty home folder and no network interface.</sub>

### What it leaves behind

104 new files in 41 new folders, 4.4 MB.

| Where | Files | Size |
| --- | --: | --: |
| `~/.config/obsidian` | 68 | 2.8 MB |
| `~/.cache/mesa_shader_cache` | 7 | 1.3 MB |
| `~/.cache/fontconfig` | 24 | 0.2 MB |
| `~/.local/share/pki` | 3 | 66.0 kB |
| `/tmp/scoped_dirXXXXXX` | 2 | 20 bytes |

To remove it all, **including your settings and anything the app keeps there**, close the app, leave out anything another program of yours also uses, and run:

```bash
rm -rf -- ~/'.config/obsidian'
```

Not in that list, because other programs or you use them too: `~/.cache/fontconfig`, `~/.cache/mesa_shader_cache`, `~/.local/share/pki`

<sub>From one short run nobody touched, ended by force, so temporary files it would tidy up on a normal exit are included. Use may create more.</sub>

### Accessibility

- Registers with the accessibility bus (Chromium): 105 elements
- **96%** of buttons, menu items, fields and other controls have a name (55 of 57)

| Control | With a name |
| --- | --- |
| combo box | 0 of 1 |
| menu | 0 of 1 |
| menu item | 51 of 51 |
| push button | 4 of 4 |

<sub>First screen only, read over AT-SPI. A name can still be a bad name.</sub>

### On a 2x (HiDPI) screen

| 1x | 2x |
| --- | --- |
| ![at 1x](screenshot.png) | ![at 2x](screenshot-2x.png) |

<sub>1x is the main test. 2x is a separate launch on a 2560×1600 screen; sharp text and the same layout mean it scales, tiny or blurry means it doesn't.</sub>

## Missing libraries

| Library | Needed by | On AppImage excludelist |
| --- | --- | --- |
| `libdbusmenu-gtk.so.4` | usr/lib/libappindicator.so.1 | no, it should be bundled |

It launched without these, so they're optional: something like a tray icon or a plugin may not work. Install them only if you miss a feature.

On Nix, appimage-run's environment also lacks: `libdbusmenu-glib.so.4` (optional too, since it launched without them on Ubuntu)

## How to run it

**Nix, any distro (appimage-run)**

```bash
nix shell --impure --expr '(builtins.getFlake "nixpkgs").legacyPackages.${builtins.currentSystem}.appimage-run.override { extraPkgs = p: [ p.libdbusmenu ]; }' -c appimage-run ./Obsidian-1.16.2.AppImage
```
<sub>no nixpkgs package found for libdbusmenu-gtk.so.4; the expression evaluates against nixpkgs</sub>

**NixOS configuration**

```nix
programs.appimage = {
  enable = true;
  binfmt = true;
  package = pkgs.appimage-run.override {
    extraPkgs = pkgs: [ pkgs.libdbusmenu ];
  };
};
```
- then run ./Obsidian-1.16.2.AppImage directly
<sub>no nixpkgs package found for libdbusmenu-gtk.so.4; the expression evaluates against nixpkgs</sub>

**Fedora (dnf)**

```bash
sudo dnf install libdbusmenu-gtk2
```
<sub>queried in the fedora:latest container</sub>

## Optional at runtime

While running, it also tried to load `libva.so.2` and didn't find it anywhere. If the app works, you only need these for optional features.

- Ubuntu 24.04, Mint 22, Pop!\_OS (apt): `sudo apt install libva2`
- Nix, any distro (appimage-run): nothing to install (libva.so.2 comes from libva, already in appimage-run's environment)
- Fedora (dnf): `sudo dnf install libva`
- Arch, Manjaro (pacman): `sudo pacman -S --needed libva`

<sub>readelf DT\_NEEDED of every bundled x86-64 ELF, minus what the AppImage ships, minus what a stock Ubuntu 24.04 desktop has. Libraries loaded with dlopen() are not in it: optional\_at\_runtime has the ones the app looked for during the run.</sub>

<sub>Check `remedy`: skipped: the deps check suggested no apt packages</sub>

## Security

What was observed in one short run and in the files, and what was not checked. Not a verdict.

### Behaviour while running

| Looked for | Seen in this run |
| --- | --- |
| Wrote to the autostart folder | not seen |
| Wrote to shell or session startup files | not seen |
| Wrote systemd user units | not seen |
| Changed or tried to change a crontab | not seen |
| Added a menu entry (normal for apps that integrate themselves) | not seen |
| Opened files in ~/.ssh | not seen |
| Opened browser profile or cookie paths | not seen |
| Ran or looked for sudo, pkexec or similar | not seen |
| Listened for network connections | not seen |

8 canary files (fake SSH keys and browser profiles) were planted; the app opened 0.

<sub>Not covered: anything the app would do after the run ended or only when used; paths given relative to an already opened folder, unless the path itself is telling; services started for it over D-Bus (they are outside the trace).</sub>

### Signature and checksum

- Embedded signature: not signed (the signature section is empty)
- Compared with earlier versions: no earlier version on record to compare the key with
- Published checksum: none found in the release

### Recognised packages (SBOM)

syft 1.58.0 recognised 4 packages (4 npm). Bundled libraries without package metadata are not in this list.

<details><summary>Packages</summary>

`@electron/remote 2.1.2`, `btime 1.0.0`, `electron 45.3.4`, `get-fonts 1.0.0`

</details>

<sub>Full list: `sbom.cdx.json` in the evidence bundle.</sub>

### Known vulnerabilities

grype 0.124.0, database of 2026-12-28, looked up the 4 recognised packages. No known vulnerabilities were listed for them.

<sub>A listed vulnerability is in the bundled version of a package. Whether this app can be attacked through it was not checked. Bundled libraries that could not be identified were not looked up.</sub>

### ClamAV scan

ClamAV 1.5.5 (database 28224, Mon Dec 28 06:25:39 2026) scanned 97 files: no file matched a signature.

<sub>Signature scanners miss new malware and sometimes flag harmless files.</sub>

### VirusTotal

_Skipped: no VT\_API\_KEY secret is available to this run, so VirusTotal was not asked_

### Electron

- Electron 45.3.4, Chromium 156.0.8078.100: 3 major versions behind the stable release at test time (159.0.8154.112)
- Window options found in the app's JavaScript:

| Option | `true` | `false` | Weaker setting |
| --- | --- | --- | --- |
| `nodeIntegration` | 3 | 0 | ⚠️ `true`, found |
| `nodeIntegrationInWorker` | 2 | 0 | ⚠️ `true`, found |
| `contextIsolation` | 0 | 3 | ⚠️ `false`, found |
| `sandbox` | 1 | 0 | `false`, not found |
| `webviewTag` | 2 | 0 | ⚠️ `true`, found |

<details><summary>Electron fuses</summary>

- `EnableCookieEncryption`: on
- `EnableEmbeddedAsarIntegrityValidation`: off (the app code archive is not integrity-checked)
- `EnableNodeCliInspectArguments`: off
- `EnableNodeOptionsEnvironmentVariable`: off
- `GrantFileProtocolExtraPrivileges`: on
- `LoadBrowserProcessSpecificV8Snapshot`: off
- `OnlyLoadAppFromAsar`: off (app code can be loaded from outside the archive)
- `RunAsNode`: off
- `WasmTrapHandlers`: on

</details>

<sub>Text matches only: options set at run time are not seen, and a match doesn't show which window uses it. Electron backports some Chromium fixes, so the version gap alone doesn't show what is unpatched.</sub>

### setuid files and capabilities

- setuid/setgid files: none found
- Files with capabilities: none found

### Binary hardening

15 ELF files read.

| Protection | Files that have it |
| --- | --- |
| PIE (executables) | 100% (4 of 4) |
| RELRO | full 46% (7), partial 53% (8), none 0% (0) |
| Non-executable stack (NX) | 100% (15 of 15) |
| Stack canary | 73% (11 of 15) |
| FORTIFY (files that call fortifiable functions) | 63% (7 of 11) |

<details><summary>Files missing the most</summary>

- `libffmpeg.so`: no FORTIFY
- `libvk_swiftshader.so`: no FORTIFY
- `libvulkan.so.1`: no FORTIFY
- `resources/app.asar.unpacked/node_modules/btime/binding.node`: no FORTIFY
- `usr/lib/libXss.so.1`: no canary
- `usr/lib/libappindicator.so.1`: no canary
- `usr/lib/libindicator.so.7`: no canary
- `usr/lib/libnotify.so.4`: no canary

</details>

<sub>A missing canary or FORTIFY can be normal: a small library may have nothing to protect, and Rust and Go code doesn't use them.</sub>

## Packaging

How the AppImage is put together, read from the file without running it.

### Packaging tool

- Runtime: AppImageKit (the old C runtime), build `effcebc`
- Made with: electron-builder (its AppRun script)
- Desktop file keys: `X-AppImage-Version=1.16.2`

### Desktop integration

- Desktop file `md.obsidian.Obsidian.desktop`: ⚠️ desktop-file-validate: 1 warning
  - warning: value "Obsidian" for key "Comment" in group "Desktop Entry" looks the same as that of key "Name"
- ✅ Icon `obsidian` in the hicolor theme: 16, 24, 32, 48, 64, 128, 256, 512 px PNG
- ✅ `.DirIcon` (the file manager thumbnail): PNG, 512x512
- ⚠️ No AppStream metadata, so software centres have no description or licence to show

### Update information

- No update information in the file, so AppImageUpdate and similar tools can't update it. The app may still have an updater of its own.

### What takes up the space

313.2 MB in 97 files, unpacked.

| Component | Size | Share |
| --- | ---: | ---: |
| Chromium / Electron | 268.0 MB | 85.6% |
| The app itself and everything else | 25.9 MB | 8.3% |
| ICU data and libraries | 10.8 MB | 3.5% |
| Translations | 8.0 MB | 2.6% |
| Other libraries | 0.4 MB | 0.1% |
| Icons, docs and other shared data | 0.2 MB | 0.1% |

What could go (estimates, unpacked):

- Duplicate files: 0.0 kB in 0 groups
- Debug information and symbol tables (`strip`): 1.9 MB
- Translations other than English: 7.8 MB

### Licences

- The app: proprietary, `UNLICENSED` (from `resources/app.asar/package.json`)
- Bundled with it: 13 licence statements recognised: MIT (4), BSD-2-Clause (3), BSD-3-Clause (2), UNLICENSED (2), CC0-1.0 (1), OFL-1.1 (1)
- Licence files we couldn't make sense of: 1, such as `LICENSES.chromium.html`
- No part was recognised as purely GPL or AGPL

<details><summary>All of them</summary>

- `@electron/remote 2.1.2`: MIT
- `LICENSE.electron.txt`: MIT
- `btime 1.0.0`: UNLICENSED
- `get-fonts 1.0.0`: UNLICENSED
- `resources/app.asar/node_modules/@electron/remote/LICENSE`: MIT
- `resources/obsidian.asar/lib/pdfjs/cmaps/LICENSE`: BSD-3-Clause
- `resources/obsidian.asar/lib/pdfjs/iccs/LICENSE`: CC0-1.0
- `resources/obsidian.asar/lib/pdfjs/standard_fonts/LICENSE_FOXIT`: BSD-3-Clause
- `resources/obsidian.asar/lib/pdfjs/standard_fonts/LICENSE_LIBERATION`: OFL-1.1
- `resources/obsidian.asar/lib/pdfjs/wasm/LICENSE_OPENJPEG`: BSD-2-Clause
- `resources/obsidian.asar/lib/pdfjs/wasm/LICENSE_PDFJS_OPENJPEG`: BSD-2-Clause
- `resources/obsidian.asar/lib/pdfjs/wasm/LICENSE_PDFJS_QCMS`: BSD-2-Clause
- `resources/obsidian.asar/lib/pdfjs/wasm/LICENSE_QCMS`: MIT

</details>

<sub>Read from licence texts by their wording. Libraries bundled without one are not listed.</sub>

### Development leftovers

| Leftover | Files | Size | For example |
| --- | ---: | ---: | --- |
| Programs and libraries with debug information | 1 | 1.7 MB | `libvulkan.so.1` |
| Programs and libraries with a symbol table (not stripped) | 3 | 0.2 MB | `libvulkan.so.1` |

None found: static libraries (`.a`); C and C++ headers; Python bytecode (`.pyc`); test folders; Git data.

### Bundled libraries

9 libraries, versions as in their file names.

<details><summary>List</summary>

- `libXss` 1
- `libXtst` 6
- `libappindicator` 1
- `libffmpeg`
- `libgconf-2` 4
- `libindicator` 7
- `libnotify` 4
- `libvk_swiftshader`
- `libvulkan` 1

</details>

## Badges

[![Launches on Ubuntu 24.04](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fobsidian%2Flaunches.json)](https://binary64.github.io/tyrekick/results/obsidian/) [![Launches on n of 6 distros](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fobsidian%2Fdistros.json)](https://binary64.github.io/tyrekick/results/obsidian/) [![Known vulnerabilities](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fobsidian%2Fcves.json)](https://binary64.github.io/tyrekick/results/obsidian/) [![AppImage size](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fobsidian%2Fsize.json)](https://binary64.github.io/tyrekick/results/obsidian/)

<details><summary>For your README</summary>

```markdown
[![Launches on Ubuntu 24.04](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fobsidian%2Flaunches.json)](https://binary64.github.io/tyrekick/results/obsidian/)
[![Launches on n of 6 distros](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fobsidian%2Fdistros.json)](https://binary64.github.io/tyrekick/results/obsidian/)
[![Known vulnerabilities](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fobsidian%2Fcves.json)](https://binary64.github.io/tyrekick/results/obsidian/)
[![AppImage size](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fobsidian%2Fsize.json)](https://binary64.github.io/tyrekick/results/obsidian/)
```

They follow the newest version tested on the main branch, and work once the app is merged there.

</details>
