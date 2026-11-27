"""SVG drawing helpers for the hand-made figures of the book.

Colours never appear here: every shape gets a role (`comb`, `seq`, `ctl`, `mem`, `io`, `hot`,
`data`, `gold`) and the page stylesheet maps roles to the light / dark palette.

    f = Fig(720, 260)
    a = f.box(40, 60, 120, 56, "ALU", "组合逻辑", role="comb")
    r = f.reg(260, 60, 90, 56, "PC")
    f.wire(a.r, "h", r.x, role="data")
    svg = f.svg()
"""
from __future__ import annotations

from dataclasses import dataclass
from html import escape

ROLES = ("comb", "seq", "ctl", "mem", "io", "hot", "data", "gold")


def tw(s: str, size: float = 13, mono: bool = False) -> float:
    """Estimated text width in px."""
    w = 0.0
    for ch in s:
        if ord(ch) > 0x2e80:
            w += size
        elif mono:
            w += size * 0.602
        elif ch in "il.,:;|!'` ":
            w += size * 0.3
        elif ch in "mwMW":
            w += size * 0.85
        elif ch.isupper() or ch.isdigit():
            w += size * 0.64
        else:
            w += size * 0.54
    return w


@dataclass
class Box:
    x: float
    y: float
    w: float
    h: float

    @property
    def cx(self): return self.x + self.w / 2
    @property
    def cy(self): return self.y + self.h / 2
    @property
    def x2(self): return self.x + self.w
    @property
    def y2(self): return self.y + self.h
    @property
    def l(self): return (self.x, self.cy)
    @property
    def r(self): return (self.x + self.w, self.cy)
    @property
    def t(self): return (self.cx, self.y)
    @property
    def b(self): return (self.cx, self.y + self.h)

    def p(self, side: str, frac: float = 0.5) -> tuple[float, float]:
        """Point on a side ('l', 'r', 't', 'b') at fraction `frac` from the top / left."""
        if side == "l":
            return (self.x, self.y + self.h * frac)
        if side == "r":
            return (self.x + self.w, self.y + self.h * frac)
        if side == "t":
            return (self.x + self.w * frac, self.y)
        return (self.x + self.w * frac, self.y + self.h)


class Fig:
    def __init__(self, w: float, h: float):
        self.w, self.h = w, h
        self.o: list[str] = []

    # ── low level ──────────────────────────────────────────────────────────
    def raw(self, s: str) -> None:
        self.o.append(s)

    def rect(self, x, y, w, h, cls="f-box", rx=8, extra="") -> Box:
        self.o.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" class="{cls}" {extra}/>')
        return Box(x, y, w, h)

    def text(self, x, y, s, size=13, cls="f-ink", anchor="middle", weight=None, mono=False, lh=1.35, extra="") -> None:
        """Text centred vertically on y; '\\n' makes extra lines."""
        lines = str(s).split("\n")
        klass = cls + (" m" if mono else "")
        wt = f' font-weight="{weight}"' if weight else ""
        y0 = y - (len(lines) - 1) * size * lh / 2
        if len(lines) == 1:
            self.o.append(f'<text x="{x:g}" y="{y0:g}" dy=".35em" font-size="{size:g}" text-anchor="{anchor}" class="{klass}"{wt} {extra}>{escape(lines[0])}</text>')
            return
        spans = "".join(f'<tspan x="{x:g}" y="{y0 + i * size * lh:g}" dy=".35em">{escape(t)}</tspan>' for i, t in enumerate(lines))
        self.o.append(f'<text font-size="{size:g}" text-anchor="{anchor}" class="{klass}"{wt} {extra}>{spans}</text>')

    def line(self, x1, y1, x2, y2, role=None, width=1.6, dash=False, arrow=False, cls="") -> None:
        self.wire((x1, y1), "to", x2, y2, role=role, width=width, dash=dash, arrow=arrow, cls=cls, radius=0)

    def wire(self, start, *steps, role=None, arrow=True, bus=False, dash=False, width=None, both=False, radius=7, cls="") -> tuple[float, float]:
        """Orthogonal polyline: start point then steps 'h', x / 'v', y / 'to', x, y.  Returns the end point."""
        pts = [tuple(start)]
        i = 0
        while i < len(steps):
            op = steps[i]
            x, y = pts[-1]
            if op == "h":
                pts.append((steps[i + 1], y)); i += 2
            elif op == "v":
                pts.append((x, steps[i + 1])); i += 2
            elif op == "dh":
                pts.append((x + steps[i + 1], y)); i += 2
            elif op == "dv":
                pts.append((x, y + steps[i + 1])); i += 2
            elif op == "to":
                pts.append((steps[i + 1], steps[i + 2])); i += 3
            else:
                raise ValueError(f"wire step {op!r}")
        d = [f"M{pts[0][0]:g},{pts[0][1]:g}"]
        for k in range(1, len(pts)):
            px, py = pts[k]
            if radius and 0 < k < len(pts) - 1:
                ax, ay = pts[k - 1]
                nx, ny = pts[k + 1]
                r1 = min(radius, (abs(px - ax) + abs(py - ay)) / 2, (abs(nx - px) + abs(ny - py)) / 2)
                def toward(fx, fy, tx, ty, r):
                    dist = ((tx - fx) ** 2 + (ty - fy) ** 2) ** 0.5 or 1
                    return (fx + (tx - fx) * r / dist, fy + (ty - fy) * r / dist)
                e = toward(px, py, ax, ay, r1)
                s = toward(px, py, nx, ny, r1)
                d.append(f"L{e[0]:g},{e[1]:g} Q{px:g},{py:g} {s[0]:g},{s[1]:g}")
            else:
                d.append(f"L{px:g},{py:g}")
        klass = "f-wire" + (f" s-{role}" if role else "") + (" f-bus" if bus else "") + (" f-dash" if dash else "") + (f" {cls}" if cls else "")
        mk = role or "ink"
        attrs = f' marker-end="url(#ah-{mk})"' if arrow else ""
        if both:
            attrs += f' marker-start="url(#ah-{mk})"'
        if width:
            attrs += f' style="stroke-width:{width:g}"'
        self.o.append(f'<path d="{" ".join(d)}" class="{klass}"{attrs}/>')
        return pts[-1]

    def dot(self, x, y, role=None, r=3.2) -> None:
        self.o.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" class="b-{role or "ink"}"/>')

    # ── blocks ─────────────────────────────────────────────────────────────
    def box(self, x, y, w, h, title="", sub=None, role="comb", rx=9, size=14, mono=False, dash=False, weight=650) -> Box:
        self.rect(x, y, w, h, f"f-{role}", rx, 'stroke-width="1.5"' + (' stroke-dasharray="5 4"' if dash else ""))
        if title and sub:
            self.text(x + w / 2, y + h / 2 - 9, title, size, "f-ink", weight=weight, mono=mono)
            self.text(x + w / 2, y + h / 2 + 10, sub, 11.5, "f-ink2")
        elif title:
            self.text(x + w / 2, y + h / 2, title, size, "f-ink", weight=weight, mono=mono)
        return Box(x, y, w, h)

    def reg(self, x, y, w, h, title="", sub=None, role="seq", size=14, mono=False) -> Box:
        """Register: a box with the clock wedge at the bottom edge."""
        if sub:      # two lines of text sit a little higher, clear of the clock wedge
            b = self.box(x, y, w, h, role=role, rx=5)
            self.text(x + w / 2, y + h / 2 - 11, title, size, "f-ink", weight=650, mono=mono)
            self.text(x + w / 2, y + h / 2 + 6, sub, 11.5, "f-ink2")
        else:
            b = self.box(x, y, w, h, title, role=role, rx=5, size=size, mono=mono)
        cx = x + w / 2
        self.o.append(f'<path d="M{cx - 7:g},{y + h:g} L{cx:g},{y + h - 9:g} L{cx + 7:g},{y + h:g}" class="b-none s-{role}" stroke-width="1.5"/>')
        return b

    def group(self, x, y, w, h, title="", role="io", size=12, pos="tl") -> Box:
        """Dashed frame with a small caption on its border."""
        self.o.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="12" class="b-none s-{role}" stroke-width="1.3" stroke-dasharray="6 5" opacity=".8"/>')
        if title:
            wlab = tw(title, size) + 14
            tx = x + 14 if pos == "tl" else x + w - 14 - wlab
            self.o.append(f'<rect x="{tx:g}" y="{y - 10:g}" width="{wlab:g}" height="20" rx="6" class="b-paper"/>')
            self.text(tx + wlab / 2, y, title, size, f"t-{role}", weight=650)
        return Box(x, y, w, h)

    def pill(self, x, y, s, role="io", size=11.5, mono=False, solid=False, anchor="middle") -> Box:
        w = tw(s, size, mono) + 16
        x0 = x - w / 2 if anchor == "middle" else x if anchor == "start" else x - w
        if solid:
            self.o.append(f'<rect x="{x0:g}" y="{y - 10:g}" width="{w:g}" height="20" rx="10" class="b-{role}"/>')
            self.text(x0 + w / 2, y, s, size, "b-paper", weight=650, mono=mono)
        else:
            self.o.append(f'<rect x="{x0:g}" y="{y - 10:g}" width="{w:g}" height="20" rx="10" class="f-{role}" stroke-width="1.1"/>')
            self.text(x0 + w / 2, y, s, size, f"t-{role}", weight=650, mono=mono)
        return Box(x0, y - 10, w, 20)

    def badge(self, x, y, s, role="data", r=11) -> None:
        self.o.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" class="b-{role}"/>')
        self.text(x, y, s, r * 1.05, "b-paper", weight=700, mono=True)

    def note(self, x, y, s, role="gold", size=12, w=None, anchor="middle") -> Box:
        """Small rounded caption box (multi-line with \\n)."""
        lines = str(s).split("\n")
        ww = w or max(tw(t, size) for t in lines) + 20
        hh = len(lines) * size * 1.4 + 12
        x0 = x - ww / 2 if anchor == "middle" else x if anchor == "start" else x - ww
        self.o.append(f'<rect x="{x0:g}" y="{y - hh / 2:g}" width="{ww:g}" height="{hh:g}" rx="7" class="f-{role}" stroke-width="1"/>')
        self.text(x0 + ww / 2, y, s, size, "f-ink", lh=1.4)
        return Box(x0, y - hh / 2, ww, hh)

    def brace(self, x1, x2, y, s="", up=True, role="io", size=12) -> None:
        d = -1 if up else 1
        m = (x1 + x2) / 2
        self.o.append(f'<path d="M{x1:g},{y:g} v{6 * d} H{m - 5:g} l5,{5 * d} l5,{-5 * d} H{x2:g} v{-6 * d}" class="b-none s-{role}" stroke-width="1.3"/>')
        if s:
            self.text(m, y + 22 * d, s, size, f"t-{role}", weight=600)

    # ── logic symbols ──────────────────────────────────────────────────────
    def mux(self, x, y, h=64, w=26, n=2, role="ctl", labels=None, sel_top=False) -> dict:
        """Trapezoid multiplexer, inputs on the left.  Returns {'i': [pts], 'o': pt, 's': pt}."""
        sl = min(h * 0.18, 13)
        self.o.append(f'<path d="M{x:g},{y:g} L{x + w:g},{y + sl:g} L{x + w:g},{y + h - sl:g} L{x:g},{y + h:g} Z" class="f-{role}" stroke-width="1.5" stroke-linejoin="round"/>')
        ins = [(x, y + h * (k + 1) / (n + 1)) for k in range(n)]
        for k, (ix, iy) in enumerate(ins):
            lab = labels[k] if labels else str(k)
            self.text(ix + 8, iy, lab, 10.5, f"t-{role}", weight=700, mono=True)
        s = (x + w / 2, y + sl / 2) if sel_top else (x + w / 2, y + h - sl / 2)
        return {"i": ins, "o": (x + w, y + h / 2), "s": s, "box": Box(x, y, w, h)}

    def gate(self, kind: str, x, y, s=1.0, role="comb") -> dict:
        """Logic gate drawn in a 46×34 box at (x, y).  kind: and or xor not nand nor xnor buf."""
        w, h = 46 * s, 34 * s
        k = kind.lower()
        base = k.replace("n", "", 1) if k in ("nand", "nor", "xnor") else ("buf" if k == "not" else k)
        inv = k in ("nand", "nor", "xnor", "not")
        body_w = w - (8 * s if inv else 0)
        if base == "and":
            d = f"M{x:g},{y:g} H{x + body_w - h / 2:g} A{h / 2:g},{h / 2:g} 0 0 1 {x + body_w - h / 2:g},{y + h:g} H{x:g} Z"
        elif base in ("or", "xor"):
            d = (f"M{x:g},{y:g} Q{x + body_w * .55:g},{y:g} {x + body_w:g},{y + h / 2:g} "
                 f"Q{x + body_w * .55:g},{y + h:g} {x:g},{y + h:g} Q{x + 9 * s:g},{y + h / 2:g} {x:g},{y:g} Z")
        else:  # buf / not
            d = f"M{x:g},{y:g} L{x + body_w:g},{y + h / 2:g} L{x:g},{y + h:g} Z"
        self.o.append(f'<path d="{d}" class="f-{role}" stroke-width="1.5" stroke-linejoin="round"/>')
        if base == "xor":
            self.o.append(f'<path d="M{x - 5 * s:g},{y:g} Q{x + 4 * s:g},{y + h / 2:g} {x - 5 * s:g},{y + h:g}" class="b-none s-{role}" stroke-width="1.5"/>')
        if inv:
            self.o.append(f'<circle cx="{x + body_w + 4 * s:g}" cy="{y + h / 2:g}" r="{3.6 * s:g}" class="f-{role}" stroke-width="1.5"/>')
        dx = 4 * s if base in ("or", "xor") else 0
        ins = [(x + dx, y + h * .28), (x + dx, y + h * .72)] if base not in ("buf",) else [(x, y + h / 2)]
        return {"i": ins, "a": ins[0], "b": ins[-1], "o": (x + w, y + h / 2), "box": Box(x, y, w, h)}

    def alu(self, x, y, w=70, h=110, title="ALU", role="comb") -> dict:
        """The classic notched ALU outline; inputs a, b on the left, result on the right."""
        n = h * .16
        d = (f"M{x:g},{y:g} L{x + w:g},{y + h * .22:g} L{x + w:g},{y + h * .78:g} L{x:g},{y + h:g} "
             f"L{x:g},{y + h / 2 + n:g} L{x + w * .22:g},{y + h / 2:g} L{x:g},{y + h / 2 - n:g} Z")
        self.o.append(f'<path d="{d}" class="f-{role}" stroke-width="1.5" stroke-linejoin="round"/>')
        self.text(x + w * .6, y + h / 2, title, 13.5, "f-ink", weight=650)
        return {"a": (x, y + h * .2), "b": (x, y + h * .8), "o": (x + w, y + h / 2), "op": (x + w * .55, y + h * .88),
                "top": (x + w * .55, y + h * .12), "box": Box(x, y, w, h)}

    def adder(self, x, y, r=15, sym="+", role="comb") -> dict:
        self.o.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" class="f-{role}" stroke-width="1.5"/>')
        self.text(x, y, sym, r * 1.15, f"t-{role}", weight=700)
        return {"l": (x - r, y), "r": (x + r, y), "t": (x, y - r), "b": (x, y + r), "tl": (x - r * .7, y - r * .7), "bl": (x - r * .7, y + r * .7)}

    # ── bit fields ─────────────────────────────────────────────────────────
    def bits(self, x, y, fields, total=32, bit_w=19.0, h=36, numbers=True, size=12.5) -> list[Box]:
        """Bit-field strip.  fields: (hi, lo, label, role[, value]) with bit numbers; MSB on the left."""
        out = []
        for fld in fields:
            hi, lo, label, role = fld[:4]
            fx = x + (total - 1 - hi) * bit_w
            fw = (hi - lo + 1) * bit_w
            self.o.append(f'<rect x="{fx:g}" y="{y:g}" width="{fw:g}" height="{h:g}" rx="4" class="f-{role}" stroke-width="1.4"/>')
            if len(fld) > 4 and fld[4] is not None:
                self.text(fx + fw / 2, y + h / 2 - 8, label, size - 1, f"t-{role}", weight=650)
                self.text(fx + fw / 2, y + h / 2 + 8, fld[4], size - 1, "f-ink", mono=True, weight=600)
            else:
                self.text(fx + fw / 2, y + h / 2, label, size, "f-ink", weight=650, mono=True)
            if numbers:
                self.text(fx + 3, y - 9, str(hi), 10, "f-dim", anchor="start", mono=True)
                if hi != lo:
                    self.text(fx + fw - 3, y - 9, str(lo), 10, "f-dim", anchor="end", mono=True)
            out.append(Box(fx, y, fw, h))
        return out

    def cells(self, x, y, values, cw=30, h=30, role="io", size=13, mono=True, gap=0) -> list[Box]:
        """A row of equal cells, one value each (bit strings, array slots)."""
        out = []
        for i, v in enumerate(values):
            r, txt = (v[1], v[0]) if isinstance(v, tuple) else (role, v)
            cx = x + i * (cw + gap)
            self.o.append(f'<rect x="{cx:g}" y="{y:g}" width="{cw:g}" height="{h:g}" rx="4" class="f-{r}" stroke-width="1.3"/>')
            self.text(cx + cw / 2, y + h / 2, txt, size, "f-ink", mono=mono, weight=600)
            out.append(Box(cx, y, cw, h))
        return out

    # ── output ─────────────────────────────────────────────────────────────
    def svg(self) -> str:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w:g} {self.h:g}" width="{self.w:g}" height="{self.h:g}" role="img">'
                + "".join(self.o) + "</svg>")


def defs_svg() -> str:
    """Arrow heads and hatch patterns shared by every figure on a page (emitted once per page)."""
    parts = []
    for role in ("ink",) + ROLES:
        parts.append(f'<marker id="ah-{role}" viewBox="0 0 10 10" refX="8.6" refY="5" markerWidth="8.5" markerHeight="8.5" '
                     f'markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0.5,1 L9.5,5 L0.5,9 Z" class="b-{role}"/></marker>')
    parts.append('<pattern id="hatch-x" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                 '<line x1="0" y1="0" x2="0" y2="6" style="stroke:var(--wave-x);stroke-width:2;opacity:.5"/></pattern>')
    return ('<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>' + "".join(parts) + "</defs></svg>")
