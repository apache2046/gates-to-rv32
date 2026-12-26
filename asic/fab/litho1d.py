#!/usr/bin/env python3
"""一维空间像：光穿过掩膜上的一排线条，经过镜头，落到晶圆上还剩多少明暗。标量、部分相干，只用标准库。

    python3 -B litho1d.py k1         等宽线条的对比度随 k1 怎样变，五种光源
    python3 -B litho1d.py focus      晶圆离焦多少，图像就糊了
    python3 -B litho1d.py pitch      同一条线，旁边的线远近不同，印出来不一样宽；掩膜上该画多宽才对。后面加 ring、dipole 换光源
    python3 -B litho1d.py check      和能用纸笔算的几种情形比

道理只有三句：
  1. 周期为 P 的一排线只会把光折向几个固定的方向，第 m 级的方向是 m x 波长 / P。镜头能收多斜的光，由 NA 决定。
  2. 只收到第 0 级，晶圆上就是一片均匀的灰；至少再收到一个第 1 级，两束光叠在一起才有明暗。
  3. 光源不是一个点。把它分成许多小点，每一点各成一个像，再把亮度（不是振幅）加起来。

──────────────────────── 接口（别的程序也在用：名字、参数次序、返回值不再改）────────────────────────
长度一律是 nm；亮度以没有图形、完全透光的地方为 1。

  LIGHT                                           常用的光，波长：LIGHT["i"] 365、["KrF"] 248、["ArF"] 193、["EUV"] 13.5
  source(形状, n=41, …)                           光源，返回 [(sx, sy, 权重)]，坐标以镜头的 NA 为 1，权重之和是 1
      source("point")                                 一个点（完全相干）
      source("circle", sigma=0.5)                     圆，半径 sigma
      source("ring", inner=0.6, outer=0.9)            环
      source("dipole", centre=0.8, radius=0.15)       左右两个小圆，圆心在 -+centre；适合竖直的线
  grating(line, pitch, mask="binary")             掩膜：每隔 pitch 一条宽 line 的线，线的中心在 x = 0；返回 {衍射级: 振幅}
      mask="binary" 线不透光；mask="att" 线透 6% 的光而且相位反过来（半透光移相掩膜）
  image(xs, orders, pitch, lam, na, src, defocus=0.0, index=1.0)      每个 x 处的亮度（列表）；index 是镜头和晶圆之间的折射率
  contrast(line, pitch, lam, na, src, mask="binary", …)               (最亮 - 最暗) / (最亮 + 最暗)
  level_for(line, pitch, lam, na, src, target=None, mask="binary", …) 门槛该定在哪里，这条线才正好印成 target 宽（默认就是 line）
  printed(line, pitch, lam, na, src, level, mask="binary", …)         门槛是 level 时印出来多宽；0 = 没印出来，pitch = 连成一片
  solve_bias(target, pitch, lam, na, src, level, mask="binary", …)    掩膜上画多宽，印出来才是 target；做不到时返回 None
  “…”是传给 image 的 defocus、index。
光刻胶按正胶、一刀切的门槛算：亮度低于 level 的地方胶留下来。曝光量加大 10%，等于 level 除以 1.1。
"""
from __future__ import annotations

import sys
from cmath import exp as cexp
from math import cos, pi, sin, sqrt

LIGHT = {"i": 365.0, "KrF": 248.0, "ArF": 193.0, "EUV": 13.5}


def source(kind: str, n: int = 41, **k) -> list[tuple[float, float, float]]:
    """把光源铺上 n x n 的格子，落在形状里面的格子各算一个点光源。"""
    inside = {
        "point": lambda x, y: False,
        "circle": lambda x, y: x * x + y * y <= k["sigma"] ** 2,
        "ring": lambda x, y: k["inner"] ** 2 <= x * x + y * y <= k["outer"] ** 2,
        "dipole": lambda x, y: (abs(x) - k["centre"]) ** 2 + y * y <= k["radius"] ** 2,
    }[kind]
    side = [2 * (i + 0.5) / n - 1 for i in range(n)]
    pts = [(x, y) for x in side for y in side if inside(x, y)] or [(0.0, 0.0)]
    return [(x, y, 1 / len(pts)) for x, y in pts]


def grating(line: float, pitch: float, mask: str = "binary") -> dict[int, float]:
    """掩膜的傅里叶系数：第 m 级衍射光的振幅。"""
    t = {"binary": 0.0, "att": -sqrt(0.06)}[mask]                     # 线条本身透过多少（振幅，不是亮度）
    d = line / pitch
    out = {0: 1 - d + t * d}
    for m in range(1, 200):
        out[m] = out[-m] = (t - 1) * sin(pi * m * d) / (pi * m)
    return out


def image(xs, orders, pitch, lam, na, src, defocus: float = 0.0, index: float = 1.0) -> list[float]:
    step = lam / pitch / na                                           # 相邻两级在镜头上隔多远（以 NA 为 1）
    reach = int(2 / step) + 1
    waves = {m: [cexp(2j * pi * m * x / pitch) for x in xs] for m in range(-reach, reach + 1) if abs(orders.get(m, 0)) > 1e-12}

    # 光源上的每一点：第 m 级落在镜头的 (sx + m step, sy) 处，在半径 1 以内才收得到。
    # 对准焦的时候，收到同样几级的点成的像一模一样，合在一起只算一次。
    group: dict[tuple, float] = {}
    for sx, sy, w in src:
        got = tuple(m for m in waves if (sx + m * step) ** 2 + sy * sy <= 1 + 1e-9)
        key = (got, sx, abs(sy)) if defocus else (got, 0.0, 0.0)
        group[key] = group.get(key, 0.0) + w

    out = [0.0] * len(xs)
    for (got, sx, sy), w in group.items():
        amp = [0j] * len(xs)
        for m in got:
            c = orders[m]
            if defocus:                                               # 离焦：越斜的光，走的路和正着来的差得越多
                r2 = min((sx + m * step) ** 2 + sy * sy, 1.0)
                c = c * cexp(2j * pi * defocus / lam * (sqrt(index * index - na * na * r2) - index))
            amp = [a + c * q for a, q in zip(amp, waves[m])]
        out = [o + w * (a.real * a.real + a.imag * a.imag) for o, a in zip(out, amp)]
    return out


def contrast(line, pitch, lam, na, src, mask: str = "binary", **k) -> float:
    v = image([pitch * i / 60 for i in range(31)], grating(line, pitch, mask), pitch, lam, na, src, **k)
    return (max(v) - min(v)) / (max(v) + min(v))


def level_for(line, pitch, lam, na, src, target: float | None = None, mask: str = "binary", **k) -> float:
    return image([(target or line) / 2], grating(line, pitch, mask), pitch, lam, na, src, **k)[0]


def printed(line, pitch, lam, na, src, level, mask: str = "binary", **k) -> float:
    orders = grating(line, pitch, mask)
    xs = [pitch / 2 * i / 64 for i in range(65)]                      # 从线的中心走到两条线的正中间
    v = image(xs, orders, pitch, lam, na, src, **k)
    if v[0] >= level:
        return 0.0
    for a, b, bright in zip(xs, xs[1:], v[1:]):
        if bright >= level:                                           # 边在 a 和 b 之间，对半逼近
            for _ in range(20):
                mid = (a + b) / 2
                a, b = (mid, b) if image([mid], orders, pitch, lam, na, src, **k)[0] < level else (a, mid)
            return a + b
    return pitch


def solve_bias(target, pitch, lam, na, src, level, mask: str = "binary", **k) -> float | None:
    lo, hi = 0.2 * target, min(3 * target, 0.98 * pitch)
    for _ in range(26):                                               # 掩膜上的线越宽，target 的边上就越暗
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if level_for(mid, pitch, lam, na, src, target, mask, **k) > level else (lo, mid)
    return lo if abs(printed(lo, pitch, lam, na, src, level, mask, **k) - target) < 0.01 * target else None


# ─────────────────────────────── 下面是命令行 ───────────────────────────────
SHAPES = {"几乎一个点": dict(kind="circle", n=81, sigma=0.05), "圆 0.5": dict(kind="circle", sigma=0.5), "圆 0.8": dict(kind="circle", sigma=0.8),
          "环 0.6-0.9": dict(kind="ring", inner=0.6, outer=0.9), "双极 0.8": dict(kind="dipole", n=61, centre=0.8, radius=0.15)}


def pad(s: str, n: int) -> str:
    """中文字占两格，按显示宽度补空格。"""
    return " " * (n - sum(2 if ord(c) > 0x2E80 else 1 for c in s)) + s


def show_k1() -> None:
    lam, na = LIGHT["KrF"], 0.70
    print(f"等宽线条的对比度（{lam:.0f} nm，NA {na:.2f}）。线宽 = k1 x 波长 / NA")
    print("  k1   线宽 nm" + "".join(pad(s, 13) for s in SHAPES))
    srcs = [source(**k) for k in SHAPES.values()]
    for k1 in (0.80, 0.70, 0.60, 0.50, 0.45, 0.40, 0.35, 0.30, 0.28, 0.26, 0.24):
        w = k1 * lam / na
        print(f" {k1:.2f}  {w:6.1f} " + "".join(f"{contrast(w, 2 * w, lam, na, s):13.3f}" for s in srcs))


def show_focus() -> None:
    lam, src = LIGHT["KrF"], source(**SHAPES["圆 0.5"])
    nas = (0.60, 0.70, 0.85)
    print("线宽 150 nm、间隔 150 nm，晶圆离开焦面以后的对比度（248 nm，圆形光源 0.5）")
    print("离焦 nm" + "".join(f"  NA {a:.2f}" for a in nas))
    for z in range(0, 601, 100):
        print(f"{z:6d} " + "".join(f"{contrast(150, 300, lam, a, src, defocus=z):9.3f}" for a in nas))
    print("波长/NA^2" + "".join(f"{lam / a / a:7.0f}  " for a in nas))


def show_pitch(kind: str = "circle") -> None:
    names = {"circle": "圆 0.5", "ring": "环 0.6-0.9", "dipole": "双极 0.8"}
    if kind not in names:
        sys.exit("光源有 " + " ".join(names))
    lam, na, src = LIGHT["KrF"], 0.70, source(**SHAPES[names[kind]])
    level = level_for(150, 360, lam, na, src)
    print(f"光源：{names[kind]}。掩膜上都画 150 nm 宽。门槛按最密的周期 360 nm 定：{level:.3f}")
    print("周期 nm   印出来 nm   掩膜改画 nm   再印 nm")
    for pitch in (360, 420, 500, 640, 900, 1500):
        got, fix = printed(150, pitch, lam, na, src, level), solve_bias(150, pitch, lam, na, src, level)
        print(f"{pitch:6d}  {got:9.1f}  {fix:11.1f}  {printed(fix, pitch, lam, na, src, level):9.1f}")


def check() -> int:
    bad = 0

    def one(name: str, got: float, want: float, tol: float) -> None:
        nonlocal bad
        ok = abs(got - want) <= tol
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'}  {name}：{got:.4f}，纸笔算的是 {want:.4f}")
    lam, na, point = 193.0, 1.0, source("point")
    p = 1.5 * lam / na                                                # 一个点光源，只收到 0 和 -+1 级
    v = image([0.0, p / 8, p / 4, p / 2], grating(p / 2, p), p, lam, na, point)
    for f, a in zip((0, 0.125, 0.25, 0.5), v):
        one(f"三束光，x = {f} P", a, (0.5 - 2 / pi * cos(2 * pi * f)) ** 2, 1e-9)
    one("点光源，k1 = 0.49：收不到第 1 级，没有明暗", contrast(0.49 * lam, 0.98 * lam, lam, na, point), 0.0, 1e-9)
    # 光源的两点放在 -+波长 / 2P：每一点正好收到第 0 级和一个第 1 级，两束光对称
    w = 0.3 * lam
    two = [(s * lam / (4 * w), 0.0, 0.5) for s in (1, -1)]
    dark, light = image([0.0, w], grating(w, 2 * w), 2 * w, lam, na, two)
    one("两束光，最暗处", dark, (0.5 - 1 / pi) ** 2, 1e-9)
    one("两束光，最亮处", light, (0.5 + 1 / pi) ** 2, 1e-9)
    one("两束对称的光，离焦 500 nm 也不变", image([0.0], grating(w, 2 * w), 2 * w, lam, na, two, defocus=500.0)[0], dark, 1e-9)
    w = 0.24 * lam
    one("k1 = 0.24：什么光源都没有明暗", max(contrast(w, 2 * w, lam, na, s) for s in (source("circle", sigma=1.0), source("dipole", 61, centre=0.9, radius=0.1))), 0.0, 1e-9)
    src = source("circle", sigma=0.5)
    level = level_for(150, 360, 248.0, 0.7, src)
    one("按 360 nm 定的门槛，印 360 nm 的线", printed(150, 360, 248.0, 0.7, src, level), 150.0, 0.01)
    one("补过的掩膜在周期 640 nm 处印出来", printed(solve_bias(150, 640, 248.0, 0.7, src, level), 640, 248.0, 0.7, src, level), 150.0, 0.05)
    one("换波长、换 NA，只要 k1 一样，对比度就一样", contrast(13.5, 27, 13.5, 0.4, src), contrast(200, 400, 200, 0.4, src), 1e-9)
    print("FAIL  litho1d" if bad else "PASS  litho1d")
    return 1 if bad else 0


if __name__ == "__main__":
    job = {"k1": show_k1, "focus": show_focus, "pitch": show_pitch, "check": check}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    sys.exit(__doc__.split("\n\n道理")[0] if job is None else job(*sys.argv[2:3]) if job is show_pitch else job())
