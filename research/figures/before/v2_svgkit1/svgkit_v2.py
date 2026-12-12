"""SVG-native diagram kit: hand-placed, deterministic, editable SVG.

Used for architecture figures (Fig 1 + arch_*). Coordinates are in a
fixed viewBox grid; every arrow is an explicit elbow path so layout is
reviewable in source. Conversion to PDF/PNG via CairoSVG (documented
dependency: cairosvg + system libcairo; see FIGURE_STYLE_GUIDE.md).
"""
from __future__ import annotations
import xml.sax.saxutils as _esc

INK = "#1B3A5C"; TEAL = "#0E7C7B"; STEEL = "#5B7FA6"; SLATE = "#6B7280"
VERMILION = "#C0392B"; FILL = "#EEF2F6"; WHITE = "#FFFFFF"; LINE = "#333333"
AMBER = "#D98E00"


def e(s) -> str:
    return _esc.escape(str(s), {'"': "&quot;"})


class Canvas:
    def __init__(self, w=1000, h=640):
        self.w, self.h = w, h
        self.parts: list[str] = []

    def zone(self, x, y, w, h, label):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{FILL}"/>')
        self.parts.append(
            f'<text x="{x + 14}" y="{y + 22}" class="zone">{e(label)}</text>')

    def box(self, x, y, w, h, title, subs=(), stroke=INK, fill=WHITE, tsize=15):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.8"/>')
        lines = list(subs)
        if lines:
            ty = y + h * 0.40
            sy = y + h * 0.62
            self.parts.append(
                f'<text x="{x + w/2}" y="{ty}" class="bt" font-size="{tsize}">{e(title)}</text>')
            for i, ln in enumerate(lines):
                self.parts.append(
                    f'<text x="{x + w/2}" y="{sy + i * 17}" class="bs">{e(ln)}</text>')
        else:
            self.parts.append(
                f'<text x="{x + w/2}" y="{y + h/2 + 5}" class="bt" font-size="{tsize}">{e(title)}</text>')

    def band(self, x, y, w, h, label, desc, chip):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{WHITE}" stroke="{LINE}" stroke-width="1.3"/>')
        self.parts.append(f'<rect x="{x + 3}" y="{y + 4}" width="7" height="{h - 8}" rx="3.5" fill="{chip}"/>')
        self.parts.append(f'<text x="{x + 26}" y="{y + h/2 + 5}" class="band">{e(label)}</text>')
        self.parts.append(f'<text x="{x + w - 18}" y="{y + h/2 + 5}" class="bd" text-anchor="end">{e(desc)}</text>')

    def text(self, x, y, s, cls="bs", anchor="middle", size=None):
        sz = f' font-size="{size}"' if size else ""
        self.parts.append(f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}"{sz}>{e(s)}</text>')

    def arrow(self, points, kind="data", label=None, lx=None, ly=None):
        """points: list[(x,y)] elbow path. kind: data|control|feedback."""
        if kind == "data":
            stroke, dash, marker = INK, "", "arrInk"
        elif kind == "control":
            stroke, dash, marker = TEAL, ' stroke-dasharray="7 5"', "arrTeal"
        else:
            stroke, dash, marker = SLATE, ' stroke-dasharray="2.5 4"', "arrSlate"
        pts = " ".join(f"{x},{y}" for x, y in points)
        # polyline + separate arrowhead marker via marker-end on path
        d = "M " + " L ".join(f"{x} {y}" for x, y in points)
        anchor = "start-start"
        self.parts.append(
            f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="2"{dash} '
            f'marker-end="url(#{marker})"/>')
        if label:
            self.parts.append(
                f'<text x="{lx}" y="{ly}" class="lab" fill="{stroke}">{e(label)}</text>')

    def diamond(self, cx, cy, w, h, label, sub=""):
        pts = f"{cx},{cy - h/2} {cx + w/2},{cy} {cx},{cy + h/2} {cx - w/2},{cy}"
        self.parts.append(
            f'<polygon points="{pts}" fill="{WHITE}" stroke="{TEAL}" stroke-width="1.8"/>')
        self.parts.append(f'<text x="{cx}" y="{cy - 2}" class="bt" font-size="12.5">{e(label)}</text>')
        if sub:
            self.parts.append(f'<text x="{cx}" y="{cy + 15}" class="bs">{e(sub)}</text>')

    def render(self, title=""):
        head = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}">
<defs>
<marker id="arrInk" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker>
<marker id="arrTeal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{TEAL}"/></marker>
<marker id="arrSlate" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{SLATE}"/></marker>
<style>
text {{ font-family: "DejaVu Sans", sans-serif; fill: #1a1a1a; }}
.bt {{ font-size: 15px; font-weight: bold; fill: {INK}; text-anchor: middle; }}
.bs {{ font-size: 11.5px; fill: #444444; text-anchor: middle; }}
.band {{ font-size: 14px; font-weight: bold; fill: {INK}; }}
.bd {{ font-size: 12px; fill: #444444; }}
.zone {{ font-size: 11px; font-weight: bold; fill: {SLATE}; letter-spacing: 2px; }}
.lab {{ font-size: 11.5px; font-weight: bold; }}
.title {{ font-size: 21px; font-weight: bold; fill: {INK}; }}
.sub {{ font-size: 12.5px; fill: {SLATE}; }}
</style>
</defs>
'''
        bg = f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="#FFFFFF"/>\n'
        return head + bg + "\n".join(self.parts) + "\n</svg>\n"
