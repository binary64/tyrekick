#!/usr/bin/env python3
"""Assemble the GitHub Pages site (the gh-pages branch) from this checkout.

  build_site.py OUT_DIR

Copies the Markdown pages, images, badges and feeds; GitHub's own Jekyll turns the Markdown
into HTML. Two things are changed on the way:
  - Jekyll would run {{ }} and {% %} as code. Page text comes from untrusted apps, so both are escaped.
  - links to files that aren't part of the site point at the repository instead.
"""
import glob
import os
import re
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from tyrekick.links import GITHUB, NAME  # noqa: E402

FILES = ("README.md", "docs/*.md", "results/*/README.md", "results/*/HISTORY.md", "results/*/*.png",
         "results/*/charts/*.svg", "results/*/feed.xml", "badges/*/*.json", "feed.xml")
CONFIG = f"""title: Tyre Kicker
description: AppImages, downloaded, unpacked and launched in a throwaway VM
baseurl: /{NAME}
theme: jekyll-theme-primer
markdown: CommonMarkGhPages
commonmark:
  options: [UNSAFE]
  extensions: [table, autolink, strikethrough, tagfilter]
"""
LINK = re.compile(r"(\]\()([^)\s]+)(\))")


def no_liquid(text):
    return re.sub(r"\{\{|\{%", lambda m: '{{ "%s" }}' % m.group(0), text)


def fix_links(text, page, files, repo=REPO):
    folder = os.path.dirname(page)

    def fix(m):
        target, _, anchor = m.group(2).partition("#")
        if not target or re.match(r"[a-z][a-z0-9+.-]*:|/", target, re.I):
            return m.group(0)
        path = os.path.normpath(os.path.join(folder, target))
        if path in files or f"{path}/README.md" in files or path == ".":
            return m.group(0)
        if path.startswith("releases/"):
            url = f"{GITHUB}/{path}"
        elif not path.startswith("..") and os.path.exists(os.path.join(repo, path)):
            url = f"{GITHUB}/blob/main/{path}"
        else:
            return m.group(0)
        return m.group(1) + url + (f"#{anchor}" if anchor else "") + m.group(3)
    return LINK.sub(fix, text)


def build(out, repo=REPO):
    files = {os.path.relpath(p, repo) for pattern in FILES for p in glob.glob(os.path.join(repo, pattern)) if not os.path.islink(p)}
    for rel in sorted(files):
        dest = os.path.join(out, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if rel.endswith(".md"):
            with open(os.path.join(repo, rel), encoding="utf-8") as f:
                text = f.read()
            with open(dest, "w", encoding="utf-8") as f:
                f.write(no_liquid(fix_links(text, rel, files, repo)))
        else:
            shutil.copyfile(os.path.join(repo, rel), dest)
    with open(os.path.join(out, "_config.yml"), "w", encoding="utf-8") as f:
        f.write(CONFIG)
    return files


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(f"{len(build(sys.argv[1]))} files")
