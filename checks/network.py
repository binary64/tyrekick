"""Which servers did the app contact, and are any of them known trackers?

Reads the packet capture of the app's own user (see checks/_net.py), so the runner's
traffic to GitHub and Azure is not in it. Tracker names come from a pinned, bundled copy of
an open blocklist (data/trackers.json says which release; scripts/update-trackers.py).
"""
import gzip
import json
import os

from checks import _net
from checks._launch import at_work
from tyrekick.registry import REPO, Skip

NAME = "network"
SCHEMA = 1
PHASE = "evidence"
SECTION = "Behaviour"
TITLE = "Network"
ORDER = 22

LIST = os.path.join(REPO, "data", "trackers.txt.gz")
LIST_INFO = os.path.join(REPO, "data", "trackers.json")


def load_trackers():
    with gzip.open(LIST, "rt", encoding="ascii") as f:
        return set(f.read().split())


def tracker(host, listed):
    """The list entry that covers this host (itself or a parent domain), or None."""
    parts = (host or "").split(".")
    return next((d for d in (".".join(parts[i:]) for i in range(len(parts) - 1)) if d in listed), None)


def run(ctx):
    if not ctx.has("run.json"):
        raise Skip("no run evidence (the app was not run)")
    traffic = _net.app_traffic(ctx)
    if traffic is None:
        raise Skip("no packet capture")
    listed = load_trackers()
    with open(LIST_INFO, encoding="utf-8") as f:
        info = json.load(f)
    grouped, requests = {}, set()
    for f in traffic["flows"]:
        key = (f["host"] or f["address"], f["port"], f["protocol"])
        d = grouped.setdefault(key, {
            "host": f["host"], "address": None if f["host"] else f["address"], "name_from": f["host_from"],
            "port": f["port"], "transport": f["transport"], "protocol": f["protocol"],
            "scope": _net.scope(f["address"]), "tracker": tracker(f["host"], listed), "connections": 0})
        d["connections"] += 1
        requests |= {(m, h or f["host"] or f["address"], p) for m, h, p in f["requests"]}
    destinations = [grouped[k] for k in sorted(grouped, key=str)]
    names = traffic["dns_names"]
    return {
        "attribution": traffic["attribution"],
        "destinations": destinations[:100],
        "destination_count": len(destinations),
        "http_requests": [{"method": m, "host": h, "path": p} for m, h, p in sorted(requests)][:50],
        "dns_names": names[:100],
        "trackers": sorted({n for n in names + [d["host"] for d in destinations] if n and tracker(n, listed)})[:100],
        "tracker_list": {"name": info["name"], "version": info["version"]},
    }


def render(data, md, record):
    data, about = at_work(NAME, data, record, md)
    dest, trackers = data["destinations"], set(data["trackers"])
    names = {d["host"] for d in dest}
    if not dest and not data["dns_names"]:
        out = ["It contacted nobody during the run."]
    else:
        out = []
        if dest:
            out += ["| Server | Port | Protocol | On the tracker list |", "| --- | --- | --- | --- |"]
            for d in sorted(dest, key=lambda d: (d["scope"], d["host"] or d["address"])):
                where = f"`{md.html(d['host'] or d['address'])}`" + (" (local network)" if d["scope"] == "local network" else "")
                out.append(f"| {where} | {int(d['port'])} | {md.e(d['protocol'])} | {'⚠️ yes' if d['tracker'] else 'no'} |")
        only_asked = [n for n in data["dns_names"] if n not in names]
        if only_asked:
            out += ["", "Looked up, but no connection was matched to the name: "
                    + ", ".join(f"`{md.html(n)}`{' ⚠️ tracker list' if n in trackers else ''}" for n in only_asked)]
        if data["http_requests"]:
            out += ["", "⚠️ Sent without encryption (plain HTTP):", ""]
            out += [f"- `{md.html(r['method'])} http://{md.html(r['host'])}{md.html(r['path'])}`" for r in data["http_requests"]]
    if about:
        out = [about, "", *out]
    how = ("Packets sent by the app's own user account; the test machine's traffic is not included."
           if data["attribution"] == "uid" else
           "Matched through the app's connect() calls; older runs have no separate capture.")
    lst = data["tracker_list"]
    return [*out, "", f"<sub>{how} Names come from TLS, HTTP or DNS; for QUIC only from DNS. Tracker list: "
            f"{md.e(lst['name'])} {md.e(lst['version'])}. A server on it isn't proof of tracking.</sub>", ""]
