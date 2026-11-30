#!/usr/bin/env python3
"""Copy one sandbox result into results/<slug>/ and render its page.

Runs in the `publish` job, which has write access. The artifact came from a VM that
ran hostile code, so it is treated as untrusted DATA: only report.json and
screenshot.png are accepted, both are size- and format-checked, and every string is
escaped before it lands in Markdown. Nothing from the artifact is executed.

usage: publish.py <artifact-dir> <slug>
"""
import html
import json
import os
import re
import shutil
import sys

SRC, SLUG = sys.argv[1], sys.argv[2]
if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", SLUG):
    sys.exit(f"bad slug {SLUG!r}")
DEST = os.path.join("results", SLUG)
os.makedirs(DEST, exist_ok=True)

rp = os.path.join(SRC, "report.json")
if os.path.getsize(rp) > 512 * 1024:
    sys.exit("report.json too large")
report = json.load(open(rp, encoding="utf-8"))
if report.get("slug") != SLUG:
    sys.exit("report slug mismatch")

shot = os.path.join(SRC, "screenshot.png")
has_shot = False
if os.path.exists(shot) and os.path.getsize(shot) < 8 * 1024 * 1024:
    with open(shot, "rb") as f:
        if f.read(8) == b"\x89PNG\r\n\x1a\n":
            shutil.copyfile(shot, os.path.join(DEST, "screenshot.png"))
            has_shot = True

with open(os.path.join(DEST, "report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)


def e(s):
    """Escape untrusted text for inline Markdown."""
    s = str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_\[\]|])", r"\\\1", s)


def bullets(items, empty="none seen"):
    items = items or []
    return "\n".join(f"- `{html.escape(str(i))}`" for i in items) if items else f"_{empty}_"


st, dy = report.get("static", {}), report.get("dynamic", {})
icon = {"launched": "✅", "crashed": "❌", "error-dialog": "❌"}.get(report.get("verdict"), "⚠️")
name = st.get("desktop_entry", {}).get("Name") or SLUG
mb = (st.get("size_bytes") or 0) / 1e6

lines = [
    f"# {e(name)}",
    "",
    f"**Verdict:** {icon} `{e(report.get('verdict'))}` · tested {e(report.get('tested_at'))} · "
    f"[run log]({report.get('runner', {}).get('run_url', '')})",
    "",
]
if has_shot:
    lines += ["![screenshot](screenshot.png)", ""]
lines += [
    "## The file",
    "",
    f"- Source: `{html.escape(str(report.get('source_url')))}`",
    f"- Size: {mb:.1f} MB · AppImage type {e(st.get('appimage_type'))} · sha256 `{e(st.get('sha256'))}`",
    f"- Unpacked: {e(st.get('file_count'))} files, {(st.get('unpacked_bytes') or 0) / 1e6:.1f} MB",
    f"- AppRun: {e(st.get('apprun'))} · Electron: {e(st.get('electron'))} · AppStream metadata: {e(st.get('appstream'))}",
    f"- Needs glibc ≥ {e(st.get('min_glibc'))}",
    f"- Desktop entry: {e(' · '.join(str(v) for k, v in (st.get('desktop_entry') or {}).items() if k in ('Name', 'Comment', 'Categories')))}",
    "",
    f"## What it did in {e(dy.get('observed_seconds'))} seconds",
    "",
    f"Exit code: `{e(dy.get('exit_code'))}` (empty = still running when stopped)"
    + (f" · launched with `{e(dy.get('extra_args'))}`" if dy.get("extra_args") else ""),
    "",
    "**Windows**",
    "",
    "\n".join(f"- {e(w['title'])} ({w['width']}×{w['height']})" for w in dy.get("windows", [])) or "_no window appeared_",
    "",
    "**DNS lookups**", "", bullets(dy.get("dns_lookups")), "",
    "**Outbound connections**", "", bullets(dy.get("outbound_connections")), "",
    "**Processes started**", "", bullets(dy.get("processes_started")), "",
    "**Files written outside the app**", "", bullets(dy.get("files_written")), "",
    "**Files deleted in home**", "", bullets(dy.get("files_deleted")), "",
    "<details><summary>stderr (last 3 KB)</summary>", "", "```",
    (dy.get("stderr_tail") or "").replace("```", "ˋˋˋ"),
    "```", "</details>", "",
]
with open(os.path.join(DEST, "README.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print(f"published {DEST}")
