"""Embedded AppImage signature, signing key history, and checksums published with the release.

A `job` check (check-security.yml, never runs the app): it asks the GitHub API for the
release's files. The signature is a detached OpenPGP signature in the runtime's .sha256_sig
section; the public key travels in .sig_key. So "valid" only means the file wasn't changed
after it was signed with that key. It doesn't say who owns the key, which is why the
fingerprint is compared with earlier versions in history.jsonl.
"""
import base64
import hashlib
import json
import os
import re
import struct
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request

from tyrekick.record import read_history
from tyrekick.registry import REPO, Skip

NAME = "signature"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-security.yml"
SECTION = "Security"
TITLE = "Signature and checksum"
ORDER = 41

RELEASE_URL = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/releases/download/([^/]+)/([^/?#]+)$")
SUM_ASSET = re.compile(r"(?i)sha-?_?(256|512)|checksum|digest|^latest-linux[a-z0-9-]*\.ya?ml$")
SIG_ASSET = re.compile(r"(?i)\.(asc|sig|minisig|sigstore|sigstore\.json|pem|bundle)$")
MAX_SUMS = 1024 * 1024


# ------------------------------------------------------------------ embedded signature

def sections(path, names):
    """{name: (offset, size)} of ELF sections in the AppImage runtime."""
    with open(path, "rb") as f:
        head = f.read(64)
        if head[:4] != b"\x7fELF" or head[5] != 1:
            raise Skip("not a little-endian ELF AppImage")
        if head[4] == 2:
            shoff, (entsize, count, strndx) = struct.unpack("<Q", head[0x28:0x30])[0], struct.unpack("<HHH", head[0x3A:0x40])
            pick, fmt = slice(0, 40), "<IIQQQQ"
        else:
            shoff, (entsize, count, strndx) = struct.unpack("<I", head[0x20:0x24])[0], struct.unpack("<HHH", head[0x2E:0x34])
            pick, fmt = slice(0, 24), "<IIIIII"
        f.seek(shoff)
        table = f.read(entsize * count)
        rows = [struct.unpack(fmt, table[i * entsize:][pick]) for i in range(count)]
        if strndx >= len(rows):
            return {}
        f.seek(rows[strndx][4])
        strings = f.read(min(rows[strndx][5], 1 << 20))
    out = {}
    for row in rows:
        name = strings[row[0]:].split(b"\0", 1)[0].decode("ascii", "replace")
        if name in names:
            out[name] = (row[4], row[5])
    return out


def digest_without(path, holes):
    """sha256 of the file with the given (offset, size) ranges read as zeros."""
    h, pos = hashlib.sha256(), 0
    with open(path, "rb") as f:
        for start, size in sorted(holes):
            while pos < start:
                chunk = f.read(min(1 << 20, start - pos))
                if not chunk:
                    return h.hexdigest()
                h.update(chunk)
                pos += len(chunk)
            h.update(bytes(size))
            pos += size
            f.seek(pos)
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gpg_verify(signature, key, messages):
    """Try the signature over each message: {valid, fingerprint, note}."""
    with tempfile.TemporaryDirectory(prefix="tk-gpg.") as home:
        os.chmod(home, 0o700)
        base = ["gpg", "--homedir", home, "--batch", "--no-tty", "--status-fd", "1"]

        def write(name, data):
            p = os.path.join(home, name)
            with open(p, "wb") as f:
                f.write(data)
            return p
        sig = write("sig", signature)
        if not key:
            return {"valid": None, "fingerprint": None, "note": "signed, but the file doesn't carry the public key"}
        imported = subprocess.run([*base, "--import", write("key", key)], capture_output=True, text=True, errors="replace", timeout=60)
        if "IMPORT_OK" not in imported.stdout:
            return {"valid": None, "fingerprint": None, "note": "the embedded public key can't be read"}
        note = "the signature doesn't match the file"
        for message in messages:
            out = subprocess.run([*base, "--verify", sig, write("msg", message)],
                                 capture_output=True, text=True, errors="replace", timeout=60).stdout
            m = re.search(r"^\[GNUPG:\] VALIDSIG ([0-9A-F]{40,64}) .*?([0-9A-F]{40,64})?$", out, re.M)
            if m:
                extra = [w for tag, w in (("EXPKEYSIG", "the key has expired"), ("REVKEYSIG", "the key is revoked"),
                                          ("EXPSIG", "the signature has expired")) if f"] {tag} " in out]
                return {"valid": "REVKEYSIG" not in out, "fingerprint": m.group(2) or m.group(1),
                        "note": "; ".join(extra) or None}
            if "] ERRSIG " in out or "] NODATA " in out:
                note = "the signature can't be checked with the embedded key"
        return {"valid": False, "fingerprint": None, "note": note}


def embedded(path):
    found = sections(path, (".sha256_sig", ".sig_key", ".digest_md5"))

    def content(name):
        if name not in found:
            return b""
        with open(path, "rb") as f:
            f.seek(found[name][0])
            return f.read(min(found[name][1], 1 << 20)).strip(b"\0")
    signature = content(".sha256_sig")
    if not signature:
        return {"signed": False, "valid": None, "fingerprint": None, "note": None}
    # What is signed is the file's sha256 as hex text, taken while these sections were still
    # empty. Whether .digest_md5 was already filled in depends on the appimagetool version.
    sig_holes = [found[n] for n in (".sha256_sig", ".sig_key") if n in found]
    variants = [sig_holes] + ([sig_holes + [found[".digest_md5"]]] if ".digest_md5" in found else [])
    messages = [d.encode() + end for d in dict.fromkeys(digest_without(path, v) for v in variants) for end in (b"", b"\n")]
    return {"signed": True, **gpg_verify(signature, content(".sig_key"), messages)}


# ------------------------------------------------------------------ key history

def key_history(sig, history, sha256, published_at):
    """Compare with the version released before this one (or, without dates, tested before it)."""
    earlier = []
    for i, rec in enumerate(history):
        env = (rec.get("checks") or {}).get(NAME) or {}
        when = rec.get("release_published_at")
        if env.get("status") != "ok" or rec.get("sha256") == sha256 or (published_at and when and when >= published_at):
            continue
        earlier.append((when or "", i, rec.get("app_version"), env["data"].get("embedded") or {}))
    if not earlier:
        return {"status": "no-earlier-version", "previous_version": None, "previous_fingerprint": None}
    _, _, version, old = max(earlier, key=lambda x: x[:2])
    was, now = (old.get("signed"), old.get("fingerprint")), (sig["signed"], sig["fingerprint"])
    if was == now:
        status = "same-key" if sig["fingerprint"] else "still-unsigned" if not sig["signed"] else "unknown"
    elif not old.get("signed"):
        status = "newly-signed"
    elif not sig["signed"]:
        status = "signature-dropped"
    else:
        status = "key-changed" if old.get("fingerprint") and sig["fingerprint"] else "unknown"
    return {"status": status, "previous_version": version, "previous_fingerprint": old.get("fingerprint")}


# ------------------------------------------------------------------ published checksums

def claims(text, filename, dedicated=False):
    """[(algorithm, hex)] that a checksum file states for `filename`.

    Understands sha256sum/sha512sum and BSD style lines, a file holding just a hash
    (`dedicated`: the asset is named after our file), and electron-builder's latest-linux.yml."""
    out = set()
    for raw in text.splitlines():
        words = [os.path.basename(w) for w in re.split(r"[\s*()=|`\"',<>]+", raw) if w]
        hashes = [w.lower() for w in words if re.fullmatch(r"[0-9a-fA-F]{64}|[0-9a-fA-F]{128}", w)]
        names = [w for w in words if w.lower() not in hashes]
        if hashes and (filename in names or (dedicated and not any("." in w for w in names))):
            out |= {("sha256" if len(h) == 64 else "sha512", h) for h in hashes}
    for name, b64 in re.findall(r"(?:url|path):\s*[\"']?([^\s\"']+)[\"']?\s+sha512:\s*[\"']?([A-Za-z0-9+/=]{88})", text):
        if urllib.parse.unquote(os.path.basename(name)) == filename:
            out.add(("sha512", base64.b64decode(b64).hex()))
    return sorted(out)


def fetch(url, limit=MAX_SUMS):
    req = urllib.request.Request(url, headers={"User-Agent": "tyrekick"})
    if url.startswith("https://api.github.com/"):
        req.add_header("Accept", "application/vnd.github+json")
        if os.environ.get("GH_TOKEN"):
            req.add_unredirected_header("Authorization", f"Bearer {os.environ['GH_TOKEN']}")
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(limit + 1)[:limit]


def published(source_url, ours, get=fetch):
    """What the release says about our file. ours = {"sha256": hex, "sha512": hex}."""
    m = RELEASE_URL.match(source_url)
    if not m:
        return {"published": None, "matches": None, "sources": [], "note": "not a GitHub release, so there is no file list to look in"}, []
    repo, tag, filename = m.group(1), m.group(2), urllib.parse.unquote(m.group(3))
    try:
        rel = json.loads(get(f"https://api.github.com/repos/{repo}/releases/tags/{tag}", 16 * MAX_SUMS))
    except (urllib.error.URLError, ValueError, TimeoutError) as ex:
        return {"published": None, "matches": None, "sources": [], "note": f"the release could not be read ({type(ex).__name__})"}, []
    texts, other = [("release notes", rel.get("body") or "", False)], 0
    signatures = []
    for a in rel.get("assets") or []:
        name = a["name"]
        if name.startswith(filename) and SIG_ASSET.search(name):
            signatures.append(name)
        elif SUM_ASSET.search(name) and not SIG_ASSET.search(name) and a.get("size", 0) <= MAX_SUMS:
            try:
                texts.append((name, get(a["browser_download_url"]).decode("utf-8", "replace"), name.startswith(filename)))
            except (urllib.error.URLError, TimeoutError):
                other += 1
    sources = [{"source": source[:200], "algorithm": algorithm, "matches": ours[algorithm] == value}
               for source, text, dedicated in texts for algorithm, value in claims(text, filename, dedicated)]
    note = None
    if other:
        note = f"{other} checksum file(s) could not be downloaded"
    elif not sources and len(texts) > 1:
        note = "the release has checksum files, but none of them lists this AppImage"
    return {"published": bool(sources), "matches": all(s["matches"] for s in sources) if sources else None,
            "sources": sources[:20], "note": note}, sorted(signatures)[:10]


def run(ctx):
    if not ctx.app or not os.path.exists(ctx.app):
        raise RuntimeError("the AppImage could not be downloaded")
    sig = embedded(ctx.app)
    with open(ctx.app, "rb") as f:
        sha512 = hashlib.file_digest(f, "sha512").hexdigest()
    checksum, detached = published(ctx.meta["source_url"], {"sha256": ctx.meta["sha256"], "sha512": sha512})
    history = read_history(os.path.join(REPO, "results", ctx.meta["slug"], "history.jsonl"))
    return {
        "embedded": sig,
        "key_history": key_history(sig, history, ctx.meta["sha256"], ctx.meta.get("release_published_at")),
        "checksum": checksum,
        "detached_signature_files": detached,
    }


HISTORY = {
    "no-earlier-version": "no earlier version on record to compare the key with",
    "same-key": "same key as {v}",
    "still-unsigned": "{v} was not signed either",
    "newly-signed": "{v} was not signed",
    "signature-dropped": "⚠️ {v} was signed, this version is not",
    "key-changed": "⚠️ the signing key changed since {v}, which used `{f}`",
    "unknown": "could not be compared with {v}",
}


def render(data, md, record):
    s, h, c = data.get("embedded") or {}, data.get("key_history") or {}, data.get("checksum") or {}
    if not s.get("signed"):
        first = "not signed (the signature section is empty)"
    elif s.get("valid"):
        first = f"present and matches the file. Key fingerprint `{md.html(s.get('fingerprint'))}`"
    elif s.get("valid") is False:
        first = "⚠️ present but does not verify"
    else:
        first = "present, could not be verified"
    if s.get("note"):
        first += f" ({md.e(s['note'])})"
    out = [f"- Embedded signature: {first}"]
    text = HISTORY.get(h.get("status"), HISTORY["unknown"])
    out.append("- Compared with earlier versions: " + text.format(v=md.e(h.get("previous_version")), f=md.html(h.get("previous_fingerprint"))))
    if c.get("published"):
        names = ", ".join(sorted({f"{md.e(x.get('source'))} ({md.e(x.get('algorithm'))})" for x in c.get("sources") or []}))
        out.append(f"- Published checksum: {'matches the download' if c.get('matches') else '⚠️ does NOT match the download'}, from {names}")
    elif c.get("published") is False:
        out.append("- Published checksum: none found in the release" + (f" ({md.e(c['note'])})" if c.get("note") else ""))
    else:
        out.append(f"- Published checksum: not checked, {md.e(c.get('note'))}")
    if data.get("detached_signature_files"):
        out.append("- Separate signature files in the release (not verified, the signer's key isn't known here): "
                   + ", ".join(f"`{md.html(x)}`" for x in data["detached_signature_files"]))
    if s.get("signed"):
        out += ["", "<sub>The key comes from the same file, so a match shows the file is unchanged since signing, not who signed it.</sub>"]
    return out + [""]
