"""Escaping helpers for rendering untrusted check data into Markdown pages."""
import html as _html
import json
import re


def e(s):
    """Escape untrusted text for inline Markdown."""
    s = str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_\[\]|])", r"\\\1", s)


def html(s):
    """Escape for use inside an inline code span."""
    return _html.escape(str(s)).replace("`", "ˋ")


def bullets(items, empty="none seen"):
    items = items or []
    return "\n".join(f"- `{html(i)}`" for i in items) if items else f"_{empty}_"


def fence(text, lang=""):
    """A fenced block that untrusted text cannot break out of."""
    return [f"```{lang}", str(text).replace("```", "ˋˋˋ"), "```"]


def json_details(title, data, limit=6000):
    """Generic rendering for checks without their own render(): collapsed JSON."""
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)
    if len(text) > limit:
        text = text[:limit] + "\n… (truncated; full data in report.json)"
    return [f"<details><summary>{e(title)}</summary>", "", *fence(text, "json"), "</details>", ""]
