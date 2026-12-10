"""Small dependency-free SVG chart helpers for the phase-5.2.1 report (tb/p521_report.py).

Colours are CSS custom properties, so one definition serves light and dark and the inline (HTML) and standalone
(plots/*.svg) forms. Identity is fixed per entity across every figure:
  engine configuration   M0 blue, M1 orange, M2 aqua          (categorical slots 1-3 of the reference palette)
  activity               compute yellow, operand load / wait magenta, load port green, accumulator / drain violet,
                         result path / blocked red, other control dark grey, idle light grey   (slots 4-8 + neutrals)
Every mark carries a <title> (native tooltip) and a data-tip attribute (the report's hover layer).
"""
from __future__ import annotations

import html, math

LIGHT = {"surface": "#ffffff", "ink": "#191919", "ink2": "#666666", "grid": "#e4e4e4", "axis": "#b9b9b9",
         "m0": "#257de0", "m1": "#f47230", "m2": "#00b894",
         "compute": "#f2a600", "operand": "#ee7fac", "port": "#008a17", "acc": "#6a4ce2", "result": "#ec4647", "ctrl": "#777777", "idle": "#d6d6d6",
         "opb": "#008a17", "p0": "#4d4d4d", "p1": "#a6a6a6"}
DARK = {"surface": "#191919", "ink": "#efefef", "ink2": "#9c9c9c", "grid": "#333333", "axis": "#555555",
        "m0": "#338ced", "m1": "#e76624", "m2": "#00a888",
        "compute": "#d28e05", "operand": "#e24d8b", "port": "#0aac23", "acc": "#9887ef", "result": "#eb6263", "ctrl": "#8f8f8f", "idle": "#3d3d3d",
        "opb": "#0aac23", "p0": "#c9c9c9", "p1": "#6f6f6f"}


def css_vars(d):
    return "".join(f"--{k}:{v};" for k, v in d.items())


STANDALONE_STYLE = ("<style>svg{" + css_vars(LIGHT) + "background:var(--surface)}@media (prefers-color-scheme:dark){svg{" + css_vars(DARK) + "}}"
                    "text{font-family:system-ui,-apple-system,'Segoe UI',sans-serif}</style>")


def V(name):
    return f"var(--{name})"


def esc(s):
    return html.escape(str(s), quote=True)


def fmt(x, nd=None):
    if x is None:
        return "n/a"
    if isinstance(x, float):
        if nd is None:
            nd = 0 if abs(x) >= 1000 or x == int(x) else (1 if abs(x) >= 100 else 2)
        s = f"{x:,.{nd}f}"
        return s
    return f"{x:,}" if isinstance(x, int) else str(x)


def nice_ticks(lo, hi, n=5):
    if hi <= lo:
        hi = lo + 1
    raw = (hi - lo) / max(1, n)
    mag = 10 ** math.floor(math.log10(raw))
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw)
    t0 = math.ceil(lo / step) * step
    out = []
    while t0 <= hi + 1e-9:
        out.append(round(t0, 10)); t0 += step
    return out


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h, self.title, self.b = w, h, title, []

    def add(self, s):
        self.b.append(s)

    def text(self, x, y, s, size=11, fill="ink2", anchor="start", weight=None, rot=None):
        tr = f' transform="rotate({rot} {x:.1f} {y:.1f})"' if rot else ""
        w = f' font-weight="{weight}"' if weight else ""
        self.b.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{V(fill)}" text-anchor="{anchor}"{w}{tr}>{esc(s)}</text>')

    def rect(self, x, y, w, h, fill, tip=None, rx=0, opacity=None, stroke=None):
        if w <= 0 or h <= 0:
            return
        o = f' fill-opacity="{opacity}"' if opacity is not None else ""
        st = f' stroke="{V(stroke)}" stroke-width="1"' if stroke else ""
        t = f' data-tip="{esc(tip)}"><title>{esc(tip)}</title></rect>' if tip else "/>"
        self.b.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rx}" fill="{V(fill)}"{o}{st}{t}')

    def line(self, x1, y1, x2, y2, stroke="grid", width=1, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.b.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{V(stroke)}" stroke-width="{width}"{d}/>')

    def path(self, d, stroke=None, fill=None, width=2, opacity=None, dash=None):
        a = f' stroke="{V(stroke)}" stroke-width="{width}" stroke-linejoin="round"' if stroke else ""
        a += f' fill="{V(fill)}"' if fill else ' fill="none"'
        if opacity is not None:
            a += f' fill-opacity="{opacity}"'
        if dash:
            a += f' stroke-dasharray="{dash}"'
        self.b.append(f'<path d="{d}"{a}/>')

    def dot(self, x, y, fill, tip=None, r=4, hollow=False):
        t = f' data-tip="{esc(tip)}"><title>{esc(tip)}</title></circle>' if tip else "/>"
        if hollow:
            self.b.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{V("surface")}" stroke="{V(fill)}" stroke-width="2"{t}')
        else:
            self.b.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{V(fill)}" stroke="{V("surface")}" stroke-width="1.5"{t}')

    def legend(self, x, y, items, gap=16):
        """items: [(colour, label)] or (colour, label, 'line' | 'hollow'); laid out left to right"""
        for it in items:
            c, lab = it[0], it[1]
            kind = it[2] if len(it) > 2 else "box"
            if kind == "line":
                self.line(x, y - 4, x + 14, y - 4, c, 2)
            elif kind == "hollow":
                self.dot(x + 6, y - 4, c, r=4, hollow=True)
            elif kind == "dot":
                self.dot(x + 6, y - 4, c, r=4)
            else:
                self.rect(x, y - 9, 12, 10, c, rx=2)
            self.text(x + 18, y, lab, 11, "ink2")
            x += 18 + 6.2 * len(lab) + gap
        return x

    def render(self, standalone=False):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" role="img" aria-label="{esc(self.title)}">'
                if standalone else f'<svg viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{esc(self.title)}" preserveAspectRatio="xMinYMin meet">')
        return head + (STANDALONE_STYLE if standalone else "") + f"<title>{esc(self.title)}</title>" + "".join(self.b) + "</svg>"


class Plot:
    """A plot area with linear scales inside an Svg."""

    def __init__(self, svg, x, y, w, h, xr, yr):
        self.s, self.x, self.y, self.w, self.h, self.xr, self.yr = svg, x, y, w, h, xr, yr

    def X(self, v):
        return self.x + (v - self.xr[0]) / (self.xr[1] - self.xr[0]) * self.w

    def Y(self, v):
        return self.y + self.h - (v - self.yr[0]) / (self.yr[1] - self.yr[0]) * self.h

    def yaxis(self, ticks=None, label=None, n=4, nd=None):
        for t in (ticks if ticks is not None else nice_ticks(self.yr[0], self.yr[1], n)):
            self.s.line(self.x, self.Y(t), self.x + self.w, self.Y(t), "grid")
            self.s.text(self.x - 6, self.Y(t) + 4, fmt(float(t), nd) if nd is not None else fmt(t if t != int(t) else int(t)), 10, "ink2", "end")
        if label:
            self.s.text(self.x - 40, self.y + self.h / 2, label, 11, "ink2", "middle", rot=-90)

    def xaxis(self, ticks=None, label=None, n=6, labels=None):
        self.s.line(self.x, self.y + self.h, self.x + self.w, self.y + self.h, "axis")
        ts = ticks if ticks is not None else nice_ticks(self.xr[0], self.xr[1], n)
        for i, t in enumerate(ts):
            self.s.line(self.X(t), self.y + self.h, self.X(t), self.y + self.h + 4, "axis")
            self.s.text(self.X(t), self.y + self.h + 16, labels[i] if labels else fmt(t if t != int(t) else int(t)), 10, "ink2", "middle")
        if label:
            self.s.text(self.x + self.w / 2, self.y + self.h + 32, label, 11, "ink2", "middle")

    def polyline(self, pts, stroke, width=2, dash=None):
        if pts:
            self.s.path("M" + "L".join(f"{self.X(a):.1f},{self.Y(b):.1f}" for a, b in pts), stroke=stroke, width=width, dash=dash)

    def steps(self, pts, stroke=None, fill=None, end=None, width=1.5, opacity=None):
        """pts: [(x, value)] change points, value holds until the next x; end: x where the last value stops"""
        if not pts:
            return
        d, prev = [f"M{self.X(pts[0][0]):.1f},{self.Y(0 if fill else pts[0][1]):.1f}"], None
        for xv, yv in pts:
            if prev is not None:
                d.append(f"H{self.X(xv):.1f}")
            d.append(f"V{self.Y(yv):.1f}"); prev = yv
        d.append(f"H{self.X(end if end is not None else pts[-1][0]):.1f}")
        if fill:
            d.append(f"V{self.Y(0):.1f}Z")
        self.s.path("".join(d), stroke=stroke, fill=fill, width=width, opacity=opacity)
