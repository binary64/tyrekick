"""Can the AppImage update itself with the usual tools (AppImageUpdate, AppImageLauncher)?

A `job` check (check-updates.yml, never runs or unpacks the app). The runtime's .upd_info
section says where the .zsync file for the newest version lives. This works out the address
like AppImageUpdate does and asks the server, with a HEAD request, whether the file exists.
Format: https://github.com/AppImage/AppImageSpec/blob/master/draft.md#update-information
"""
import fnmatch
import json
import re
import urllib.error
import urllib.request

from checks._files import elf_sections
from checks.signature import fetch
from tyrekick.registry import Skip

NAME = "updates"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-updates.yml"
SECTION = "Packaging"
TITLE = "Update information"
ORDER = 53
MAX_API = 16 * 1024 * 1024
GONE = (404, 410)
NO_HEAD = (400, 403, 405, 501)          # some servers refuse HEAD: ask for one byte instead


def update_info(path):
    for name, _, offset, size in elf_sections(path) or []:
        if name == ".upd_info":
            with open(path, "rb") as f:
                f.seek(offset)
                return f.read(min(size, 4096)).split(b"\0", 1)[0].decode("utf-8", "replace").strip()
    return ""


def status_of(url):
    """HTTP status of the file, following redirects. Only the number is kept."""
    code = None
    for method, headers in (("HEAD", {}), ("GET", {"Range": "bytes=0-0"})):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": "tyrekick", **headers})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status
        except urllib.error.HTTPError as ex:
            code = ex.code
            if code not in NO_HEAD:
                break
    return code


def github_asset(fields, get):
    """(address, release tag, note) for gh-releases-zsync|owner|repo|tag|file pattern."""
    if len(fields) != 5 or not all(re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", x) for x in fields[1:3]) \
            or not re.fullmatch(r"[A-Za-z0-9_.+~-]{1,200}", fields[3]):
        return None, None, "the update information is malformed"
    _, owner, repo, tag, pattern = fields
    base = f"https://api.github.com/repos/{owner}/{repo}/releases"
    if tag in ("latest-pre", "latest-all"):
        rels = [r for r in json.loads(get(base + "?per_page=30", MAX_API)) if tag == "latest-all" or r.get("prerelease")]
        if not rels:
            return None, None, "the repository has no such release"
        rel = rels[0]
    else:
        rel = json.loads(get(f"{base}/latest" if tag == "latest" else f"{base}/tags/{tag}", MAX_API))
    hits = sorted((a["name"], a["browser_download_url"]) for a in rel.get("assets") or [] if fnmatch.fnmatchcase(a["name"], pattern))
    if not hits:
        return None, rel.get("tag_name"), "no file in the release matches the pattern"
    return hits[0][1], rel.get("tag_name"), f"{len(hits)} files match the pattern, the first was checked" if len(hits) > 1 else None


def resolve(info, get=fetch, status=status_of):
    out = {"info": info[:1000] or None, "type": None, "status": "none", "zsync_url": None, "http_status": None,
           "release_tag": None, "note": None}
    if not info:
        return out
    fields = info.split("|")
    out["type"] = fields[0][:40]
    out["status"] = "not-checked"
    try:
        if fields[0] == "zsync" and len(fields) == 2:
            url = fields[1]
        elif fields[0] == "gh-releases-zsync":
            url, out["release_tag"], out["note"] = github_asset(fields, get)
            if not url:
                return {**out, "status": "broken"}
        else:
            return {**out, "note": "a kind of update information we don't check"}
        if not re.match(r"https?://[^\s/]", url):        # urllib would also open file:// and ftp://
            return {**out, "status": "broken", "note": "not a web address"}
        out["zsync_url"] = url[:1000]
        out["http_status"] = code = status(url)
        out["status"] = "works" if code in (200, 206) else "broken" if code in GONE else "not-checked"
    except urllib.error.HTTPError as ex:                # from the GitHub API
        out["http_status"] = ex.code
        out["status"] = "broken" if ex.code in GONE else "not-checked"
        out["note"] = "the release named in the update information was not found" if ex.code in GONE else "GitHub did not answer the question"
    except (OSError, ValueError) as ex:                 # URLError and timeouts are OSErrors
        out["note"] = f"the server could not be asked ({type(ex).__name__})"
    return out


def run(ctx):
    if not ctx.app or elf_sections(ctx.app) is None:
        raise Skip("not a little-endian ELF AppImage")
    return resolve(update_info(ctx.app))


def render(data, md, record):
    if data["status"] == "none":
        return ["- No update information in the file, so AppImageUpdate and similar tools can't update it. "
                "The app may still have an updater of its own.", ""]
    out = [f"- Update information: `{md.html(data['info'])}`"]
    where = f" (release {md.e(data['release_tag'])})" if data.get("release_tag") else ""
    note = f": {md.e(data['note'])}" if data.get("note") else ""
    code = f" (HTTP {data['http_status']})" if data.get("http_status") else ""
    if data["status"] == "works":
        out.append(f"- ✅ The `.zsync` file it points to exists{where}{note}")
    elif data["status"] == "broken":
        out.append(f"- ❌ The `.zsync` file it points to doesn't exist{where}{code}{note}")
    else:
        out.append(f"- Not checked whether the `.zsync` file exists{code}{note}")
    if data.get("zsync_url"):
        out.append(f"  - `{md.html(data['zsync_url'])}`")
    return out + [""]
