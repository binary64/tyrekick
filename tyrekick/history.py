"""Compare the records of one app: release diffs, first broken version, trends.

Works only from results/<slug>/history.jsonl. Nothing here knows a check by name: what to
compare and how to word it is in data/history-fields.json (docs/history.md), and everything a
check records that isn't listed there is still compared generically.

The app and the analyser both change over time, so a comparison is made per check, between the
two records that are most alike:

  same      both made by the same analyser commit
  major     different commits, same ANALYSER_MAJOR and same check schema (comparable by contract)
  differs   anything else. If some file was tested by both analysers, whatever changed on that
            file is put down to the analyser; if not, the change is reported as unclear.
"""
import json
import os
import re

from .canonical import canonical
from .registry import REPO

FIELDS_FILE = os.path.join(REPO, "data", "history-fields.json")
IDENTITY = ("id", "name", "soname", "host", "path", "file", "tool", "title")     # what names an object in a list
MISSING = object()


# ------------------------------------------------------------------ field definitions

class Field:
    """One line of data/history-fields.json. Path syntax, after the check's name:
    a.b nested keys, * every key ({key} in the label), x[] items of a list, x[].y that key of
    every item, x{} the keys of an object."""

    def __init__(self, spec):
        self.check, _, path = spec["path"].partition(".")
        self.path = path
        self.segments = path.split(".")
        self.label = spec["label"]
        self.good = spec.get("good")
        self.skip = spec.get("skip", [])
        self.bad_word = spec.get("bad_word", "broken")
        self.each_is_bad = spec.get("each_is_bad")
        self.unit = spec.get("unit")
        self.noise = spec.get("noise", 0)
        self.versions = spec.get("versions")
        self.strip = re.compile(spec["strip"]) if spec.get("strip") else None
        self.min_major = spec.get("min_major", 0)

    @property
    def is_set(self):
        return "[]" in self.path or "{}" in self.path

    def prefix(self):
        """Path segments this field accounts for, so the generic comparison leaves them out."""
        out = []
        for s in self.segments:
            out.append(re.sub(r"(\[\]|\{\})$", "", s))
            if s != out[-1]:
                break
        return tuple(out)


class Fields:
    def __init__(self, path=FIELDS_FILE):
        with open(path, encoding="utf-8") as f:
            spec = json.load(f)
        self.fields = [Field(s) for s in spec["fields"]]
        self.trends = spec["trends"]
        self.normalise = [(re.compile(a), b) for a, b in spec["normalise"]]
        self.ignore = {}
        for p in spec["ignore"]:
            check, _, rest = p.partition(".")
            self.ignore.setdefault(check, []).append(tuple(rest.split(".")))
        for f in self.fields:
            self.ignore.setdefault(f.check, []).append(f.prefix())

    def of(self, check):
        return [f for f in self.fields if f.check == check]

    def ignored(self, check, segments):
        return any(len(p) <= len(segments) and all(a in ("*", b) for a, b in zip(p, segments))
                   for p in self.ignore.get(check, []))

    def clean(self, text, strip=None):
        text = str(text)
        if strip:
            text = strip.sub("", text)
        for pattern, new in self.normalise:
            text = pattern.sub(new, text)
        return text


def walk(value, segments):
    """Yield (key matched by *, value) for a path; nothing if it isn't there."""
    if not segments:
        yield "", value
        return
    head, rest = segments[0], segments[1:]
    if not isinstance(value, dict):
        return
    if head == "*":
        for k in sorted(value):
            for _, v in walk(value[k], rest):
                yield k, v
    elif head.endswith("[]"):
        items = value.get(head[:-2])
        if isinstance(items, list):
            if rest:
                yield "", [v for i in items for _, v in walk(i, rest)]
            else:
                yield "", items
    elif head.endswith("{}"):
        items = value.get(head[:-2])
        if isinstance(items, dict):
            yield "", sorted(items)
    elif head in value:
        yield from walk(value[head], rest)


def read_field(field, data, defs):
    """{key: value}; a set of strings for list fields, {name: "versions"} for `versions` fields."""
    out = {}
    for key, value in walk(data, field.segments):
        if field.versions:
            name, version = field.versions
            found = {}
            for item in value:
                if isinstance(item, dict) and item.get(name):
                    found.setdefault(str(item[name]), set()).add(str(item.get(version) or "?"))
            out[key] = {n: ", ".join(sorted(v)) for n, v in found.items()}
        elif field.is_set:
            out[key] = {defs.clean(v if isinstance(v, str) else canonical_text(v), field.strip) for v in value if v is not None}
        else:
            out[key] = value
    return out


def canonical_text(value):
    return json.dumps(canonical(value), ensure_ascii=False, sort_keys=True)


# ------------------------------------------------------------------ versions and records

def data_of(record, check):
    """The data of a check that ran ok, else None. "record" is a pseudo-check for top-level fields."""
    if check == "record":
        return {"verdict": record.get("verdict"), "size_bytes": record.get("size_bytes")}
    env = (record.get("checks") or {}).get(check) or {}
    return env.get("data") if env.get("status") == "ok" and isinstance(env.get("data"), dict) else None


def schema_of(record, check):
    return None if check == "record" else record["checks"][check].get("schema")


class Version:
    """All records of one app version. If its file was replaced, only the newest file counts."""

    def __init__(self, name, records):
        self.name = name
        newest = max(records, key=lambda r: r["tested_at"])
        self.sha256 = newest["sha256"]
        self.replaced = len({r["sha256"] for r in records}) > 1
        self.records = sorted((r for r in records if r["sha256"] == self.sha256), key=lambda r: r["tested_at"])
        self.published = max((r["release_published_at"] for r in records if r.get("release_published_at")), default=None)
        self.first_tested = min(r["tested_at"] for r in records)

    @property
    def newest(self):
        """The newest record of a real run (a reanalysis lacks the checks that need their own VM)."""
        runs = [r for r in self.records if r.get("environment") != "reanalysis"]
        return (runs or self.records)[-1]

    def having(self, check):
        return [r for r in self.records if data_of(r, check) is not None]


def versions(history):
    """[Version], oldest release first. Re-running failed jobs of a workflow run appends a second
    record of the same test; the later one replaces the earlier."""
    tests, groups = {}, {}
    for r in history:
        if "checks" in r:
            tests[(r["app_version"], r["sha256"], r["run_id"], r["tested_at"], r["environment"], r["analyser_version"])] = r
    for r in tests.values():
        groups.setdefault(r["app_version"], []).append(r)
    return sorted((Version(n, rs) for n, rs in groups.items()), key=lambda v: (v.published or v.first_tested, v.first_tested))


def basis(a, b, check):
    if a["analyser_version"] == b["analyser_version"]:
        return "same"
    if a["analyser_major"] == b["analyser_major"] and schema_of(a, check) == schema_of(b, check):
        return "major"
    return "differs"


def pick_pair(va, vb, check):
    """(record of va, record of vb, basis), the most comparable pair, newest first; or None."""
    pairs = [(a, b, basis(a, b, check)) for a in va.having(check) for b in vb.having(check)]
    order = {"same": 2, "major": 1, "differs": 0}
    return max(pairs, key=lambda p: (order[p[2]], p[1]["tested_at"], p[0]["tested_at"]), default=None)


# ------------------------------------------------------------------ comparing

def differ(field, old, new):
    """The parts of a change, or None if there is none worth reporting.
    A field that one side doesn't have at all wasn't measured there, so that's no change."""
    if old is MISSING or new is MISSING or old == new:
        return None
    if field.versions:
        parts = {"added": sorted(f"{n} {new[n]}" for n in new.keys() - old.keys()),
                 "removed": sorted(f"{n} {old[n]}" for n in old.keys() - new.keys()),
                 "changed": sorted((n, old[n], new[n]) for n in old.keys() & new.keys() if old[n] != new[n])}
        return parts if any(parts.values()) else None
    if field.is_set:
        parts = {"added": sorted(new - old), "removed": sorted(old - new)}
        return parts if any(parts.values()) else None
    if old in field.skip or new in field.skip:
        return None
    if field.noise and number(old) and number(new) and abs(new - old) <= field.noise * max(abs(old), abs(new)):
        return None
    return {"old": old, "new": new}


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def compare_fields(ra, rb, check, defs):
    """{(field path, key): change} for the listed fields of one check."""
    out = {}
    da, db = data_of(ra, check), data_of(rb, check)
    for f in defs.of(check):
        if min(ra["analyser_major"], rb["analyser_major"]) < f.min_major:
            continue
        a, b = read_field(f, da, defs), read_field(f, db, defs)
        for key in sorted(set(a) | set(b)):
            parts = differ(f, a.get(key, MISSING), b.get(key, MISSING))
            if parts:
                out[(f.path, key)] = {"check": check, "label": f.label.replace("{key}", key), "unit": f.unit, **parts}
    return out


def flatten(value, defs, check, segments=()):
    """{path: scalar, or {item name: item} for a list} for everything not listed and not ignored."""
    if segments and defs.ignored(check, segments):
        return {}
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            out.update(flatten(v, defs, check, segments + (str(k),)))
        return out
    if isinstance(value, list):
        items = {}
        for v in value:
            name = next((v[k] for k in IDENTITY if v.get(k)), None) if isinstance(v, dict) else v
            if isinstance(v, dict):
                v = {k: x for k, x in v.items() if k != "rank"}
            items[defs.clean(name if name is not None else canonical_text(v))] = canonical_text(v) if isinstance(v, dict) else None
        return {segments: items}
    return {segments: value}


def compare_rest(ra, rb, check, defs):
    a, b = (flatten(data_of(r, check), defs, check) for r in (ra, rb))
    out = {}
    for path in sorted(set(a) | set(b)):
        old, new = a.get(path, MISSING), b.get(path, MISSING)
        if old == new:
            continue
        label = ".".join((check,) + path)
        if isinstance(old, dict) or isinstance(new, dict):
            old, new = (x if isinstance(x, dict) else {} for x in (old, new))
            parts = {"added": sorted(new.keys() - old.keys()), "removed": sorted(old.keys() - new.keys()),
                     "altered": sorted(k for k in old.keys() & new.keys() if old[k] != new[k])}
            if not any(parts.values()):
                continue
        else:
            parts = {"old": None if old is MISSING else old, "new": None if new is MISSING else new}
            if parts["old"] == parts["new"]:
                continue
        out[(".".join(path), "")] = {"check": check, "label": label, "unit": None, **parts}
    return out


def compare(ra, rb, check, defs):
    return compare_fields(ra, rb, check, defs), compare_rest(ra, rb, check, defs)


def calibration(all_versions, ra, rb, check, defs):
    """Fields that differ when one file is tested by both analysers, or None if no file was."""
    def kind(r):
        return r["analyser_major"], schema_of(r, check)
    for v in reversed(all_versions):
        old = [r for r in v.having(check) if kind(r) == kind(ra)]
        new = [r for r in v.having(check) if kind(r) == kind(rb)]
        if old and new:
            listed, rest = compare(old[-1], new[-1], check, defs)
            return set(listed) | set(rest)
    return None


def checks_in(*vs):
    return sorted({c for v in vs for r in v.records for c in r["checks"]})


def diff(all_versions, va, vb, defs):
    """What changed from va to vb:
    {app, analyser, unclear: [change], other: [change], not_compared: [check], bases: {basis: [check]}, pairs}"""
    out = {"from": va.name, "to": vb.name, "app": [], "analyser": [], "unclear": [], "other": [],
           "not_compared": [], "bases": {"same": [], "major": [], "differs": []}, "analysers": set()}
    order = {(f.check, f.path): i for i, f in enumerate(defs.fields)}
    for check in ["record", *checks_in(va, vb)]:
        pair = pick_pair(va, vb, check)
        if not pair:
            out["not_compared"].append(check)
            continue
        ra, rb, how = pair
        if check != "record":
            out["bases"][how].append(check)
            out["analysers"].add((ra["analyser_version"], rb["analyser_version"]))
        listed, rest = compare(ra, rb, check, defs)
        # the file's size can't depend on the analyser
        blame = calibration(all_versions, ra, rb, check, defs) if how == "differs" and (listed or rest) else set()
        for group, changes in (("app", listed), ("other", rest)):
            for key, change in changes.items():
                change["order"] = (order.get((check, key[0]), 999), key[1])
                if key[0] == "size_bytes" and check == "record" or blame is not None and key not in blame:
                    out[group].append(change)
                else:
                    out["unclear" if blame is None else "analyser"].append(change)
    for group in ("app", "analyser", "unclear", "other"):
        out[group].sort(key=lambda c: (c["order"], c["label"]))
    return out


def retest(version, defs):
    """What differs between the oldest and the newest test of the same file: analyser changes and chance.
    None if it was tested once."""
    changes, analysers = [], []
    for check in ["record", *checks_in(version)]:
        have = version.having(check)
        if len(have) > 1:
            changes += compare_fields(have[0], have[-1], check, defs).values()
    for r in version.records:
        if r["analyser_version"] not in analysers:
            analysers.append(r["analyser_version"])
    return {"tests": len(version.records), "analysers": analysers, "changes": changes} if len(version.records) > 1 else None


# ------------------------------------------------------------------ series and first broken version

def series(all_versions, check):
    """[(Version, record or None, comparable)]: one record per version, preferring the analyser
    major that covers most versions so the values can be compared."""
    cover = {}
    for v in all_versions:
        for m in {r["analyser_major"] for r in v.having(check)}:
            cover[m] = cover.get(m, 0) + 1
    major = max(cover, key=lambda m: (cover[m], m), default=None)
    out = []
    for v in all_versions:
        have = v.having(check)
        best = [r for r in have if r["analyser_major"] == major]
        out.append((v, (best or have or [None])[-1], bool(best)))
    return out


def bisect(all_versions, defs):
    """For every good/bad field: where it last flipped.
    [{label, word, state: bad | good, since, before, first, last, count, history: [(version, bad)], mixed}]
    Fields that were good in every version are left out."""
    out = []
    for f in defs.fields:
        if f.good is None and not f.each_is_bad:
            continue
        rows = [(v, r, ok) for v, r, ok in series(all_versions, f.check) if r and r["analyser_major"] >= f.min_major]
        values = [(v, read_field(f, data_of(r, f.check), defs), ok) for v, r, ok in rows]
        if f.each_is_bad:
            items = sorted({i for _, x, _ in values for i in x.get("", ())})
            timelines = [(f.each_is_bad.replace("{item}", i), [(v.name, i in x[""], ok) for v, x, ok in values if "" in x]) for i in items]
        else:
            keys = sorted({k for _, x, _ in values for k in x})
            timelines = [(f.label.replace("{key}", k),
                          [(v.name, x[k] not in f.good, ok) for v, x, ok in values if x.get(k) is not None and x[k] not in f.skip])
                         for k in keys]
        for label, line in timelines:
            if not any(bad for _, bad, _ in line):
                continue
            now, at = line[-1][1], len(line) - 1
            while at and line[at - 1][1] == now:
                at -= 1
            names = [v.name for v in all_versions]
            skipped = names[names.index(line[at - 1][0]) + 1:names.index(line[at][0])] if at else []
            started = None                                  # for something fixed: when had it broken?
            if not now:
                start = at - 1
                while start and line[start - 1][1]:
                    start -= 1
                started = {"since": line[start][0], "before": line[start - 1][0] if start else None}
            out.append({"label": label, "word": f.bad_word, "state": "bad" if now else "good", "since": line[at][0],
                        "before": line[at - 1][0] if at else None, "first": line[0][0], "last": line[-1][0],
                        "count": len(line), "unmeasured": skipped, "started": started,
                        "history": [(n, bad) for n, bad, _ in line], "mixed": not all(ok for _, _, ok in line)})
    return out


def explain(b):
    """A bisect result in words. Version numbers are safe text (tyrekick.record.safe_version)."""
    word, note = b["word"], ""
    if b["unmeasured"]:
        note += f"; not measured in between: {', '.join(b['unmeasured'])}"
    if b["mixed"]:
        note += "; measured with different analyser versions"
    if b["count"] == 1:
        return f"{word} in {b['last']}, the only version measured{note}"
    if b["before"] is None:
        return f"{word} in all {b['count']} versions measured ({b['first']} to {b['last']}), no good version on record{note}"
    if b["state"] == "bad":
        return f"{word} since {b['since']} (last good {b['before']}){note}"
    start = b["started"]
    was = f"{word} since {start['since']}, last good {start['before']}" if start["before"] else f"{word} from the first version measured, {start['since']}"
    return f"fixed in {b['since']} (last bad {b['before']}; {was}){note}"


def trend(all_versions, spec):
    """[(version name, value)] for one trend; versions without the measurement are left out."""
    out = {}
    for path in spec["from"]:
        check, _, rest = path.partition(".")
        for v, r, ok in series(all_versions, check):
            if r and v.name not in out:
                for _, value in walk(data_of(r, check), rest.split(".")):
                    if number(value):
                        out[v.name] = value
    return [(v.name, out[v.name]) for v in all_versions if v.name in out]


# ------------------------------------------------------------------ wording

def amount(value, unit):
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if unit == "bytes" and number(value):
        size = abs(value)
        return f"{value / 1e6:.1f} MB" if size >= 1e6 else f"{value / 1e3:.1f} kB" if size >= 1e3 else f"{value} bytes"
    if unit == "ms" and number(value):
        return f"{value / 1000:.1f} s" if value >= 1000 else f"{value} ms"
    return plain(value)


def plain(text, limit=160):
    """One line of printable text."""
    text = " ".join(re.sub(r"[\x00-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]", " ", str(text)).split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def describe(change, quote=str, limit=12):
    """One change as text. `quote` wraps every string that came from the app."""
    def some(items):
        text = ", ".join(quote(plain(i)) for i in items[:limit])
        return text + (f" and {len(items) - limit} more" if len(items) > limit else "")
    if "old" in change:
        old, new, unit = change["old"], change["new"], change["unit"]
        text = f"{quote(amount(old, unit))} → {quote(amount(new, unit))}"
        if unit == "bytes" and number(old) and number(new):
            text += f" ({'+' if new > old else '-'}{amount(abs(new - old), unit)}" + (f", {100 * (new - old) / old:+.1f}%)" if old else ")")
        return text
    parts = []
    if change.get("added"):
        parts.append("added " + some(change["added"]))
    if change.get("removed"):
        parts.append("removed " + some(change["removed"]))
    if change.get("changed"):
        rows = change["changed"]
        parts.append("changed " + ", ".join(f"{quote(plain(n))} {quote(plain(a))} → {quote(plain(b))}" for n, a, b in rows[:limit])
                     + (f" and {len(rows) - limit} more" if len(rows) > limit else ""))
    if change.get("altered"):
        parts.append("details differ for " + some(change["altered"]))
    return "; ".join(parts)


def app_name(all_versions, slug):
    for v in reversed(all_versions):
        for r in reversed(v.records):
            name = ((data_of(r, "static") or {}).get("desktop_entry") or {}).get("Name")
            if name:
                return plain(name, 60)
    return slug
