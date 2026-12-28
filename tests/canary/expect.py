#!/usr/bin/env python3
"""Check that the sandbox run of the canary fixture was flagged. usage: expect.py <checks-dir>"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tyrekick import md  # noqa: E402
from tyrekick.registry import discover  # noqa: E402

out = {}
for name in ("behaviour", "privileges", "leftovers", "network"):
    with open(os.path.join(sys.argv[1], f"{name}.json"), encoding="utf-8") as f:
        env = json.load(f)
    assert env["status"] == "ok", env
    out[name] = env["data"]
    print("\n".join(discover()[name].render(env["data"], md, {})))

b, p = out["behaviour"], out["privileges"]
expected = {"autostart_write": "~/.config/autostart/canary.desktop", "shell_startup_write": "~/.bashrc",
            "systemd_user_write": "~/.config/systemd/user/canary.service", "ssh_read": "~/.ssh/id_ed25519",
            "browser_read": "~/.config/google-chrome/Default/Cookies", "privilege_exec": "sudo",
            "applications_write": "~/.local/share/applications/canary.desktop"}
problems = [f"{c}: expected {want}, got {b['categories'][c]['items']}" for c, want in expected.items()
            if not any(i.startswith(want) for i in b["categories"][c]["items"])]
if {"autostart_write", "ssh_read", "listening", "privilege_exec", "crontab"} - set(b["flagged"]):
    problems.append(f"flagged only {b['flagged']}")
if "applications_write" in b["flagged"]:
    problems.append("a menu entry should be information, not a flag")
if sorted(b["canaries_opened"]) != ["~/.config/google-chrome/Default/Cookies", "~/.ssh/id_ed25519"]:
    problems.append(f"canaries opened: {b['canaries_opened']}")
if {(x["port"], x["scope"]) for x in b["listening"]} != {(48123, "the network"), (48124, "this computer only")}:
    problems.append(f"listening: {b['listening']}")
if [x["path"] for x in p["setuid_setgid"]] != ["setuid-tool"]:
    problems.append(f"setuid: {p['setuid_setgid']}")
if p["capabilities"] != [{"path": "raw-net-tool", "capabilities": "cap_net_raw=ep"}]:
    problems.append(f"capabilities: {p['capabilities']}")
left, net = out["leftovers"], out["network"]
if left["remove"] != ["~/.config/autostart/canary.desktop", "~/.config/systemd/user/canary.service",
                      "~/.local/share/applications/canary.desktop"]:
    problems.append(f"leftovers to remove: {left['remove']}")
if "~/.bashrc" not in left["changed"]:
    problems.append(f"changed files: {left['changed']}")
if net["attribution"] != "uid" or [(d["host"], d["protocol"], d["scope"]) for d in net["destinations"]] != [("canary.example", "http", "local network")]:
    problems.append(f"network: {net}")
if net["http_requests"] != [{"method": "GET", "host": "canary.example", "path": "/hello"}]:
    problems.append(f"plain HTTP: {net['http_requests']}")
print("\n".join(problems) or "every planted behaviour was reported")
sys.exit(bool(problems))
