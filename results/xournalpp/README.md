# Xournal++

**Verdict:** ❌ `error-dialog` · version 1.3.8 · tested 2026-12-28T17:29:54Z · [run log](https://github.com/binary64/tyrekick/actions/runs/52347897399)

<sub>Analyser 458a190 (major 2) · ubuntu-24.04-xvfb · 9 records in [history.jsonl](history.jsonl) · [changes between versions](HISTORY.md) · [raw evidence](../../releases/tag/evidence-xournalpp)</sub>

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

## Behaviour

Measured in short runs nobody touched, on a machine without a GPU.

### Start-up, memory and CPU

| | |
| --- | --- |
| First window after | **0.5 s** (Unsaved Document - Xournal++) |
| Peak memory | **137 MB** resident, 91 MB with shared memory counted once |
| CPU time | 0.4 s in 40 s |
| Processes | up to 3 |

<sub>One launch of the unpacked app with an empty home folder, on a 4-core GitHub runner without a GPU, checked every 100 ms. Unpacking or mounting the AppImage is not included, and its files were already in the disk cache. The missing libraries were installed first (libjack-jackd2-0).</sub>

### Network

From the re-test with libjack-jackd2-0 installed, because the app didn't start properly without.

It contacted nobody during the run.

<sub>Packets sent by the app's own user account; the test machine's traffic is not included. Names come from TLS, HTTP or DNS; for QUIC only from DNS. Tracker list: The Block List Project, tracking v2026.10.26. A server on it isn't proof of tracking.</sub>

### Without a network

✅ Starts offline: Unsaved Document - Xournal++

<sub>First start with an empty home folder and no network interface. The missing libraries were installed first (libjack-jackd2-0).</sub>

### What it leaves behind

From the re-test with libjack-jackd2-0 installed, because the app didn't start properly without.

1 new file in 4 new folders, 10.4 kB.

| Where | Files | Size |
| --- | --: | --: |
| `~/.config/xournalpp` | 1 | 10.4 kB |

To remove it all, **including your settings and anything the app keeps there**, close the app, leave out anything another program of yours also uses, and run:

```bash
rm -rf -- ~/'.config/xournalpp'
```

<sub>From one short run nobody touched, ended by force, so temporary files it would tidy up on a normal exit are included. Use may create more.</sub>

### Accessibility

- Registers with the accessibility bus (gtk): 576 elements
- **70%** of buttons, menu items, fields and other controls have a name (247 of 351)

| Control | With a name |
| --- | --- |
| check menu item | 23 of 23 |
| combo box | 1 of 1 |
| menu | 21 of 22 |
| menu item | 77 of 77 |
| push button | 7 of 55 |
| radio button | 7 of 7 |
| radio menu item | 82 of 82 |
| slider | 0 of 1 |
| spin button | 0 of 1 |
| toggle button | 29 of 82 |

<sub>First screen only, read over AT-SPI. A name can still be a bad name. The missing libraries were installed first (libjack-jackd2-0).</sub>

### On a 2x (HiDPI) screen

| 1x | 2x |
| --- | --- |
| ![at 1x](screenshot.png) | ![at 2x](screenshot-2x.png) |

<sub>1x is the main test. 2x is a separate launch on a 2560×1600 screen; sharp text and the same layout mean it scales, tiny or blurry means it doesn't. The missing libraries were installed first (libjack-jackd2-0).</sub>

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

## Packaging

How the AppImage is put together, read from the file without running it.

### Packaging tool

- Runtime: type2-runtime (the current static one), build `75849dc`
- Made with: appimagetool (digest written into the runtime), linuxdeploy (AppRun says so), linuxdeploy-plugin-gettext (file in apprun-hooks), linuxdeploy-plugin-gtk (file in apprun-hooks)
- Desktop file keys: `X-AppImage-Version=1.3.8`

### Desktop integration

- Desktop file `com.github.xournalpp.xournalpp.desktop`: ✅ desktop-file-validate: no problems
- ✅ Icon `com.github.xournalpp.xournalpp` in the hicolor theme: SVG
- ✅ `.DirIcon` (the file manager thumbnail): SVG
- AppStream metadata `usr/share/metainfo/com.github.xournalpp.xournalpp.appdata.xml`: ✅ appstreamcli: 2 notes
  - info: com.github.xournalpp.xournalpp:47: developer-name-tag-deprecated
  - info: com.github.xournalpp.xournalpp:~: developer-info-missing

### Update information

- Update information: `gh-releases-zsync|xournalpp|xournalpp|latest|xournalpp-*x86_64.AppImage.zsync`
- ✅ The `.zsync` file it points to exists (release v1.3.8)
  - `https://github.com/xournalpp/xournalpp/releases/download/v1.3.8/xournalpp-1.3.8-x86_64.AppImage.zsync`

### What takes up the space

144.7 MB in 739 files, unpacked.

| Component | Size | Share |
| --- | ---: | ---: |
| GTK and GNOME libraries | 61.7 MB | 42.6% |
| Other libraries | 40.2 MB | 27.8% |
| ICU data and libraries | 31.7 MB | 21.9% |
| The app itself and everything else | 7.0 MB | 4.9% |
| Translations | 2.6 MB | 1.8% |
| Icons, docs and other shared data | 1.5 MB | 1.0% |

What could go (estimates, unpacked):

- Duplicate files: 29.0 MB in 28 groups; the image already stores identical files once, so the download wouldn't shrink
- Debug information and symbol tables (`strip`): 0.0 kB
- Translations other than English: 2.6 MB

<details><summary>Largest duplicates</summary>

- 3 × 11.0 MB: `usr/lib/librsvg-2.so`, `usr/lib/librsvg-2.so.2`, `usr/lib/librsvg-2.so.2.48.0`
- 3 × 2.0 MB: `usr/lib/libgio-2.0.so`, `usr/lib/libgio-2.0.so.0`, `usr/lib/libgio-2.0.so.0.7200.4`
- 3 × 0.4 MB: `usr/lib/libpango-1.0.so`, `usr/lib/libpango-1.0.so.0`, `usr/lib/libpango-1.0.so.0.5000.6`
- 3 × 0.4 MB: `usr/lib/libgobject-2.0.so`, `usr/lib/libgobject-2.0.so.0`, `usr/lib/libgobject-2.0.so.0.7200.4`
- 3 × 0.2 MB: `usr/lib/libgdk_pixbuf-2.0.so`, `usr/lib/libgdk_pixbuf-2.0.so.0`, `usr/lib/libgdk_pixbuf-2.0.so.0.4200.8`
- 3 × 0.1 MB: `usr/lib/libpangoft2-1.0.so`, `usr/lib/libpangoft2-1.0.so.0`, `usr/lib/libpangoft2-1.0.so.0.5000.6`
- 4 × 0.1 MB: `usr/share/doc/libgssapi-krb5-2/copyright`, `usr/share/doc/libk5crypto3/copyright`, `usr/share/doc/libkrb5-3/copyright`, `usr/share/doc/libkrb5support0/copyright`
- 3 × 0.1 MB: `usr/lib/libpangocairo-1.0.so`, `usr/lib/libpangocairo-1.0.so.0`, `usr/lib/libpangocairo-1.0.so.0.5000.6`
- 3 × 0.1 MB: `usr/share/doc/libpango-1.0-0/copyright`, `usr/share/doc/libpangocairo-1.0-0/copyright`, `usr/share/doc/libpangoft2-1.0-0/copyright`
- 11 × 4.2 kB: `usr/share/icons/hicolor/scalable/mimetypes/application-x-xojpp.svg`, `usr/share/icons/hicolor/scalable/mimetypes/application-x-xopp.svg`, `usr/share/icons/hicolor/scalable/mimetypes/application-x-xopt.svg`, `usr/share/icons/hicolor/scalable/mimetypes/gnome-mime-application-x-xopp.svg`, `usr/share/icons/hicolor/scalable/mimetypes/gnome-mime-application-x-xopt.svg`

</details>

### Licences

- The app: `GPL-2.0` (from `usr/share/metainfo/com.github.xournalpp.xournalpp.appdata.xml`)
- Bundled with it: 97 licence statements recognised: MIT (30), BSD-3-Clause (24), LGPL-2.1-or-later (18), GPL-2.0-or-later (15), HPND (13), LGPL-2.0-or-later (12), GPL-2.0 (5), GPL-2.0 WITH exception (5), GPL-2.0-or-later WITH exception (5), ISC (5), Apache-2.0 (4), GPL-3.0 (4) and 20 more licences

<details><summary>All of them</summary>

- `libatk-bridge2.0-0`: LGPL-2.0-or-later
- `libatk1.0-0`: LGPL-2.0-or-later
- `libatspi2.0-0`: LGPL-2.0-or-later
- `libavahi-client3`: BSD-3-Clause, GPL-2.0, LGPL-2.0-or-later
- `libavahi-common3`: BSD-3-Clause, GPL-2.0, LGPL-2.0-or-later
- `libblkid1`: GPL-2.0-or-later
- `libbrotli1`: MIT
- `libbsd0`: BSD-3-Clause
- `libcairo-gobject2`: HPND, LGPL-2.1, MPL-1.1
- `libcairo2`: HPND, LGPL-2.1, MPL-1.1
- `libcolord2`: GPL-2.0-or-later
- `libcups2`: Apache-2.0-with-GPL2-LGPL2-Exception
- `libdatrie1`: LGPL-2.1-or-later
- `libdb5.3`: BSD-3-Clause, Sleepycat
- `libdeflate0`: MIT
- `libepoxy0`: MIT
- `libfcitx-gclient1`: GPL-2.0-or-later
- `libfcitx-utils0`: GPL-2.0-or-later
- `libfcitx5gclient2`: LGPL-2.1-or-later
- `libffi8`: GPL-2.0-or-later, MIT
- `libflac8`: GPL-2.0-or-later, LGPL-2.1-or-later
- `libgcin`: LGPL-2.1
- `libgcroots0`: BSD-3-Clause
- `libgcrypt20`: BSD-3-Clause, GPL-2.0 WITH exception, GPL-2.0-or-later WITH exception, LGPL-2.1-or-later, MIT
- `libgdk-pixbuf-2.0-0`: CC0-1.0, LGPL-2.0-or-later, LGPL-2.1-or-later
- `libglib2.0-0`: GPL-2.0-or-later, LGPL-2.0-or-later, MIT
- `libgnutls30`: Apache-2.0, BSD-3-Clause, GPL-2.0-or-later, GPL-3.0, GPL-3.0-or-later, ISC, LGPL-2.1, LGPL-2.1-or-later, LGPL-3.0-or-later, MIT
- `libgraphite2-3`: GPL-2.0-or-later, LGPL-2.1-or-later, MPL-1.1
- `libgssapi-krb5-2`: BSD-3-Clause, GPL-2.0 WITH exception, GPL-2.0-or-later WITH exception, ISC, MIT
- `libgtk-3-0`: LGPL-2.0-or-later, LGPL-2.1-or-later, MIT
- `libgtksourceview-4-0`: LGPL-2.1-or-later
- `libhogweed6`: GPL-2.0-or-later, LGPL-3.0-or-later
- `libibus-1.0-5`: LGPL-2.1-or-later
- `libicu70`: MIT
- `libidn2-0`: GPL-3.0-or-later
- `libjbig0`: GPL-2.0-or-later
- `libjpeg-turbo8`: JPEG
- `libk5crypto3`: BSD-3-Clause, GPL-2.0 WITH exception, GPL-2.0-or-later WITH exception, ISC, MIT
- `libkrb5-3`: BSD-3-Clause, GPL-2.0 WITH exception, GPL-2.0-or-later WITH exception, ISC, MIT
- `libkrb5support0`: BSD-3-Clause, GPL-2.0 WITH exception, GPL-2.0-or-later WITH exception, ISC, MIT
- `liblcms2-2`: MIT
- `liblua5.3-0`: MIT
- `liblz4-1`: BSD-2-Clause
- `libmd0`: BSD-3-Clause
- `libmount1`: GPL-2.0-or-later
- `libnettle8`: GPL-2.0-or-later, LGPL-3.0-or-later
- `libnspr4`: MPL-2.0
- `libnss3`: MPL-2.0
- `libogg0`: BSD-3-Clause
- `libopenjp2-7`: BSD-2-Clause, BSD-3-Clause, LIBPNG, LIBTIFF, LIBTIFF-GLARSON, LIBTIFF-PIXAR, MIT, Zlib, public-domain
- `libopus0`: BSD-3-Clause
- `libp11-kit0`: BSD-3-Clause
- `libpango-1.0-0`: LGPL-2.0-or-later, LGPL-2.1-or-later
- `libpangocairo-1.0-0`: LGPL-2.0-or-later, LGPL-2.1-or-later
- `libpangoft2-1.0-0`: LGPL-2.0-or-later, LGPL-2.1-or-later
- `libpcre2-8-0`: BSD-3-Clause
- `libpixman-1-0`: MIT
- `libpng16-16`: libpng
- `libpoppler-glib8`: GPL-2.0, GPL-3.0
- `libpoppler118`: GPL-2.0, GPL-3.0
- `libportaudio2`: MIT
- `libportaudiocpp0`: MIT
- `libqpdf28`: Apache-2.0, MIT
- `librsvg2-2`: LGPL-2.0-or-later
- `libsndfile1`: LGPL-2.1-or-later
- `libssl3`: Apache-2.0
- `libsystemd0`: LGPL-2.1-or-later
- `libtasn1-6`: GPL-3.0, GPL-3.0-or-later, LGPL-2.1-or-later
- `libthai0`: LGPL-2.1-or-later
- `libtiff5`: Hylafax
- `libudev1`: LGPL-2.1-or-later
- `libuim-scm0`: BSD-3-Clause
- `libuim8`: BSD-3-Clause
- `libunistring2`: GPL-2.0-or-later, LGPL-3.0-or-later
- `libvorbis0a`: BSD-3-Clause
- `libvorbisenc2`: BSD-3-Clause
- `libwayland-cursor0`: MIT
- `libwayland-egl1`: MIT
- `libwebp7`: Apache-2.0, BSD-3-Clause
- `libxau6`: HPND
- `libxcb-render0`: MIT
- `libxcb-shm0`: MIT
- `libxcomposite1`: HPND, MIT
- `libxcursor1`: HPND
- `libxdamage1`: HPND
- `libxdmcp6`: HPND
- `libxext6`: HPND, MIT
- `libxfixes3`: HPND, MIT
- `libxi6`: HPND, MIT
- `libxinerama1`: HPND, MIT
- `libxkbcommon0`: MIT
- `libxml2`: MIT-1
- `libxrandr2`: HPND
- `libxrender1`: HPND
- `libzip4`: BSD-3-Clause, GPL
- `libzstd1`: BSD-3-Clause, GPL-2.0
- `xournalpp`: GPL-2.0-or-later

</details>

<sub>Read from licence texts by their wording. Libraries bundled without one are not listed.</sub>

### Development leftovers

| Leftover | Files | Size | For example |
| --- | ---: | ---: | --- |
| Static libraries (`.a`) | 1 | 0.1 MB | `usr/lib/gdk-pixbuf-2.0/2.10.0/loaders/io-wmf.a` |

None found: programs and libraries with debug information; programs and libraries with a symbol table (not stripped); C and C++ headers; Python bytecode (`.pyc`); test folders; Git data.

### Bundled libraries

135 libraries, versions as in their file names.

<details><summary>List</summary>

- `libFLAC` 8
- `libFcitx5GClient` 2
- `libXau` 6
- `libXcomposite` 1
- `libXcursor` 1
- `libXdamage` 1
- `libXdmcp` 6
- `libXext` 6
- `libXfixes` 3
- `libXi` 6
- `libXinerama` 1
- `libXrandr` 2
- `libXrender` 1
- `libatk-1.0` 0
- `libatk-bridge-2.0` 0
- `libatspi` 0
- `libavahi-client` 3
- `libavahi-common` 3
- `libblkid` 1
- `libbrotlicommon` 1
- `libbrotlidec` 1
- `libbsd` 0
- `libbz2` 1.0
- `libcairo` 2
- `libcairo-gobject` 2
- `libcap` 2
- `libcolord` 2
- `libcrypto` 3
- `libcups` 2
- `libdatrie` 1
- `libdb` 5.3
- `libdbus-1` 3
- `libdeflate` 0
- `libepoxy` 0
- `libfcitx-gclient` 1
- `libfcitx-utils` 0
- `libffi` 8
- `libgcin-im-client` 1
- `libgcroots` 0
- `libgcrypt` 20
- `libgdk-3` 0
- `libgdk_pixbuf` 2.0
- `libgdk_pixbuf-2.0` 0.4200.8
- `libgio` 2.0
- `libgio-2.0` 0.7200.4
- `libglib-2.0` 0
- `libgmodule-2.0` 0
- `libgnutls` 30
- `libgobject` 2.0
- `libgobject-2.0` 0.7200.4
- `libgraphite2` 3
- `libgssapi_krb5` 2
- `libgtk-3` 0
- `libgtksourceview-4` 0
- `libhogweed` 6
- `libibus-1.0` 5
- `libicudata` 70
- `libicuuc` 70
- `libidn2` 0
- `libjbig` 0
- `libjpeg` 8
- `libk5crypto` 3
- `libkeyutils` 1
- `libkrb5` 3
- `libkrb5support` 0
- `liblcms2` 2
- `liblua5.3` 0
- `liblz4` 1
- `liblzma` 5
- `libmd` 0
- `libmount` 1
- `libnettle` 8
- `libnspr4`
- `libnss3`
- `libnssutil3`
- `libogg` 0
- `libopenjp2` 7
- `libopus` 0
- `libp11-kit` 0
- `libpango` 1.0
- `libpango-1.0` 0.5000.6
- `libpangocairo` 1.0
- `libpangocairo-1.0` 0.5000.6
- `libpangoft2` 1.0
- `libpangoft2-1.0` 0.5000.6
- `libpcre` 3
- `libpcre2-8` 0
- `libpixbufloader-ani`
- `libpixbufloader-bmp`
- `libpixbufloader-gif`
- `libpixbufloader-icns`
- `libpixbufloader-ico`
- `libpixbufloader-pnm`
- `libpixbufloader-qtif`
- `libpixbufloader-svg`
- `libpixbufloader-tga`
- `libpixbufloader-tiff`
- `libpixbufloader-xbm`
- `libpixbufloader-xpm`
- `libpixman-1` 0
- `libplc4`
- `libplds4`
- `libpng16` 16
- `libpoppler` 118
- `libpoppler-glib` 8
- `libportaudio` 2
- `libportaudiocpp` 0
- `libprintbackend-cups`
- `libprintbackend-file`
- `libprintbackend-lpr`
- `libprintbackend-test`
- `libqpdf` 28
- `librsvg-2` 2.48.0
- `libselinux` 1
- `libsmime3`
- `libsndfile` 1
- `libsystemd` 0
- `libtasn1` 6
- `libthai` 0
- `libtiff` 5
- `libudev` 1
- `libuim` 8
- `libuim-scm` 0
- `libunistring` 2
- `libvorbis` 0
- `libvorbisenc` 2
- `libwayland-cursor` 0
- `libwayland-egl` 1
- `libwebp` 7
- `libxcb-render` 0
- `libxcb-shm` 0
- `libxkbcommon` 0
- `libxml2` 2
- `libzip` 4
- `libzstd` 1

</details>

## Badges

[![Launches on Ubuntu 24.04](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fxournalpp%2Flaunches.json)](https://binary64.github.io/tyrekick/results/xournalpp/) [![Launches on n of 6 distros](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fxournalpp%2Fdistros.json)](https://binary64.github.io/tyrekick/results/xournalpp/) [![Known vulnerabilities](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fxournalpp%2Fcves.json)](https://binary64.github.io/tyrekick/results/xournalpp/) [![AppImage size](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fxournalpp%2Fsize.json)](https://binary64.github.io/tyrekick/results/xournalpp/)

<details><summary>For your README</summary>

```markdown
[![Launches on Ubuntu 24.04](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fxournalpp%2Flaunches.json)](https://binary64.github.io/tyrekick/results/xournalpp/)
[![Launches on n of 6 distros](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fxournalpp%2Fdistros.json)](https://binary64.github.io/tyrekick/results/xournalpp/)
[![Known vulnerabilities](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fxournalpp%2Fcves.json)](https://binary64.github.io/tyrekick/results/xournalpp/)
[![AppImage size](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fbinary64%2Ftyrekick%2Fmain%2Fbadges%2Fxournalpp%2Fsize.json)](https://binary64.github.io/tyrekick/results/xournalpp/)
```

They follow the newest version tested on the main branch, and work once the app is merged there.

</details>
