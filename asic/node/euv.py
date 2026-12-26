#!/usr/bin/env python3
"""用 13.5 nm 的光印线条：能印多密，光子够不够。

    make euv                 三种光刻机，一次曝光能把多密的线印出明暗
    make photons             一平方纳米分到几个光子；剂量不够时，一百亿个孔里会缺几个
    make rough DOSE=30       同样的线，用不同的剂量印一遍，边缘有多毛（画在终端里）

成像用的是“晶圆厂”一章的 litho1d.py，这里只换波长和镜头。
"""
from __future__ import annotations

import json
import sys
from math import erf, exp, lgamma, log, pi, sqrt
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "fab"))
from litho1d import LIGHT, contrast, grating, image, source  # noqa: E402

from tab import table  # noqa: E402

TOOLS = [("193 nm 浸没，NA 1.35", LIGHT["ArF"], 1.35), ("13.5 nm，NA 0.33", LIGHT["EUV"], 0.33), ("13.5 nm，NA 0.55", LIGHT["EUV"], 0.55)]
PITCH = (90, 80, 76, 72, 64, 57, 48, 40, 36, 32, 28, 26, 24, 22, 20, 18, 16, 14)
ENOUGH = 0.5                                           # 对比度到这里才算印得出来（我们定的线；实际还要看光刻胶）


# ───────────────────────── 能印多密 ─────────────────────────
def lamp(pitch: float, lam: float, na: float) -> list:
    """给这一种周期配最合适的照明：左右两个光点，正好让第 0 级和一个第 1 级对称地进镜头。"""
    return source("dipole", 121, centre=min(lam / (2 * pitch * na), 0.85), radius=0.15)


def best(pitch: float, lam: float, na: float) -> float:
    return contrast(pitch / 2, pitch, lam, na, lamp(pitch, lam, na))


def show_pitch() -> None:
    rows = [[p, *(f"{best(p, lam, na):.2f}" + (" 能" if best(p, lam, na) >= ENOUGH else "   ") for _, lam, na in TOOLS)] for p in PITCH]
    print(f"等宽线条的对比度；照明按每种周期配到最好。对比度到 {ENOUGH} 算能印")
    print(table(["周期 nm", *(t for t, *_ in TOOLS)], rows, left=0))


# ───────────────────────── 光子够不够 ─────────────────────────
def photons(dose: float, lam: float) -> float:
    """每平方纳米落下几个光子。dose：mJ/cm²；一个光子的能量是 hc / 波长。"""
    joule = 6.62607015e-34 * 299792458 / (lam * 1e-9)
    return dose * 1e-3 / joule / 1e14                  # 1 cm² = 1e14 nm²


def fewer(mean: float, limit: float) -> float:
    """平均 mean 个，实际不到 limit 个的概率（泊松分布，从 limit 往下加，加到不起作用为止）。"""
    k = int(limit) - 1
    total, term = 0.0, exp(k * log(mean) - mean - lgamma(k + 1))
    while k >= 0 and term > total * 1e-15:
        total += term
        term *= k / mean
        k -= 1
    return total


def show_photons() -> None:
    one = [6.62607015e-34 * 299792458 / (LIGHT[k] * 1e-9) / 1.602176634e-19 for k in ("ArF", "EUV")]
    print(f"一个光子的能量：193 nm 是 {one[0]:.1f} eV，13.5 nm 是 {one[1]:.1f} eV，相差 {one[1] / one[0]:.1f} 倍")
    print(f"30 mJ/cm² 落在 13 × 13 nm 上：193 nm 有 {photons(30, LIGHT['ArF']) * 169:,.0f} 个光子，13.5 nm 有 {photons(30, LIGHT['EUV']) * 169:,.0f} 个")
    side, catch, need = 18, 0.2, 0.8
    rows = []
    for dose in (10, 15, 20, 30, 40, 60):
        n = photons(dose, LIGHT["EUV"]) * side ** 2 * catch
        p = fewer(n, need * n)
        rows.append([dose, f"{n:,.0f}", f"{100 / sqrt(n):.1f}%", f"{p:.0e}", f"{p * 1e10:.2g}" if p * 1e10 >= 0.01 else "不到 0.01"])
    print(f"\n一个 {side} × {side} nm 的接触孔，13.5 nm 的光。假定光刻胶收下 {catch:.0%} 的光子，比平均少收 {1 - need:.0%} 就开不出孔")
    print(table(["剂量 mJ/cm²", "收下几个光子", "起伏", "一个孔开不出来的概率", "一百亿个孔里缺几个"], rows, left=0))


# ───────────────────────── 边缘有多毛 ─────────────────────────
def poisson(rnd: Random, mean: float) -> int:
    """抽一个泊松随机数：平均数小时逐个数，大时用正态分布近似。"""
    if mean > 50:
        return max(0, round(rnd.gauss(mean, sqrt(mean))))
    limit, k, p = exp(-mean), 0, rnd.random()
    while p > limit:
        k += 1
        p *= rnd.random()
    return k


def lines(dose: float, pitch: int = 36, count: int = 5, length: int = 160, blur: float = 3.0, catch: float = 0.2, seed: int = 1) -> dict:
    """印 count 条线，格子 1 nm。每格收到的光子数随机，再按 blur 抹匀（光子打出的电子会跑开几纳米）；够门槛的地方胶被洗掉。"""
    lam, na = LIGHT["EUV"], 0.33
    xs = list(range(pitch * count))
    bright = image([x + 0.5 - pitch / 2 for x in xs], grating(pitch / 2, pitch), pitch, lam, na, lamp(pitch, lam, na))
    level = image([pitch / 4], grating(pitch / 2, pitch), pitch, lam, na, lamp(pitch, lam, na))[0]
    unit, rnd = photons(dose, lam) * catch, Random(seed)
    got = [[poisson(rnd, unit * b) for b in bright] for _ in range(length)]
    reach = int(3 * blur)
    w = [(erf((k + 0.5) / blur / sqrt(2)) - erf((k - 0.5) / blur / sqrt(2))) / 2 for k in range(-reach, reach + 1)]
    n, m = len(xs), length
    rows = [[sum(w[k + reach] * r[(x + k) % n] for k in range(-reach, reach + 1)) for x in xs] for r in got]
    soft = [[sum(w[k + reach] * rows[(y + k) % m][x] for k in range(-reach, reach + 1)) for x in xs] for y in range(m)]
    keep = [[v < level * unit for v in r] for r in soft]                 # True：胶留着（线），False：洗掉
    wide = [[sum(r[c * pitch:(c + 1) * pitch]) for r in keep] for c in range(count)]
    flat = [v for c in wide for v in c]
    mean = sum(flat) / len(flat)
    return {"keep": keep, "mean": mean, "rough": 3 * sqrt(sum((v - mean) ** 2 for v in flat) / len(flat)), "photons": unit}


def show_rough(dose: float) -> None:
    r = lines(dose)
    print(f"周期 36 nm，线宽 18 nm，13.5 nm 的光，NA 0.33，剂量 {dose:g} mJ/cm²；每个字横着 2 nm、竖着 4 nm")
    for y in range(0, 96, 4):
        print("".join("█" if sum(r["keep"][y + j][x + i] for i in (0, 1) for j in range(4)) >= 4 else " " for x in range(0, 180, 2)))
    print(f"每平方纳米收下 {r['photons']:.2f} 个光子；线宽平均 {r['mean']:.1f} nm，上下起伏（3σ）{r['rough']:.1f} nm")


def main(argv: list[str]) -> int:
    what = argv[0] if argv else ""
    if what == "":
        show_pitch()
    elif what == "photons":
        show_photons()
    elif what == "rough":
        show_rough(float(argv[1]) if len(argv) > 1 else 30)
    elif what == "json":                                                 # 给网页上的图用
        fine = [p / 2 for p in range(24, 201)]
        out = {"curve": {t: [[p, round(best(p, lam, na), 4)] for p in fine] for t, lam, na in TOOLS}, "rough": {}}
        for dose in (8, 30, 120):
            r = lines(dose, count=4, length=120)
            out["rough"][dose] = {"mean": r["mean"], "rough": r["rough"], "photons": r["photons"],
                                  "rows": ["".join("1" if v else "0" for v in row) for row in r["keep"]]}
        print(json.dumps(out))
    else:
        sys.exit(__doc__.split("\n\n成像")[0])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
