#!/usr/bin/env python3
"""把 D 的变化一点点推近时钟沿，看触发器 dfxtp_1 什么时候开始犹豫、什么时候存错。

    python3 ff.py setup fall              D 从 1 变 0，扫提前量，找建立时间，和 .lib 对照（make setup EDGE=fall）
    python3 ff.py setup rise              D 从 0 变 1
    python3 ff.py hold rise               D 变成 1 之后，时钟沿过去多久才能再变（make hold EDGE=rise）
    python3 ff.py meta                    逼近临界点，看输出拖多久才定下来（make meta）
    python3 ff.py --data                  给网页部件用：几十个提前量，每个都带波形

建立时间的定义取自 .lib：提前量减小到使“时钟到 Q”的延迟比平时长 10%（violation_delay_degrade_pct : 10）的那一点。
时钟和 D 的转换时间都取 10 ps，Q 接 0.5 fF，对应 .lib 表里左上角那一格。
"""
from __future__ import annotations

import argparse
import json
import math
import sys

from spicelib import LIB, Result, deck, groups, lut, run, timing

FIRST, EDGE = 0.4, 1.8         # 第一个时钟沿把触发器置成旧值；第二个沿（1.8 ns）才是要考察的
RAMP = 0.01 / 0.6              # 10 ps 的转换时间（20% – 80%）对应的 0 – 100% 斜坡，ns
MASTER = "v(x1.n_a_634_159__m1009_d)"        # 主锁存器的输出；从锁存器再把它反相两次送到 Q


def simulate(offsets: list[float], rise: bool = True, hold: list[float] | None = None, stop: float = 1.0, save: str = "") -> list[float]:
    """offsets：D 过 50% 比时钟过 50% 早多少（ps）。返回每个提前量下“时钟到 Q”的延迟（ps）；Q 没有变成新值就是 nan。
    hold：给出时，D 在时钟沿之后这么多 ps 又变回旧值。stop：时钟沿之后再看多久（ns）。save：把 Q 和主锁存器的波形存成 build/<save><序号>.txt。"""
    old, new = (0, 1.8) if rise else (1.8, 0)
    ctl = ["option reltol=1e-4 abstol=1e-13 vntol=1e-7"]                # 临界点附近差之毫厘，误差限收紧十倍
    for k, ts in enumerate(offsets):
        t0 = EDGE - ts / 1000 - RAMP / 2
        back = EDGE + hold[k] / 1000 - RAMP / 2 if hold else 100
        ctl += [f"alter @vd[pulse] = [ {old} {new} {t0:.12f}n {RAMP}n {RAMP}n {back - t0 - RAMP:.12f}n 200n ]", f"tran 1p {EDGE + stop}n 0 5p", "let d = -1",
                f"meas tran d trig v(clk) val=0.9 rise=2 targ v(q) val=0.9 {'rise' if rise else 'fall'}=last td={EDGE - 0.1}n",
                f"meas tran e find v(q) at={EDGE + stop - 0.01}n", 'echo "ROW $&d $&e"']
        if save:
            ctl.append(f"wrdata build/{save}{k}.txt v(q) {MASTER}")
        ctl.append("destroy all")
    h, mid = RAMP / 2, (FIRST + EDGE) / 2                    # 时钟只有两个上升沿，第二个之后一直是高电平
    clock = " ".join(f"{t:.6f}n {v}" for t, v in ((0, 0), (FIRST - h, 0), (FIRST + h, 1.8), (mid - h, 1.8), (mid + h, 0), (EDGE - h, 0), (EDGE + h, 1.8)))
    net = deck(f"vclk clk 0 pwl({clock})", f"vd d 0 pulse({old} {new} 3n {RAMP}n {RAMP}n 100n 200n)",
               f"x1 0 vdd clk d vdd q 0 {LIB}dfxtp_1", "cq q 0 0.5f", control=ctl, title=f"dfxtp_1：D {'上升' if rise else '下降'}，扫提前量")
    out = []
    for d, e in run(net, f"ff_{'rise' if rise else 'fall'}{'_hold' if hold else ''}", may_miss=True).rows("ROW"):
        ok = (e > 0.9) == rise and d > 0
        out.append(d * 1e12 if ok else math.nan)
    return out


def library(kind: str, rise: bool) -> float:
    """.lib 里 10 ps / 10 ps 那一格的建立或保持时间（ps）。"""
    t = timing("dfxtp_1", "D", "CLK", kind=kind)
    return 1000 * lut(groups(t, "rise_constraint" if rise else "fall_constraint")[0])[2][0][0]


def limit(good, lo: float, hi: float, eps: float) -> tuple[float, float]:
    """二分的多路版本：lo 不合格、hi 合格，每轮同时试 6 个点。good(一组提前量) 返回一组真假。"""
    while hi - lo > eps:
        xs = [lo + (hi - lo) * k / 7 for k in range(1, 7)]
        ok = good(xs)
        k = next((i for i, g in enumerate(ok) if g), 6)
        lo, hi = (xs[k - 1] if k else lo), (xs[k] if k < 6 else hi)
    return lo, hi


def degraded(rise: bool, kind: str, eps: float = 0.1) -> tuple[float, float, float]:
    """(平时的延迟, 延迟刚好多 10% 的提前量, 刚好还能存对的提前量)，ps。"""
    scan = (lambda xs: simulate(xs, rise)) if kind == "setup" else (lambda xs: simulate([600.0] * len(xs), rise, hold=xs))
    nominal = scan([600.0])[0]
    seen: dict[float, float] = {}

    def good(top):
        def f(xs):
            seen.update(zip(xs, scan(xs)))
            return [seen[x] <= top for x in xs]                 # nan 和任何数比都是假
        return f
    lo, hi = limit(good(1.1 * nominal), -150, 250, eps)
    bad = max([x for x, d in seen.items() if math.isnan(d)], default=-150)
    ok = min(x for x, d in seen.items() if not math.isnan(d))
    return nominal, hi, limit(good(1e9), bad, ok, eps)[1]


GAPS = [40, 10, 4, 1, 1 / 4, 1 / 16, 1 / 64, 1 / 256]


def critical(rise: bool) -> tuple[float, list[float], float]:
    """(临界提前量, 比临界早 GAPS 那么多时的延迟, 时间常数 τ)，ps。"""
    hi = limit(lambda xs: [not math.isnan(d) for d in simulate(xs, rise, stop=2.0)], 0, 120, 2e-5)[1]
    ds = simulate([hi + g for g in GAPS], rise, stop=2.0, save="meta")
    pts = [(math.log(g), d) for g, d in zip(GAPS, ds) if g <= 1]            # 距离取对数之后，延迟是一条直线；斜率就是 −τ
    n, sx, sy = len(pts), sum(p[0] for p in pts), sum(p[1] for p in pts)
    return hi, ds, -(n * sum(x * y for x, y in pts) - sx * sy) / (n * sum(x * x for x, _ in pts) - sx * sx)


def wave(name: str, t0: float, t1: float, step: float) -> list[list[int]]:
    """把 wrdata 的波形重新按等间隔取样，电压换成占 1.8 V 的百分数（整数）。返回 [Q, 主锁存器]。"""
    t, *vs = Result.data(name)
    out = []
    for v in vs:
        row, k = [], 0
        for i in range(int(round((t1 - t0) / step)) + 1):
            x = (t0 + i * step) * 1e-9
            while k + 2 < len(t) and t[k + 1] < x:
                k += 1
            f = (x - t[k]) / ((t[k + 1] - t[k]) or 1)
            row.append(round((v[k] + min(max(f, 0), 1) * (v[k + 1] - v[k])) / 1.8 * 100))
        out.append(row)
    return out


def main(argv: list[str]) -> int:
    if "--data" in argv:
        lim = limit(lambda xs: [not math.isnan(d) for d in simulate(xs, False)], 80, 95, 0.01)[1]
        near = [13, 11, 9, 7, 5.5, 4, 3, 2, 1.3, 0.8, 0.4, 0.2, 0.1, 0.05, -0.05, -0.2, -1, -3, -8]
        xs = [250, 200, 170, 150, 135, 125, 118, 113, 108, 104] + [round(lim + g, 2) for g in near] + [65, 40, 0, -40]
        ds = simulate(xs, False, stop=1.2, save="scan")
        print(json.dumps({"x": xs, "d": [None if math.isnan(d) else round(d, 1) for d in ds], "t0": -300, "step": 10,
                          "wave": [wave(f"scan{k}.txt", EDGE - 0.3, EDGE + 1.0, 0.01) for k in range(len(xs))]}))
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["setup", "hold", "meta"])
    ap.add_argument("edge", nargs="?", choices=["rise", "fall"], default="fall")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rise = a.edge == "rise"
    way = "从 0 变 1" if rise else "从 1 变 0"
    if a.mode == "meta":
        hi, ds, tau = critical(rise)
        if a.json:
            print(json.dumps({"limit": hi, "gaps": GAPS, "d": ds, "tau": tau}))
            return 0
        print(f"dfxtp_1，D {way}。临界提前量 {hi:.4f} ps：再晚一点就存错")
        print("  比临界早多少 ps    时钟到 Q ps    比上一行多")
        for k, (g, d) in enumerate(zip(GAPS, ds)):
            print(f"  {g:12.5f}       {d:8.1f}" + (f"      {d - ds[k - 1]:6.1f}" if k else ""))
        print(f"从 1 ps 往下，距离每缩小到 1/4，延迟就多出差不多同样的一截：τ·ln 4，τ = {tau:.1f} ps")
        return 0
    nominal, t10, last = degraded(rise, a.mode)
    ref = library(a.mode, rise)
    if a.mode == "hold":
        print(f"dfxtp_1，D 先变成 {'1' if rise else '0'}，时钟沿之后再变回去。平时时钟到 Q 是 {nominal:.1f} ps")
        print(f"延迟多出 10% 的那一点（保持时间）：{t10:.1f} ps；库里写的是 {ref:.1f} ps。负数表示时钟沿到来之前就可以变")
        return 0
    xs = [x for x in (200, 150, 120, 100, 80, 60, 50) if x > last + 4] + [round(last + e, 1) for e in (3, 1, 0.3, -0.5)]
    ds = simulate(xs, rise)
    if a.json:
        print(json.dumps({"x": xs, "d": [None if math.isnan(d) else d for d in ds], "nominal": nominal, "t10": t10, "last": last, "lib": ref}))
        return 0
    print(f"dfxtp_1，D {way}。D 早到很多时，时钟到 Q 是 {nominal:.1f} ps")
    print("  提前量 ps    时钟到 Q ps")
    for x, d in zip(xs, ds):
        print(f"  {x:8.1f}    " + ("存错了，Q 还是旧值" if math.isnan(d) else f"{d:8.1f}  （{100 * (d / nominal - 1):+.1f}%）"))
    print(f"延迟多出 10% 的提前量（建立时间）：{t10:.1f} ps；库里写的是 {ref:.1f} ps")
    print(f"提前量小于 {last:.1f} ps 就存错了")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
