#!/usr/bin/env python3
"""栅极管得住多短的沟道？只算电势就能看出来。

    make field                 沟道从 120 nm 缩到 10 nm，三种结构的斜率和 DIBL
    make field-map L=20        每个位置的电势有几成听漏极的，直接用数字画出来
    make field-lambda [FIN=6.5]   漏极的影响每走多远剩下 1/e，最短能做到多短；FIN 是鳍厚，也是线的直径
    make field-depth           平面管想留在 30 nm，衬底要掺多重
    make field-check [BUG=1]   和能用纸笔算的六种情形比；BUG=1 故意忘掉栅介质和硅的介电常数不同，BUG=2 故意忘掉离子

    make field-real            ASAP7 和 Intel 10 nm 的鳍，别人给的数和这个程序算的差多少

管子关着的时候，沟道里几乎没有载流子。没有掺杂的硅，这时一点电荷也没有，电势有一条很朴素的规律：
每一点都等于四周邻居的平均。四条边上的电势是给定的：栅极、源极、漏极，平面管还有下面的衬底。
从一个随便的初值开始，反复把每个点改成邻居的平均，直到不再变，就是答案。
掺了杂质的硅，载流子赶走以后留下带负电的离子，每一点就要比邻居的平均再低一点。

三种结构的栅介质一样厚，栅极放的位置不同：
    plane   平面管：栅极只在上面，下面 body 纳米深的地方是接地的衬底。不掺杂就没有这个底，所以它有离子：
            掺多少，正好让耗尽层有 body 纳米深（make field-depth 列出浓度）
    fin     鳍：左右两面都是栅极，中间的硅厚 body 纳米（只算一半，另一半对称）
    wire    线：栅极裹住一整圈，直径 body 纳米（按圆柱算）
            鳍和线薄到不掺也关得住，所以真的就不掺；掺到 1e17，6.5 nm 厚的硅里电势也只差不到 1 毫伏
这是示意用的模型：源漏是两堵直立的墙，耗尽层的深浅取定不变，不算量子效应。要看的是三种结构之间的差别。
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from math import exp, log, pi, sqrt, tan

from tab import table

SI, OX = 11.7, 3.9                                     # 相对介电常数：硅、二氧化硅
VT = 0.025693                                          # 热电压 kT/q，25 °C，伏
VS, VB = 0.55, -0.45                                   # 源极（重掺杂 N 型）、衬底（P 型）的电势，伏，以本征硅为零
BEND = -2 * VB                                         # 管子刚要打开时，平面管的表面比衬底高这么多伏：表面的电子和衬底的空穴一样多
KIND = {"plane": "平面", "fin": "鳍", "wire": "线"}
SIZE = {"plane": 25.0, "fin": 6.5, "wire": 6.5}        # 平面管管到多深；鳍的厚度（ASAP7 的鳍）；线的直径，纳米
TOX = 1.0                                              # 栅介质，折合成二氧化硅的厚度，纳米
NX, NO, NS = 48, 4, 24                                 # 格子数：沿沟道、栅介质里、硅里
BUG = 0                                                # 故意种下的错：1 把栅介质当成硅来算，2 忘了离子的电荷


# ───────────────────────── 电势 ─────────────────────────
@lru_cache(None)
def solve(kind: str, length: float, body: float, tox: float, wall: str) -> tuple:
    """wall 这条边的电势是 1、其余的边都是 0 时，各点的电势 u[列][行]。列：从源到漏；行：从栅极往里。
    wall 是 "ions" 时，四条边全是 0，只有离子的电荷，算出来的是伏。"""
    n = NO + NS
    dx, dy = length / NX, heights(kind, body, tox)
    eps = [SI if BUG == 1 else OX] * NO + [SI] * NS
    r = rings(kind, body, tox)
    last = n if kind == "plane" else n + 1             # 平面管最下面一行是衬底（给定）；另两种是对称轴（要算）
    charge = 2 * BEND / body ** 2 if wall == "ions" and BUG != 2 else 0.0         # 离子的电荷 ÷ 硅的介电常数，伏每平方纳米

    weight = []                                        # 每一行：上、下、左右邻居各占多重；离子把它拉低多少
    for j in range(1, last):
        inner = j < n
        up = eps[j - 1] * r[j - 1] / dy[j - 1]
        down = eps[j] * r[j] / dy[j] if inner else 0.0
        side = (eps[j - 1] * r[j - 1] * dy[j - 1] + (eps[j] * r[j] * dy[j] if inner else 0.0)) / 2 / dx ** 2
        s = up + down + 2 * side
        silicon = ((dy[j - 1] if j > NO else 0) + (dy[j] if NO <= j < n else 0)) / 2     # 这一行管着多厚的硅，离子只在硅里
        weight.append((up / s, down / s, side / s, SI * charge * silicon / s))

    u = [[0.0] * (n + 1) for _ in range(NX + 1)]
    if wall == "source":
        u[0] = [min(1.0, j / NO) for j in range(n + 1)]                  # 栅介质的侧面：从栅极到源极均匀地升上去
        if kind == "plane":
            u[0][-1] = 0.0
    elif wall == "bulk":
        for col in u:
            col[-1] = 1.0
    for _ in range(4000):
        move = 0.0
        for i in range(1, NX):
            a, c, b = u[i - 1], u[i], u[i + 1]
            for j, (up, down, side, pull) in enumerate(weight, 1):
                new = up * c[j - 1] + side * (a[j] + b[j]) + (down * c[j + 1] if down else 0.0) - pull
                d = 1.9 * (new - c[j])                                   # 每次多走九成，收敛快十倍
                c[j] += d
                move = max(move, d, -d)
        if move < 1e-7:
            break
    return tuple(map(tuple, u))


def heights(kind: str, body: float, tox: float) -> list[float]:
    """每一行格子的高，纳米：先是栅介质，然后是硅。"""
    return [tox / NO] * NO + [(body if kind == "plane" else body / 2) / NS] * NS


def rings(kind: str, body: float, tox: float) -> list[float]:
    """圆柱越往里圈越小，每一行按半径加权；平面和鳍都是 1。"""
    dy = heights(kind, body, tox)
    return [body / 2 + tox - sum(dy[:j]) - dy[j] / 2 for j in range(NO + NS)] if kind == "wire" else [1.0] * (NO + NS)


@lru_cache(None)
def share(kind: str, length: float, body: float | None = None, tox: float = TOX, ions: bool = True) -> dict:
    """每一点的电势各听谁的：源极、漏极、衬底、栅极的份额，四份加起来是 1；平面管另有离子自己压低的一份，单位是伏。"""
    body = body or SIZE[kind]
    s = solve(kind, length, body, tox, "source")
    d = s[::-1]                                                          # 漏极和源极左右对称
    none = tuple((0.0,) * len(c) for c in s)
    b = solve(kind, length, body, tox, "bulk") if kind == "plane" else none
    p = solve(kind, length, body, tox, "ions") if kind == "plane" and ions else none
    g = [[1 - s[i][j] - d[i][j] - b[i][j] for j in range(len(s[0]))] for i in range(len(s))]
    return {"source": s, "drain": d, "bulk": b, "gate": g, "ions": p, "dx": length / NX, "dy": heights(kind, body, tox), "r": rings(kind, body, tox)}


# ───────────────────────── 电流 ─────────────────────────
def current(q: dict, vg: float, vd: float) -> float:
    """关断区的电流，安每微米栅宽：各处的电子数随电势指数变化，沿着沟道一段一段串起来。"""
    dy, r, n = q["dy"], q["r"], NO + NS
    rim = r[NO] + dy[NO] / 2 if r[0] != 1.0 else 1.0                     # 硅的表面在半径多大处
    wide = [((dy[j - 1] if j > NO else 0) + (dy[j] if j < n else 0)) / 2 * r[min(j, n - 1)] / rim for j in range(NO, n + 1)]
    resist = 0.0
    for i in range(1, NX):
        g, s, d, b, p = (q[k][i] for k in ("gate", "source", "drain", "bulk", "ions"))
        resist += q["dx"] / sum(w * exp((g[j] * vg + s[j] * VS + d[j] * (VS + vd) + b[j] * VB + p[j]) / VT) for j, w in enumerate(wide, NO))
    unit = 1.602e-19 * 300 * VT * 1.0e10 * 1e-4                          # 电荷 × 扩散系数（迁移率取 300 cm²/Vs）× 本征浓度
    return unit * (1 - exp(-vd / VT)) / resist


def gate_for(q: dict, vd: float, target: float) -> float | None:
    """电流等于 target 时栅极的电势：对半逼近。加到 -2 V 还关不断，就返回 None。"""
    lo, hi = -2.0, 1.5
    if current(q, lo, vd) > target:
        return None
    for _ in range(45):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if current(q, mid, vd) < target else (lo, mid)
    return lo


def measure(kind: str, length: float, body: float | None = None, tox: float = TOX, ions: bool = True) -> tuple[float, float] | None:
    """(斜率 mV/十倍, DIBL mV/V)。在电流等于 1 – 10 nA × 宽 / 长 的地方量，漏极 0.05 V 和 0.70 V。关不断就是 None。"""
    q, ref = share(kind, length, body, tox, ions), 1e-9 * 1000 / length
    v = [gate_for(q, 0.05, ref), gate_for(q, 0.70, ref), gate_for(q, 0.70, ref * 10)]
    return None if None in v else (1000 * (v[2] - v[1]), 1000 * (v[0] - v[1]) / 0.65)


def half_way(length: float, body: float, ions: bool = True) -> float:
    """平面管关着时漏的电，一半走在离表面多深以内（纳米）：在最难过的那一列里数电子。漏极 0.70 V。"""
    q = share("plane", length, body, TOX, ions)
    vg, best = gate_for(q, 0.70, 1e-9 * 1000 / length), None
    for i in range(1, NX):
        n = [exp((q["gate"][i][j] * vg + q["source"][i][j] * VS + q["drain"][i][j] * (VS + 0.70) + q["bulk"][i][j] * VB + q["ions"][i][j]) / VT) for j in range(NO, NO + NS + 1)]
        best = n if best is None or sum(n) < sum(best) else best
    step, part, k = body / NS, best[0] / 2, 0
    half = (sum(best) - (best[0] + best[-1]) / 2) / 2
    while part + best[k + 1] < half:                                     # 从表面往下加，加到一半为止
        k += 1
        part += best[k]
    return (k + 0.5 + (half - part) / best[k + 1]) * step


def decay(kind: str, body: float | None = None, tox: float = TOX) -> float:
    """源极的影响沿着沟道每走多少纳米剩下 1/e，在一条很长的沟道中段量。"""
    length = 60.0 if kind == "plane" else 30.0
    u, row = solve(kind, length, body or SIZE[kind], tox, "source"), NO + 10
    return (NX // 4) * length / NX / log(u[NX // 4][row] / u[NX // 2][row])


def by_hand(kind: str, body: float, tox: float) -> float:
    """同一个长度，用纸笔推出来的方程解。平面和鳍有简单的式子，圆柱没有。"""
    if kind == "plane":
        f, lo, hi = (lambda x: -SI * tan(tox / x) - OX * tan(body / x)), body / pi * 1.0001, 2 * body / pi * 0.9999
    else:
        f, lo, hi = (lambda x: OX - SI * tan(tox / x) * tan(body / 2 / x)), body / pi * 1.0001, 100.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return lo


# ───────────────────────── 命令行 ─────────────────────────
LENGTHS = (120, 80, 60, 50, 40, 30, 24, 20, 16, 12, 10)


def show() -> None:
    rows = []
    for length in LENGTHS:
        got = [measure(k, length) for k in KIND]
        rows.append([length] + [f"{m[i]:.0f}" if m else "关不断" for m in got for i in (0, 1)])
    print("栅介质都折合 1 nm 二氧化硅；平面管管到 25 nm 深，鳍厚 6.5 nm，线的直径 6.5 nm；25 °C")
    print(table(["沟道 nm", "平面：斜率", "DIBL", "鳍：斜率", "DIBL", "线：斜率", "DIBL"], rows))


def show_map(length: float) -> None:
    print(f"沟道 {length:g} nm。每个数字：那里的电势有几成听漏极的（. 不到一成）。左边是源极，右边是漏极，一行 1 nm")
    for kind, name in KIND.items():
        q = share(kind, length)
        half = SIZE[kind] / (1 if kind == "plane" else 2)
        lines = []
        k = 0.5
        while k < half:
            j = NO + min(NS, round(k / half * NS))
            lines.append("".join("." if (v := q["drain"][round((i + 0.5) / 40 * NX)][j]) < 0.1 else str(int(v * 10)) for i in range(40)))
            k += 1
        lines = lines if kind == "plane" else lines + lines[::-1]
        print(f"\n{name}\n" + "\n".join(["栅" * 20, *lines, "衬" * 20 if kind == "plane" else "栅" * 20]))


def shortest(kind: str, body: float | None = None, tox: float = TOX) -> int:
    """DIBL 还没有超过 100 mV/V 的最短沟道，整数纳米：对半逼近。"""
    bad, good = 6, 160
    while good - bad > 1:
        mid = (bad + good) // 2
        m = measure(kind, mid, body, tox)
        bad, good = (bad, mid) if m and m[1] < 100 else (mid, good)
    return good


def show_lambda() -> None:
    rows = []
    for kind, name in KIND.items():
        near, short = decay(kind), shortest(kind)
        rows.append([name, f"{SIZE[kind]:g}", f"{near:.2f}", f"{by_hand(kind, SIZE[kind], TOX):.2f}" if kind != "wire" else None, short, f"{short / near:.1f}"])
    print(table(["结构", "硅 nm", "衰减长度 nm", "纸笔算的", "最短沟道 nm", "最短 / 衰减长度"], rows))
    print("最短沟道：DIBL 还没有超过 100 mV/V")


def one_atom(length: float = 30, wide: float = 30) -> float:
    """沟道表面多一个杂质原子，阈值升多少毫伏：一个电子的电荷 ÷ 栅极的电容。"""
    return 1000 * 1.602e-19 / (OX * 8.854e-14 / (TOX * 1e-7) * length * wide * 1e-14)


def dopants(deep: float, length: float = 30, wide: float = 30) -> tuple[float, float, float]:
    """想让耗尽层正好 deep 纳米深：每立方厘米掺多少，管子底下摊到几个原子，它们随机落下来让阈值起伏多少毫伏。

    越靠近表面的原子越管用，落在耗尽层底上的等于没有，所以每个乘上 1 - 深度 / deep，平方的平均是三分之一。
    """
    dope = 2 * SI * 8.854e-14 * BEND / 1.602e-19 / (deep * 1e-7) ** 2
    atoms = dope * length * wide * deep * 1e-21
    return dope, atoms, one_atom(length, wide) * sqrt(atoms / 3)


# 谁的鳍, 鳍厚, 栅长, 斜率 mV, DIBL mV/V；出处是 data/SOURCE.txt 里的 C
PAPER = ("Intel 10 nm（论文的报道）", 7.0, 18.0, 70, 70)


def show_real() -> None:
    from fin import GATE, THICK, fins
    m, rows = fins()["ASAP7 N 鳍"], []
    for name, thick, gate, slope, dibl in (("ASAP7（编出来的模型）", THICK, GATE, m["slope"], m["dibl"]), PAPER):
        ours = measure("fin", gate, thick)
        rows.append([name, f"{thick:g}", f"{gate:g}", f"{slope:.0f}", f"{dibl:.0f}", f"{ours[0]:.0f}", f"{ours[1]:.0f}"])
    print("两种别人的鳍：他们给的数，和这个程序算的")
    print(table(["谁的鳍", "厚 nm", "栅长 nm", "斜率", "DIBL", "本程序：斜率", "DIBL"], rows))


def show_depth() -> None:
    rows = []
    for deep in (25, 20, 15, 12, 10, 8):
        m = measure("plane", 30, deep)
        dope, atoms, spread = dopants(deep)
        rows.append([deep, f"{m[0]:.0f}", f"{m[1]:.0f}", f"{shortest('plane', deep)}", f"{dope:.1e}", f"{atoms:.0f}", f"{spread:.0f}"])
    print("平面管，沟道长 30 nm、宽 30 nm，栅介质折合 1 nm")
    print(table(["管到多深 nm", "斜率", "DIBL", "最短沟道 nm", "要掺多浓 /cm³", "沟道下面有几个杂质原子", "阈值起伏 mV"], rows, left=0))
    print("阈值起伏是一个标准差；十亿只管子里，运气最差的大约偏出六个")
    a, b = half_way(30, 25), half_way(30, 25, ions=False)
    m = measure("plane", 30, 25, ions=False)
    print(f"第一行要是把离子的电荷拿掉，会变成 {m[0]:.0f} 和 {m[1]:.0f}：一半的漏电改走 {b:.0f} nm 以下的深处，有离子时是 {a:.0f} nm")


def check() -> int:
    bad = 0

    def one(name: str, got: float, want: float, tol: float) -> None:
        nonlocal bad
        good = abs(got - want) <= tol
        bad += not good
        print(f"{'ok  ' if good else 'FAIL'}  {name}：{got:.3f}，纸笔算的是 {want:.3f}")
    q = share("plane", 400)                                              # 沟道很长时，栅极和衬底是两只串联的电容，按电容分压
    one("很长的平面管，表面的电势栅极占的份额", q["gate"][NX // 2][NO], (OX / TOX) / (OX / TOX + SI / 25), 0.002)
    one("很长的平面管，离子把表面的电势压低几伏", q["ions"][NX // 2][NO], -BEND / (1 + (OX / TOX) / (SI / 25)), 0.0005)
    ideal = 1000 * VT * log(10)
    one("很长的鳍，斜率 mV", measure("fin", 120)[0], ideal, 0.5)
    one("很长的线，斜率 mV", measure("wire", 120)[0], ideal, 0.5)
    one("平面管的衰减长度 nm", decay("plane"), by_hand("plane", 25, TOX), 0.1)
    one("鳍的衰减长度 nm", decay("fin"), by_hand("fin", 6.5, TOX), 0.05)
    print("FAIL  field" if bad else "PASS  field")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    what = argv[0] if argv else ""
    if what == "map":
        show_map(float(argv[1]) if len(argv) > 1 else 20)
        return 0
    if what == "json":                                                   # 给网页上的图用
        curve = {k: [[n, *(measure(k, n) or (None, None))] for n in (120, 100, 80, 70, 60, 50, 45, 40, 35, 30, 27, 24, 22, 20, 18, 16, 14, 12, 10)] for k in KIND}
        maps = {k: [[round(v, 3) for v in col[NO:]] for col in share(k, 20)["drain"]] for k in KIND}
        short = {"plane": [[d, shortest("plane", d)] for d in (8, 10, 12, 15, 20, 25, 30, 35, 40)], "sky130": shortest("plane", 50, 4.1)}
        print(json.dumps({"curve": curve, "map": maps, "size": SIZE, "short": short}))
        return 0
    if what == "check" and argv[1:]:
        global BUG
        BUG = int(argv[1])
    if what == "lambda" and len(argv) > 1:
        SIZE["fin"] = SIZE["wire"] = float(argv[1])
    job = {"": show, "lambda": show_lambda, "depth": show_depth, "real": show_real, "check": check}.get(what)
    if job is None:
        sys.exit(__doc__.split("\n\n管子")[0])
    return job() or 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
