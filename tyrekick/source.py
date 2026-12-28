"""Where an app's AppImage comes from, and which versions exist.

apps/<slug>.yml is flat `key: value` YAML. Recognised keys:

  name:         display name (required)
  github:       owner/repo whose releases carry the AppImage
  asset:        regex for the release asset name (default: x86_64\\.AppImage$)
  asset_aarch64: regex for the ARM release asset; also runs the sandbox on an ARM runner (optional)
  prereleases:  true to include pre-releases (default false)
  tag_regex:    regex with one group extracting the version from the tag (default: strip a leading "v")
  url:          a fixed https AppImage URL instead of `github`
  version:      the version of that fixed URL (default "unversioned")
  homepage:     shown on the page

Unknown keys are kept (plug-ins may add their own, of their own); nested YAML is
not supported. Command line:

  python3 -m tyrekick.source resolve apps/x.yml [--version V] [--download]
  python3 -m tyrekick.source list apps/x.yml [--count N]
"""
import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request

DEFAULT_ASSET = r"x86_64\.AppImage$"
KEY = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
MACHINES = {62: "x86_64", 183: "aarch64", 3: "i386", 40: "armhf"}
MAX_BYTES = 2 * 1024 ** 3


def load_app(path):
    app = {}
    with open(path, encoding="utf-8") as f:
        for n, raw in enumerate(f, 1):
            line = raw.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if line[0] in " \t-":
                raise ValueError(f"{path}:{n}: only flat `key: value` lines are supported")
            key, sep, value = line.partition(":")
            key = key.strip()
            if not sep or not KEY.match(key):
                raise ValueError(f"{path}:{n}: bad key {key!r}")
            value = value.strip()
            if value[:1] == '"':
                value = json.loads(value)                 # double-quoted YAML ~ JSON string
            elif value[:1] == "'":
                value = value[1:-1].replace("''", "'")
            else:
                value = re.sub(r"\s+#.*$", "", value)     # trailing comment
                value = {"true": True, "false": False}.get(value, value)
            app[key] = value
    if not app.get("name"):
        raise ValueError(f"{path}: `name` is required")
    if bool(app.get("github")) == bool(app.get("url")):
        raise ValueError(f"{path}: give exactly one of `github` or `url`")
    if app.get("github") and not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", app["github"]):
        raise ValueError(f"{path}: bad github repo")
    if app.get("url") and not str(app["url"]).startswith("https://"):
        raise ValueError(f"{path}: url must be https")
    if app.get("asset_aarch64") and not app.get("github"):
        raise ValueError(f"{path}: asset_aarch64 needs `github` releases")
    return app


def _api(path):
    req = urllib.request.Request("https://api.github.com/" + path,
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "tyrekick"})
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")    # only ever sent to api.github.com
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def version_of(app, tag):
    rx = app.get("tag_regex")
    if rx:
        m = re.search(rx, tag)
        if not m:
            return None
        return m.group(1)
    return re.sub(r"^[vV](?=\d)", "", tag)


def releases(app, count=10):
    """Newest first: [{version, tag, url, asset, sha256 (from the API digest, may be None), published_at}]."""
    if app.get("url"):
        return [{"version": str(app.get("version") or "unversioned"), "tag": None, "url": app["url"],
                 "asset": app["url"].rsplit("/", 1)[-1], "sha256": None, "published_at": None}]
    pat = re.compile(app.get("asset") or DEFAULT_ASSET)
    out = []
    for page in range(1, 6):
        batch = _api(f"repos/{app['github']}/releases?per_page=30&page={page}")
        for rel in batch:
            if rel.get("draft") or (rel.get("prerelease") and app.get("prereleases") is not True):
                continue
            hits = sorted((a for a in rel.get("assets", []) if pat.search(a["name"])), key=lambda a: a["name"])
            version = version_of(app, rel["tag_name"])
            if not hits or not version:
                continue
            digest = hits[0].get("digest") or ""
            out.append({"version": version, "tag": rel["tag_name"], "url": hits[0]["browser_download_url"],
                        "asset": hits[0]["name"],
                        "sha256": digest[7:] if digest.startswith("sha256:") else None,
                        "published_at": rel.get("published_at")})
            if len(out) >= count:
                return out
        if len(batch) < 30:
            break
    return out


def resolve(app, version=None):
    rels = releases(app, count=1 if version is None else 150)
    for r in rels:
        if version is None or r["version"] == version or r["tag"] == version:
            return r
    raise LookupError(f"no release {version or '(latest)'} with a matching AppImage asset")


def download(url, dest=None):
    """Stream a download; return {sha256, size_bytes, arch}. Nothing is executed."""
    if not url.startswith("https://"):
        raise ValueError("https only")
    h, size, head = hashlib.sha256(), 0, b""
    req = urllib.request.Request(url, headers={"User-Agent": "tyrekick"})
    out = open(dest, "wb") if dest else None
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            for chunk in iter(lambda: r.read(1 << 20), b""):
                if len(head) < 20:
                    head += chunk[:20]
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError("file larger than 2 GiB")
                h.update(chunk)
                if out:
                    out.write(chunk)
    finally:
        if out:
            out.close()
    arch = None
    if head[:4] == b"\x7fELF":
        arch = MACHINES.get(int.from_bytes(head[18:20], "little" if head[5] == 1 else "big"), "unknown")
    return {"sha256": h.hexdigest(), "size_bytes": size, "arch": arch or "unknown"}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["resolve", "list"])
    p.add_argument("app")
    p.add_argument("--version")
    p.add_argument("--count", type=int, default=5)
    p.add_argument("--download", action="store_true", help="download and hash the file")
    a = p.parse_args(argv)
    app = load_app(a.app)
    if a.cmd == "list":
        print(json.dumps(releases(app, a.count), indent=2))
        return
    rel = resolve(app, a.version)
    if a.download:
        got = download(rel["url"])
        if rel["sha256"] and rel["sha256"] != got["sha256"]:
            sys.exit(f"sha256 mismatch: release says {rel['sha256']}, downloaded {got['sha256']}")
        rel.update(got)
    print(json.dumps(rel, indent=2))


if __name__ == "__main__":
    main()
