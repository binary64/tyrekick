# Obsidian

**Verdict:** ✅ `launched` · tested 2026-12-01T05:55:46Z · [run log](https://github.com/binary64/tyrekick/actions/runs/46586411740)

![screenshot](screenshot.png)

## The file

- Source: `https://github.com/obsidianmd/obsidian-releases/releases/download/v1.15.1/Obsidian-1.15.1.AppImage`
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

- `glb-2a3c35-public-internal.githubapp.com`
- `hosted-compute-watchdog-gccus02-02.githubapp.com`
- `raw.githubusercontent.com`
- `redirector.gvt1.com`
- `releases.obsidian.md`
- `rr4---sn-vgqsrnsy.gvt1.com`

**Outbound connections**

- `104.26.0.147:443`
- `142.250.217.110:443`
- `173.194.55.9:443`
- `185.199.109.133:443`

**Processes started**

- `$APPDIR/AppRun`
- `$APPDIR/obsidian`
- `/proc/self/exe`
- `/usr/bin/bash`

**Files written outside the app**

- `~/.cache/fontconfig/ (48 files)`
- `~/.cache/mesa_shader_cache/ (7 files)`
- `~/.config/obsidian/ (61 files)`
- `~/.local/share/ (5 files)`

**Files deleted in home**

- `~/.cache/fontconfig/ (48 files)`
- `~/.config/obsidian/ (1 file)`
- `~/.local/share/ (2 files)`

## Missing libraries

| Library | Needed by | On AppImage excludelist |
| --- | --- | --- |
| `libdbusmenu-gtk.so.4` | usr/lib/libappindicator.so.1 | no, it should be bundled |

Not in Nix's appimage-run environment: `libdbusmenu-glib.so.4`

## How to run it

**Nix, any distro (appimage-run)**

```bash
nix shell --impure --expr '(builtins.getFlake "nixpkgs").legacyPackages.${builtins.currentSystem}.appimage-run.override { extraPkgs = p: [ p.libdbusmenu ]; }' -c appimage-run ./Obsidian-1.15.1.AppImage
```
<sub>the expression evaluates against nixpkgs</sub>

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
<sub>the expression evaluates against nixpkgs</sub>

**Fedora (dnf)**

```bash
sudo dnf install libdbusmenu-gtk2
```
<sub>queried in a fedora:latest container</sub>

<sub>readelf DT\_NEEDED of every bundled x86-64 ELF, minus what the AppImage ships, minus what a stock Ubuntu 24.04 desktop has. Libraries loaded with dlopen() are not seen.</sub>

<details><summary>stderr (last 3 KB)</summary>

```

```
</details>
