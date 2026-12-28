# Obsidian

**Verdict:** ✅ `launched` · version 1.16.2 · tested 2026-12-28T15:16:05Z · [run log](https://github.com/binary64/tyrekick/actions/runs/52323839224)

<sub>Analyser 4a6cedb (major 1) · ubuntu-24.04-xvfb · 3 records in [history.jsonl](history.jsonl) · [raw evidence](../../releases/tag/evidence-obsidian)</sub>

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

**DNS lookups**

- `glb-2a3c35-public-internal.githubapp.com`
- `hosted-compute-request-orchestrator-gccus02-02.githubapp.com`
- `raw.githubusercontent.com`
- `redirector.gvt1.com`
- `releases.obsidian.md`
- `rr3---sn-2onx5c-5x.gvt1.com`

**Outbound connections**

- `104.26.1.147:443`
- `185.199.110.133:443`
- `74.125.195.101:443`
- `74.125.5.3:443`

**Processes started**

- `$APPDIR/AppRun`
- `$APPDIR/obsidian`
- `/proc/self/exe`
- `/usr/bin/bash`

**Files written outside the app**

- `/var/cache/fontconfig/ (1 file)`
- `~/.cache/fontconfig/ (49 files)`
- `~/.cache/mesa_shader_cache/ (7 files)`
- `~/.config/obsidian/ (72 files)`
- `~/.fontconfig/4c599c202bc5c08e2d34565a40eac3b2-le64.cache-12`
- `~/.local/share/ (5 files)`

**Files deleted in home**

- `~/.cache/fontconfig/ (46 files)`
- `~/.config/obsidian/ (1 file)`
- `~/.local/share/ (2 files)`

<details><summary>stderr (last 3 KB)</summary>

```

```
</details>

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
