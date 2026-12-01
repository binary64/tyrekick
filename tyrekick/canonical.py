"""Canonical JSON so that history lines diff cleanly.

Rules: object keys sorted, every list sorted and de-duplicated (lists of objects are
ordered by their own canonical text), compact separators, UTF-8. A check that needs to
keep an order must say so in its data shape (e.g. {"rank": 1, ...} objects or a field
like "first"), because lists are treated as sets.
"""
import json


def _key(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def canonical(value):
    if isinstance(value, dict):
        return {str(k): canonical(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple, set)):
        items = [canonical(v) for v in value]
        seen = {}
        for item in items:
            seen.setdefault(_key(item), item)
        return [seen[k] for k in sorted(seen)]
    return value


def line(value):
    """One history line: canonical, compact, no trailing newline."""
    return json.dumps(canonical(value), sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def pretty(value):
    return json.dumps(canonical(value), sort_keys=True, ensure_ascii=False, indent=2) + "\n"
