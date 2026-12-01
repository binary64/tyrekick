# Xournal++

**Verdict:** ❌ `error-dialog` · version 1.3.8 · tested 2026-12-01T07:25:14Z · [run log](https://github.com/binary64/tyrekick/actions/runs/46598160195)

<sub>Analyser d51e8e7 (major 1) · ubuntu-24.04-xvfb · 1 record in [history.jsonl](history.jsonl) · [raw evidence](../../releases/tag/evidence-xournalpp)</sub>

![screenshot](screenshot.png)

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

- `glb-p4a577-public-internal.githubapp.com`
- `hosted-compute-request-orchestrator-prod-eus-01.githubapp.com`

**Outbound connections**

_none seen_

**Processes started**

- `$APPDIR/AppRun`
- `$APPDIR/AppRun.wrapped`
- `$APPDIR/usr/bin/xournalpp`
- `/usr/bin/bash`
- `/usr/bin/cut`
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
<sub>20 of 20 libraries it links against found in appimage-run's environment (its 459-path closure)</sub>

**NixOS configuration**

```nix
programs.appimage = {
  enable = true;
  binfmt = true;
};
```
- then run ./xournalpp-1.3.8-x86\_64.AppImage directly
<sub>20 of 20 libraries it links against found in appimage-run's environment (its 459-path closure)</sub>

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

<sub>readelf DT\_NEEDED of every bundled x86-64 ELF, minus what the AppImage ships, minus what a stock Ubuntu 24.04 desktop has. Libraries loaded with dlopen() are not seen.</sub>
