"""Which licences the app and the things bundled with it carry.

Sources, all inside the AppImage: the package list of the sbom check, Debian copyright files
(usr/share/doc/*/copyright), and LICENSE / COPYING files, also inside Electron's asar
archives. Free text is recognised by well-known phrases, so this is a reading aid, not legal
advice: a file can be misread, and libraries that ship without a licence text don't show up.

`strength` of a component: "strong" if everything recognised for it is GPL or AGPL, "mixed" if
GPL or AGPL comes with an exception or is one of several licences, else "none". Strong ones are
listed under `check` when the app's own licence is proprietary or unknown.
"""
import glob
import json
import os
import re

from checks._electron import asar_files, asars
from checks._files import inside, read, regular
from tyrekick.registry import Skip

NAME = "licences"
SCHEMA = 1
PHASE = "static"
REQUIRES = ["sbom"]
SECTION = "Packaging"
TITLE = "Licences"
ORDER = 55
SBOM = "sbom.cdx.json"
MAX_TEXT = 1024 * 1024
MAX_LISTED = 400

LICENCE_FILE = re.compile(r"(?i)^(licen[cs]es?|copying|unlicense)([._-][^/]*)?$")
NOT_TEXT = re.compile(r"(?i)\.(js|ts|py|pyc|json|png|svg|so|node|css|xml|qml)$")
GNU = re.compile(r"(?i)GNU (AFFERO |LESSER |LIBRARY |LIBRARY \(?OR LESSER\)? |LESSER \(?OR LIBRARY\)? )?(?:GENERAL )PUBLIC LICEN[CS]E")
COMMON = re.compile(r"common-licenses/(LGPL|GPL)(?:-(\d(?:\.\d)?))?")
EXCEPTION = re.compile(r"(?i)(runtime library|linking|special|classpath|font) exception")
PHRASES = [
    ("MIT", r"Permission is hereby granted, free of charge, to any person obtaining a copy of this software"),
    ("Apache-2.0", r"Apache License,? Version 2\.0|apache\.org/licenses/LICENSE-2\.0|common-licenses/Apache-2\.0"),
    ("MPL-2.0", r"Mozilla Public License,? (Version |v\.? ?)2\.0|common-licenses/MPL-2\.0"),
    ("MPL-1.1", r"Mozilla Public License,? Version 1\.1|common-licenses/MPL-1\.1"),
    ("ISC", r"Permission to use, copy, modify, and(/or)? distribute this software for any purpose with or without fee"),
    ("HPND", r"Permission to use, copy, modify, distribute, and sell this software"),
    ("Zlib", r"Altered source versions must be plainly marked"),
    ("OFL-1.1", r"SIL Open Font License"),
    ("CC0-1.0", r"CC0 1\.0 Universal|creativecommons\.org/publicdomain/zero"),
    ("BSL-1.0", r"Boost Software License"),
    ("OpenSSL", r"OpenSSL License"),
    ("Unlicense", r"This is free and unencumbered software released into the public domain"),
    ("Sleepycat", r"accompanied by information on how to obtain complete source code for the DB software"),
    ("FTL", r"FreeType Project LICENSE"),
]
PHRASES = [(name, re.compile("(?i)" + p)) for name, p in PHRASES]
# Debian's short names -> SPDX
SHORT = {"expat": "MIT", "mit/x11": "MIT", "bsd-3-clause": "BSD-3-Clause", "bsd-2-clause": "BSD-2-Clause", "bsd-3": "BSD-3-Clause", "bsd-2": "BSD-2-Clause", "zlib": "Zlib", "apache-2": "Apache-2.0",
         "zlib/libpng": "Zlib", "boost-1.0": "BSL-1.0", "public-domain": "public-domain"}
STRONG = re.compile(r"^A?GPL")
CLOSED = re.compile(r"(?i)proprietary|^unlicensed$|^see licen[cs]e|^LicenseRef|all rights reserved|commercial|eula")


def gnu_name(family, version, later):
    version = f"{version}.0" if re.fullmatch(r"\d", version or "") else version
    return f"{family}-{version}{'-or-later' if later else ''}" if version else family


def recognise(text):
    """Set of licence names whose wording appears in a licence or copyright text."""
    text = re.sub(r"[\s*#%;/]*\s[\s*#%;/]*", " ", text)
    found = set()
    head = GNU.search(text[:300])
    marks = [head] if head and head.group(0).isupper() else list(GNU.finditer(text))   # a full GPL text cites its relatives
    for i, m in enumerate(marks):
        kind = (m.group(1) or "").upper()
        family = "AGPL" if "AFFERO" in kind else "LGPL" if kind else "GPL"
        # its version stands behind it ("..., version 2", "License 2") and before the next licence, or right in front
        after = text[m.end():min([m.end() + 300] + [x.start() for x in marks[i + 1:i + 2]])]
        version = re.match(r"[ ,(]*v?(\d(?:\.\d)?)\b", after) or re.search(r"(?i)\bversions? (\d(?:\.\d)?)\b", after) \
            or re.search(r"(?i)\bversion (\d(?:\.\d)?)(?: or later| only)? of the $", text[max(0, m.start() - 40):m.start()])
        later = bool(re.search(r"(?i)any later version|or later|or newer|or \(at your option\)", after)) and m is not head
        found.add(gnu_name(family, version.group(1) if version else None, later))
    if not any("GPL" in x for x in found):
        found |= {gnu_name(m.group(1), m.group(2), False) for m in COMMON.finditer(text)}
    # "GPL" next to "GPL-2.0-or-later" is the same licence mentioned without its version
    found -= {f for f in ("GPL", "LGPL", "AGPL") if any(x.startswith(f + "-") for x in found)}
    if EXCEPTION.search(text):
        found = {f"{x} WITH exception" if STRONG.match(x) else x for x in found}
    found |= {name for name, pattern in PHRASES if pattern.search(text)}
    if re.search(r"(?i)Redistributions? (of|in) source code must retain", text):
        found.add("BSD-3-Clause" if re.search(r"(?i)neither the names? of|may not be used to endorse|contributors may not", text) else "BSD-2-Clause")
    return found


def spdx(name):
    """One Debian or SPDX licence name, tidied."""
    name = " ".join(name.split()).strip(" ,.()")
    if name.lower() in SHORT:
        return SHORT[name.lower()]
    m = re.fullmatch(r"(?i)(A?GPL|LGPL)-?v?(\d(?:\.\d)?)(\.0)?(\+|-only|-or-later)?( with .*exception.*)?", name)
    if m:
        base = gnu_name(m.group(1).upper(), m.group(2), m.group(4) in ("+", "-or-later"))
        return base + ("-only" if m.group(4) == "-only" else "") + (" WITH exception" if m.group(5) else "")
    return name[:80]


def split_names(expression):
    """The licences in "GPL-2+ or MIT", "(MIT AND Zlib)"..."""
    return {spdx(x) for x in re.split(r"(?i)\s+(?:and/or|and|or)\s+|,\s+|\s*\|\s*", expression) if x.strip(" ,.()")}


def debian(text):
    """(licences of the package, licences of other parts) from a Debian copyright file."""
    if not re.search(r"(?im)^Format:\s*\S*copyright-format|^Format-Specification:", text[:2000]):
        return recognise(text), set()
    main, other = set(), set()
    for stanza in re.split(r"\n\s*\n", text):
        files = re.search(r"(?m)^Files:\s*((?:.*)(?:\n[ \t].*)*)", stanza)
        name = re.search(r"(?m)^License:[ \t]*(.+)$", stanza)
        if files and name:
            globs = files.group(1).split()
            if "*" in globs:
                main |= split_names(name.group(1))
            elif not all(g.startswith("debian/") for g in globs):
                other |= split_names(name.group(1))
    return main or other, other


def strength(names, others=()):
    if not any(STRONG.match(n) for n in names):
        return "none"
    pure = all(STRONG.match(n) and "exception" not in n for n in names)
    return "strong" if pure and not any(o.startswith("LGPL") for o in others) else "mixed"


def row(name, names, source, others=()):
    return {"name": name[:200], "licences": sorted(names)[:20], "source": source[:300], "strength": strength(names, others)}


def text_at(root, path):
    real = inside(root, path)
    return read(real, MAX_TEXT).decode("utf-8", "replace") if real else ""


def app_manifests(root):
    """(where, package.json) of the Electron app itself."""
    for p in asars(root):
        try:
            for name, blob in asar_files(p, lambda x: x == "package.json", max_file=MAX_TEXT):
                yield os.path.relpath(p, root) + "/" + name, json.loads(blob)
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            continue
    p = "resources/app/package.json"
    try:
        yield p, json.loads(text_at(root, os.path.join(root, p)) or "{}")
    except ValueError:
        return


def own_licence(root):
    """{licence, kind, source}: what the app says about itself."""
    def found(licence, source):
        return {"licence": licence[:200], "kind": "proprietary" if CLOSED.search(licence) else "stated", "source": source[:300]}
    here = glob.escape(root)
    for p in sorted(glob.glob(f"{here}/usr/share/metainfo/*.xml") + glob.glob(f"{here}/usr/share/appdata/*.xml")):
        m = re.search(r"<project_license>\s*([^<]+?)\s*</project_license>", text_at(root, p))
        if m:
            return found(m.group(1), os.path.relpath(p, root))
    for where, manifest in app_manifests(root):
        licence = manifest.get("license") if isinstance(manifest, dict) else None
        if isinstance(licence, str) and licence.strip():
            return found(licence.strip(), where)
    for p in sorted(os.listdir(root)):
        if LICENCE_FILE.match(p) and not re.search(r"(?i)chromium|electron", p):
            names = recognise(text_at(root, os.path.join(root, p)))
            if names:
                return found(" / ".join(sorted(names)), p)
    return {"licence": None, "kind": "unknown", "source": None}


def from_sbom(path):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        bom = json.load(f)
    for c in bom.get("components") or []:
        names = set()
        for x in c.get("licenses") or []:
            lic = x.get("license") or {}
            names |= split_names(str(x.get("expression") or lic.get("id") or lic.get("name") or ""))
        if names and c.get("type") != "file" and c.get("name"):
            yield row(f"{c['name']} {c.get('version') or ''}".strip(), names, "package list")


def from_files(root):
    """(components, files that were too big or not recognised)"""
    rows, unread = [], []

    def add(name, names, where, others=()):
        if names:
            rows.append(row(name, names, where, others))
        else:
            unread.append(where[:300])
    for path, rel, size in regular(root):
        folder, base = os.path.split(rel)
        if re.fullmatch(r"(usr/)?share/doc/[^/]+", folder) and base == "copyright":
            names, others = debian(read(path, MAX_TEXT).decode("utf-8", "replace"))
            add(os.path.basename(folder), names, rel, others)
        elif LICENCE_FILE.match(base) and not NOT_TEXT.search(base):
            names = recognise(read(path, MAX_TEXT).decode("utf-8", "replace")) if size <= MAX_TEXT else set()
            add(rel, names, rel)
    for p in asars(root):
        where = os.path.relpath(p, root)
        try:
            for name, blob in asar_files(p, lambda x: LICENCE_FILE.match(os.path.basename(x)) and not NOT_TEXT.search(x), max_file=MAX_TEXT):
                add(f"{where}/{name}", recognise(blob.decode("utf-8", "replace")), f"{where}/{name}")
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            unread.append(where[:300])
    return rows, unread


def summarise(app, rows, unread):
    counts = {}
    for r in rows:
        for name in r["licences"]:
            counts[name] = counts.get(name, 0) + 1
    closed = app["kind"] != "stated"
    return {
        "app": app, "component_count": len(rows), "licences": dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:100]),
        "components": rows[:MAX_LISTED],
        "check": [r for r in rows if r["strength"] == "strong"][:50] if closed else [],
        "mixed": [r["name"] for r in rows if r["strength"] == "mixed"][:50] if closed else [],
        "not_recognised": sorted(unread)[:50], "not_recognised_count": len(unread),
    }


def run(ctx):
    if ctx.root is None:
        raise Skip("the squashfs could not be unpacked")
    rows, unread = from_files(ctx.root)
    rows += from_sbom(ctx.path(SBOM)) if ctx.evidence else []
    return summarise(own_licence(ctx.root), sorted(rows, key=lambda r: (r["name"], r["source"])), unread)


def render(data, md, record):
    app, n = data["app"], data["component_count"]
    if app["kind"] == "unknown":
        out = ["- The app doesn't say which licence it has"]
    else:
        out = [f"- The app: {'proprietary, ' if app['kind'] == 'proprietary' else ''}`{md.html(app['licence'])}` "
               f"(from `{md.html(app['source'])}`)"]
    names = sorted(data["licences"].items(), key=lambda kv: (-kv[1], kv[0]))
    out.append(f"- Bundled with it: {n} licence statement{'' if n == 1 else 's'} recognised"
               + (": " + ", ".join(f"{md.e(k)} ({v})" for k, v in names[:12]) if names else "")
               + (f" and {len(names) - 12} more licences" if len(names) > 12 else ""))
    if data["not_recognised_count"]:
        out.append(f"- Licence files we couldn't make sense of: {data['not_recognised_count']}, such as "
                   + ", ".join(f"`{md.html(x)}`" for x in sorted(data["not_recognised"])[:3]))
    if app["kind"] != "stated":
        if data["check"]:
            out.append("- 🔎 Worth a check: GPL or AGPL parts in an app whose own licence is "
                       + ("proprietary" if app["kind"] == "proprietary" else "unknown") + ". That can be fine, for example for a separate program")
            out += [f"  - `{md.html(r['name'])}`: {md.e(', '.join(r['licences']))}" for r in data["check"][:15]]
        else:
            out.append("- No part was recognised as purely GPL or AGPL")
        if data["mixed"]:
            out.append("- GPL or AGPL with an exception, or as one of several licences: " + ", ".join(f"`{md.html(x)}`" for x in sorted(data["mixed"])[:15]))
    out += ["", "<details><summary>All of them</summary>", ""]
    out += [f"- `{md.html(r['name'])}`: {md.e(', '.join(r['licences']))}" for r in sorted(data["components"], key=lambda r: r["name"])[:150]]
    if n > 150:
        out.append(f"- and {n - 150} more in `report.json`")
    return out + ["", "</details>", "", "<sub>Read from licence texts by their wording. Libraries bundled without one are not listed.</sub>", ""]
