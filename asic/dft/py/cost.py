"""良率、漏网率和测试时间的小算例。

    python3 py/cost.py quality                 覆盖率 → 每百万颗里有几颗坏的混过去（公式和模拟各算一遍）
    python3 py/cost.py escape 0.7623 0.9979    良率 76.23%、覆盖率 99.79%：每百万颗里有几颗坏的混过去
    python3 py/cost.py time 24 47 50           链长 24、47 组向量、移位频率 50 MHz：测一颗要多久

模型：缺陷随机散布在晶圆上，一颗芯片上平均有 λ = 面积 × 缺陷密度 个。
    良率        Y = e^(-λ)                     一个缺陷都没有的概率
    漏网率      DL = 1 - Y^(1 - T)             覆盖率是 T 的测试放行的芯片里，坏的占多少
"""
from __future__ import annotations

import math
import random
import sys


def make_chips(lam: float, chips: int, rng: random.Random) -> list[float]:
    """造 chips 颗芯片。每个缺陷有一个 0 到 1 之间的难度，覆盖率是 T 的测试看得见难度小于 T 的那些。
    好芯片不用记；每颗坏芯片记下它最容易看见的那个缺陷的难度。"""
    stop, bad = math.exp(-lam), []
    for _ in range(chips):
        n, p = 0, rng.random()                       # 按泊松分布抽出这颗芯片上有几个缺陷
        while p > stop:
            n += 1
            p *= rng.random()
        if n:
            bad.append(min(rng.random() for _ in range(n)))
    return bad


def quality() -> int:
    area, d0, chips = 0.5, 0.4, 2_000_000            # cm²、每 cm² 几个缺陷、模拟多少颗
    lam = area * d0
    y = math.exp(-lam)
    print(f"面积 {area} cm²，缺陷密度 {d0} 个/cm²：平均每颗 λ = {lam:g} 个缺陷，良率 Y = e^-{lam:g} = {100 * y:.2f}%")
    print(f"模拟 {chips:,} 颗：")
    print("  覆盖率     公式：每百万颗放行的里有几颗坏的    模拟")
    broken, ok = make_chips(lam, chips, random.Random(1)), True
    for t in (0.0, 0.5, 0.9, 0.95, 0.99, 0.999):
        want = 1e6 * (1 - y ** (1 - t))
        bad = sum(d >= t for d in broken)            # 最容易的那个缺陷都看不见：坏的，却放行了
        passed = chips - len(broken) + bad
        got = 1e6 * bad / passed
        sigma = 1e6 * math.sqrt(max(want / 1e6 * (1 - want / 1e6), 1e-12) / passed)       # 模拟本身的随机误差
        ok = ok and abs(got - want) < 4 * sigma
        print(f"  {100 * t:5.1f}%     {want:12,.0f}                        {got:12,.0f}")
    print("PASS  公式和模拟的差别都在随机误差之内" if ok else "FAIL  公式和模拟对不上")
    return 0 if ok else 1


def test_time(chain: int, vectors: int, mhz: float) -> int:
    cycles = vectors * (chain + 1) + chain
    print(f"{vectors:,} 组 ×（移入 {chain:,} + 捕获 1）+ 最后移出 {chain:,} = {cycles:,} 个周期")
    print(f"按 {mhz:g} MHz 移位：{1e3 * cycles / (mhz * 1e6):.3f} ms")
    for n in (4, 16):
        c = vectors * (math.ceil(chain / n) + 1) + math.ceil(chain / n)
        print(f"拆成 {n} 条链同时移：{c:,} 个周期，{1e3 * c / (mhz * 1e6):.3f} ms")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["quality"]:
        sys.exit(quality())
    if sys.argv[1:2] == ["escape"] and len(sys.argv) == 4:
        y, t = float(sys.argv[2]), float(sys.argv[3])
        print(f"良率 {100 * y:.2f}%，覆盖率 {100 * t:.2f}%：1 - {y:g}^(1 - {t:g}) = {1 - y ** (1 - t):.6f}，每百万颗放行的里约有 {1e6 * (1 - y ** (1 - t)):,.0f} 颗坏的")
        sys.exit(0)
    if sys.argv[1:2] == ["time"] and len(sys.argv) == 5:
        sys.exit(test_time(int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])))
    print(__doc__)
    sys.exit(2)
