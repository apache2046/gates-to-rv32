#!/usr/bin/env python3
"""往晶圆上撒缺陷，数一数能切出多少颗好的；再看泊松公式和负二项公式，哪个说得准。

    python3 -B defects.py map [边长 mm]         两片晶圆，缺陷一样多，一片乱撒，一片扎堆：各剩多少颗好的
    python3 -B defects.py yield                 各 25 片，芯片从小到大：数出来的良率，和两条公式算的比
    python3 -B defects.py patterns              四张有毛病的测试图，毛病各有各的来历
    python3 -B defects.py check                 程序自己的检查

晶圆直径 300 mm，最外面 3 mm 不用。缺陷密度 0.5 个 / cm²，只算会要命的那些；碰上一个，这颗芯片就报废。
"""
from __future__ import annotations

import random
import sys
from math import exp, hypot, pi

RADIUS, RIM = 150.0, 3.0                                              # mm
DENSITY = 0.5                                                         # 每平方厘米几个
AREA = pi * RADIUS ** 2 / 100                                         # cm²
CLUMPS, SPREAD = 35, 16.0                                             # 扎堆的时候：一片上约有几堆，一堆散开多宽（mm）


def sprinkle(n: int, rng: random.Random, clumps: int = 0) -> list[tuple[float, float]]:
    """撒 n 个缺陷。clumps = 0 是乱撒，落在哪里的机会都一样；否则先挑几个中心，缺陷都落在中心附近。"""
    def anywhere():
        while True:
            x, y = rng.uniform(-RADIUS, RADIUS), rng.uniform(-RADIUS, RADIUS)
            if hypot(x, y) < RADIUS:
                return x, y
    centres = [anywhere() for _ in range(clumps)]
    out = []
    while len(out) < n:
        x, y = anywhere()
        if centres:
            cx, cy = rng.choice(centres)
            x, y = rng.gauss(cx, SPREAD), rng.gauss(cy, SPREAD)
        if hypot(x, y) < RADIUS:
            out.append((x, y))
    return out


def how_many(rng: random.Random, mean: float) -> int:
    """平均 mean 个的时候，这一次是几个（泊松分布）：把一段路分成很多小步，每一步都有一点点机会碰上一个。"""
    n, left = 0, rng.expovariate(1)
    while left < mean:
        n, left = n + 1, left + rng.expovariate(1)
    return n


def shape(die) -> tuple[float, float]:
    """芯片的宽和高，mm。只给一个数，就是正方形。"""
    return die if isinstance(die, tuple) else (die, die)


def dies(die) -> list[tuple[int, int]]:
    """四个角都落在可用范围里的格子。晶圆的中心是格子线的交点。"""
    w, h = shape(die)
    m, n = int(RADIUS / w) + 1, int(RADIUS / h) + 1
    return [(i, j) for j in range(n, -n - 1, -1) for i in range(-m, m) if max(hypot((i + a) * w, (j + b) * h) for a in (0, 1) for b in (0, 1)) <= RADIUS - RIM]


def hits(points, die) -> dict[tuple[int, int], int]:
    """每颗芯片上有几个缺陷。"""
    w, h = shape(die)
    out = dict.fromkeys(dies(die), 0)
    for x, y in points:
        cell = (int(x // w), int(y // h))
        if cell in out:
            out[cell] += 1
    return out


def poisson(ad: float) -> float:
    """平均每颗 ad 个缺陷，一个也没有的机会。"""
    return exp(-ad)


def negative_binomial(ad: float, alpha: float) -> float:
    """缺陷扎堆的时候用它。alpha 越小扎得越紧；alpha 很大，就变回泊松。"""
    return (1 + ad / alpha) ** -alpha


def estimate(counts: list[int]) -> tuple[float, float]:
    """从每颗芯片的缺陷数，算出 (平均几个, alpha)。乱撒的时候方差等于平均值；扎堆让方差变大，大多少就说明扎得多紧。"""
    m = sum(counts) / len(counts)
    var = sum((c - m) ** 2 for c in counts) / (len(counts) - 1)
    return m, m * m / (var - m) if var > m else float("inf")


def wafers(clumps: int, seed: int, n: int = 25) -> list[list[tuple[float, float]]]:
    rng = random.Random(seed)
    return [sprinkle(how_many(rng, DENSITY * AREA), rng, clumps) for _ in range(n)]


def good_part(lots, die) -> float:
    every = [c for w in lots for c in hits(w, die).values()]
    return every.count(0) / len(every)


def draw(result: dict[tuple[int, int], int]) -> list[str]:
    ys, xs = sorted({j for _, j in result}, reverse=True), sorted({i for i, _ in result})
    return [" ".join(" " if (i, j) not in result else "." if result[i, j] == 0 else "x" for i in xs) for j in ys]


def show_map(side: float) -> None:
    n = round(DENSITY * AREA)
    a, b = (hits(sprinkle(n, random.Random(seed), clumps), side) for clumps, seed in ((0, 1), (CLUMPS, 1)))
    left, right = draw(a), draw(b)
    width = max(map(len, left)) + 6
    print(f"芯片 {side:g} × {side:g} mm，每片 {len(a)} 颗，{n} 个缺陷。. 是好的，x 是坏的\n")
    print("乱撒".ljust(width - 2) + "扎堆")
    print("\n".join(p.ljust(width) + q for p, q in zip(left, right)))
    good = [list(m.values()).count(0) for m in (a, b)]
    print(f"\n好的 {good[0]} 颗（{100 * good[0] / len(a):.0f}%）".ljust(width - 6) + f"好的 {good[1]} 颗（{100 * good[1] / len(b):.0f}%）")


def show_yield() -> None:
    even, uneven = wafers(0, 11), wafers(CLUMPS, 12)
    _, alpha = estimate([c for w in uneven for c in hits(w, 5).values()])
    print(f"每平方厘米 {DENSITY} 个缺陷，各 25 片。alpha 从扎堆的那 25 片上、5 mm 的小芯片算出来：{alpha:.2f}\n")
    print(" 大小   面积    每片    乱撒            扎堆")
    print("  mm    cm²     几颗   数出来  泊松    数出来  泊松   负二项")
    for die in (5, 7, 10, 14, 20, (26, 30)):                          # 光刻机一次最多印 26 x 33 mm，不能更大了
        w, h = shape(die)
        ad = DENSITY * w * h / 100
        row = [good_part(even, die), poisson(ad), good_part(uneven, die), poisson(ad), negative_binomial(ad, alpha)]
        print(f"{f'{w}x{h}':>5}  {w * h / 100:5.2f}  {len(dies(die)):6d}  " + " ".join(f"{100 * v:6.1f}%" for v in row))


# ───────── 四张有毛病的测试图 ─────────
FIELD = (3, 2)                                                        # 一次曝光印 3 x 2 颗


def pattern(name: str, side: float = 10.0) -> dict[tuple[int, int], int]:
    """每张都先乱撒一点底子，再加上一种有来历的毛病。"""
    rng = random.Random(name)
    out = hits(sprinkle(round(0.06 * AREA), rng), side)
    for (i, j) in out:
        x, y = (i + 0.5) * side, (j + 0.5) * side
        r = hypot(x, y)
        if name == "ring":
            out[i, j] += r > 122 and rng.random() < 0.85
        elif name == "centre":
            out[i, j] += r < 45 and rng.random() < 1.15 - r / 60
        elif name == "scratch":
            out[i, j] += abs(y - (0.9 * x + 20 - x * x / 260)) < 7 and -95 < x < 70
        elif name == "repeat":
            out[i, j] += i % FIELD[0] == 1 and j % FIELD[1] == 0
    return out


def show_patterns() -> None:
    for name in ("ring", "centre", "scratch", "repeat"):
        m = pattern(name)
        print(f"── {name}：坏 {sum(v > 0 for v in m.values())} / {len(m)}\n" + "\n".join(draw(m)))


def check() -> int:
    bad = 0

    def one(name, got, want, tol):
        nonlocal bad
        ok = abs(got - want) <= tol
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'}  {name}：{got:.3f}，应当是 {want:.3f} ± {tol:g}")
    even, uneven = wafers(0, 21, 60), wafers(CLUMPS, 22, 60)
    one("撒出来的密度", sum(map(len, even)) / 60 / AREA, DENSITY, 0.02)
    one("乱撒，1 cm² 的良率等于泊松公式", good_part(even, 10), poisson(0.5), 0.015)
    m, a = estimate([c for w in uneven for c in hits(w, 5).values()])
    one("扎堆，2 cm² 的良率等于负二项公式", good_part(uneven, 14), negative_binomial(m * 196 / 25, a), 0.02)
    one("泊松公式在扎堆的时候错得多", max(0.0, 0.08 - (good_part(uneven, 14) - poisson(0.98))), 0.0, 0.0)
    rng = random.Random(3)                                            # 每颗芯片的脏法不同：密度先按伽马分布抽一次，再按泊松抽
    counts = [how_many(rng, rng.gammavariate(2.0, 0.5)) for _ in range(40000)]
    one("alpha = 2 的数据，估出来的 alpha", estimate(counts)[1], 2.0, 0.1)
    one("alpha = 2 的数据，一个缺陷也没有的比例", counts.count(0) / len(counts), negative_binomial(1.0, 2.0), 0.01)
    print("FAIL  defects" if bad else "PASS  defects")
    return 1 if bad else 0


if __name__ == "__main__":
    arg = sys.argv[1:] or [""]
    if arg[0] == "map":
        show_map(float(arg[1]) if len(arg) > 1 else 14.0)
    elif arg[0] in ("yield", "patterns", "check"):
        sys.exit({"yield": show_yield, "patterns": show_patterns, "check": check}[arg[0]]())
    else:
        sys.exit(__doc__)
