#!/usr/bin/env python3
"""锁相环：25 MHz 的石英 × 10 = 250 MHz。纯 Python，不需要 ngspice；振荡器的快慢查 vco_curve.csv，那是用晶体管量出来的。

    python3 pll.py             三种滤波器：电阻太小、合适、太大（make pll；R= C1= C2= 自己试一组，单位欧、pF）
    python3 pll.py early       一个停得太早的测试（make pll-early）
    python3 pll.py jitter      振荡器每个周期都有一点随机的误差，锁住和不锁有什么差别（make pll-jitter）
    python3 pll.py spice       同一个环，振荡器换成晶体管，用 ngspice 从头算一遍来对照（make pll-spice，约 15 秒）

模型只有四个部分，每一步走到下一件事发生为止：
  鉴相器    两面小旗。参考时钟来一个沿，举起 up；分频后的时钟来一个沿，举起 dn；两面都举起来就一起放下。
  电荷泵    up 举着，往滤波器里灌 10 µA；dn 举着，抽走 10 µA。
  滤波器    电阻 R 串电容 C1，旁边并一只小电容 C2。电流不变的一段时间里，两只电容的电压有现成的公式。
  振荡器    频率查表，相位是频率乘时间，一点一点加起来；每走 10 圈算分频器的一个沿。
"""
from __future__ import annotations

import json
import os
import random
import sys
from bisect import bisect_right
from math import exp

from osc import saved

ICP, N, FREF, VDD = 10e-6, 10, 25e6, 1.8
GOAL = N * FREF
VS, FS = saved()


def freq(v: float) -> float:
    """控制电压 v 对应的频率，在两个量过的点之间按直线算。"""
    if v <= VS[0]:
        return FS[0]
    k = min(bisect_right(VS, v), len(VS) - 1)
    return FS[k - 1] + (FS[k] - FS[k - 1]) * (v - VS[k - 1]) / (VS[k] - VS[k - 1])


def simulate(r: float, c1: float, c2: float, stop: float, v0: float = 0.0, dt: float = 0.5e-9, noise: float = 0.0, closed: bool = True, seed: int = 1):
    """返回 [(时间, 控制电压, 频率)] 和振荡器每个上升沿的时刻。noise：每个周期的随机误差（秒）；closed=False 是把环断开，控制电压不动。"""
    rnd = random.Random(seed)
    total, tau, share = c1 + c2, r * c1 * c2 / (c1 + c2), r * c1 / (c1 + c2)
    v1 = v2 = v0                                  # v1 是 C1 上的电压，v2 是 C2 上的，也就是控制电压
    t, phase, turns, up, dn, nref = 0.0, 0.0, 0, False, False, 1
    slip = 1.0                                    # 这个周期比正常的长几倍
    trace, edges = [], []
    while t < stop:
        f = freq(v2) / slip
        to_ref, to_vco = nref / FREF - t, (1 - phase) / f
        h = min(dt, to_ref, to_vco)
        i = ((ICP if up else 0) - (ICP if dn else 0)) if closed else 0.0
        mean = (v1 * c1 + v2 * c2 + i * h) / total                     # 两只电容合起来的电压只看灌进去多少电荷
        gap = ((v2 - v1) - i * share) * exp(-h / tau) + i * share      # 它们之间的差经过电阻慢慢变
        v1, v2 = mean - gap * c2 / total, min(max(mean + gap * c1 / total, 0.0), VDD)
        t += h
        phase += f * h
        if h == to_ref:
            nref += 1
            up = True
        if h == to_vco:
            phase, turns = 0.0, turns + 1
            edges.append(t)
            slip = 1 + rnd.gauss(0, noise) * freq(v2) if noise else 1.0
            if turns % N == 0:
                dn = True
        if up and dn:
            up = dn = False
        trace.append((t, v2, f))
    return trace, edges


def report(trace, tol: float = 0.001) -> dict:
    """锁定时间：从这一刻起，频率再也没有离开目标 ±0.1%。最后 2 µs 里还在离开，就是没有锁住。"""
    end = trace[-1][0]
    bad = [t for t, _, f in trace if abs(f / GOAL - 1) > tol]
    tail = [f for t, _, f in trace if t > end - 2e-6]
    return {"lock": None if bad and bad[-1] > end - 2e-6 else bad[-1] if bad else 0.0, "peak": max(f for _, _, f in trace),
            "first": next((t for t, _, f in trace if f >= GOAL), None), "swing": max(tail) - min(tail)}


FILTERS = (("电阻太小", 300, 150e-12, 10e-12), ("合适", 4.7e3, 150e-12, 10e-12), ("电阻太大", 47e3, 150e-12, 10e-12))
SLOW = (820, 4.7e-9, 330e-12)


def show(name: str, r: float, c1: float, c2: float, stop: float) -> None:
    q = report(simulate(r, c1, c2, stop)[0])
    print(f"  {name}（R = {r:g} Ω，C1 = {1e12 * c1:g} pF，C2 = {1e12 * c2:g} pF）")
    print("    " + (f"{1e6 * q['lock']:.1f} µs 锁定" if q["lock"] is not None else f"{1e6 * stop:.0f} µs 了还没有锁定") + f"；最高冲到 {q['peak'] / 1e6:.0f} MHz；最后 2 µs 里频率上下 {q['swing'] / 1e6:.2f} MHz")


def three(js: bool) -> None:
    if js:
        out = []
        for name, *f in FILTERS:
            trace = simulate(*f, 60e-6)[0][::60]
            out.append({"name": name, "t": [round(t, 10) for t, _, _ in trace], "v": [round(v, 5) for _, v, _ in trace], "f": [round(x) for _, _, x in trace]})
        print(json.dumps(out))
        return
    own = [os.environ.get(k) for k in ("R", "C1", "C2")]
    if any(own):
        r, c1, c2 = (float(v) if v else d for v, d in zip(own, (4.7e3, 150, 10)))
        show("你的一组", r, c1 * 1e-12, c2 * 1e-12, 60e-6)
        return
    for name, *f in FILTERS:
        show(name, *f, 60e-6)


def early(js: bool) -> None:
    trace = simulate(*SLOW, 800e-6, dt=2e-9)[0]
    print("滤波器的电容换成 30 倍大：R = 820 Ω，C1 = 4.7 nF，C2 = 330 pF")
    for stop in (60e-6, 300e-6, 800e-6):
        part = [x for x in trace if x[0] <= stop]
        q = report(part)
        print(f"  看到 {1e6 * stop:.0f} µs 为止：控制电压 {part[-1][1]:.2f} V，频率 {part[-1][2] / 1e6:6.1f} MHz，" + (f"{1e6 * q['lock']:.0f} µs 时锁定" if q["lock"] is not None else "没有锁定"))
    soft = report(simulate(*FILTERS[0][1:], 60e-6)[0])
    print("反过来，电阻只有 300 Ω 的那个环，如果“第一次看见 250 MHz”就算通过：")
    print(f"  {1e6 * soft['first']:.1f} µs 就通过了，真正锁定是在 {1e6 * soft['lock']:.1f} µs")


def spread(xs: list[float]) -> float:
    m = sum(xs) / len(xs)
    return (sum((x - m) ** 2 for x in xs) / len(xs)) ** 0.5


def jitter(js: bool) -> None:
    """noise=2 ps 是假定的，不是量出来的：要量它得仿真器件自己的噪声，这里没有做。"""
    v = next(VS[k] + (GOAL - FS[k]) * (VS[k + 1] - VS[k]) / (FS[k + 1] - FS[k]) for k in range(len(VS) - 1) if FS[k] <= GOAL < FS[k + 1])
    rows = {}
    for name, closed in (("不锁", False), ("锁住", True)):
        edges = simulate(*FILTERS[1][1:], 200e-6, v0=v, noise=2e-12, closed=closed)[1][2500:]          # 头 10 µs 不算
        period = [b - a for a, b in zip(edges, edges[1:])]
        rows[name] = (spread(period), spread([b - a for a, b in zip(period, period[1:])]), {n: spread([b - a for a, b in zip(edges, edges[n:])]) for n in (10, 100, 1000, 10000)})
    print("假定振荡器每个周期有 2 ps 的随机误差（均方根）")
    print("  皮秒，均方根              不锁     锁住")
    print("  一个周期的长短       " + "".join(f"{1e12 * rows[k][0]:9.1f}" for k in rows))
    print("  相邻两个周期之差     " + "".join(f"{1e12 * rows[k][1]:9.1f}" for k in rows))
    for n in (10, 100, 1000, 10000):
        print(f"  {n:>5} 个周期合起来   " + "".join(f"{1e12 * rows[k][2][n]:9.1f}" for k in rows))


def spice(js: bool) -> None:
    from anlib import deck, run
    _, r, c1, c2 = FILTERS[1]
    stop, v0 = 16e-6, 0.6
    dut = ['.include "vco.spice"', "Vdd vdd 0 1.8", "x1 clk vdd vc vco", f".ic v(vc)={v0} v(c1)={v0} v(x1.n0)=0 v(x1.n1)=1.8 v(x1.n2)=0 v(x1.n3)=1.8 v(x1.n4)=0", "Vref ref 0 pulse(0 1.8 40n 0.1n 0.1n 20n 40n)",
           # ngspice 自带的数字元件：除 10、两面小旗（触发器）、一个与门把它们一起放下
           "abr [ref clk] [dref dclk] adc", ".model adc adc_bridge(in_low=0.9 in_high=0.9 rise_delay=1p fall_delay=1p)", "adv dclk ddiv div", ".model div d_fdiv(div_factor=10 high_cycles=5 i_count=0 rise_delay=1p fall_delay=1p)",
           "aone hi one", ".model one d_pullup(load=1p)", "azero lo zero", ".model zero d_pulldown(load=1p)", "aup hi dref lo rst up ~upn ff", "adn hi ddiv lo rst dn ~dnn ff",
           ".model ff d_dff(clk_delay=1p set_delay=1p reset_delay=1p rise_delay=1p fall_delay=1p ic=0)", "aand [up dn] rst both", ".model both d_and(rise_delay=20p fall_delay=20p)",
           "adac [up dn] [aup adn] dac", ".model dac dac_bridge(out_low=0 out_high=1 out_undef=0 t_rise=10p t_fall=10p)", "Bcp 0 vc i=10u*(v(aup)-v(adn))", f"R1 vc c1 {r}", f"C1 c1 0 {c1}", f"C2 vc 0 {c2}"]
    t, v = run(deck(*dut, control=[f"tran 0.1n {stop} 0 0.1n uic", "linearize v(vc)", "wrdata build/pll_spice.txt v(vc)"]), "pll_spice").data("pll_spice.txt")
    trace = simulate(r, c1, c2, stop, v0=v0)[0]

    def mean(rows, x):                            # 一个参考周期里的平均值
        part = [b for a, b in rows if x - 1 / FREF < a <= x]
        return sum(part) / len(part)
    a, b = list(zip(t, v)), [(x, y) for x, y, _ in trace]
    if js:
        xs = [k * 0.1e-6 for k in range(1, 160)]
        print(json.dumps({"t": xs, "spice": [mean(a, x) for x in xs], "model": [mean(b, x) for x in xs]}))
        return
    print("控制电压（V），从 0.6 V 开始")
    print("  时间 µs    " + "".join(f"{x:>8}" for x in (1, 2, 4, 6, 8, 12, 16)))
    for name, rows in (("ngspice", a), ("Python ", b)):
        print(f"  {name}    " + "".join(f"{mean(rows, x * 1e-6):8.3f}" for x in (1, 2, 4, 6, 8, 12, 16)))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else "three"
    table = {"three": three, "early": early, "jitter": jitter, "spice": spice}
    if what not in table:
        sys.exit(__doc__)
    table[what]("--json" in sys.argv)
