"""Public addresses of the repository, its GitHub Pages site and the badges."""
import os
from urllib.parse import quote

GITHUB_REPO = os.environ.get("GITHUB_REPOSITORY", "binary64/tyrekick")
OWNER, NAME = GITHUB_REPO.split("/")
GITHUB = f"https://github.com/{GITHUB_REPO}"
PAGES = f"https://{OWNER}.github.io/{NAME}"
RAW = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main"
BADGES = {"launches": "Launches on Ubuntu 24.04", "distros": "Launches on n of 6 distros",
          "cves": "Known vulnerabilities", "size": "AppImage size"}


def badge_url(slug, name):
    """The shields.io image for badges/<slug>/<name>.json on main."""
    return "https://img.shields.io/endpoint?url=" + quote(f"{RAW}/badges/{slug}/{name}.json", safe="")


def badge_section(slug):
    """Markdown for the app page: the badges, and the lines a maintainer can copy."""
    page = f"{PAGES}/results/{slug}/"
    rows = [f"[![{title}]({badge_url(slug, name)})]({page})" for name, title in BADGES.items()]
    return ["## Badges", "", " ".join(rows), "",
            "<details><summary>For your README</summary>", "", "```markdown", *rows, "```", "",
            "They follow the newest version tested on the main branch, and work once the app is merged there.", "", "</details>", ""]
