"""把做好的版图画成书里的图（pics/*.svg）。坐标都从 build/flow/<名字>/ 的 DEF 里读，不是示意图。

    python3 pictures.py cores 工具做的 [工具最好的] 手工做的      同一个比例并排放，每个单元按它是哪一块上色
    python3 pictures.py socs 流程做的.def 手工做的              带存储器的整颗芯片
    python3 pictures.py clock 工具做的 手工做的                 时钟树
    python3 pictures.py order 工具摆的 钉住阵列的               寄存器堆的每一位在哪里
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib"), str(ROOT / "tools")]
import cellnet as C  # noqa: E402
import flow as F  # noqa: E402
from gds_draw import Plane, Sheet, View, compose, png_bytes  # noqa: E402
from gds_pics_cpu import blocks, raster  # noqa: E402
from gds_read import read_def, read_lef  # noqa: E402
from hand import widths  # noqa: E402

PICS = HERE / "pics"
INK, DIM = "#e6ebf2", "#9aa7b8"
COLOR = {"logic": "#4a5766", "extra": "#8b98a6", "read": "#1757ac", "regs": "#338ced", "pipe": "#e76624", "csr": "#00a888", "alu": "#a06be0", "clk": "#ffd34d"}
NAME = {"regs": "寄存器堆的存储", "read": "寄存器堆的读出", "pipe": "PC 和流水线寄存器", "csr": "CSR 和计数器", "alu": "ALU", "logic": "其余的逻辑", "clk": "时钟树", "extra": "修时序加的缓冲器"}


class Lay:
    def __init__(self, name: str):
        self.dir = Path(name).parent if name.endswith(".def") else F.OUT / name
        self.d = d = read_def(Path(name) if name.endswith(".def") else next(f for f in (self.dir / "out.def", self.dir / "placed.def") if f.exists()))
        self.w, self.h = d.um(d.die[2]), d.um(d.die[3])
        self.hand = any(i.startswith("ck_") for i in d.insts)
        w = widths()
        self.macros = [i for i in d.insts.values() if i.cell not in w and "sram" in i.cell]
        part = self.parts() if self.hand or any(".rf.n_w" in i for i in d.insts) else blocks(None, d)
        self.cells = [(d.um(i.x), d.um(i.y), d.um(i.x) + w[i.cell] * F.SITE, d.um(i.y) + F.ROW, self.kind(part[i.name], i)) for i in d.insts.values() if i.cell in w and part[i.name] not in ("fill", "tap", "end")]

        self.taps = [w[i.cell] * F.SITE * F.ROW for i in d.insts.values() if "__tap" in i.cell]

    @staticmethod
    def kind(p: str, i) -> str:
        if "__dlxtp" in i.cell:                                # 改过的 RTL 交给工具：寄存器堆用的是工艺库的锁存器
            return "regs"
        if p == "extra" and (i.name.startswith(("clkbuf", "clkload", "delaybuf")) or "dlclkp" in i.cell):
            return "clk"
        return {"other_ff": "pipe"}.get(p, p)

    def parts(self) -> dict[str, str]:
        """手工的网表：单元的名字、时钟是谁给的，就说明了它是哪一块。"""
        clk = {}
        for n in self.d.nets.values():
            src = next((i for i, q in n.pins if q == "GCLK" or q == "X" and i.startswith("ck_")), None)
            for i, q in n.pins:
                if q == "CLK" and src:
                    clk[i] = src
        out = {}
        for i in self.d.insts.values():
            n, k = i.name, i.cell.split("__")[-1]
            out[n] = "fill" if k.startswith(("fill", "decap", "tap")) else "clk" if n.startswith(("ck_", "clkbuf", "clkload", "delaybuf")) or "dlclkp" in k \
                else ("regs" if re.search(r"rf\.[nq]_w", n) else "read") if ".rf." in n else "alu" if ".u_alu." in n \
                else ("csr" if "csr" in clk.get(n, "") else "pipe") if k.startswith("dfxtp") else "csr" if ".u_csr." in n \
                else "extra" if re.match(r"(hold|late|[sz]i?\d|y\dxi?\d|rebuffer|split|place|wire|max|load|fanout)", n) or k.startswith(("dly", "diode")) else "logic"
        return out

    def draw(self, s: Sheet, v: View) -> None:
        by: dict[str, list] = {}
        for *r, p in self.cells:
            by.setdefault(p, []).append(r)
        s.rect(v.ox, v.oy, v.ox + v.w, v.oy + v.h, fill="#141a22")
        raster(s, v, [(COLOR[k], 1, by[k]) for k in COLOR if k in by], 1.6)
        for m in self.macros:
            r = read_lef(F.pnr.pdk() / f"libs.ref/sky130_sram_macros/lef/{m.cell}.lef").macros[m.cell]
            x, y = self.d.um(m.x), self.d.um(m.y)
            q = v.rect((x, y, x + r.w, y + r.h))
            s.rect(*q, fill="#3b4a63", stroke="#c8d2e0", sw=1)
            s.text((q[0] + q[2]) / 2, (q[1] + q[3]) / 2, "SRAM 宏，1 KB", 16, INK, "middle", bold=True)
        s.rect(v.ox, v.oy, v.ox + v.w, v.oy + v.h, stroke=DIM, sw=1.2)


def side(names: list[str], titles: list[str], out: str, wide: float = 960) -> None:
    ls = [Lay(n) for n in names]
    gap = 22
    k = (wide - gap * (len(ls) + 1)) / sum(x.w for x in ls)
    top = max(x.h for x in ls) * k
    s, ox = Sheet(wide, top + 134, title="同一个比例"), float(gap)
    for x, t in zip(ls, titles):
        head, *rest = t.split("|")
        v = View((0, 0, x.w, x.h), x.w * k, ox=ox, oy=58 + top - x.h * k)
        s.text(ox, v.oy - 28, head, 15, INK, bold=True)
        for q in rest[:1]:
            s.text(ox, v.oy - 10, q, 13, DIM)
        x.draw(s, v)
        ox += x.w * k + gap
    a, y = gap, top + 88
    s.scalebar(View((0, 0, ls[0].w, ls[0].h), ls[0].w * k, ox=gap, oy=y - 40), 100, x=wide - 190, y=y + 4)
    for i, p in enumerate(q for q in COLOR if any(c[4] == q for x in ls for c in x.cells)):
        cx, cy = a + (i % 4) * 190, y + (i // 4) * 24
        s.rect(cx, cy - 12, cx + 14, cy + 2, fill=COLOR[p])
        s.text(cx + 21, cy, NAME[p], 13.5)
    save(s, out)


BITS = ["#3f8cf0", "#2fbf7a", "#f2c230", "#ee5c4a"]


def order(names: list[str], titles: list[str]) -> None:
    """同一份网表的两种摆法：寄存器堆的存储和读口按它是第几位上色，八位一种颜色，别的单元都是灰的。排得齐不齐一眼就看出来。"""
    ls, w = [Lay(n) for n in names], widths()
    gap = 22
    k = (960 - gap * (len(ls) + 1)) / sum(x.w for x in ls)
    top = max(x.h for x in ls) * k
    s, ox = Sheet(960, top + 112, title="寄存器堆的每一位在哪里"), float(gap)
    for x, title in zip(ls, titles):
        v, d = View((0, 0, x.w, x.h), x.w * k, ox=ox, oy=58 + top - x.h * k), x.d
        by: dict[int, list] = {}
        for i in d.insts.values():
            if i.cell in w and not re.search(r"__(fill|decap|tap)", i.cell):
                m = re.search(r"\.rf\.(?:[nq]_w\d+|r[12])_b(\d+)", i.name)
                by.setdefault(int(m[1]) // 8 if m else -1, []).append((d.um(i.x), d.um(i.y), d.um(i.x) + w[i.cell] * F.SITE, d.um(i.y) + F.ROW))
        s.rect(v.ox, v.oy, v.ox + v.w, v.oy + v.h, fill="#141a22")
        raster(s, v, [("#3c4756", 1, by[-1])] + [(BITS[b], 1, by[b]) for b in range(4) if b in by], 1.6)
        s.rect(v.ox, v.oy, v.ox + v.w, v.oy + v.h, stroke=DIM, sw=1.2)
        s.text(ox, v.oy - 28, title, 15, INK, bold=True)
        s.text(ox, v.oy - 10, f"{x.w:.0f} × {x.h:.0f} µm", 13, DIM)
        ox += x.w * k + gap
    y = top + 90
    for b, c in enumerate(BITS):
        s.rect(gap + 150 * b, y - 12, gap + 150 * b + 14, y + 2, fill=c)
        s.text(gap + 150 * b + 20, y, f"第 {8 * b}–{8 * b + 7} 位", 13.5)
    s.rect(gap + 600, y - 12, gap + 614, y + 2, fill="#4a5766")
    s.text(gap + 620, y, "别的单元", 13.5)
    save(s, "order")


def walk(x: Lay) -> dict:
    """从时钟引脚出发，一级一级往下走。lines：[(从哪, 到哪, 是不是最后一段)]，dots：缓冲器和门控单元，depth：触发器在第几级。"""
    d, w = x.d, widths()
    mid = lambda i: (d.um(i.x) + w[i.cell] * F.SITE / 2, d.um(i.y) + F.ROW / 2)                 # noqa: E731
    out = {i: n for n in d.nets.values() for i, q in n.pins if q in ("X", "Y", "GCLK") and i in d.insts}
    p = d.ports["clk"]["rects"][0]
    todo, lines, dots, depth, gates = [("clk", ((d.um(p[1]) + d.um(p[3])) / 2, (d.um(p[2]) + d.um(p[4])) / 2), 0)], [], [], [], 0
    while todo:
        n, at, lv = todo.pop()
        for i, q in d.nets[n].pins:
            c = d.insts.get(i)
            if c is None or q in ("X", "Y", "GCLK") or "diode" in c.cell:
                continue
            k = c.cell.split("__")[-1]
            to = mid(c)
            if q in ("A", "CLK") and k.startswith(("clkbuf", "buf", "clkinv", "dlclkp", "clkdlybuf", "inv")) and i in out:
                lines.append((at, to, 0))
                dots.append(to)
                gates += k.startswith("dlclkp")
                todo.append((out[i].name, to, lv + 1))
            else:
                lines.append((at, to, 1))
                depth.append(lv)
    return {"lines": lines, "dots": dots, "depth": depth, "gates": gates}


def clock(names: list[str], titles: list[str]) -> None:
    ls = [Lay(n) for n in names]
    gap = 22
    k = (960 - gap * (len(ls) + 1)) / sum(x.w for x in ls)
    top = max(x.h for x in ls) * k
    s, ox = Sheet(960, top + 104, title="两棵时钟树"), float(gap)
    for x, t in zip(ls, titles):
        v, r = View((0, 0, x.w, x.h), x.w * k, ox=ox, oy=58 + top - x.h * k), walk(x)
        z = 1.25
        pv = View(v.box, round(v.w * z), round(v.h * z))
        pl = [Plane(round(pv.w), round(pv.h)) for _ in range(3)]
        for *q, _ in x.cells:
            pl[0].rect(*pv.rect(q))
        for a, b, leaf in r["lines"]:
            pl[1 if leaf else 2].line(pv.x(a[0]), pv.y(a[1]), pv.x(b[0]), pv.y(b[1]), 1.1 if leaf else 2.4)
        idx, pal = compose([(pl[0], "#26303d", 1), (pl[1], COLOR["regs"], 0.8), (pl[2], COLOR["pipe"], 1)])
        s.image(png_bytes(round(pv.w), round(pv.h), idx, pal), v.ox, v.oy, v.w, v.h)
        for a, b in r["dots"]:
            s.circle(v.x(a), v.y(b), 2.6, COLOR["clk"])
        s.rect(v.ox, v.oy, v.ox + v.w, v.oy + v.h, stroke=DIM, sw=1.2)
        lo, hi = min(r["depth"]), max(r["depth"])
        s.text(ox, v.oy - 28, t, 15, INK, bold=True)
        s.text(ox, v.oy - 10, f"{len(r['dots'])} 个缓冲器和门控单元，触发器在第 {lo} 到 {hi} 级" if lo != hi else f"{len(r['dots'])} 个缓冲器和门控单元，触发器都在第 {hi} 级后面", 13, DIM)
        print(t, len(r["dots"]), "个，其中门控", r["gates"], "级数", {q: r["depth"].count(q) for q in sorted(set(r["depth"]))})
        ox += x.w * k + gap
    y = top + 88
    for j, (c, n) in enumerate(((COLOR["pipe"], "引脚到最后一级"), (COLOR["regs"], "最后一级到触发器"), (COLOR["clk"], "缓冲器、门控单元"))):
        s.rect(gap + 210 * j, y - 12, gap + 210 * j + 14, y + 2, fill=c)
        s.text(gap + 210 * j + 21, y, n, 13.5)
    save(s, "clock")


def save(s: Sheet, name: str) -> None:
    PICS.mkdir(exist_ok=True)
    print(f"pics/{name}.svg：{s.save(PICS / f'{name}.svg'):,} 字节")


def main(a: list[str]) -> int:
    if len(a) < 2:
        print(__doc__)
        return 0
    names, titles = [x.split("=")[0] for x in a[1:]], [x.split("=", 1)[1] if "=" in x else x for x in a[1:]]
    if a[0] in ("clock", "order"):
        {"clock": clock, "order": order}[a[0]](names, titles)
        return 0
    side(names, titles, {"cores": "cores", "socs": "socs"}[a[0]], 960)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
