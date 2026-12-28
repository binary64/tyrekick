# Xournal++

**Verdict:** ❌ `error-dialog` · version 1.3.8 · tested 2026-12-28T15:16:05Z · [run log](https://github.com/binary64/tyrekick/actions/runs/52323835104)

<sub>Analyser 675f607 (major 1) · ubuntu-24.04-xvfb · 6 records in [history.jsonl](history.jsonl) · [raw evidence](../../releases/tag/evidence-xournalpp)</sub>

![screenshot](screenshot.png)

## Will it run on my distro?

| Debian 12 | Ubuntu 22.04 | Ubuntu 24.04 | Fedora | Arch | openSUSE TW |
| :-: | :-: | :-: | :-: | :-: | :-: |
| ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |

- **Debian 12**: launched (Unsaved Document - Xournal++)
- **Ubuntu 22.04**: launched (Unsaved Document - Xournal++)
- **Ubuntu 24.04**: missing-libs (error while loading shared libraries: libjack.so.0: cannot open shared object file)
- **Fedora**: launched (Unsaved Document - Xournal++)
- **Arch**: launched (Unsaved Document - Xournal++)
- **openSUSE TW**: launched (Unsaved Document - Xournal++)

<sub>Run once per distro in a clean container with a like-for-like set of desktop libraries, all of which that distro's default GNOME desktop installs ([exact packages](../../data/desktop-baseline.json)). Unpacked first, so FUSE plays no part here.</sub>

## Oldest system that has what it needs

**Debian 12 · Ubuntu 22.04 · Fedora 36 · RHEL 10**

| Needs | Newest version asked for | Asked for by |
| --- | --- | --- |
| libc.so.6 | `GLIBC_2.35` | `usr/bin/xournalpp` and 3 more |
| libstdc++.so.6 | `GLIBCXX_3.4.30` | `usr/bin/xournalpp` |
| libstdc++.so.6 | `CXXABI_1.3.13` | `usr/bin/xournalpp` and 1 more |

Links against GTK 3 (bundled, so no limit).

<sub>From the symbol versions of every bundled ELF, against what each release ships ([table](../../data/distro-versions.json), measured 2026-12-28, starting at Debian 10, Ubuntu 18.04, Fedora 36 and RHEL 8). If only a side tool needs the newest version, the main program may start on something older; other missing libraries can still stop it.</sub>

## Double-click test (FUSE)

Runtime: static, brings its own FUSE code.

- ✅ Starts without libfuse2 installed
- ✅ `--appimage-extract-and-run` works, no FUSE needed

<sub>Ubuntu 24.04 with fuse3. "Starts" means the runtime mounted or unpacked the app and began running it; whether a window appears is tested above.</sub>

## Wayland

⚠️ Needs XWayland: no window on pure Wayland, launches through X11

<sub>Tested under weston 13.0.0, headless, with the missing libraries installed first (libjack-jackd2-0).</sub>

## ARM (aarch64)

❌ error-dialog: Crash report

Libraries it looked for and didn't find: `libGLX.so.1`, `libjack.so.0`

![on ARM](arm-screenshot.png)

<sub>`https://github.com/xournalpp/xournalpp/releases/download/v1.3.8/xournalpp-1.3.8-aarch64.AppImage`, sha256 `b3da34917ad5e8604a4269f149e456803afb2fca038ee535e922b8055d7e3441`, on ubuntu24-arm64 20261213.212.1 aarch64.</sub>

## The file

- Source: `https://github.com/xournalpp/xournalpp/releases/download/v1.3.8/xournalpp-1.3.8-x86_64.AppImage` (version 1.3.8)
- Size: 40.1 MB · AppImage type 2 · sha256 `fda3587ace5504275a227d4013ba5da0988bac52be281d04a4040e5e1abd5682`
- Unpacked: 777 files, 144.7 MB
- AppRun: script · Electron: False · AppStream metadata: True
- Needs glibc ≥ 2.35
- Desktop entry: Xournal++ · Take handwritten notes · Office;GNOME;GTK

## What it did in 40 seconds

Exit code: `None` (empty = still running when stopped)

**Windows**

- Crash report (808×651)

**DNS lookups**

- `glb-2a3c35-public-internal.githubapp.com`
- `hosted-compute-request-orchestrator-gccus02-02.githubapp.com`

**Outbound connections**

_none seen_

**Processes started**

- `$APPDIR/AppRun`
- `$APPDIR/AppRun.wrapped`
- `$APPDIR/usr/bin/xournalpp`
- `/usr/bin/bash`
- `/usr/bin/dbus-send`
- `/usr/bin/dirname`
- `/usr/bin/gsettings`
- `/usr/bin/readlink`

**Files written outside the app**

_none seen_

**Files deleted in home**

_none seen_

<details><summary>stderr (last 3 KB)</summary>

```

```
</details>

## Missing libraries

| Library | Needed by | On AppImage excludelist |
| --- | --- | --- |
| `libjack.so.0` | usr/lib/libportaudio.so.2 | yes, so the host must supply it |

## How to run it

**Ubuntu 24.04, Mint 22, Pop!\_OS (apt)**

```bash
sudo apt install libjack-jackd2-0
```
✅ Re-tested with this installed: `launched`, window Unsaved Document - Xournal++
<sub>packages resolved from the Ubuntu archive Contents index; baseline is ubuntu-24.04.5.1-desktop-amd64.manifest</sub>

![with the fix](remedy-screenshot.png)

**Nix, any distro (appimage-run)**

```bash
nix run nixpkgs#appimage-run -- ./xournalpp-1.3.8-x86_64.AppImage
```
- libjack.so.0 comes from libjack2, already in appimage-run's environment
<sub>20 of 20 libraries it links against found in appimage-run's environment (its 463-path closure)</sub>

**NixOS configuration**

```nix
programs.appimage = {
  enable = true;
  binfmt = true;
};
```
- then run ./xournalpp-1.3.8-x86\_64.AppImage directly
<sub>20 of 20 libraries it links against found in appimage-run's environment (its 463-path closure)</sub>

**Fedora (dnf)**

```bash
sudo dnf install jack-audio-connection-kit
```
<sub>queried in the fedora:latest container</sub>

**Arch, Manjaro (pacman)**

```bash
sudo pacman -S --needed jack2
```
<sub>queried in the archlinux:latest container</sub>

## Optional at runtime

While running, it also tried to load `libGLX.so.1` and didn't find it anywhere. If the app works, you only need these for optional features.

No distro we look at packages `libGLX.so.1`.

<sub>readelf DT\_NEEDED of every bundled x86-64 ELF, minus what the AppImage ships, minus what a stock Ubuntu 24.04 desktop has. Libraries loaded with dlopen() are not in it: optional\_at\_runtime has the ones the app looked for during the run.</sub>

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

syft 1.58.0 recognised no packages. Bundled libraries that carry no package metadata can't be identified, so they can't be matched against vulnerability databases either.

### Known vulnerabilities

_Skipped: no packages were recognised in this AppImage, so there was nothing to look up_

### ClamAV scan

ClamAV 1.5.5 (database 28224, Mon Dec 28 06:25:39 2026) scanned 739 files: no file matched a signature.

<sub>Signature scanners miss new malware and sometimes flag harmless files.</sub>

### VirusTotal

_Skipped: no VT\_API\_KEY secret is available to this run, so VirusTotal was not asked_

### Electron

_Skipped: not an Electron app (no Electron binary found)_

### setuid files and capabilities

- setuid/setgid files: none found
- Files with capabilities: none found

### Binary hardening

165 ELF files read.

| Protection | Files that have it |
| --- | --- |
| PIE (executables) | 100% (3 of 3) |
| RELRO | full 74% (123), partial 25% (42), none 0% (0) |
| Non-executable stack (NX) | 100% (165 of 165) |
| Stack canary | 93% (154 of 165) |
| FORTIFY (files that call fortifiable functions) | 70% (90 of 128) |

<details><summary>Files missing the most</summary>

- `usr/lib/libogg.so.0`: no FORTIFY, canary
- `usr/lib/libplc4.so`: no FORTIFY, canary
- `usr/lib/librsvg-2.so`: no FORTIFY, canary
- `usr/lib/librsvg-2.so.2`: no FORTIFY, canary
- `usr/lib/librsvg-2.so.2.48.0`: no FORTIFY, canary
- `usr/bin/xournalpp-thumbnailer`: no FORTIFY
- `usr/lib/gdk-pixbuf-2.0/2.10.0/loaders/libpixbufloader-bmp.so`: no FORTIFY
- `usr/lib/gdk-pixbuf-2.0/2.10.0/loaders/libpixbufloader-gif.so`: no FORTIFY
- `usr/lib/gdk-pixbuf-2.0/2.10.0/loaders/libpixbufloader-icns.so`: no FORTIFY
- `usr/lib/gdk-pixbuf-2.0/2.10.0/loaders/libpixbufloader-ico.so`: no FORTIFY

</details>

<sub>A missing canary or FORTIFY can be normal: a small library may have nothing to protect, and Rust and Go code doesn't use them.</sub>
