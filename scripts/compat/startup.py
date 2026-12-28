#!/usr/bin/env python3
"""Watch one launch: when does each window appear, how much memory and CPU does it take?

usage: startup.py <cgroup> <exec-time-file> <seconds>    (as root, prints JSON)

Every 100 ms: list the visible windows, add up the memory of the processes in the cgroup.
CPU time comes from the cgroup, so processes that lived for a moment count too. The time
the app was started is written to <exec-time-file> right before exec of AppRun.
"""
import json
import os
import re
import subprocess
import sys
import time

cgroup, exec_file, seconds = sys.argv[1], sys.argv[2], float(sys.argv[3])
POLL = 0.1
PAGE = os.sysconf("SC_PAGE_SIZE")
HARNESS = {"sudo", "dbus-run-sessio", "dbus-daemon"}      # ours, not the app's


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def xdotool(*args):
    try:
        return subprocess.run(["xdotool", *args], capture_output=True, text=True, errors="replace", timeout=5).stdout
    except subprocess.TimeoutExpired:
        return ""


def cpu_seconds():
    m = re.search(r"^usage_usec (\d+)", read(f"{cgroup}/cpu.stat"), re.M)
    return int(m.group(1)) / 1e6 if m else None


start_cpu = cpu_seconds() or 0
windows = {}
peak = {"rss": 0, "pss": 0, "processes": 0}
exec_time, first_seen, tick, samples = None, time.time(), 0, 0
while True:
    began = time.time()
    if exec_time is None:
        text = read(exec_file).strip()
        if re.fullmatch(r"\d{9,11}\.\d{1,9}", text) and abs(float(text) - began) < 5:
            exec_time = float(text)
    if began - (exec_time or first_seen + 10) > seconds:
        break
    for w in xdotool("search", "--onlyvisible", "--name", ".").split():
        if w in windows:
            continue
        g = dict(re.findall(r"(WIDTH|HEIGHT)=(\d+)", xdotool("getwindowgeometry", "--shell", w)))
        width, height = int(g.get("WIDTH", 0)), int(g.get("HEIGHT", 0))
        if width * height >= 100 * 100:                   # same rule as checks/dynamic.py
            windows[w] = {"at": began, "title": xdotool("getwindowname", w).strip()[:200], "width": width, "height": height}
    pids = [p for p in read(f"{cgroup}/cgroup.procs").split() if read(f"/proc/{p}/comm").strip() not in HARNESS]
    rss = sum(int((read(f"/proc/{p}/statm").split() + ["0", "0"])[1]) for p in pids) * PAGE
    peak["rss"], peak["processes"] = max(peak["rss"], rss), max(peak["processes"], len(pids))
    if tick % 10 == 0:                                    # slower to read, so once a second
        pss = sum(int(m.group(1)) for p in pids if (m := re.search(r"^Pss:\s+(\d+)", read(f"/proc/{p}/smaps_rollup"), re.M)))
        peak["pss"] = max(peak["pss"], pss * 1024)
    tick += 1
    samples += bool(pids)
    time.sleep(max(0, POLL - (time.time() - began)))

zero = exec_time or first_seen
print(json.dumps({
    "started": exec_time is not None,
    "windows": [{**{k: v for k, v in w.items() if k != "at"}, "ms": round((w["at"] - zero) * 1000)}
                for w in sorted(windows.values(), key=lambda w: w["at"])][:20],
    "peak_rss_bytes": peak["rss"], "peak_pss_bytes": peak["pss"], "peak_processes": peak["processes"],
    "cpu_seconds": round((cpu_seconds() or 0) - start_cpu, 2), "cpus": os.cpu_count(), "samples": samples}))
