"""Line charts as plain SVG files: no JavaScript, no fonts or images loaded, light and dark mode."""
from xml.sax.saxutils import escape

from .history import amount

WIDTH, HEIGHT = 720, 260
LEFT, RIGHT, TOP, BOTTOM = 70, 20, 44, 44
STYLE = """
  .bg{fill:#fff} text{font:12px system-ui,sans-serif;fill:#57606a} .title{font-size:15px;font-weight:600;fill:#1f2328}
  .grid{stroke:#d8dee4} .line{fill:none;stroke:#0969da;stroke-width:2} .dot{fill:#0969da} .value{fill:#1f2328;paint-order:stroke;stroke:#fff;stroke-width:4px}
  @media(prefers-color-scheme:dark){.bg{fill:#0d1117} text{fill:#8d96a0} .title,.value{fill:#e6edf3} .value{stroke:#0d1117}
  .grid{stroke:#30363d} .line{stroke:#4493f8} .dot{fill:#4493f8}}
"""


def nice_top(value):
    """The next round number at or above value."""
    if value <= 0:
        return 1
    step = 1
    while step * 10 <= value:
        step *= 10
    return next(m * step for m in (1, 2, 4, 5, 6, 8, 10) if m * step >= value)


def line_chart(title, points, unit):
    """points: [(version, number)], oldest first. The scale starts at zero, so a small change looks small."""
    unit = None if unit == "count" else unit
    top = nice_top(max(v for _, v in points))
    if unit is None:
        top = max(top, 4)
    inner_w, inner_h = WIDTH - LEFT - RIGHT, HEIGHT - TOP - BOTTOM

    def x(i):
        return LEFT + (inner_w * (i + 0.5) / len(points))

    def y(v):
        return TOP + inner_h * (1 - v / top)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img">',
           f"<title>{escape(title)}: " + escape(", ".join(f"{n} {amount(v, unit)}" for n, v in points)) + "</title>",
           f"<style>{STYLE}</style>", f'<rect class="bg" width="{WIDTH}" height="{HEIGHT}" rx="6"/>',
           f'<text class="title" x="{LEFT}" y="24">{escape(title)}</text>']
    for i in range(3):
        v = top * i / 2
        v = int(v) if v == int(v) else v
        out.append(f'<line class="grid" x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>')
        out.append(f'<text x="{LEFT - 8}" y="{y(v) + 4:.1f}" text-anchor="end">{escape(amount(v, unit))}</text>')
    out.append('<polyline class="line" points="' + " ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(points)) + '"/>')
    every = -(-len(points) // 10)                    # at most 10 labels along the bottom
    for i, (name, v) in enumerate(points):
        out.append(f'<circle class="dot" cx="{x(i):.1f}" cy="{y(v):.1f}" r="3.5"/>')
        if (len(points) - 1 - i) % every == 0:
            short = name if len(name) <= 12 else name[:11] + "…"
            out.append(f'<text x="{x(i):.1f}" y="{HEIGHT - 16}" text-anchor="middle">{escape(short)}</text>')
            out.append(f'<text class="value" x="{x(i):.1f}" y="{y(v) - 9:.1f}" text-anchor="middle">{escape(amount(v, unit))}</text>')
    return "\n".join(out + ["</svg>", ""])
