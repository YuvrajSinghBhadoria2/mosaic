"""SVG-native kit v2 — 'Geometric Silence' reference style.

Rules (binding):
- Warm off-white canvas #F7F5F0, dividers #E2DFD7.
- EVERY <text> carries explicit inline font-family/font-size/font-weight/
  fill attributes (no CSS <style> — CairoSVG drops it in PNG conversion).
- Palette: Teal #1A7F7A (RAM/ingest), Crimson #D92B4B (compression/
  pressure), Slate Navy #1E293B (SSD/execution), Grey #94A3B8 (evicted).
- Block grids: rounded squares rx=3. Arcs/pills for loops and states.
"""
from __future__ import annotations
import math
import xml.sax.saxutils as _esc

BG = "#F7F5F0"; DIV = "#E2DFD7"; INK = "#18181B"; SUB = "#64748B"
TEAL = "#1A7F7A"; CRIMSON = "#D92B4B"; NAVY = "#1E293B"; GREY = "#94A3B8"
WHITE = "#FFFFFF"; BORDER = "#D8D3C8"; EMPTY = "#EFEBE2"
FONT = "Helvetica, Arial, sans-serif"


def e(s) -> str:
    return _esc.escape(str(s), {'"': "&quot;"})


class Canvas:
    def __init__(self, w=1000, h=640):
        self.w, self.h = w, h
        self.parts: list[str] = [
            f'<rect x="0" y="0" width="{w}" height="{h}" fill="{BG}"/>']

    def text(self, x, y, s, size=12, weight=400, fill=INK, anchor="start", spacing=None):
        sp = f' letter-spacing="{spacing}"' if spacing else ""
        self.parts.append(
            f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{sp}>{e(s)}</text>')

    def header(self, title, subtitle, x=36, y=40):
        self.text(x, y, title, size=23, weight=700, fill=INK)
        self.text(x, y + 26, subtitle, size=12.5, weight=400, fill=SUB)
        self.hline(x, y + 42, self.w - x)

    def hline(self, x1, y, x2):
        self.parts.append(f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{DIV}" stroke-width="1.5"/>')

    def vline(self, x, y1, y2):
        self.parts.append(f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="{DIV}" stroke-width="1.5"/>')

    def section(self, x, y, s):
        self.text(x, y, s.upper(), size=11, weight=700, fill=INK, spacing=2)

    def box(self, x, y, w, h, title, subs=(), stroke=INK, fill=WHITE, tsize=14.5):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.8"/>')
        lines = list(subs)
        if lines:
            self.text(x + w/2, y + h * 0.42, title, size=tsize, weight=700, fill=INK, anchor="middle")
            for i, ln in enumerate(lines):
                self.text(x + w/2, y + h * 0.42 + 20 + i * 16, ln, size=11, weight=400, fill="#444444", anchor="middle")
        else:
            self.text(x + w/2, y + h/2 + 5, title, size=tsize, weight=700, fill=INK, anchor="middle")

    def pill(self, x, y, w, h, label, sub="", stroke=INK, fill=WHITE, tsize=13):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}" fill="{fill}" stroke="{stroke}" stroke-width="1.8"/>')
        if sub:
            self.text(x + w/2, y + h/2 - 2, label, size=tsize, weight=700, fill=INK, anchor="middle")
            self.text(x + w/2, y + h/2 + 16, sub, size=10, weight=400, fill=SUB, anchor="middle")
        else:
            self.text(x + w/2, y + h/2 + 5, label, size=tsize, weight=700, fill=INK, anchor="middle")

    def grid(self, x, y, cols, rows, color, filled, size=16, gap=5):
        total = cols * rows
        for i in range(total):
            cx = x + (i % cols) * (size + gap)
            cy = y + (i // cols) * (size + gap)
            if i < filled:
                self.parts.append(
                    f'<rect x="{cx}" y="{cy}" width="{size}" height="{size}" rx="3" fill="{color}"/>')
            else:
                self.parts.append(
                    f'<rect x="{cx}" y="{cy}" width="{size}" height="{size}" rx="3" fill="{EMPTY}" stroke="{BORDER}" stroke-width="1"/>')

    def tier(self, x, y, w, h, title, sub, color, cols, rows, filled):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{WHITE}" stroke="{BORDER}" stroke-width="1.5"/>')
        self.text(x + 16, y + 26, title.upper(), size=11.5, weight=700, fill=INK, spacing=1.5)
        self.text(x + 16, y + 44, sub, size=10.5, weight=400, fill=SUB)
        gw = cols * 16 + (cols - 1) * 5
        self.grid(x + (w - gw) / 2, y + 58, cols, rows, color, filled)

    def circle_node(self, cx, cy, r, label, stroke=INK, fill=WHITE, tsize=11.5):
        self.parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.8"/>')
        self.text(cx, cy + 4, label, size=tsize, weight=700, fill=INK, anchor="middle")

    def arc(self, cx, cy, r, a1_deg, a2_deg, kind="control"):
        """Clockwise arc (screen coords, angles from +x axis, y down)."""
        def pt(a):
            t = math.radians(a)
            return cx + r * math.cos(t), cy + r * math.sin(t)
        x1, y1 = pt(a1_deg); x2, y2 = pt(a2_deg)
        span = (a2_deg - a1_deg) % 360
        large = 1 if span > 180 else 0
        color, dash, marker = {
            "data": (INK, "", "arrInk"),
            "control": (TEAL, ' stroke-dasharray="7 5"', "arrTeal"),
            "feedback": (GREY, ' stroke-dasharray="2.5 4"', "arrGrey"),
        }[kind]
        self.parts.append(
            f'<path d="M {x1:.1f} {y1:.1f} A {r} {r} 0 {large} 1 {x2:.1f} {y2:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="2"{dash} marker-end="url(#{marker})"/>')

    def arrow(self, points, kind="data", label=None, lx=None, ly=None, anchor="start"):
        color, dash, marker = {
            "data": (INK, "", "arrInk"),
            "control": (TEAL, ' stroke-dasharray="7 5"', "arrTeal"),
            "feedback": (GREY, ' stroke-dasharray="2.5 4"', "arrGrey"),
        }[kind]
        d = "M " + " L ".join(f"{x} {y}" for x, y in points)
        self.parts.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2"{dash} marker-end="url(#{marker})"/>')
        if label:
            self.text(lx, ly, label, size=11, weight=700, fill=color, anchor=anchor)

    def diamond(self, cx, cy, w, h, label, sub=""):
        pts = f"{cx},{cy - h/2} {cx + w/2},{cy} {cx},{cy + h/2} {cx - w/2},{cy}"
        self.parts.append(f'<polygon points="{pts}" fill="{WHITE}" stroke="{TEAL}" stroke-width="1.8"/>')
        self.text(cx, cy - 1, label, size=12.5, weight=700, fill=INK, anchor="middle")
        if sub:
            self.text(cx, cy + 16, sub, size=10.5, weight=400, fill="#444444", anchor="middle")

    def render(self):
        defs = f'''<defs>
<marker id="arrInk" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker>
<marker id="arrTeal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{TEAL}"/></marker>
<marker id="arrGrey" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{GREY}"/></marker>
<marker id="arrCrimson" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{CRIMSON}"/></marker>
</defs>
'''
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
                f'width="{self.w}" height="{self.h}">\n{defs}')
        return head + "\n".join(self.parts) + "\n</svg>\n"
