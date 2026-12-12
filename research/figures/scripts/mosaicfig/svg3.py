"""Blog-reference SVG kit v3 — warm paper, greige blocks, one clay accent.

Matches the LLM Inference Blog card system (assets/thumbs/*.svg):
paper #FAF9F5, hairline frame #E8E5DC, ink #141413, clay #B0532F used
sparingly, greige block fills, tracked micro-labels, hairline open arrows.
Every <text> carries explicit inline font attributes (CairoSVG-safe).
"""
from __future__ import annotations
import math
import xml.sax.saxutils as _esc

PAPER = "#FAF9F5"; INK = "#141413"; BODY = "#3D3C38"; MUTED = "#5E5D59"; FAINT = "#726F68"
RULE = "#E8E5DC"; RULE2 = "#D8D4C9"; CLAY = "#B0532F"; CLAY_LT = "#C97B57"; CLAY_SOFT = "#F2E4DC"
G1 = "#D9D2C4"; G2 = "#CFC6B4"; G3 = "#B8AE9C"; TAUPE = "#6E6455"; HAIR = "#8A867E"
WHITE = "#FFFFFF"; EMPTY = "#EFEBE2"
FONT = "Helvetica, Arial, sans-serif"


def e(s) -> str:
    return _esc.escape(str(s), {'"': "&quot;"})


class Canvas:
    def __init__(self, w=1000, h=640, frame=True):
        self.w, self.h = w, h
        self.parts = [f'<rect x="0" y="0" width="{w}" height="{h}" fill="{PAPER}"/>']
        if frame:
            self.parts.append(
                f'<rect x="28" y="28" width="{w-56}" height="{h-56}" fill="none" stroke="{RULE}" stroke-width="1.2"/>')

    def text(self, x, y, s, size=12, weight=400, fill=INK, anchor="start", spacing=None):
        sp = f' letter-spacing="{spacing}"' if spacing else ""
        self.parts.append(
            f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{sp}>{e(s)}</text>')

    def micro(self, x, y, s, fill=FAINT, anchor="start", size=11):
        self.text(x, y, s.upper(), size=size, weight=500, fill=fill, anchor=anchor, spacing=2)

    def payoff(self, x, y, s, size=30):
        self.text(x, y, s, size=size, weight=500, fill=INK)

    def hline(self, x1, y, x2, color=RULE2):
        self.parts.append(f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{color}" stroke-width="1.2"/>')

    def box(self, x, y, w, h, title, subs=(), stroke=INK, fill=WHITE, tsize=14.5):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/>')
        lines = list(subs)
        if lines:
            self.text(x + w/2, y + h * 0.42, title, size=tsize, weight=600, fill=INK, anchor="middle")
            for i, ln in enumerate(lines):
                self.text(x + w/2, y + h * 0.42 + 20 + i * 16, ln, size=11, weight=400, fill=MUTED, anchor="middle")
        else:
            self.text(x + w/2, y + h/2 + 5, title, size=tsize, weight=600, fill=INK, anchor="middle")

    def pill(self, x, y, w, h, label, sub="", stroke=INK, fill=WHITE, tsize=13):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/>')
        if sub:
            self.text(x + w/2, y + h/2 - 2, label, size=tsize, weight=600, fill=INK, anchor="middle")
            self.text(x + w/2, y + h/2 + 16, sub, size=10, weight=400, fill=FAINT, anchor="middle")
        else:
            self.text(x + w/2, y + h/2 + 5, label, size=tsize, weight=600, fill=INK, anchor="middle")

    def block(self, x, y, w, h, fill, stroke=None):
        st = f' stroke="{stroke}" stroke-width="1.2"' if stroke else ""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{fill}"{st}/>')

    def block_row(self, x, y, n, bw, bh, gap, fill):
        for i in range(n):
            self.block(x + i * (bw + gap), y, bw, bh, fill)
        return x + n * bw + (n - 1) * gap

    def grid(self, x, y, cols, rows, color, filled, size=15, gap=5):
        for i in range(cols * rows):
            cx = x + (i % cols) * (size + gap)
            cy = y + (i // cols) * (size + gap)
            if i < filled:
                self.parts.append(f'<rect x="{cx}" y="{cy}" width="{size}" height="{size}" rx="3" fill="{color}"/>')
            else:
                self.parts.append(f'<rect x="{cx}" y="{cy}" width="{size}" height="{size}" rx="3" fill="{EMPTY}" stroke="{RULE}" stroke-width="1"/>')

    def tier(self, x, y, w, h, title, sub, color, cols, rows, filled):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{WHITE}" stroke="{RULE}" stroke-width="1.3"/>')
        self.text(x + 16, y + 27, title.upper(), size=11, weight=600, fill=INK, spacing=1.5)
        self.text(x + 16, y + 45, sub, size=10.5, weight=400, fill=FAINT)
        gw = cols * 15 + (cols - 1) * 5
        self.grid(x + (w - gw) / 2, y + 58, cols, rows, color, filled)

    def circle_node(self, cx, cy, r, label, stroke=INK, fill=WHITE, tsize=11.5):
        self.parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/>')
        self.text(cx, cy + 4, label, size=tsize, weight=600, fill=INK, anchor="middle")

    def arc(self, cx, cy, r, a1_deg, a2_deg, kind="data"):
        def pt(a):
            t = math.radians(a)
            return cx + r * math.cos(t), cy + r * math.sin(t)
        x1, y1 = pt(a1_deg); x2, y2 = pt(a2_deg)
        span = (a2_deg - a1_deg) % 360
        large = 1 if span > 180 else 0
        color, dash, marker = {
            "data": (HAIR, "", "arrHair"),
            "control": (CLAY, ' stroke-dasharray="6 5"', "arrClay"),
            "feedback": (FAINT, ' stroke-dasharray="2.5 4"', "arrFaint"),
        }[kind]
        self.parts.append(
            f'<path d="M {x1:.1f} {y1:.1f} A {r} {r} 0 {large} 1 {x2:.1f} {y2:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="1.6"{dash} marker-end="url(#{marker})"/>')

    def arrow(self, points, kind="data", label=None, lx=None, ly=None, anchor="start"):
        color, dash, marker = {
            "data": (HAIR, "", "arrHair"),
            "control": (CLAY, ' stroke-dasharray="6 5"', "arrClay"),
            "feedback": (FAINT, ' stroke-dasharray="2.5 4"', "arrFaint"),
        }[kind]
        d = "M " + " L ".join(f"{x} {y}" for x, y in points)
        self.parts.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.6"{dash} marker-end="url(#{marker})"/>')
        if label:
            self.text(lx, ly, label, size=11, weight=600, fill=color, anchor=anchor)

    def curve(self, p1, p2, c1, c2, kind="data"):
        color, dash, marker = {
            "data": (HAIR, "", "arrHair"),
            "control": (CLAY, ' stroke-dasharray="6 5"', "arrClay"),
            "feedback": (FAINT, ' stroke-dasharray="2.5 4"', "arrFaint"),
        }[kind]
        self.parts.append(
            f'<path d="M {p1[0]} {p1[1]} C {c1[0]} {c1[1]}, {c2[0]} {c2[1]}, {p2[0]} {p2[1]}" '
            f'fill="none" stroke="{color}" stroke-width="1.5"{dash} marker-end="url(#{marker})"/>')

    def render(self):
        defs = f'''<defs>
<marker id="arrHair" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0.5,0.5 L9.5,5 L0.5,9.5" fill="none" stroke="{HAIR}" stroke-width="1.8"/></marker>
<marker id="arrClay" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0.5,0.5 L9.5,5 L0.5,9.5" fill="none" stroke="{CLAY}" stroke-width="1.8"/></marker>
<marker id="arrFaint" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0.5,0.5 L9.5,5 L0.5,9.5" fill="none" stroke="{FAINT}" stroke-width="1.8"/></marker>
</defs>
'''
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
                f'width="{self.w}" height="{self.h}">\n{defs}')
        return head + "\n".join(self.parts) + "\n</svg>\n"
