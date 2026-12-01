# Obsidian

**Verdict:** ✅ `launched` · tested 2026-12-01T05:40:05Z · [run log](https://github.com/binary64/tyrekick/actions/runs/46584402416)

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
- `hosted-compute-request-orchestrator-prod-iad-02.githubapp.com`
- `raw.githubusercontent.com`
- `redirector.gvt1.com`
- `releases.obsidian.md`
- `rr5---sn-2ovgq5-5q.gvt1.com`

**Outbound connections**

- `104.26.0.147:443`
- `173.194.193.102:443`
- `173.194.33.53:443`
- `185.199.111.133:443`

**Processes started**

- `$APPDIR/AppRun`
- `$APPDIR/obsidian`
- `/usr/bin/bash`

**Files written outside the app**

- `~/.cache/fontconfig/ (48 files)`
- `~/.cache/mesa_shader_cache/ (7 files)`
- `~/.config/obsidian/ (61 files)`
- `~/.local/share/ (5 files)`

**Files deleted in home**

- `~/.cache/fontconfig/ (48 files)`
- `~/.config/obsidian/ (1 file)`
- `~/.local/share/ (1 file)`

## Missing libraries

| Library | Needed by | On AppImage excludelist |
| --- | --- | --- |
| `libdbusmenu-gtk.so.4` | usr/lib/libappindicator.so.1 | no, it should be bundled |

## How to run it

**Nix, any distro (appimage-run)**

```bash
nix run nixpkgs#appimage-run -- ./Obsidian-1.15.1.AppImage
```
<sub>every library it needs is already in appimage-run's environment (checked against its 458-path closure)</sub>

**NixOS configuration**

```nix
programs.appimage = {
  enable = true;
  binfmt = true;
};
```
- then run ./Obsidian-1.15.1.AppImage directly
<sub>every library it needs is already in appimage-run's environment (checked against its 458-path closure)</sub>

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
