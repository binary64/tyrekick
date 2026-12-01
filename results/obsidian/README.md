# Obsidian

**Verdict:** ✅ `launched` · version 1.15.1 · tested 2026-12-01T07:25:29Z · [run log](https://github.com/binary64/tyrekick/actions/runs/46598162938)

<sub>Analyser 9b05d06 (major 1) · ubuntu-24.04-xvfb · 1 record in [history.jsonl](history.jsonl) · [raw evidence](../../releases/tag/evidence-obsidian)</sub>

![screenshot](screenshot.png)

## The file

- Source: `https://github.com/obsidianmd/obsidian-releases/releases/download/v1.15.1/Obsidian-1.15.1.AppImage` (version 1.15.1)
- Size: 138.2 MB · AppImage type 2 · sha256 `515ff49bb263d08841069adc46002dae94562e5041fb7762b3a1dcb7be10a51a`
- Unpacked: 101 files, 356.5 MB
- AppRun: script · Electron: True · AppStream metadata: False
- Needs glibc ≥ 2.34
- Desktop entry: Obsidian · Obsidian · Office;

## What it did in 40 seconds

Exit code: `None` (empty = still running when stopped) · launched with `--no-sandbox`

**Windows**

- Obsidian (800×650)

**DNS lookups**

- `ip-10-0-141-145.ec2.internal`
- `raw.githubusercontent.com`
- `redirector.gvt1.com`
- `releases.obsidian.md`
- `rr1---sn-qjp5q5-54.gvt1.com`

**Outbound connections**

- `104.26.0.147:443`
- `185.199.109.133:443`
- `64.233.180.102:443`
- `74.125.155.33:443`

**Processes started**

- `$APPDIR/AppRun`
- `$APPDIR/obsidian`
- `/usr/bin/bash`

**Files written outside the app**

- `~/.cache/fontconfig/ (48 files)`
- `~/.cache/mesa_shader_cache/ (7 files)`
- `~/.config/obsidian/ (57 files)`
- `~/.local/share/ (5 files)`

**Files deleted in home**

- `~/.cache/fontconfig/ (48 files)`
- `~/.config/obsidian/ (1 file)`
- `~/.local/share/ (1 file)`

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
nix shell --impure --expr '(builtins.getFlake "nixpkgs").legacyPackages.${builtins.currentSystem}.appimage-run.override { extraPkgs = p: [ p.libdbusmenu ]; }' -c appimage-run ./Obsidian-1.15.1.AppImage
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
- then run ./Obsidian-1.15.1.AppImage directly
<sub>no nixpkgs package found for libdbusmenu-gtk.so.4; the expression evaluates against nixpkgs</sub>

**Fedora (dnf)**

```bash
sudo dnf install libdbusmenu-gtk2
```
<sub>queried in the fedora:latest container</sub>

<sub>readelf DT\_NEEDED of every bundled x86-64 ELF, minus what the AppImage ships, minus what a stock Ubuntu 24.04 desktop has. Libraries loaded with dlopen() are not seen.</sub>

<sub>Check `remedy`: skipped: the deps check suggested no apt packages</sub>
