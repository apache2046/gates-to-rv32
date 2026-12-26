#!/usr/bin/env python3
"""一根键合线有多少电感、多少电阻，能过多大的电流。

    python3 -B coil.py table        直导线的公式，和 TI 公布的表逐格对照
    python3 -B coil.py together     几根线并排接同一个网络：电感不是除以根数
    python3 -B coil.py ours         自己那张打线图上的线
    python3 -B coil.py adi          拐弯的线弧用积分算，和 ADI 公布的数对照：这里我们偏低
    python3 -B coil.py melt         一根线在多大的电流下烧断，和两家公布的实测对照

电感分两部分。自感：自己的电流产生的磁场穿过自己。互感：邻居的电流产生的磁场穿过自己，方向相同就加上去。
互感用诺伊曼积分：把两根线切成小段，M = (µ0 / 4π) Σ dl·dl' / r。µ0 / 4π 正好是 0.1 nH/mm。
框架的底部焊盘是一大块铜，快速变化的电流会在里面感应出一个反向的镜像，所以离它近的线电感小一些。
"""
from __future__ import annotations

import json
import math
import sys

import bond
import shapes
from shapes import FRAME, WIRE

RHO = {"铜": 1.68e-8, "金": 2.44e-8}          # 电阻率，Ω·m
HEAT = {"铜": 390.0, "金": 310.0}             # 导热系数，W/mK
MELT = {"铜": 1358.0, "金": 1337.0}           # 熔点，K


# ───────────────────────── 直导线：两个教科书公式（Rosa 1908，Grover） ─────────────────────────
def own(l: float, d: float = WIRE) -> float:
    """长 l、直径 d 的直导线的自感，nH（长度用 mm）。"""
    return 0.2 * l * (math.log(4 * l / d) - 1)


def mutual(l: float, s: float) -> float:
    """两根并排的直导线，长 l，中心距 s，的互感。"""
    return 0.2 * l * (math.asinh(l / s) - math.sqrt(1 + (s / l) ** 2) + s / l)


# ───────────────────────── 拐弯的线：积分 ─────────────────────────
def pieces(path):
    return [(a, b) for a, b in zip(path, path[1:]) if math.dist(a, b) > 1e-9]


def neumann(p, q, step: float = 0.05) -> float:
    """两条折线的互感，nH。对 q 的每一直段，1/r 的积分有现成的式子（两个 asinh）；沿着 p 再一小步一小步地加。"""
    total = 0.0
    for a, b in pieces(p):
        la = math.dist(a, b)
        u = [(y - x) / la for x, y in zip(a, b)]
        n = max(2, math.ceil(la / step))
        for c, d in pieces(q):
            lc = math.dist(c, d)
            v = [(y - x) / lc for x, y in zip(c, d)]
            cos = sum(x * y for x, y in zip(u, v))
            if abs(cos) < 1e-12:                                    # 互相垂直的两段没有互感
                continue
            s = 0.0
            for i in range(n):
                r = [x + (i + 0.5) / n * la * t - z for x, t, z in zip(a, u, c)]
                along = sum(x * y for x, y in zip(r, v))
                off = math.sqrt(max(sum(x * x for x in r) - along * along, 1e-12))
                s += math.asinh((lc - along) / off) + math.asinh(along / off)
            total += cos * s * la / n
    return 0.1 * total


def path_own(p, d: float = WIRE) -> float:
    """一条折线的自感：每一直段的自感，加上各段之间的互感（一来一回，所以乘 2）。"""
    seg = pieces(p)
    return sum(own(math.dist(a, b), d) for a, b in seg if math.dist(a, b) > d) + 2 * sum(neumann(seg[i], seg[j]) for i in range(len(seg)) for j in range(i + 1, len(seg)))


def mirrored(p, z: float):
    return [(x, y, 2 * z - h) for x, y, h in p]


def matrix(paths, d: float = WIRE, plane: float | None = FRAME) -> list[list[float]]:
    """几条线的电感矩阵：对角线是自感，别的是互感。plane 是那块大铜板的高度，None 表示没有。"""
    n = len(paths)
    m = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i, n):
            v = path_own(paths[i], d) if i == j else neumann(paths[i], paths[j])
            m[i][j] = m[j][i] = v - (neumann(paths[i], mirrored(paths[j], plane)) if plane is not None else 0.0)
    return m


def solve(a, b) -> list[float]:
    """高斯消去。"""
    n = len(b)
    a = [r[:] + [v] for r, v in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(a[r][i]))
        a[i], a[p] = a[p], a[i]
        for r in range(i + 1, n):
            f = a[r][i] / a[i][i]
            a[r] = [x - f * y for x, y in zip(a[r], a[i])]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (a[i][n] - sum(a[i][k] * x[k] for k in range(i + 1, n))) / a[i][i]
    return x


def together(paths, d: float = WIRE, plane: float | None = FRAME) -> float:
    """几根线两头都接在一起，合起来的电感，nH。电压相同，解出各自的电流变化率，加起来再倒过来。"""
    return 1 / sum(solve(matrix(paths, d, plane), [1.0] * len(paths)))


def ohms(paths, d: float = WIRE, metal: str = "铜") -> float:
    """几根线并联的直流电阻，Ω。"""
    return 1 / sum(math.pi / 4 * (d * 1e-3) ** 2 / (RHO[metal] * shapes.length(p) * 1e-3) for p in paths)


def wire_path(w: bond.Wire):
    return shapes.loop(w.x, w.y, w.tx, w.ty)


def groups(dia: bond.Diagram | None = None) -> dict[str, list]:
    """自己的打线图，按差事分组。29 脚不算电源，所以“内核电源”里只有 5 脚和 30 脚。"""
    dia = dia or bond.ours()
    sig = sorted((w for w in dia.bonded if bond.role(w.net) == "信号"), key=lambda w: w.length)
    io = [w for w in dia.bonded if w.net == "GND" and w.pad.startswith("IOVSS")]
    return {"最短的信号线": sig[:1], "最长的信号线": sig[-1:], "引脚电源 +3.3 V": [w for w in dia.bonded if bond.role(w.net) == "引脚电源"],
            "内核电源 +1.2 V": [w for w in dia.bonded if bond.role(w.net) == "内核电源"],
            "引脚的地，打到底下": io or [w for w in dia.bonded if w.net == "GND"][::2], "信号": sig}


# ───────────────────────── 烧断 ─────────────────────────
def fuse(d: float, l: float, metal: str) -> float:
    """一根两头冷、只从两头散热的线，正中刚好熔化时的电流，A。
    金属的导热和导电出自同一批电子：电阻率 × 导热系数 = L0 × 温度（维德曼-弗朗茨定律），代进导热方程就能积出来。"""
    L0, cold = 2.44e-8, 298.0
    return math.pi * (d * 1e-3) ** 2 / 4 * 2 * HEAT[metal] * math.acos(cold / MELT[metal]) / (l * 1e-3 * math.sqrt(L0))


def fit_ti() -> tuple[float, float]:
    """TI 的表没有写线径和间距：用全部六行各挑一个最合适的（µm）。"""
    t = [[float(v) for v in r.values()] for r in shapes.data("ti_wires.csv")]
    d = min(range(15, 60), key=lambda d: sum((own(r[0], d / 1000) / r[1] - 1) ** 2 for r in t))
    s = min(range(50, 250), key=lambda s: sum((mutual(r[0], s / 1000) / r[2] - 1) ** 2 for r in t))
    return d, s


def adi_loop(want: float, side: float, spread: float = 1.4, up: float = 0.203, base: float = 0.127):
    """ADI 那颗封装里总长 want 的一条线弧：裸片厚 0.30，胶 0.025，框架 0.127 mm；焊盘那头间距 0.36，脚那头 0.50。"""
    lo, hi = 0.2, 3.0
    for _ in range(60):
        far = (lo + hi) / 2
        p = [(0, side, base + 0.325), (0, side, base + 0.325 + up), (far / 8, side * (1 + (spread - 1) / 8), base + 0.325 + up), (far, side * spread, base)]
        lo, hi = (far, hi) if shapes.length(p) < want else (lo, far)
    return p


def main(argv: list[str]) -> int:
    what, js = (argv or [""])[0], "--json" in argv
    if what == "table":
        d, s = fit_ti()
        print(f"TI 的表没有写线径和焊盘间距。用整张表挑出来的：线径 {d} µm，间距 {s} µm")
        print("长 mm　自感 nH：表　公式　　和邻居的互感：表　公式　　隔一根：表　公式")
        worst = 0.0
        for r in shapes.data("ti_wires.csv"):
            l, a, b, c = (float(v) for v in r.values())
            x, y, z = own(l, d / 1000), mutual(l, s / 1000), mutual(l, 2 * s / 1000)
            worst = max(worst, abs(x / a - 1), abs(y / b - 1), abs(z / c - 1))
            print(f"{l:4g}　　　　　{a:9.2f} {x:6.2f}　　　　　　　　{b:6.2f} {y:6.2f}　　　　　　{c:5.2f} {z:6.2f}")
        print(f"相差最多的一格 {100 * worst:.1f}%")
    elif what == "together":
        s = 0.122                                                    # 并排的线隔多远：和自己的焊盘间距一样
        rows = [(n, together([[(0, s * k, 0), (3, s * k, 0)] for k in range(n)], plane=None)) for n in (1, 2, 3, 4, 5, 6, 7, 8)]
        one = rows[0][1]
        if js:
            print(json.dumps(rows))
            return 0
        print("3 mm 长、直径 20.3 µm 的直线，并排，中心距 122 µm")
        for n, v in [r for r in rows if r[0] in (1, 2, 3, 5, 8)]:
            print(f"  {n} 根　{v:.2f} nH　　除以根数是 {one / n:.2f}　　实际是它的 {v * n / one:.1f} 倍")
    elif what == "ours":
        out = {}
        if not js:
            print("　　　　　　　　　　　根数　电感 nH　单独一根　除以根数　电阻 mΩ")
        for name, ws in list(groups().items())[:-1]:
            ps = [wire_path(w) for w in ws]
            single = [together([p]) for p in ps]
            pins = "、".join(w.to for w in ws if w.to != "EP")
            out[name] = dict(n=len(ws), nh=together(ps), one=sum(single) / len(single), mohm=1000 * ohms(ps), pins=pins)
            if js:
                continue
            print(f"{name + (f'（{pins} 脚）' if pins else '')}　{len(ws)}　{together(ps):6.2f}　{sum(single) / len(single):6.2f}　{1 / sum(1 / s for s in single):6.2f}　{1000 * ohms(ps):5.0f}")
        if js:
            print(json.dumps(out, ensure_ascii=False))
    elif what == "adi":
        for r in shapes.data("adi_wires.csv"):
            l, a, b = float(r["wire_mm"]), float(r["own_nH"]), float(r["next_nH"])
            p, q = adi_loop(l, 0.0), adi_loop(l, 0.36)
            m = matrix([p, q], 0.030, 0.0)
            print(f"{r['where']}的脚，线长 {l} mm　自感 {m[0][0]:.3f}，公布 {a}（{100 * (m[0][0] / a - 1):+.0f}%）　互感 {m[0][1]:.3f}，公布 {b}（{100 * (m[0][1] / b - 1):+.0f}%）")
        print("我们偏低。ADI 没有说明那一小截脚算不算在内，所以这一章里的电感都当作下限，关键的结论再用大 25% 的数算一遍")
    elif what == "melt":
        for r in shapes.data("melt.csv"):
            i, ref = fuse(float(r["um"]) / 1000, float(r["mm"]), r["metal"]), float(r["amp"])
            print(f"{r['who']}　{r['metal']} {r['um']:>4} µm　{r['mm']:>5} mm　公布 {ref:.2f} A　算出来 {i:.2f} A　{100 * (i / ref - 1):+.0f}%")
        m = sum(shapes.length(wire_path(w)) for w in groups()["信号"]) / len(groups()["信号"])
        print(f"自己的线（铜，20.3 µm，平均 {m:.2f} mm）：{fuse(WIRE, m, '铜'):.2f} A 烧断")
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
