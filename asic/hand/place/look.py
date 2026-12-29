#!/usr/bin/env python3
"""读一份布局布线的结果：空地在哪里，长线是哪几根，绕了多少路。

    python3 look.py 版图名 …            asic/hand/build/pnr/ 里的目录名；几个就并排比
    python3 look.py --nets 版图名        再列出最长的十根线：多长，接着几只脚，半周长是多少
    python3 look.py --kinds 版图名 …     寄存器堆（rf.py 的网表）：每一类线的半周长、连成树最短要多长、布完线真的多长

数字都从布完线的 DEF 里数出来：单元的坐标，每一段线走过的地方。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / "lib"), str(ROOT / "tools")]
import place as P  # noqa: E402
import pnr  # noqa: E402
from gds_read import read_def  # noqa: E402
from pnr import EDGE, EX, ROW, SITE, widths  # noqa: E402

TURN = {"N": (0, 0), "FN": (1, 0), "FS": (0, 1), "S": (1, 1)}                       # DEF 里的方向 → 左右翻、上下翻


class Layout:
    def __init__(self, name: str, file: str = "out.def"):
        self.name, self.dir = name, pnr.OUT / name
        d = self.d = read_def(self.dir / file)
        self.rows = len(d.rows)
        self.sites = max(r[4] for r in d.rows)
        self.cells = {i.name: i for i in d.insts.values() if not i.cell.split("__")[1].startswith(("fill", "tap", "decap"))}
        self.taps = [i for i in d.insts.values() if "tapvpwrvgnd" in i.cell]
        self.w, self.h = self.sites * SITE, self.rows * ROW

    def box(self, i) -> tuple[float, float, float, float]:
        """单元占的矩形，µm，从核心区左下角算起。"""
        x, y = self.d.um(i.x) - EX, self.d.um(i.y) - EDGE
        return x, y, x + widths().get(i.cell, 1) * SITE, y + ROW

    def pin(self, i, q: str) -> tuple[float, float]:
        dx, dy = P.lef_pins()[i.cell][q]
        x, y, x1, _ = self.box(i)
        fx, fy = TURN[i.orient]
        return (x1 - dx if fx else x + dx), y + (ROW - dy if fy else dy)

    def port(self, n: str) -> tuple[float, float]:
        ly, x0, y0, x1, y1 = self.d.ports[n]["rects"][0]
        return self.d.um((x0 + x1) / 2) - EX, self.d.um((y0 + y1) / 2) - EDGE

    def ends(self, net) -> list[tuple[float, float]]:
        out = []
        for inst, q in net.pins:
            if inst == "PIN":
                out.append(self.port(q))
            elif q in P.lef_pins().get(self.d.insts[inst].cell, {}):
                out.append(self.pin(self.d.insts[inst], q))
        return out

    def half(self, net) -> float:
        xy = self.ends(net)
        return max(x for x, _ in xy) - min(x for x, _ in xy) + max(y for _, y in xy) - min(y for _, y in xy) if len(xy) > 1 else 0.0

    def real(self) -> dict[str, float]:
        """布完线，每根信号线真的多长。DEF 里名字带方括号的，括号前面有反斜杠，两边都去掉才对得上。"""
        out = {n.replace("\\", ""): v for n, v in pnr.wires(self.dir)[0].items()}
        if len(out.keys() & {n.name for n in self.d.nets.values()}) < 0.99 * len(out):
            raise RuntimeError("线的名字对不上")
        return out

    def nets(self) -> list[dict]:
        """每根信号线：真的多长，半周长，几只脚。长的在前。"""
        real = self.real()
        out = [{"name": n.name, "real": real.get(n.name, 0.0), "half": self.half(n), "pins": len(n.pins)} for n in self.d.nets.values()]
        return sorted(out, key=lambda x: -x["real"])

    def gaps(self) -> list[int]:
        """每一处空地有几格宽（两个单元之间连着的空格）。"""
        out = []
        for r in range(self.rows):
            busy = bytearray(self.sites)
            for i in [*self.cells.values(), *self.taps]:
                x0, y0, x1, _ = self.box(i)
                if round(y0 / ROW) == r:
                    a, b = round(x0 / SITE), round(x1 / SITE)
                    busy[a:b] = b"\1" * (b - a)
            n = 0
            for v in [*busy, 1]:
                if v:
                    if n:
                        out.append(n)
                    n = 0
                else:
                    n += 1
        return out

    def summary(self) -> dict:
        g, nets = self.gaps(), self.nets()
        used = sum(widths()[i.cell] for i in self.cells.values())
        real, half = sum(n["real"] for n in nets), sum(n["half"] for n in nets)
        top = nets[:max(1, len(nets) // 20)]
        return {"name": self.name, "cells": len(self.cells), "used": used * SITE * ROW, "core": self.w * self.h, "fill": used / (self.rows * self.sites), "gaps": len(g), "one": sum(x == 1 for x in g), "empty": sum(g),
                "real": real, "half": half, "nets": len(nets), "top5": sum(n["real"] for n in top) / real}


KINDS = (("选择线", ("wl",)), ("写脉冲", ("g",)), ("写数据，正反两根", ("d", "dn")), ("存储到读口", ("q", "n")), ("读口里面", ("r1", "r2", "r3", "out")), ("别的", ()))


def tree(xy: list) -> float:
    """只走横竖，把所有的脚连成一棵树，每次接上离树最近的一只脚。比真正最短的树长一点（最多一半，平时一成上下），比半周长老实。"""
    left, far, total = list(xy[1:]), [abs(x - xy[0][0]) + abs(y - xy[0][1]) for x, y in xy[1:]], 0.0
    while left:
        k = min(range(len(left)), key=far.__getitem__)
        total += far.pop(k)
        a, b = left.pop(k)
        far = [min(d, abs(x - a) + abs(y - b)) for d, (x, y) in zip(far, left)]
    return total


def kinds(x: Layout) -> dict[str, list]:
    """每根线归推它的单元那一类。→ {类：[根数，半周长合计，树长合计，真的线长合计，平均一根的宽，平均一根的高]}"""
    real = x.real()
    out = {zh: [0, 0.0, 0.0, 0.0, 0.0, 0.0] for zh, _ in KINDS}
    for net in x.d.nets.values():
        by = next((i.split("_")[0] for i, q in net.pins if q in ("X", "Y")), "")
        k = out[next(zh for zh, t in KINDS if by in t or not t)]
        xy = x.ends(net)
        w, h = (max(v) - min(v) for v in zip(*xy)) if len(xy) > 1 else (0.0, 0.0)
        for i, v in enumerate((1, w + h, tree(xy) if len(xy) > 1 else 0.0, real.get(net.name, 0.0), w, h)):
            k[i] += v
    for k in out.values():
        k[4:] = [v / max(1, k[0]) for v in k[4:]]
    return out


def main() -> None:
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    rows = [Layout(n) for n in names]
    s = [x.summary() for x in rows]
    say = [("单元", lambda r: f"{r['cells']}"), ("单元面积 µm²", lambda r: f"{r['used']:,.0f}"), ("这块地 µm²", lambda r: f"{r['core']:,.0f}"), ("填了", lambda r: f"{100 * r['fill']:.0f}%"),
           ("空着的格子", lambda r: f"{r['empty']}，分在 {r['gaps']} 处"), ("其中只有一格宽的", lambda r: f"{r['one']} 处"), ("连线 µm", lambda r: f"{r['real']:,.0f}（{r['nets']} 根）"),
           ("半周长合计 µm", lambda r: f"{r['half']:,.0f}，真的线长 {100 * (r['real'] / r['half'] - 1):.0f}%"), ("最长的 5% 占了", lambda r: f"{100 * r['top5']:.0f}%")]
    pad = lambda t, n: t + " " * max(0, n - sum(2 if ord(c) > 255 else 1 for c in t))                          # noqa: E731
    print((pad("", 20) + "".join(pad(n.replace("handplace_", "").replace("add_tool_x_", ""), 30) for n in names)).rstrip())
    for zh, f in say:
        print((pad(zh, 20) + "".join(pad(f(r), 30) for r in s)).rstrip())
    if "--kinds" in sys.argv:
        for x in rows:
            print(f"\n{x.name.replace('handplace_', '')}：核心区 {x.w:.0f} × {x.h:.0f} µm\n{'':<18}根数  半周长 mm  连成树 mm  布完线 mm  平均一根：宽 × 高 µm")
            for zh, (n, half, mst, real, w, h) in kinds(x).items():
                print(f"{pad(zh, 18)}{n:>4}{half / 1000:>11.1f}{mst / 1000:>11.1f}{real / 1000:>11.1f}{w:>14.0f} × {h:.0f}")
    if "--nets" in sys.argv:
        for x in rows:
            print(f"\n{x.name.replace('handplace_', '')}：最长的十根线")
            for n in x.nets()[:10]:
                print(f"  {pad(n['name'], 26)}{n['real']:>7.0f} µm，半周长 {n['half']:.0f}，{n['pins']} 只脚")


if __name__ == "__main__":
    main()
