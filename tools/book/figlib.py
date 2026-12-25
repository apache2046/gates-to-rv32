"""手绘 SVG 图的小工具箱。

图里不写颜色，只写角色：comb 组合逻辑 · seq 寄存器 / 时钟 · ctl 控制 · mem 存储 · io 外部 / 中性 · hot 警示 · data 数据 · gold 强调。
页面样式把角色对应到浅色 / 深色两套颜色。坐标单位是像素，页面正文宽 880，图宽一般取 760 – 860。

    f = Fig(800, 260)
    a = f.box(40, 60, 120, 56, "ALU", "组合逻辑", role="comb")
    r = f.reg(260, 60, 90, 56, "PC")
    f.wire(a.r, "h", r.x, role="data")

高一层的零件：wave（示意波形） state / arc / loop（状态图） pipe（流水线时空图） stack（地址映射、栈） grid（表格） nmos / pmos（晶体管）。
每张图画完后构建脚本会调用 lint()：文字出界、互相压住、比框还宽，都会报出来，看到就要改。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from html import escape

ROLES = ("comb", "seq", "ctl", "mem", "io", "hot", "data", "gold")


def tw(s: str, size: float = 13, mono: bool = False) -> float:
    """估算文字宽度（像素）。"""
    w = 0.0
    for ch in s:
        if ord(ch) > 0x2e80 or ch in "“”‘’…—":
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
        """边上的一点：side 取 'l' 'r' 't' 'b'，frac 从上 / 从左算起。"""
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
        self._texts: list[tuple[float, float, float, float, str, bool]] = []     # x0 y0 x1 y1 文字 允许重叠
        self._msgs: list[str] = []

    # ── 底层 ───────────────────────────────────────────────────────────────
    def raw(self, s: str) -> None:
        self.o.append(s)

    def rect(self, x, y, w, h, cls="f-box", rx=8, extra="") -> Box:
        self.o.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" class="{cls}" {extra}/>')
        return Box(x, y, w, h)

    def text(self, x, y, s, size=13, cls="f-ink", anchor="middle", weight=None, mono=False, lh=1.35, extra="", over=False) -> None:
        """文字，竖直方向以 y 为中心；'\\n' 换行。over=True：明知会压住别的文字（比如叠在波形上），检查时放过。"""
        lines = str(s).split("\n")
        klass = cls + (" m" if mono else "")
        wt = f' font-weight="{weight}"' if weight else ""
        y0 = y - (len(lines) - 1) * size * lh / 2
        for i, t in enumerate(lines):
            wid = tw(t, size, mono) * (1.03 if (weight or 0) >= 650 else 1.0)
            xa = x - wid / 2 if anchor == "middle" else x if anchor == "start" else x - wid
            yy = y0 + i * size * lh
            self._texts.append((xa, yy - size * 0.55, xa + wid, yy + size * 0.55, t, over))
        if len(lines) == 1:
            self.o.append(f'<text x="{x:g}" y="{y0:g}" dy=".35em" font-size="{size:g}" text-anchor="{anchor}" class="{klass}"{wt} {extra}>{escape(lines[0])}</text>')
            return
        spans = "".join(f'<tspan x="{x:g}" y="{y0 + i * size * lh:g}" dy=".35em">{escape(t)}</tspan>' for i, t in enumerate(lines))
        self.o.append(f'<text font-size="{size:g}" text-anchor="{anchor}" class="{klass}"{wt} {extra}>{spans}</text>')

    def line(self, x1, y1, x2, y2, role=None, width=1.6, dash=False, arrow=False, cls="") -> None:
        self.wire((x1, y1), "to", x2, y2, role=role, width=width, dash=dash, arrow=arrow, cls=cls, radius=0)

    def wire(self, start, *steps, role=None, arrow=True, bus=False, dash=False, width=None, both=False, radius=7, cls="") -> tuple[float, float]:
        """直角折线：起点之后跟若干步 'h',x / 'v',y / 'dh',dx / 'dv',dy / 'to',x,y。返回终点。"""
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
                raise ValueError(f"wire 不认识这一步：{op!r}")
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
        mk = role if role in ROLES else "ink"
        attrs = f' marker-end="url(#ah-{mk})"' if arrow else ""
        if both:
            attrs += f' marker-start="url(#ah-{mk})"'
        if width:
            attrs += f' style="stroke-width:{width:g}"'
        self.o.append(f'<path d="{" ".join(d)}" class="{klass}"{attrs}/>')
        return pts[-1]

    def dot(self, x, y, role=None, r=3.2) -> None:
        self.o.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" class="b-{role or "ink"}"/>')

    # ── 方框一类 ───────────────────────────────────────────────────────────
    def _fits(self, w: float, s: str, size: float, mono: bool) -> None:
        for t in str(s).split("\n"):
            if tw(t, size, mono) > w - 6:
                self._msgs.append(f"文字比框宽：“{t}”约 {tw(t, size, mono):.0f}px，框 {w:.0f}px")

    def box(self, x, y, w, h, title="", sub=None, role="comb", rx=9, size=14, mono=False, dash=False, weight=650) -> Box:
        self.rect(x, y, w, h, f"f-{role}", rx, 'stroke-width="1.5"' + (' stroke-dasharray="5 4"' if dash else ""))
        if title and sub:
            self.text(x + w / 2, y + h / 2 - 9, title, size, "f-ink", weight=weight, mono=mono)
            self.text(x + w / 2, y + h / 2 + 10, sub, 11.5, "f-ink2")
            self._fits(w, sub, 11.5, False)
        elif title:
            self.text(x + w / 2, y + h / 2, title, size, "f-ink", weight=weight, mono=mono)
        if title:
            self._fits(w, title, size, mono)
        return Box(x, y, w, h)

    def reg(self, x, y, w, h, title="", sub=None, role="seq", size=14, mono=False) -> Box:
        """寄存器：底边带时钟三角。"""
        if sub:
            b = self.box(x, y, w, h, role=role, rx=5)
            self.text(x + w / 2, y + h / 2 - 11, title, size, "f-ink", weight=650, mono=mono)
            self.text(x + w / 2, y + h / 2 + 6, sub, 11.5, "f-ink2")
            self._fits(w, title, size, mono)
            self._fits(w, sub, 11.5, False)
        else:
            b = self.box(x, y, w, h, title, role=role, rx=5, size=size, mono=mono)
        cx = x + w / 2
        self.o.append(f'<path d="M{cx - 7:g},{y + h:g} L{cx:g},{y + h - 9:g} L{cx + 7:g},{y + h:g}" class="b-none s-{role}" stroke-width="1.5"/>')
        return b

    def group(self, x, y, w, h, title="", role="io", size=12, pos="tl") -> Box:
        """虚线框，标题骑在边框上。"""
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
        """小圆角说明框（\\n 换行）。"""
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

    # ── 逻辑符号 ───────────────────────────────────────────────────────────
    def mux(self, x, y, h=64, w=26, n=2, role="ctl", labels=None, sel_top=False) -> dict:
        """多路选择器，输入在左。返回 {'i': [各输入点], 'o': 输出点, 's': 选择端}。"""
        sl = min(h * 0.18, 13)
        self.o.append(f'<path d="M{x:g},{y:g} L{x + w:g},{y + sl:g} L{x + w:g},{y + h - sl:g} L{x:g},{y + h:g} Z" class="f-{role}" stroke-width="1.5" stroke-linejoin="round"/>')
        ins = [(x, y + h * (k + 1) / (n + 1)) for k in range(n)]
        for k, (ix, iy) in enumerate(ins):
            lab = labels[k] if labels else str(k)
            self.text(ix + 8, iy, lab, 10.5, f"t-{role}", weight=700, mono=True)
        s = (x + w / 2, y + sl / 2) if sel_top else (x + w / 2, y + h - sl / 2)
        return {"i": ins, "o": (x + w, y + h / 2), "s": s, "box": Box(x, y, w, h)}

    def gate(self, kind: str, x, y, s=1.0, role="comb") -> dict:
        """逻辑门，画在 (x, y) 起 46×34 的框里。kind：and or xor not nand nor xnor buf。"""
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
        else:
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
        """带缺口的 ALU 外形；输入 a、b 在左，结果在右。"""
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

    def fet(self, kind: str, x, y, s=1.0, role=None, on=None) -> dict:
        """MOS 管：kind 'n' 或 'p'，(x, y) 是沟道中点，竖放，栅极在左。on=True / False 用颜色表示导通 / 截止。
        返回 {'g': 栅极, 't': 上端, 'b': 下端}。"""
        role = role or ("mem" if on else "io" if on is False else "comb")
        dash = ' stroke-dasharray="4 3"' if on is False else ""
        a = f'class="b-none s-{role}" stroke-width="{2.4 if on else 1.8}" stroke-linecap="round"'
        g = 13 * s
        self.o.append(f'<path d="M{x:g},{y - 26 * s:g} V{y - 12 * s:g} H{x - 8 * s:g} V{y + 12 * s:g} H{x:g} V{y + 26 * s:g}" {a}{dash}/>')
        self.o.append(f'<path d="M{x - g:g},{y - 12 * s:g} V{y + 12 * s:g}" class="b-none s-{role}" stroke-width="{2.2 * s:g}"/>')
        gx = x - g
        if kind == "p":
            self.o.append(f'<circle cx="{gx - 4.5 * s:g}" cy="{y:g}" r="{3.6 * s:g}" class="b-paper s-{role}" stroke-width="1.6"/>')
            gx -= 8 * s
        self.o.append(f'<path d="M{gx:g},{y:g} H{x - 30 * s:g}" class="b-none s-{role}" stroke-width="1.8"/>')
        return {"g": (x - 30 * s, y), "t": (x, y - 26 * s), "b": (x, y + 26 * s)}

    # ── 位段、格子、表 ─────────────────────────────────────────────────────
    def bits(self, x, y, fields, total=32, bit_w=19.0, h=36, numbers=True, size=12.5) -> list[Box]:
        """位段条。fields：(高位, 低位, 名字, 角色[, 值])，最高位在左。"""
        out = []
        for fld in fields:
            hi, lo, label, role = fld[:4]
            fx = x + (total - 1 - hi) * bit_w
            fw = (hi - lo + 1) * bit_w
            self.o.append(f'<rect x="{fx:g}" y="{y:g}" width="{fw:g}" height="{h:g}" rx="4" class="f-{role}" stroke-width="1.4"/>')
            if len(fld) > 4 and fld[4] is not None:
                self.text(fx + fw / 2, y + h / 2 - 8, label, size - 1, f"t-{role}", weight=650)
                self.text(fx + fw / 2, y + h / 2 + 8, fld[4], size - 1, "f-ink", mono=True, weight=600)
                self._fits(fw + 4, fld[4], size - 1, True)
            else:
                self.text(fx + fw / 2, y + h / 2, label, size, "f-ink", weight=650, mono=True)
            self._fits(fw + 4, label, size - 1, True)
            if numbers:
                self.text(fx + 3, y - 9, str(hi), 10, "f-dim", anchor="start", mono=True, over=True)
                if hi != lo:
                    self.text(fx + fw - 3, y - 9, str(lo), 10, "f-dim", anchor="end", mono=True, over=True)
            out.append(Box(fx, y, fw, h))
        return out

    def cells(self, x, y, values, cw=30, h=30, role="io", size=13, mono=True, gap=0) -> list[Box]:
        """一排等宽的格子；每个值写成 '1' 或 ('1', 角色)。"""
        out = []
        for i, v in enumerate(values):
            r, txt = (v[1], v[0]) if isinstance(v, tuple) else (role, v)
            cx = x + i * (cw + gap)
            self.o.append(f'<rect x="{cx:g}" y="{y:g}" width="{cw:g}" height="{h:g}" rx="4" class="f-{r}" stroke-width="1.3"/>')
            if txt != "":
                self.text(cx + cw / 2, y + h / 2, txt, size, "f-ink", mono=mono, weight=600)
                self._fits(cw + 4, txt, size, mono)
            out.append(Box(cx, y, cw, h))
        return out

    def grid(self, x, y, rows, colw, rh=28, head=True, size=12.5, mono=False) -> Box:
        """小表格。rows 的每格写成 '文字' 或 ('文字', 角色)；head=True 时第一行是表头。colw 是各列宽。"""
        total = sum(colw)
        for i, row in enumerate(rows):
            cx = x
            for j, v in enumerate(row):
                role, txt = (v[1], v[0]) if isinstance(v, tuple) else (None, v)
                cls = f"f-{role}" if role else ("f-io" if head and i == 0 else "f-paper")
                self.o.append(f'<rect x="{cx:g}" y="{y + i * rh:g}" width="{colw[j]:g}" height="{rh:g}" class="{cls}" stroke-width="1"/>')
                if txt != "":
                    self.text(cx + colw[j] / 2, y + i * rh + rh / 2, txt, size, "f-ink2" if head and i == 0 else "f-ink",
                              weight=650 if head and i == 0 else None, mono=mono and not (head and i == 0))
                    self._fits(colw[j] + 4, txt, size, mono)
                cx += colw[j]
        return Box(x, y, total, rh * len(rows))

    def stack(self, x, y, w, items, up=False, size=13) -> dict[str, Box]:
        """竖排的块（存储映射、栈帧、软件分层）。items：(名字, 高度, 角色[, 右侧注释[, 左侧地址]])，自上而下。"""
        out, yy = {}, y
        for it in items:
            name, h, role = it[:3]
            self.o.append(f'<rect x="{x:g}" y="{yy:g}" width="{w:g}" height="{h:g}" rx="3" class="f-{role}" stroke-width="1.3"/>')
            self.text(x + w / 2, yy + h / 2, name, size, "f-ink", weight=600)
            self._fits(w, name, size, False)
            if len(it) > 3 and it[3]:
                self.text(x + w + 10, yy + h / 2, it[3], 12, "f-ink2", anchor="start")
            if len(it) > 4 and it[4]:
                self.text(x - 8, yy + (h if up else 0) + (0 if up else 7), it[4], 11.5, "f-dim", anchor="end", mono=True)
            out[name] = Box(x, yy, w, h)
            yy += h
        return out

    # ── 示意波形 ───────────────────────────────────────────────────────────
    def wave(self, x, y, spec: str, cell=30.0, h=20.0, role="data", name="", labels=None, width=1.9) -> Box:
        """示意波形（不是仿真结果；仿真波形用 @wave）。(x, y) 是左上角，每个字符占 cell 像素：
        0 1 低 / 高   p 一个时钟周期（先高后低）   n 反相的时钟   . 延续前一个   x 不确定   z 高阻   = 总线值（文字依次取自 labels）"""
        hi, lo, mid = y, y + h, y + h / 2
        if name:
            self.text(x - 10, mid, name, 13, "f-ink", mono=name.isascii(), weight=700, anchor="end")
        labels = list(labels or [])
        segs: list[tuple[str, int, int]] = []
        for i, c in enumerate(spec):
            if c == "." and segs:
                segs[-1] = (segs[-1][0], segs[-1][1], i + 1)
            else:
                segs.append((c, i, i + 1))
        d, last = [], None

        def go(px, py):
            nonlocal last
            if last is None:
                d.append(f"M{px:g},{py:g}")
            else:
                if last[1] != py:
                    d.append(f"V{py:g}")
                d.append(f"H{px:g}")
            last = (px, py)
        for c, a, b in segs:
            xa, xb = x + a * cell, x + b * cell
            if c in "01":
                yy = hi if c == "1" else lo
                go(xa, last[1] if last else yy)
                go(xa, yy)
                go(xb, yy)
            elif c in "pn":
                for k in range(a, b):
                    xs = x + k * cell
                    y1, y2 = (hi, lo) if c == "p" else (lo, hi)
                    go(xs, last[1] if last else y1)
                    go(xs, y1)
                    go(xs + cell / 2, y1)
                    go(xs + cell / 2, y2)
                    go(xs + cell, y2)
            else:
                if d:
                    self.o.append(f'<path d="{" ".join(d)}" class="f-wire s-{role}" style="stroke-width:{width:g}"/>')
                    d.clear()
                last = None
                s = min(5, (xb - xa) / 4)
                if c == "z":
                    self.o.append(f'<path d="M{xa:g},{mid:g} H{xb:g}" class="f-wire f-dash s-gold" style="stroke-width:{width:g}"/>')
                else:
                    r2 = "hot" if c == "x" else role
                    self.o.append(f'<path d="M{xa:g},{mid:g} L{xa + s:g},{hi:g} H{xb - s:g} L{xb:g},{mid:g} L{xb - s:g},{lo:g} H{xa + s:g} Z" class="f-{r2}" stroke-width="1.4" stroke-linejoin="round"/>')
                    txt = labels.pop(0) if c == "=" and labels else ("x" if c == "x" else "")
                    if txt:
                        self.text((xa + xb) / 2, mid, txt, 11.5, "f-ink" if c != "x" else "t-hot", mono=True, weight=600)
                        self._fits(xb - xa + 2, txt, 11.5, True)
        if d:
            self.o.append(f'<path d="{" ".join(d)}" class="f-wire s-{role}" style="stroke-width:{width:g}"/>')
        return Box(x, y, len(spec) * cell, h)

    # ── 状态图 ─────────────────────────────────────────────────────────────
    def state(self, x, y, label, sub="", r=30, role="io", start=False) -> dict:
        """圆形状态。start=True 画出初始状态的箭头。返回值交给 arc / loop 用。"""
        self.o.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" class="f-{role}" stroke-width="1.8"/>')
        if sub:
            self.text(x, y - 7, label, 12.5, "f-ink", weight=700, mono=label.isascii())
            self.text(x, y + 9, sub, 10.5, "f-ink2", mono=sub.isascii())
        else:
            self.text(x, y, label, 13, "f-ink", weight=700, mono=label.isascii())
        self._fits(2 * r + 4, label, 12.5, label.isascii())
        if start:
            self.wire((x - r - 34, y), "h", x - r - 2, role="seq")
        return {"x": x, "y": y, "r": r}

    def arc(self, a: dict, b: dict, label="", bend=0.22, role=None, size=11.5, at=0.5, off=11) -> None:
        """从状态 a 到 b 的弧线。bend > 0 向前进方向的左侧弯，< 0 向右侧弯，0 是直线。at 是标签在弧上的位置。"""
        ax, ay, bx, by = a["x"], a["y"], b["x"], b["y"]
        dx, dy = bx - ax, by - ay
        dist = math.hypot(dx, dy) or 1
        nx, ny = dy / dist, -dx / dist
        cx, cy = (ax + bx) / 2 + nx * dist * bend * 2, (ay + by) / 2 + ny * dist * bend * 2

        def edge(px, py, qx, qy, r):
            ln = math.hypot(qx - px, qy - py) or 1
            return px + (qx - px) * r / ln, py + (qy - py) * r / ln
        sx, sy = edge(ax, ay, cx, cy, a["r"] + 1)
        ex, ey = edge(bx, by, cx, cy, b["r"] + 3)
        mk = role if role in ROLES else "ink"
        self.o.append(f'<path d="M{sx:g},{sy:g} Q{cx:g},{cy:g} {ex:g},{ey:g}" class="f-wire{f" s-{role}" if role else ""}" marker-end="url(#ah-{mk})"/>')
        if label:
            t = at
            mx = (1 - t) ** 2 * sx + 2 * t * (1 - t) * cx + t * t * ex
            my = (1 - t) ** 2 * sy + 2 * t * (1 - t) * cy + t * t * ey
            side = 1 if bend >= 0 else -1
            lx, ly = mx + nx * off * side, my + ny * off * side
            anchor = "middle" if abs(nx) < 0.5 else ("start" if nx * side > 0 else "end")
            self.text(lx, ly, label, size, f"t-{role}" if role else "f-ink2", anchor=anchor, mono=label.isascii(), weight=600)

    def loop(self, a: dict, label="", at="t", role=None, size=11.5) -> None:
        """自环。at：t 上 / b 下 / l 左 / r 右。"""
        x, y, r = a["x"], a["y"], a["r"]
        ang = {"t": -90, "b": 90, "l": 180, "r": 0}[at]
        a1, a2 = math.radians(ang - 28), math.radians(ang + 28)
        p1 = (x + r * math.cos(a1), y + r * math.sin(a1))
        p2 = (x + (r + 2) * math.cos(a2), y + (r + 2) * math.sin(a2))
        k = r + 44
        c1 = (x + k * math.cos(math.radians(ang - 34)), y + k * math.sin(math.radians(ang - 34)))
        c2 = (x + k * math.cos(math.radians(ang + 34)), y + k * math.sin(math.radians(ang + 34)))
        mk = role if role in ROLES else "ink"
        self.o.append(f'<path d="M{p1[0]:g},{p1[1]:g} C{c1[0]:g},{c1[1]:g} {c2[0]:g},{c2[1]:g} {p2[0]:g},{p2[1]:g}" class="f-wire{f" s-{role}" if role else ""}" marker-end="url(#ah-{mk})"/>')
        if label:
            d = r + 43
            lx, ly = x + d * math.cos(math.radians(ang)), y + d * math.sin(math.radians(ang))
            self.text(lx, ly, label, size, f"t-{role}" if role else "f-ink2", mono=label.isascii(), weight=600,
                      anchor={"t": "middle", "b": "middle", "l": "end", "r": "start"}[at])

    # ── 流水线时空图（示意；实测的用 @gen pipeview）─────────────────────────
    STAGE = {"IF": "io", "ID": "ctl", "EX": "comb", "MEM": "mem", "WB": "seq", "F": "io", "D": "ctl", "X": "comb", "M": "mem", "W": "seq"}

    def pipe(self, x, y, rows, n=None, cw=46, rh=32, label_w=170, first=1) -> dict[tuple[int, int], Box]:
        """rows：(指令文字, 起始周期, ['IF','ID','ID*','EX','MEM','WB'])；带 * 的是停顿重复，'-' 是气泡，'!X' 是被作废。
        返回 {(行号, 周期): Box}，方便再画转发箭头。"""
        n = n or max(s + len(st) - 1 for _, s, st in rows) - first + 1
        for c in range(n):
            self.text(x + label_w + c * cw + cw / 2, y, str(first + c), 11, "f-dim", mono=True)
        out = {}
        for i, (lab, s, stages) in enumerate(rows):
            yy = y + 16 + i * rh
            self.text(x, yy + (rh - 8) / 2, lab, 12, "f-ink", anchor="start", mono=True, weight=600)
            if tw(lab, 12, True) > label_w - 4:
                self._msgs.append(f"时空图的指令文字太长：{lab}")
            for k, st in enumerate(stages):
                c = s + k - first
                bx = x + label_w + c * cw
                name = st.strip("*!")
                role = self.STAGE.get(name, "io")
                if st == "-":
                    self.o.append(f'<circle cx="{bx + cw / 2:g}" cy="{yy + (rh - 8) / 2:g}" r="7" class="b-none s-dim" stroke-width="1.3" stroke-dasharray="3 3"/>')
                    continue
                dash = ' stroke-dasharray="4 3"' if st.endswith("*") else ""
                op = ' opacity=".45"' if st.startswith("!") else ""
                self.o.append(f'<rect x="{bx + 1.5:g}" y="{yy:g}" width="{cw - 3:g}" height="{rh - 8:g}" rx="5" class="f-{role}" stroke-width="1.4"{dash}{op}/>')
                self.text(bx + cw / 2, yy + (rh - 8) / 2, name, 11, f"t-{role}", mono=True, weight=700)
                if st.startswith("!"):
                    self.o.append(f'<path d="M{bx + 6:g},{yy + 3:g} L{bx + cw - 6:g},{yy + rh - 11:g} M{bx + cw - 6:g},{yy + 3:g} L{bx + 6:g},{yy + rh - 11:g}" class="b-none s-hot" stroke-width="1.8"/>')
                out[(i, s + k)] = Box(bx + 1.5, yy, cw - 3, rh - 8)
        return out

    # ── 检查与输出 ─────────────────────────────────────────────────────────
    def lint(self) -> list[str]:
        out = list(dict.fromkeys(self._msgs))
        for (x0, y0, x1, y1, t, _) in self._texts:
            if t.strip() and (x0 < -1 or x1 > self.w + 1 or y0 < -1 or y1 > self.h + 1):
                out.append(f"文字出界：“{t}”（{x0:.0f},{y0:.0f}）–（{x1:.0f},{y1:.0f}），图 {self.w:g}×{self.h:g}")
        ts = [t for t in self._texts if t[4].strip()]
        for i in range(len(ts)):
            for j in range(i + 1, len(ts)):
                a, b = ts[i], ts[j]
                if a[5] or b[5]:
                    continue
                ox = min(a[2], b[2]) - max(a[0], b[0])
                oy = min(a[3], b[3]) - max(a[1], b[1])
                if ox > 3 and oy > 3:
                    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1
                    if ox * oy > 0.12 * small:
                        out.append(f"文字互相压住：“{a[4]}”和“{b[4]}”")
        return out

    def svg(self) -> str:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w:g} {self.h:g}" width="{self.w:g}" height="{self.h:g}" role="img">'
                + "".join(self.o) + "</svg>")


def defs_svg() -> str:
    """整页共用的箭头和斜纹，每页输出一次。"""
    parts = []
    for role in ("ink",) + ROLES:
        parts.append(f'<marker id="ah-{role}" viewBox="0 0 10 10" refX="8.6" refY="5" markerWidth="8.5" markerHeight="8.5" '
                     f'markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0.5,1 L9.5,5 L0.5,9 Z" class="b-{role}"/></marker>')
    parts.append('<pattern id="hatch-x" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                 '<line x1="0" y1="0" x2="0" y2="6" style="stroke:var(--wave-x);stroke-width:2;opacity:.5"/></pattern>')
    return ('<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>' + "".join(parts) + "</defs></svg>")
