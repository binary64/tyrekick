# Obsidian

**Verdict:** ✅ `launched` · version 1.16.2 · tested 2026-12-28T14:42:39Z · [run log](https://github.com/binary64/tyrekick/actions/runs/52317815720)

<sub>Analyser be099a5 (major 1) · ubuntu-24.04-xvfb · 2 records in [history.jsonl](history.jsonl) · [raw evidence](../../releases/tag/evidence-obsidian)</sub>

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

## What it did in 40 seconds

Exit code: `None` (empty = still running when stopped) · launched with `--no-sandbox`

**Windows**

- Obsidian (800×650)

**DNS lookups**

- `glb-p4a577-public-internal.githubapp.com`
- `hosted-compute-request-orchestrator-prod-eus-02.githubapp.com`
- `raw.githubusercontent.com`
- `redirector.gvt1.com`
- `releases.obsidian.md`
- `rr4---sn-o097znsz.gvt1.com`

**Outbound connections**

- `104.26.0.147:443`
- `142.251.214.46:443`
- `185.199.111.133:443`
- `74.125.166.233:443`

**Processes started**

- `$APPDIR/AppRun`
- `$APPDIR/obsidian`
- `/usr/bin/bash`

**Files written outside the app**

- `/var/cache/fontconfig/ (3 files)`
- `~/.cache/fontconfig/ (51 files)`
- `~/.cache/mesa_shader_cache/ (7 files)`
- `~/.config/obsidian/ (72 files)`
- `~/.fontconfig/32b6488e5b8292a2e95c79d947e009e8-le64.cache-12`
- `~/.fontconfig/c855463f699352c367813e37f3f70ea7-le64.cache-12`
- `~/.fontconfig/fe547fea3a41b43a38975d292a2b19c7-le64.cache-12`
- `~/.local/share/ (5 files)`

**Files deleted in home**

- `~/.cache/fontconfig/ (40 files)`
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
