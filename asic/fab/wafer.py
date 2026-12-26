#!/usr/bin/env python3
"""一片晶圆的剖面：工厂里的每一种动作，是它的一个方法。只用标准库。

剖面切成 5 nm 见方的小格，cols[x] 是第 x 列，从硅的深处往上数，每一格记着自己是什么材料。
硅的格子另外记两个数，单位是每立方厘米多少个原子，施主（磷、砷）为正，受主（硼）为负：
    doped    已经坐进晶格、起作用的杂质
    fresh    刚打进去、还没有退火的杂质，暂时不起作用
高度从硅片原来的表面算起，往上为正。所有长度用 nm。

简化了什么：没有应力；离子在各种材料里停下的快慢当作一样；三种杂质用同一个扩散系数（硼的）；掺得浓的地方扩散会变快，也没有算。
"""
from __future__ import annotations

import csv
import re
from array import array
from itertools import accumulate
from math import erf, exp, pi, sqrt
from operator import mul
from pathlib import Path

AIR, SI, OX, NIT, POLY, PSG, W, TIN, AL, CU, TA, RESIST = range(12)
MATERIAL = {"Si": SI, "SiO2": OX, "Si3N4": NIT, "poly": POLY, "PSG": PSG, "W": W, "TiN": TIN, "Al": AL, "Cu": CU, "Ta": TA, "resist": RESIST}
NAME = ["空气", "硅", "氧化硅", "氮化硅", "多晶硅", "磷硅玻璃", "钨", "氮化钛", "铝", "铜", "钽", "光刻胶"]
SOLID, HOLE, SILICON = re.compile(rb"[^\0]+"), re.compile(rb"\0+"), re.compile(rb"\x01+")
SIGN = {"P": +1, "As": +1, "B": -1}
ACTIVATE = 900                      # °C。温度比它低的退火，当作没有让杂质起作用（粗略的规定，真实的情形是渐变的）
MELT = 660                          # °C，铝的熔点
D0, EA = 0.76, 3.46                 # 硼在硅里的扩散系数 D = D0 exp(-EA / kT)，cm²/s 和 eV，来源见 data/SOURCE.txt


def ranges(element: str, kev: float) -> tuple[float, float]:
    """离子停在多深、散开多宽（nm）。查表插值；表只到 200 keV，再往上按最后一段的斜率外推。"""
    with open(Path(__file__).resolve().parent / "data/implant_range.csv", encoding="utf-8") as f:
        rows = [(float(r["energy_keV"]), 1000 * float(r[f"{element}_range_um"]), 1000 * float(r[f"{element}_spread_um"])) for r in csv.DictReader(f)]
    i = min(int(kev / 20), len(rows) - 2)
    (e0, r0, s0), (e1, r1, s1) = rows[i], rows[i + 1]
    u = (kev - e0) / (e1 - e0)
    return r0 + u * (r1 - r0), s0 + u * (s1 - s0)


def diffusion_length(celsius: float, seconds: float) -> float:
    """在这个温度下待这么久，杂质平均走开多远（nm）：sqrt(2 D t)。"""
    d = D0 * exp(-EA / (8.617e-5 * (celsius + 273.15)))
    return 1e7 * sqrt(2 * d * seconds)


class Wafer:
    def __init__(self, width: float, depth: float, height: float, background: float = -8e14, d: float = 5.0):
        """width 宽，depth 硅画多深，height 上面留多高（nm）；background 是空白硅片的浓度；d 是格子的边长。"""
        self.d = d
        self.nx, self.z0 = self.k(width), self.k(depth)               # z0：硅面在第几格
        self.nz = self.z0 + self.k(height)
        self.cols = [bytearray([SI]) * self.z0 + bytearray(self.nz - self.z0) for _ in range(self.nx)]
        self.doped = [array("d", [background]) * self.z0 for _ in range(self.nx)]
        self.fresh = [array("d", bytes(8 * self.z0)) for _ in range(self.nx)]

    def k(self, nm: float) -> int:
        return round(nm / self.d)

    def top(self, x: int) -> int:
        """第 x 列最高的那一格固体，上面是第几格。"""
        return len(self.cols[x].rstrip(b"\0"))

    # ───────── 加上去 ─────────
    def deposit(self, mat: int, nm: float) -> None:
        """四面八方一起长：离固体表面不到 nm 的空地方，都变成 mat。竖直的壁上也长得一样厚。"""
        self._paint(self._near(SOLID, self.k(nm)), AIR, mat)

    def sputter(self, mat: int, nm: float) -> None:
        """只从正上方落下来：每一列的顶上加 nm，竖直的壁上几乎没有。"""
        for x, c in enumerate(self.cols):
            t = self.top(x)
            c[t:t + self.k(nm)] = bytes([mat]) * len(c[t:t + self.k(nm)])

    def grow(self, nm: float) -> None:
        """露在外面的硅和氧反应，变成 nm 厚的氧化硅。其中 44% 的厚度是吃掉的硅。不到一格的，按一格算。"""
        total = max(1, self.k(nm))
        eaten = round(0.44 * total)
        for x, c in enumerate(self.cols):
            t = self.top(x)
            if t and c[t - 1] == SI:
                c[t - eaten:t - eaten + total] = bytes([OX]) * total

    def resist(self, keep: list[bool], nm: float) -> None:
        """涂胶、曝光、显影一次做完：keep 为真的列留下胶。胶是流平的，表面比最高的地方再高 nm。"""
        z = min(max(map(self.top, range(self.nx))) + self.k(nm), self.nz)
        for c, stay in zip(self.cols, keep):
            if stay:
                c[:z] = c[:z].translate(_swap({AIR: RESIST}))

    # ───────── 去掉 ─────────
    def strip(self) -> None:
        self.cols = [c.translate(_swap({RESIST: AIR})) for c in self.cols]

    def etch(self, nm: float, rates: dict[int, float]) -> None:
        """垂直往下刻。rates 是 {材料: 快慢}，1 表示按 nm 算足；不在表里的材料刻不动，刻到它就停。"""
        for x, c in enumerate(self.cols):
            left, t = nm / self.d, self.top(x)
            while left > 0.5 and t > 0:
                m = c[t - 1]
                if m == AIR:                                          # 悬空的下面还有东西：接着往下
                    t = len(c[:t].rstrip(b"\0"))
                    continue
                if not rates.get(m):
                    break
                thick = t - len(c[:t].rstrip(bytes([m])))             # 顶上连着有几格这种材料
                take = min(thick, int(left * rates[m] + 0.5))
                c[t - take:t] = bytes(take)
                t, left = t - take, left - take / rates[m]
                if take < thick:
                    break

    def wet(self, nm: float, mats: set[int]) -> None:
        """泡在药水里：碰得到的 mats 从四面八方一起往里退 nm。一次只退三格，免得跳过薄薄的一层挡板。"""
        left = self.k(nm)
        while left > 0:
            spans = self._near(HOLE, min(3, left))
            for m in mats:
                self._paint(spans, m, AIR)
            left -= 3

    def polish_to(self, nm: float) -> None:
        """磨平到硅面以上 nm 的地方。"""
        z = self.z0 + self.k(nm)
        for c in self.cols:
            c[z:] = bytes(self.nz - z)

    def polish_stop(self, mat: int) -> bool:
        """磨到 mat 露出来就停（它比别的难磨）。没有这种材料就不知道停在哪里，不磨，返回假。"""
        z = max((c.rfind(bytes([mat])) for c in self.cols), default=-1) + 1
        if z:
            self.polish_to((z - self.z0) * self.d)
        return z > 0

    # ───────── 杂质 ─────────
    def implant(self, element: str, kev: float, dose: float) -> None:
        """从正上方打进 dose 个离子（每平方厘米）。能量决定停在多深；上面盖着什么，就先停在什么里。"""
        rp, dr = ranges(element, kev)
        peak = SIGN[element] * dose / (sqrt(2 * pi) * dr * 1e-7)      # nm 换成 cm
        far = self.k(rp + 5 * dr) + 2
        prof = [peak * exp(-((i + 0.5) * self.d - rp) ** 2 / (2 * dr * dr)) for i in range(far)]     # 从表面往下数
        blocks = []                                                   # 顶面一样高的列并成一块：[从哪列, 到哪列, 这一块里的浓度]
        for x in range(self.nx):
            t = self.top(x)
            if blocks and blocks[-1][3] == t:
                blocks[-1][1] = x
            else:
                deep = array("d", bytes(8 * self.z0))
                lo, hi = max(0, t - far), min(self.z0, t)
                deep[lo:hi] = array("d", [prof[t - 1 - z] for z in range(lo, hi)])
                blocks.append([x, x, deep, t])
        s = 0.7 * dr / self.d * sqrt(2)                               # 往两边也会散开；0.7 是粗略的取法
        blocks[0][0], blocks[-1][1] = -10 ** 6, 10 ** 6
        for x, c in enumerate(self.cols):
            add = None
            for x0, x1, deep, _ in blocks:
                if x0 - x < 5 * s and x - x1 < 5 * s:
                    w = (erf((x1 + 0.5 - x) / s) - erf((x0 - 0.5 - x) / s)) / 2
                    add = [w * q for q in deep] if add is None else [a + w * q for a, q in zip(add, deep)]
            self.fresh[x] = array("d", [f + a if m == SI else 0.0 for f, a, m in zip(self.fresh[x], add, c)])

    def anneal(self, celsius: float, seconds: float) -> None:
        """加热：离子撞乱的晶格长好，杂质坐进晶格开始起作用；同时它们也会走开一段路。"""
        if celsius > MELT:                                            # 已经铺上去的铝化掉了，当作没有了
            self.cols = [c.translate(_swap({AL: AIR})) for c in self.cols]
        if celsius >= ACTIVATE:
            self.doped = [array("d", map(float.__add__, a, b)) for a, b in zip(self.doped, self.fresh)]
            self.fresh = [array("d", bytes(8 * self.z0)) for _ in range(self.nx)]
        s = diffusion_length(celsius, seconds) / self.d
        if s < 0.2:
            return
        solid = [bytes(c[:self.z0]) for c in self.cols]
        if celsius < ACTIVATE:
            self.fresh = _spread(self.fresh, solid, s)
        self.doped = _spread(self.doped, solid, s)

    # ───────── 内部用的零件 ─────────
    def _near(self, what: re.Pattern, r: int) -> list[list[tuple[int, int]]]:
        """每一列里，离 what（固体或者空地方）不超过 r 格的范围，列成 [(从, 到), …]。"""
        blocks = []                                                   # 相邻的列多半一模一样，先并成块
        for x, c in enumerate(self.cols):
            runs = [m.span() for m in what.finditer(c)]
            if blocks and blocks[-1][2] == runs:
                blocks[-1][1] = x
            else:
                blocks.append([x, x, runs])
        out = []
        for x in range(self.nx):
            spans = []
            for x0, x1, runs in blocks:
                dx = max(x0 - x, x - x1, 0)
                if dx <= r:
                    e = int(sqrt(r * r - dx * dx))
                    spans += [(max(a - e, 0), min(b + e, self.nz)) for a, b in runs]
            spans.sort()
            joined = []
            for a, b in spans:
                if joined and a <= joined[-1][1]:
                    joined[-1] = (joined[-1][0], max(b, joined[-1][1]))
                else:
                    joined.append((a, b))
            out.append(joined)
        return out

    def _paint(self, spans, old: int, new: int) -> None:
        table = _swap({old: new})
        for c, ss in zip(self.cols, spans):
            for a, b in ss:
                c[a:b] = c[a:b].translate(table)


def _swap(change: dict[int, int]) -> bytes:
    return bytes(change.get(i, i) for i in range(256))


def _spread(cols, solid, s: float) -> list[array]:
    """二维扩散 = 先竖着散开，再横着散开。只在硅里走：每一段连着的硅单独算，走到头就弹回来，所以原子一个不少。"""
    def one(v, mats: bytes) -> list[float]:
        out = [0.0] * len(v)
        for run in SILICON.finditer(mats):
            a, b = run.span()
            out[a:b] = blur(v[a:b], s)
        return out
    cols = [one(v, m) for v, m in zip(cols, solid)]
    rows = [one(v, bytes(m)) for v, m in zip(zip(*cols), zip(*solid))]
    return [array("d", v) for v in zip(*rows)]


def mirror(v, r: int) -> list[float]:
    """两头各接上 r 个数，像在两头各放一面镜子。"""
    both, n = [*v, *v[::-1]], 2 * len(v)
    return [both[i % n] for i in range(-r, len(v) + r)]


def blur(v, s: float) -> list[float]:
    """高斯模糊，标准差 s 格，两头当镜子。窄的时候老实加权相加；宽的时候连做三次滑动平均，快得多，形状差百分之几。"""
    if s < 2.5:
        r = int(4 * s) + 1
        w = [exp(-i * i / 2 / s / s) for i in range(-r, r + 1)]
        total = sum(w)
        w = [a / total for a in w]
        ext = mirror(v, r)
        return [sum(map(mul, w, ext[i:i + 2 * r + 1])) for i in range(len(v))]
    r = round((sqrt(4 * s * s + 1) - 1) / 2)                          # 半宽 r 的滑动平均做三次，方差正好是 r (r + 1)
    for _ in range(3):
        acc = [0.0, *accumulate(mirror(v, r))]
        v = [(acc[i + 2 * r + 1] - acc[i]) / (2 * r + 1) for i in range(len(v))]
    return v
