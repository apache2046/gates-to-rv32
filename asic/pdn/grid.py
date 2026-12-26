#!/usr/bin/env python3
"""处理器的供电网格：把 data/ 里的电源条、轨道和每个单元取走的电流搭成一张电阻网，交给 mesh.py 解。只用标准库。

    python3 grid.py static              静态压降，和 PDNSim 逐个单元对账（make static）
    python3 grid.py crowd               哪里的电流最挤：金属和通孔，各用掉上限的几成（make crowd）
    python3 grid.py pads                电源从几个地方进来，压降各是多少（make pads）
    python3 grid.py straps              电源条加密，压降降多少，占掉多少走线的轨道（make straps）
    python3 grid.py one --pads "0,1 1,1" --pitch 0.5 --net VGND      自己定一种，算一次
        --pads    “左右位置,上下位置”，都是 0 到 1，几个之间用空格隔开；full = 每根电源条处处理想，corner = 左下角一个点
        --pitch   电源条的间距是原来的几倍      --width  电源条多宽，微米（原来是 1.6）
        --cut     少打一个通孔：“x,y”最近的那处第 4、5 层交叉

网里有四种电阻：第 1 层的轨道、第 4 层竖着的电源条、第 5 层横着的电源条，以及交叉处的通孔。单元从它中点下面的轨道上取电流。
"""
from __future__ import annotations

import argparse
import csv
import sys
from functools import lru_cache
from pathlib import Path

from mesh import Mesh
from tech import I_VIA, I_WIRE, PITCH, R_SHEET, R_STACK, R_VIA, STACK, ZH, pad, via4_cuts

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
VDD = 1.8
PART = {**ZH, "via": "1 – 2 层通孔", "via2": "2 – 3 层通孔", "via3": "3 – 4 层通孔", "via4": "4 – 5 层通孔"}
# 流程的默认值（LibreLane 的 PDN_*）：第一根条离 core 的边多远、隔多远一对、VPWR 和 VGND 两根中心相距多少、宽多少
VOFF, VPITCH, HOFF, HPITCH, PAIR, WIDTH = 16.32, 153.6, 16.65, 153.18, 3.3, 1.6


@lru_cache(None)
def cells() -> list[dict]:
    with open(DATA / "rv32_cells.csv") as f:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]


@lru_cache(None)
def shapes() -> list[tuple]:
    with open(DATA / "rv32_grid.csv") as f:
        return [(r["net"], r["layer"], *(float(r[k]) for k in ("x0_um", "y0_um", "x1_um", "y1_um", "width_um"))) for r in csv.DictReader(f)]


class Grid:
    """一种供电方案。rails：{y: (x0, x1, 宽)}，m4：{x: (y0, y1, 宽)}，m5：{y: (x0, x1, 宽)}。"""

    def __init__(self, net: str = "VPWR", pitch: float = 1.0, scale: float = 1.0, width: float = WIDTH, cut: tuple | None = None):
        self.net, self.scale, self.width = net, scale, width
        self.pair = width + PAIR - WIDTH                 # 电源条和地条的中心距：两根之间空出的 1.7 µm 不变
        own = [s for s in shapes() if s[0] == net]
        self.rails = {y0: (x0, x1, w) for _, ly, x0, y0, x1, y1, w in own if ly == "met1"}
        self.m4 = {x0: (y0, y1, w) for _, ly, x0, y0, x1, y1, w in own if ly == "met4"}
        self.m5 = {y0: (x0, x1, w) for _, ly, x0, y0, x1, y1, w in own if ly == "met5"}
        xs, ys = [v[0] for v in self.rails.values()], list(self.rails)
        self.core = (min(xs), min(s[3] for s in shapes() if s[1] == "met1"), max(v[1] for v in self.rails.values()), max(s[3] for s in shapes() if s[1] == "met1"))
        if pitch != 1.0 or width != WIDTH:
            x0, y0, x1, y1 = self.core
            off = 0.0 if net == "VPWR" else self.pair
            (a, b, w), (c, d, u) = next(iter(self.m4.values())), next(iter(self.m5.values()))
            n4 = int((x1 - x0 - VOFF - self.pair - width) / (VPITCH * pitch) + 1e-6) + 1
            n5 = int((y1 - y0 - HOFF - self.pair - width) / (HPITCH * pitch) + 1e-6) + 1
            self.m4 = {round(x0 + VOFF + off + k * VPITCH * pitch, 3): (a, b, w) for k in range(n4)}
            self.m5 = {round(y0 + HOFF + off + k * HPITCH * pitch, 3): (c, d, u) for k in range(n5)}
        self.m4 = {x: (a, b, width) for x, (a, b, _) in self.m4.items()}
        self.m5 = {y: (a, b, width) for y, (a, b, _) in self.m5.items()}
        self.gone = min(((x, y) for x in self.m4 for y in self.m5), key=lambda q: abs(q[0] - cut[0]) + abs(q[1] - cut[1])) if cut else None
        self.where: list = []                            # 每个单元接在哪个节点上，次序同 cells()

    def build(self, feed="full") -> Mesh:
        m, sign, col = Mesh(), 1 if self.net == "VPWR" else -1, "vpwr_y" if self.net == "VPWR" else "vgnd_y"
        on: dict = {y: {x for x in (r[0], r[1], *self.m4)} for y, r in self.rails.items()}
        self.where = [(c[col], c["x_um"]) for c in cells()]
        for y, x in self.where:
            on[y].add(x)
        for y, (_, _, w) in self.rails.items():          # 第 1 层：一行一条轨道，单元沿着它取电
            xs = sorted(on[y])
            for a, b in zip(xs, xs[1:]):
                m.res(("m1", y, a), ("m1", y, b), R_SHEET["met1"] * (b - a) / w)
            for x in self.m4:                            # 每一处交叉：一摞通孔，从第 1 层到第 4 层
                m.res(("m1", y, x), ("m4", x, y), R_STACK)
        for x, (_, _, w) in self.m4.items():             # 第 4 层：竖着的条
            ys = sorted({*self.rails, *self.m5})
            for a, b in zip(ys, ys[1:]):
                m.res(("m4", x, a), ("m4", x, b), R_SHEET["met4"] * (b - a) / w)
            for y in self.m5:                            # 第 4、5 层交叉：1.6 µm 宽的条只放得下一个大通孔
                if (x, y) != self.gone:
                    m.res(("m4", x, y), ("m5", y, x), R_VIA["via4"] / via4_cuts(self.width))
        ends = {y: {x0, x1, *self.m4} for y, (x0, x1, _) in self.m5.items()}
        points = [] if feed == "full" else [(0.0, 0.0)] if feed == "corner" else feed
        taps = []
        for fx, fy in points:                            # 电源入口：落在最近的一根第 5 层横条上
            x0, y0, x1, y1 = self.core
            y = min(self.m5, key=lambda q: abs(q - (y0 + fy * (y1 - y0))))
            x = min(max(x0 + fx * (x1 - x0), self.m5[y][0]), self.m5[y][1])
            ends[y].add(x)
            taps.append(("m5", y, x))
        for y, (_, _, w) in self.m5.items():             # 第 5 层：横着的条
            xs = sorted(ends[y])
            for a, b in zip(xs, xs[1:]):
                m.res(("m5", y, a), ("m5", y, b), R_SHEET["met5"] * (b - a) / w)
        volts = VDD if self.net == "VPWR" else 0.0
        if feed == "full":                               # 流程的假设：第 4、5 层处处都是理想的电源
            for k in list(m.g):
                if k[0] in ("m4", "m5"):
                    m.pin(k, volts)
        for t in taps:
            m.pin(t, volts)
        for (y, x), c in zip(self.where, cells()):
            m.pull(("m1", y, x), sign * c["uA"] * 1e-6 * self.scale)
        return m

    def drop(self, v: dict) -> list[float]:
        """每个单元少了（地：多了）多少伏。"""
        base = VDD if self.net == "VPWR" else 0.0
        return [abs(v[("m1", y, x)] - base) for y, x in self.where]


def solve(net: str = "VPWR", feed="full", **how) -> tuple[Grid, Mesh, dict]:
    g = Grid(net, **how)
    m = g.build(feed)
    return g, m, m.solve()


def crowded(g: Grid, m: Mesh, v: dict) -> dict[str, tuple]:
    """每一层、每一种通孔里最挤的一处：{层: (用掉几成, 毫安, 上限毫安, 在哪里)}。"""
    top: dict[str, tuple] = {}

    def note(key: str, amps: float, limit: float, at: tuple) -> None:
        r = (amps * 1e3 / limit, amps * 1e3, limit, at)
        if key not in top or r[0] > top[key][0]:
            top[key] = r
    width = {"m1": next(iter(g.rails.values()))[2], "m4": next(iter(g.m4.values()))[2], "m5": next(iter(g.m5.values()))[2]}
    for a, b, amps in m.currents(v):
        kinds = {a[0], b[0]}
        amps = abs(amps)
        if kinds == {"m1", "m4"}:                        # 一摞三种通孔，电流一样，个数和上限不同
            for k, n in STACK.items():
                note(k, amps, I_VIA[k] * n, (a[2], a[1]) if a[0] == "m1" else (b[2], b[1]))
        elif kinds == {"m4", "m5"}:
            note("via4", amps, I_VIA["via4"] * via4_cuts(g.width), (a[1], a[2]) if a[0] == "m4" else (b[1], b[2]))
        elif len(kinds) == 1 and a[0] in width:
            ly = {"m1": "met1", "m4": "met4", "m5": "met5"}[a[0]]
            at = (a[1], (a[2] + b[2]) / 2) if a[0] == "m4" else ((a[2] + b[2]) / 2, a[1])
            note(ly, amps, I_WIRE[ly] * width[a[0]], at)
    return top


def tracks(g: Grid) -> tuple[int, int]:
    """电源条挡住了几条走线轨道（第 4 层，第 5 层）：条的边上还要空出最小间距，才能走别的线。两张网都算上。"""
    lay = {"met4": (0.46, 0.3, 0.3), "met5": (1.7, 1.6, 1.6)}      # 第一条轨道在哪里、线宽、间距
    other = Grid("VGND" if g.net == "VPWR" else "VPWR")
    other.m4 = {x + (g.pair if g.net == "VPWR" else -g.pair): r for x, r in g.m4.items()}
    other.m5 = {y + (g.pair if g.net == "VPWR" else -g.pair): r for y, r in g.m5.items()}
    out = []
    for name, span in (("met4", [*g.m4, *other.m4]), ("met5", [*g.m5, *other.m5])):
        first, w, gap = lay[name]
        reach = g.width / 2 + gap + w / 2 - 1e-6
        hit = set()
        for c in span:
            k0, k1 = int((c - reach - first) / PITCH[name]) - 1, int((c + reach - first) / PITCH[name]) + 1
            hit |= {k for k in range(k0, k1 + 1) if abs(first + k * PITCH[name] - c) < reach}
        out.append(len(hit))
    return out[0], out[1]


# ───────────────────────────────── 命令 ─────────────────────────────────
FEEDS = {"full": "每根电源条处处接着理想的 1.8 V", "corner": "电源只从左下角的一个点进来"}


def cmd_static(a) -> int:
    total = sum(c["uA"] for c in cells()) / 1000
    print(f"{len(cells()):,} 个单元一共取 {total:.3f} mA")
    print(pad("", 43) + "最远的单元      PDNSim     一个单元最多差")
    for feed, zh in FEEDS.items():
        for net, what in (("VPWR", "电源低"), ("VGND", "地高")):
            g, m, v = solve(net, feed)
            mine = g.drop(v)
            ref = [c[f"pdnsim_{net.lower()}_{feed}_uV"] / 1e6 for c in cells()]
            err = max(abs(x - y) for x, y in zip(mine, ref))
            print(f"{pad(zh if net == 'VPWR' else '', 33)}{pad(what, 8)}{max(mine) * 1e3:8.3f} mV  {max(ref) * 1e3:8.3f} mV      {err * 1e3:6.3f} mV")
    print(f"网里有 {len(m.g):,} 个节点、{len(m.parts):,} 个电阻")
    return 0


@lru_cache(None)
def pdnsim_most() -> dict[tuple, float]:
    """PDNSim 自己列出来的最大电流：{(哪张网, 怎样供电, 哪一层或者哪种通孔): 毫安}。"""
    with open(DATA / "rv32_em.csv") as f:
        return {(r["net"], r["feed"], r["part"]): float(r["mA"]) for r in csv.DictReader(f)}


def cmd_crowd(a) -> int:
    for feed, zh in FEEDS.items():
        g, m, v = solve(a.net, feed)
        print(f"{zh}（{a.net}）")
        print("                    最挤的一处      电流 mA    PDNSim   上限 mA    用掉")
        for key, (use, ma, lim, (x, y)) in sorted(crowded(g, m, v).items(), key=lambda kv: -kv[1][0]):
            print(f"  {pad(PART[key], 14)}（{x:5.1f}, {y:5.1f}）   {ma:7.3f}   {pdnsim_most()[a.net, feed, key]:7.3f}   {lim:7.3f}   {use * 100:5.1f}%{'  ★ 超过上限' if use > 1 else ''}")
    return 0


PADSETS = [("左下角 1 个", [(0, 0)]), ("左边 1 个，在中间", [(0, 0.5)]), ("左右各 1 个", [(0, 0.5), (1, 0.5)]), ("左右各 2 个", [(0, 0), (0, 1), (1, 0), (1, 1)]),
           ("左右各 3 个", [(0, 0), (0, 0.5), (0, 1), (1, 0), (1, 0.5), (1, 1)])]


def cmd_pads(a) -> int:
    print(f"电源入口接在第 5 层横条的端点上；{a.net}")
    print("  入口                    最远的单元     平均       最挤的地方用掉上限的")
    for zh, pts in PADSETS:
        g, m, v = solve(a.net, pts)
        d = g.drop(v)
        key, (use, *_) = max(crowded(g, m, v).items(), key=lambda kv: kv[1][0])
        print(f"  {pad(zh, 20)} {max(d) * 1e3:8.2f} mV  {sum(d) / len(d) * 1e3:8.2f} mV     {use * 100:5.0f}%（{PART[key]}）")
    return 0


def cmd_straps(a) -> int:
    n4, n5 = round(449.05 / PITCH["met4"]), round(459.77 / PITCH["met5"])
    print(f"电源从左右两边进来，每边每根横条一个入口；{a.net}。第 4、5 层本来有 {n4}、{n5} 条走线轨道")
    print("  间距         宽      竖条 × 横条    最远的单元    占掉的轨道：第 4 层     第 5 层")
    for p, w in ((2.0, 1.6), (1.0, 1.6), (1.0, 3.2), (0.5, 1.6), (0.5, 3.2), (0.25, 1.6)):
        g = Grid(a.net, p, width=w)
        x0, y0, x1, y1 = g.core
        m = g.build([(x, (y - y0) / (y1 - y0)) for y in g.m5 for x in (0, 1)])
        t4, t5 = tracks(g)
        print(f"  {VPITCH * p:6.1f} µm   {w:.1f} µm    {len(g.m4):2d} × {len(g.m5):<2d}     {max(g.drop(m.solve())) * 1e3:8.3f} mV         {t4:3d} 条 {t4 / n4 * 100:4.1f}%    {t5:3d} 条 {t5 / n5 * 100:4.1f}%{'  ← 默认' if (p, w) == (1.0, 1.6) else ''}")
    return 0


def points(text: str):
    return text if text in FEEDS else [tuple(map(float, p.split(","))) for p in text.split()]


def cmd_one(a) -> int:
    cut = tuple(float(x) for x in a.cut.split(",")) if a.cut else None
    g, m, v = solve(a.net, points(a.pads), pitch=a.pitch, scale=a.scale, width=a.width, cut=cut)
    d = g.drop(v)
    k = max(range(len(d)), key=d.__getitem__)
    key, (use, ma, lim, at) = max(crowded(g, m, v).items(), key=lambda kv: kv[1][0])
    y, x = g.where[k]
    if g.gone:
        print(f"少了（{g.gone[0]:.0f}, {g.gone[1]:.0f}）处的通孔")
    print(f"{a.net}：最远的单元差 {max(d) * 1e3:.3f} mV，在（{x:.0f}, {y:.0f}）；平均 {sum(d) / len(d) * 1e3:.3f} mV")
    print(f"最挤的是 {PART[key]}，在（{at[0]:.0f}, {at[1]:.0f}），{ma:.3f} mA，用掉上限的 {use * 100:.0f}%")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["static", "crowd", "pads", "straps", "one"])
    ap.add_argument("--net", default="VPWR", choices=["VPWR", "VGND"])
    ap.add_argument("--pads", default="corner")
    ap.add_argument("--cut", default="")
    for name, d in (("pitch", 1.0), ("scale", 1.0), ("width", WIDTH)):
        ap.add_argument(f"--{name}", type=float, default=d)
    a = ap.parse_args(argv)
    return globals()[f"cmd_{a.cmd}"](a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
