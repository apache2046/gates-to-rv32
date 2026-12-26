#!/usr/bin/env python3
"""两根线之间有多大电容：把线的横截面切成小方格，解出电场。解方程用的还是 mesh.py：绝缘层里相邻两点之间的“导纳”是介电常数乘宽除长，
流出一根线的“电流”就是它上面的电荷。只用标准库。

    python3 cap2d.py table              自己算的，和 PDK 里两份提取数据对（make cap）
    python3 cap2d.py space              线距、隔壁有没有地线，耦合电容各是多少（make space）

高度和介电常数取自 PDK 的层次图（metal_stack.svg）。线画成矩形，绝缘层一层一层平铺；芯片表面以上看成 5 µm 厚的同一种绝缘层。
"""
from __future__ import annotations

import csv
import sys
from functools import lru_cache
from pathlib import Path

from mesh import Mesh
from tech import pad

DATA = Path(__file__).resolve().parent / "data"
EPS0 = 8.854e-3                                            # fF/µm
# 绝缘层：从衬底算起，每一层顶面的高度（微米）和相对介电常数
LAYERS = [(0.9361, 3.9), (1.3761, 4.05), (2.0061, 4.5), (2.7861, 4.2), (4.0211, 4.1), (99.0, 4.0)]
SHOW = [("met2", s) for s in ("0.14", "0.28", "0.42", "0.7", "1.4")] + [("met4", s) for s in ("0.3", "0.6", "0.9", "1.5")]
METAL = {"met1": (1.3761, 1.7361), "met2": (2.0061, 2.3661), "met3": (2.7861, 3.6311), "met4": (4.0211, 4.8661)}      # 底面、顶面


def lines(fixed: list[float], fine: float, grow: float = 1.35) -> list[float]:
    """网格线：经过每一个 fixed，紧挨着它们的格子宽 fine，离得越远越宽。"""
    out = sorted(set(fixed))
    grid = [out[0]]
    for a, b in zip(out, out[1:]):
        left, right, step = [a], [b], fine
        while right[-1] - left[-1] > 2.2 * step:
            left.append(left[-1] + step)
            right.append(right[-1] - step)
            step *= grow
        gap = right[-1] - left[-1]
        n = max(1, round(gap / step))
        grid += left[1:] + [left[-1] + gap * k / n for k in range(1, n)] + right[::-1]
    return grid


class Section:
    """一个横截面。wires：{名字: (左, 底, 右, 顶)}。最底下是衬底，接地；ground 里的名字也接地。"""

    def __init__(self, wires: dict[str, tuple], fine: float = 0.012, side: float = 3.0, top: float = 5.0):
        self.wires = wires
        x0, x1 = min(w[0] for w in wires.values()) - side, max(w[2] for w in wires.values()) + side
        self.xs = lines([x0, x1, *(v for w in wires.values() for v in (w[0], w[2]))], fine)
        high = max(w[3] for w in wires.values()) + top
        self.ys = lines([0.0, high, *(v for w in wires.values() for v in (w[1], w[3])), *(h for h, _ in LAYERS if h < high)], fine)

    def owner(self, x: float, y: float) -> str | None:
        """这一点在哪根线里。"""
        if y == 0:
            return "sub"
        return next((n for n, (a, b, c, d) in self.wires.items() if a - 1e-9 <= x <= c + 1e-9 and b - 1e-9 <= y <= d + 1e-9), None)

    def solve(self, live: str) -> tuple[dict[str, float], dict]:
        """live 接 1 V，其余全部接地。返回 {名字: 每微米长度上的电容 fF}（live 自己那一项是总电容）和每一点的电压。"""
        m, xs, ys = Mesh(), self.xs, self.ys
        for n in (*self.wires, "sub"):
            m.pin(n, 1.0 if n == live else 0.0)
        name = {(i, j): self.owner(x, y) or (i, j) for i, x in enumerate(xs) for j, y in enumerate(ys)}
        eps = [next(k for h, k in LAYERS if (a + b) / 2 < h) for a, b in zip(ys, ys[1:])]
        dx, dy = [b - a for a, b in zip(xs, xs[1:])], [b - a for a, b in zip(ys, ys[1:])]
        for (i, j), a in name.items():
            if i < len(dx) and (b := name[i + 1, j]) != a:             # 横向：上下两个半格并在一起
                m.res(a, b, dx[i] / sum(eps[k] * dy[k] / 2 for k in (j - 1, j) if 0 <= k < len(dy)))
            if j < len(dy) and (b := name[i, j + 1]) != a:             # 纵向：左右两个半格并在一起
                m.res(a, b, dy[j] / (eps[j] * sum(dx[k] / 2 for k in (i - 1, i) if 0 <= k < len(dx))))
        v = m.solve()
        q = dict.fromkeys((*self.wires, "sub"), 0.0)
        for a, b, amps in m.currents(v):
            if a in q:
                q[a] += amps
            if b in q:
                q[b] -= amps
        return {n: abs(x) * EPS0 for n, x in q.items()}, {k: v[n] for k, n in name.items()}


def row(layer: str, width: float, gaps: list[float], names: list[str]) -> dict[str, tuple]:
    """同一层里并排的几根线：names 比 gaps 多一个。"""
    z0, z1 = METAL[layer]
    out, x = {}, 0.0
    for n, g in zip(names, [*gaps, 0.0]):
        out[n] = (round(x, 6), z0, round(x + width, 6), z1)
        x += width + g
    return out


@lru_cache(None)
def pair(layer: str, width: float, gap: float, wires: int = 3, fine: float = 0.012) -> tuple[float, float]:
    """一排等间距的线，中间那根：对一边的邻居有多大电容；对其余的一切（衬底、更远的线）有多大，也按一边算。fF/µm。"""
    names = [f"w{k}" for k in range(wires)]
    c, _ = Section(row(layer, width, [gap] * (wires - 1), names), fine).solve(names[wires // 2])
    near = c[names[wires // 2 - 1]]
    return near, c[names[wires // 2]] / 2 - near


def cmd_table() -> int:
    """data/wirecap.csv 是从 PDK 里抄出来的：OpenRCX 的查找表，和 magic 的公式 k ÷（线距 + a）。"""
    print("三根并排的线，下面只有衬底：中间那根每微米对一边的邻居有多少飞法")
    print("  层     线宽    线距      自己算    OpenRCX 的表      magic 的公式")
    with open(DATA / "wirecap.csv") as f:
        rows = [r for r in csv.DictReader(f) if (r["layer"], r["space_um"]) in SHOW]
    for r in rows:
        w, s, rcx, mag = (float(r[k]) for k in ("width_um", "space_um", "rcx_couple_fF", "magic_couple_fF"))
        c, _ = pair(r["layer"], w, s)
        print(f"  {r['layer']}   {w:.2f}    {s:.2f}     {c:.4f}    {rcx:.4f}（{(c / rcx - 1) * 100:+4.0f}%）    {mag:.4f}（{(c / mag - 1) * 100:+4.0f}%）")
    return 0


def cmd_space() -> int:
    z = "met2"
    print("第 2 层，线宽 0.14 µm，两根线并排走：每微米的电容 fF")
    print("  布法                            中心距     两根线之间    其余的（一根）    之间占")
    for zh, gap in (("最小线距", 0.14), ("相邻的走线轨道", 0.32), ("隔开一条轨道", 0.78), ("隔开两条轨道", 1.24)):
        c, _ = Section(row(z, 0.14, [gap], ["a", "b"])).solve("a")
        print(f"  {pad(zh, 30)}{gap + 0.14:5.2f} µm     {c['b']:.4f}       {c['a'] - c['b']:.4f}        {c['b'] / c['a'] * 100:4.1f}%")
    c, _ = Section(row(z, 0.14, [0.32, 0.32], ["a", "shield", "b"])).solve("a")
    print(f"  {pad('隔开一条轨道，中间放一根地线', 30)} 0.92 µm     {c['b']:.4f}       {c['a'] - c['b']:.4f}        {c['b'] / c['a'] * 100:4.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit({"table": cmd_table, "space": cmd_space}[sys.argv[1] if len(sys.argv) > 1 else "table"]())
