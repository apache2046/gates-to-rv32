#!/usr/bin/env python3
"""给做好的反相器通电、量尺寸。只看剖面本身，不问它是怎样做出来的。

truth()   把连在一起的导体、N 型硅、P 型硅各找出来，再按“栅极是 1 就吸来电子，是 0 就吸来空穴”接通沟道，看输出 Y 连到电源还是地。
          答案和门那一章的开关仿真一样有四种：1、0、x（两边都连着，短路了）、z（哪边也没连着）。
sizes()   量出十几个尺寸和浓度，和 data/published.csv 里公开的数比。
"""
from __future__ import annotations

import csv
import re
from math import exp
from pathlib import Path

from wafer import AL, CU, MATERIAL, NIT, OX, POLY, SI, TA, TIN, W, Wafer

METAL = bytes(1 if m in (POLY, W, TIN, AL, CU, TA) else 0 for m in range(256))
RUN = re.compile(rb"\x01+|\x02+|\x03+")                               # 1 导体，2 N 型硅，3 P 型硅
OHMIC = 1e19                                                          # 金属碰到的硅要掺到这么浓，才算接上了


class Nets:
    """剖面上的一段段导体和硅，连着的归到同一个号。"""

    def __init__(self, w: Wafer):
        self.w, self.runs, self.first = w, [], []                     # runs：(列, 从, 到, 哪一类)
        for x, c in enumerate(w.cols):
            low = bytes((2 if v > 0 else 3) if m == SI else METAL[m] for v, m in zip(w.doped[x], c))
            kinds = low + c[w.z0:].translate(METAL)
            self.first.append(len(self.runs))
            self.runs += [(x, m.start(), m.end(), kinds[m.start()]) for m in RUN.finditer(kinds)]
        self.first.append(len(self.runs))
        self.up = list(range(len(self.runs)))
        for x in range(w.nx):
            here, right = range(self.first[x], self.first[x + 1]), range(self.first[x + 1], self.first[min(x + 2, w.nx)])
            for i, j in zip(here, here[1:]):                          # 同一列里，上下挨着
                (_, a, b, p), (_, c, d, q) = self.runs[i], self.runs[j]
                if b == c and 1 in (p, q) and self._dense(x, b - 1 if q == 1 else c, b if q == 1 else c + 1):
                    self.join(i, j)
            for i in here:                                            # 和右边一列挨着
                _, a, b, p = self.runs[i]
                for j in right:
                    _, c, d, q = self.runs[j]
                    lo, hi = max(a, c), min(b, d)
                    if lo < hi and (p == q or 1 in (p, q) and self._dense(x if p != 1 else x + 1, lo, hi)):
                        self.join(i, j)

    def _dense(self, x: int, lo: int, hi: int) -> bool:
        return any(abs(v) >= OHMIC for v in self.w.doped[x][lo:hi])

    def find(self, i: int) -> int:
        while self.up[i] != i:
            self.up[i] = self.up[self.up[i]]
            i = self.up[i]
        return i

    def join(self, i: int, j: int) -> None:
        self.up[self.find(i)] = self.find(j)

    def at(self, x: int, z: int) -> int | None:
        """这一格属于哪一段。"""
        return next((i for i in range(self.first[x], self.first[x + 1]) if self.runs[i][1] <= z < self.runs[i][2]), None)

    def highest(self, x: int, kinds=(1,)) -> int | None:
        """这一列里最高的一段导体（或者最高的一段硅）。"""
        return next((i for i in reversed(range(self.first[x], self.first[x + 1])) if self.runs[i][3] in kinds), None)


class Places:
    """在剖面的哪里下探针。位置从掩膜上算，和这一片做得好不好无关。"""

    def __init__(self, r):
        nx, d = len(r.points), 5.0
        p1m, fom = r.mask("P1M", nx, d), r.mask("FOM", nx, d)
        gates, areas = _runs(p1m), _runs(fom)
        self.gate_n, self.gate_p = gates[0], gates[-1]                # (第一列, 最后一列)
        self.area_n, self.area_p = areas[0], areas[-1]
        self.gnd, self.vdd = 3, nx - 4
        self.y = (self.area_n[1] + self.area_p[0]) // 2               # 两只管子中间的隔离区，输出从上面跨过去
        self.sd_n = (self.gate_n[1] + self.area_n[1]) // 2            # N 管漏极的正中
        self.sd_p = (self.gate_p[0] + self.area_p[0]) // 2


def _runs(flags) -> list[tuple[int, int]]:
    out = []
    for x, v in enumerate(flags):
        if v and out and out[-1][1] == x - 1:
            out[-1] = (out[-1][0], x)
        elif v:
            out.append((x, x))
    return out


def channel(w: Wafer, gate: tuple[int, int], sign: int) -> int:
    """栅极下面，类型是 sign（+1 N 型，-1 P 型）的一段有几列宽。硅面往下 60 nm 以内一层一层数，取最窄的一层。"""
    best = gate[1] - gate[0] + 1
    for z in range(w.z0 - 12, w.z0):
        row = [w.doped[x][z] * sign > 0 for x in range(gate[0], gate[1] + 1) if w.cols[x][z] == SI]
        best = min(best, sum(row)) if row else best
    return best


def spilled(w: Wafer, n: Nets, at: Places) -> list[str]:
    """源极、漏极应当停在有源区的边上。漫进了隔离区，就会和隔壁的管子连成一片。"""
    out = []
    for name, area, gate, kind in (("N 管", at.area_n, at.gate_n, 2), ("P 管", at.area_p, at.gate_p, 3)):
        for inside, outside in ((area[0] + 2, area[0] - 12), (area[1] - 2, area[1] + 12)):      # 有源区边上，和外面 60 nm 处
            i, j = n.highest(inside, (2, 3)), n.highest(outside, (2, 3))
            if i is not None and j is not None and n.runs[i][3] == n.runs[j][3] == kind and n.find(i) == n.find(j):
                out.append(f"{name}的源漏漫出了有源区，会和隔壁的管子连成一片")
                break
    return out


def truth(w: Wafer, r) -> tuple[dict[int, str], list[str]]:
    """({A: Y}, 发现的毛病)。"""
    at, out, why = Places(r), {}, []
    for a in (0, 1):
        n = Nets(w)
        gnd, vdd, y = n.highest(at.gnd), n.highest(at.vdd), n.highest(at.y)
        dark = [name for name, i in (("地线", gnd), ("电源线", vdd)) if i is None or w.cols[n.runs[i][0]][n.runs[i][2] - 1] not in (AL, CU)]
        gnd, vdd = (None if "地线" in dark else gnd), (None if "电源线" in dark else vdd)      # 电从第 1 层金属进来，没有它就接不进来
        ends = [("地", gnd), ("电源", vdd), ("输出", y)]
        gates = [(name, g, n.at((g[0] + g[1]) // 2, w.z0 + 20)) for name, g in (("N 管", at.gate_n), ("P 管", at.gate_p))]
        stuck = {end for _, _, i in gates for end, j in ends if i is not None and j is not None and n.find(i) == n.find(j)}
        fight = "输出" in stuck or ("地" if a else "电源") in stuck    # 外面要把 A 拉到这个电压，里面却有人拉着不放
        if a == 0:
            why += [f"{'和'.join(dark)}没有第 1 层金属，电接不进来"] if dark else []
            why += [f"{name}没有栅极" for name, _, i in gates if i is None or w.cols[n.runs[i][0]][w.z0 + 20] != POLY]
            why += [f"{name}的栅极和{end}碰在一起" for name, _, i in gates for end, j in ends if i is not None and j is not None and n.find(i) == n.find(j)]
            why += ["电源和地在加电之前就连着"] if gnd is not None and vdd is not None and n.find(gnd) == n.find(vdd) else []
            why += spilled(w, n, at)
        # 阱要接好电位：衬底接地，N 阱接电源（真的芯片里由专门的单元来接，这个剖面里没有）
        body = n.at(0, 0)
        well = n.at((at.gate_p[0] + at.gate_p[1]) // 2, w.z0 - 100)
        if gnd is not None and n.runs[body][3] == 3:
            n.join(gnd, body)
        if vdd is not None and well is not None and n.runs[well][3] == 2:
            n.join(vdd, well)
        for _, (g0, g1), i in gates:                                  # 栅极是 1：硅面上聚起电子，挨着它的 N 型区连成一片；是 0：换成空穴和 P 型区
            if i is not None and w.cols[n.runs[i][0]][w.z0 + 20] == POLY:
                near = [n.highest(x, (2, 3)) for x in range(max(g0 - 1, 0), min(g1 + 2, w.nx))]
                face = n.runs[n.highest((g0 + g1) // 2, (2, 3))][2]    # 栅极正下方的硅面。旁边的硅要够到这个高度，栅极才管得着
                near = [j for j in near if j is not None and n.runs[j][3] == (2 if a else 3) and n.runs[j][2] >= face - 3]
                for j in near[1:]:
                    n.join(near[0], j)
        hi, lo = (e is not None and y is not None and n.find(e) == n.find(y) for e in (vdd, gnd))
        out[a] = "x" if fight else {(True, False): "1", (False, True): "0", (True, True): "x", (False, False): "z"}[hi, lo]
    for name, g, sign in (("N 管", at.gate_n, -1), ("P 管", at.gate_p, +1)):
        if channel(w, g, sign) == 0:
            why.append(f"{name}的栅极下面没有 {'P' if sign < 0 else 'N'} 型的沟道，源极和漏极一直连着，关不断")
    return out, why


def mobility(n: float, sign: int) -> float:
    """电子（sign > 0）或空穴在掺了 n 个杂质的硅里跑得多快，cm²/Vs。Masetti 等人 1983 年的拟合公式，常数取砷和硼的。"""
    if sign > 0:
        return 52.2 + (1417 - 52.2) / (1 + (n / 9.68e16) ** 0.68) - 43.4 / (1 + (3.43e20 / n) ** 2)
    return 44.9 * exp(-9.23e16 / n) + 470.5 / (1 + (n / 2.23e17) ** 0.719) - 29.0 / (1 + (6.1e20 / n) ** 2)


def sheet(w: Wafer, x: int, sign: int, start: float = 0) -> float:
    """第 x 列里，从高度 start（nm）往下遇到的第一层 sign 型硅，薄层电阻是多少 Ω/□。"""
    z = w.z0 + w.k(start) - 1
    stop = z - 20                                                     # 顶上可能吃掉了一两格，往下找 100 nm 为止
    while z > stop and (w.cols[x][z] != SI or w.doped[x][z] * sign <= 0):
        z -= 1
    g = 0.0
    while z >= 0 and w.cols[x][z] == SI and w.doped[x][z] * sign > 0:
        v = abs(w.doped[x][z])
        g += 1.602e-19 * v * mobility(v, sign) * w.d * 1e-7
        z -= 1
    return 1 / g if g else float("inf")


def depth(w: Wafer, x: int, sign: int) -> float:
    """从硅面往下，类型是 sign 的硅有多深（nm）。"""
    z = w.z0
    while z > 0 and (w.cols[x][z - 1] != SI or w.doped[x][z - 1] * sign > 0):
        z -= 1
    return (w.z0 - z) * w.d


def sizes(w: Wafer, r) -> dict[str, float]:
    at, d, z0 = Places(r), w.d, w.z0
    g0, g1 = at.gate_n
    row = bytes(c[z0 + 12] for c in w.cols)                           # 硅面以上 60 nm 处横着看一刀
    left = row.rfind(bytes([POLY]), 0, g1 + 40)
    side = 0
    while left >= 0 and row[left + 1 + side] in (OX, NIT):
        side += 1
    mid, field = w.cols[(g0 + g1) // 2], w.cols[at.y]
    under = w.doped[(at.gate_p[0] + at.gate_p[1]) // 2]
    pw = w.doped[at.sd_n]
    low = min(range(z0 - 45), key=pw.__getitem__)
    hole = w.cols[(_runs(r.mask("LICM1", w.nx, d))[0][0] + 8)]
    rail = w.cols[at.gnd]
    return {
        "gate": row[max(g0 - 40, 0):g1 + 40].count(POLY) * d, "spacer": side * d, "trench": field[:z0].count(OX) * d,
        "gate_top": max(mid.rfind(bytes([POLY])) + 1 - z0, 0) * d, "contact": max(hole.find(bytes([TIN])) - z0, 0) * d,
        "met1_low": max(rail.find(bytes([AL])) - z0, 0) * d, "met1_thick": rail.count(AL) * d,
        "nwell_peak": max(under) / 1e17, "nwell_deep": depth(w, (at.gate_p[0] + at.gate_p[1]) // 2, +1), "pwell_peak": -pw[low] / 1e17, "pwell_at": (z0 - low) * d,
        "xj_n": depth(w, at.sd_n, +1), "xj_p": depth(w, at.sd_p, -1), "channel": channel(w, at.gate_n, -1) * d,
        "rs_n": sheet(w, at.sd_n, +1), "rs_p": sheet(w, at.sd_p, -1),
        "rs_nw": sheet(w, w.nx - 1, +1, -325), "rs_pw": sheet(w, 0, -1, -325)}      # 阱在隔离沟下面的那一段


def published() -> list[dict]:
    with open(Path(__file__).resolve().parent / "data/published.csv", encoding="utf-8") as f:
        return [{**r, "value": float(r["value"]), "tol": float(r["tol"])} for r in csv.DictReader(f)]


def judge(w: Wafer, r) -> tuple[dict[int, str], list[str], list[tuple[dict, float, bool]]]:
    """(真值表, 毛病, [(公开的一条, 量到的, 合不合格), …])。没凑上的几条只列在 make measure 里，不算进来。"""
    y, why = truth(w, r)
    got = sizes(w, r)
    return y, why, [(p, got[p["key"]], abs(got[p["key"]] - p["value"]) <= p["tol"]) for p in published() if p["tuned"] != "没凑上"]


def report(w: Wafer, r, all_sizes: bool = False) -> list[str]:
    y, why, rows = judge(w, r)
    bad = [q for q in rows if not q[2]]
    good = y == {0: "1", 1: "0"}
    out = ["通电：" + "　".join(f"A = {a} 时 Y = {y[a]}" + ("" if y[a] == str(1 - a) else f"（应当是 {1 - a}）") for a in (0, 1))] + ["毛病：" + t for t in why]
    if bad or all_sizes:
        out.append(_pad("量什么", 24) + _pad("做出来", 9) + _pad("公开的数", 10) + "单位")
    out += [_pad(p["name"], 24) + _pad(_show(v), 9) + _pad(_show(p["value"]), 10) + _pad(p["unit"], 10) + ("（照它凑的）" if all_sizes and p["tuned"] else "") + ("" if ok else "← 差太多") for p, v, ok in (rows if all_sizes else bad)]
    if all_sizes:
        got = sizes(w, r)
        out += [_pad(p["name"], 24) + _pad(_show(got[p["key"]]), 9) + _pad(_show(p["value"]), 10) + _pad(p["unit"], 10) + "（没凑上，不算在内）" for p in published() if p["tuned"] == "没凑上"]
    out.append(("PASS" if good and not why and not bad else "FAIL") + f"  逻辑{'对' if good else '不对'}，毛病 {len(why)} 处，{len(rows)} 个尺寸里 {len(rows) - len(bad)} 个合格")
    return [t.rstrip() for t in out]


def _show(v: float) -> str:
    return "∞" if v == float("inf") else f"{v:.1f}" if v < 10 else f"{v:.0f}"


def _pad(s: str, n: int) -> str:
    return s + " " * (n - sum(2 if ord(c) > 0x2E80 else 1 for c in s))


__all__ = ["truth", "sizes", "judge", "report", "MATERIAL"]
