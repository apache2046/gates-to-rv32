#!/usr/bin/env python3
"""两种振荡器：芯片里的环（快慢能调，但是不准）和电路板上的石英（准，但是不能调）。

    python3 osc.py vco         控制电压和频率的关系（make vco）；加 --save 把曲线写进 vco_curve.csv，锁相环的模型读它
    python3 osc.py corners     同一个控制电压，换工艺角、温度、电源（make vco-corners）
    python3 osc.py step        一只电感加一只电容，频率早就知道，看仿真器的时间步长把它量成多少（make step）
    python3 osc.py start       25 MHz 的石英振荡器从通电到起振（make xtal）
    python3 osc.py xtal        起振以后的频率，换工艺角、温度、电源（make xtal-corners）

加 --json 只输出数据，画图用。
"""
from __future__ import annotations

import json
import sys
from math import atan, pi

from anlib import HERE, crossings, deck, parallel, run

CSV = HERE / "vco_curve.csv"
F0 = 25e6                                        # 石英的频率


# ── 压控振荡器 ──
def vco(vc: float, corner: str = "tt", temp: float = 25, vdd: float = 1.8) -> tuple[float, float]:
    """返回频率（Hz）和功耗（瓦）。转得慢就把仿真时间加长，直到看见 8 个上升沿。"""
    n, stop = f"vco_{vc:g}_{corner}_{temp:g}_{vdd:g}", 60e-9
    for _ in range(5):
        r = run(deck('.include "vco.spice"', f"Vdd vdd 0 {vdd}", f"Vc vc 0 {vc}", "x1 out vdd vc vco", f".ic v(x1.n0)=0 v(x1.n1)={vdd} v(x1.n2)=0 v(x1.n3)={vdd} v(x1.n4)=0", corner=corner, temp=temp,
                     control=[f"tran {stop / 6000} {stop} uic", f"wrdata build/{n}.txt v(out) i(vdd)"]), n)
        t, v, i = r.data(f"{n}.txt")
        up = crossings(t, v, vdd / 2)
        if len(up) >= 8:                          # 头两个周期还没有稳，不算
            a, b = up[2], up[-1]
            charge = sum((i[k] + i[k - 1]) / 2 * (t[k] - t[k - 1]) for k in range(1, len(t)) if a <= t[k] <= b)
            return (len(up) - 3) / (b - a), -charge / (b - a) * vdd
        stop *= 6
    return 0.0, 0.0


POINTS = [0.5, 0.55, 0.6, 0.625, 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1.0, 1.05, 1.1, 1.15, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8]


def saved() -> tuple[list[float], list[float]]:
    """vco_curve.csv 里存着的曲线：控制电压（V），频率（Hz）。"""
    rows = [t.split(",") for t in CSV.read_text(encoding="utf-8").splitlines() if t and not t.startswith("#")]
    return [float(v) for v, _ in rows], [1e6 * float(f) for _, f in rows]


def curve(js: bool) -> None:
    if js:
        print(json.dumps(saved()))
        return
    if "--save" in sys.argv:
        got = parallel(vco, POINTS)
        CSV.write_text("# vco.spice 在 tt、25 °C、1.8 V 下的频率，由 python3 osc.py vco --save 写出。控制电压 V，频率 MHz\n" + "".join(f"{v:g},{f / 1e6:.3f}\n" for v, (f, _) in zip(POINTS, got)), encoding="utf-8")
        print(f"写好了 vco_curve.csv，{len(POINTS)} 个点")
        return
    pick = [0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0, 1.2, 1.5, 1.8]
    got = parallel(vco, pick)
    vs, fs = saved()
    print("  控制电压        频率        功耗")
    for v, (f, p) in zip(pick, got):
        print(f"  {v:6.2f} V{f / 1e6:8.1f} MHz{1e6 * p:9.1f} µW")
    print(f"和 vco_curve.csv 里存着的相差最多 {100 * max(abs(f / fs[vs.index(v)] - 1) for v, (f, _) in zip(pick, got)):.1f}%")


def corners(js: bool) -> None:
    cases = [("tt，25 °C，1.80 V", ("tt", 25, 1.8)), ("ss", ("ss", 25, 1.8)), ("ff", ("ff", 25, 1.8)), ("-40 °C", ("tt", -40, 1.8)), ("125 °C", ("tt", 125, 1.8)), ("电源 1.62 V", ("tt", 25, 1.62)),
             ("ss，-40 °C，1.62 V", ("ss", -40, 1.62)), ("ff，125 °C，1.98 V", ("ff", 125, 1.98))]
    got = [f for f, _ in parallel(lambda c: vco(0.9, *c[1]), cases)]
    if js:
        print(json.dumps(got))
        return
    print("控制电压都是 0.90 V")
    for (name, _), f in zip(cases, got):
        print(f"  {f / 1e6:6.1f} MHz   {100 * (f / got[0] - 1):+5.1f}%   {name}")


# ── 时间步长 ──
def turned(w: float, h: float) -> float:
    """梯形法走一步 h 秒，相位转了多少：不是 ωh，而是 2·atan(ωh/2)，总比该转的少一点。"""
    return 2 * atan(w * h / 2)


def tank(h: float, method: str) -> tuple[float, float]:
    """1 µH 和一只算好的电容，没有损耗，从 1 V 开始自己荡。返回频率和 20 µs 以后还剩多少伏。"""
    n = f"tank_{method}_{h:g}"
    r = run(deck("L1 a 0 1u", f"C1 a 0 {1 / (2 * pi * F0) ** 2 / 1e-6}", ".ic v(a)=1", f".option method={method}", control=[f"tran {h} 20u 0 {h} uic", f"wrdata build/{n}.txt v(a)"]), n)
    t, v = r.data(f"{n}.txt")
    up = crossings(t, v, 0)
    return (len(up) - 1) / (up[-1] - up[0]) if len(up) > 2 else 0.0, max(v[-200:])


def step(js: bool) -> None:
    hs, w = (4e-9, 2e-9, 1e-9, 0.5e-9), 2 * pi * F0
    got = parallel(lambda c: tank(*c), [(h, m) for h in hs for m in ("trap", "gear")])
    print("真的频率是 25 MHz。没有损耗，幅度应当一直是 1 V")
    print("  步长      梯形法量到       差多少     公式预言    梯形法 20 µs 后   Gear 法 20 µs 后")
    for k, h in enumerate(hs):
        (f, a), (_, b) = got[2 * k], got[2 * k + 1]
        print(f"  {1e9 * h:.1f} ns{f / 1e6:10.4f} MHz{1e6 * (f / F0 - 1):+9.0f} ppm{1e6 * (turned(w, h) / (w * h) - 1):+9.0f} ppm{a:17.2f} V{b:17.2f} V")


# ── 石英 ──
def start(js: bool) -> None:
    h, stop = 4e-9, 2.4e-3
    r = run(deck('.include "xtal.spice"', "Vdd vdd 0 PWL(0 0 1u 3.3)", "x1 xin xout vdd xtal", control=[f"tran {h} {stop} 0 {h} uic", "wrdata build/xtal_start.txt v(xin)"]), "xtal_start")
    t, v = r.data("xtal_start.txt")
    m = round(2 / F0 / h)                         # 两个周期里的最高减最低，就是当时的幅度
    env = [(t[k], max(v[k:k + m]) - min(v[k:k + m])) for k in range(len(t) // 40, len(t) - m, len(t) // 240)]      # 头 60 µs 是电源那一下的余波，不算
    if js:
        print(json.dumps({"t": [round(a, 9) for a, _ in env], "a": [float(f"{b:.4g}") for _, b in env]}))
        return
    for us in (100, 300, 500, 700, 900, 1100, 1300, 1500):
        print(f"  通电 {us / 1000:.1f} ms：幅度 {1000 * min(env, key=lambda e: abs(e[0] - us * 1e-6))[1]:10.3f} mV")
    print(f"到最终值的 90%，用了 {1000 * next(a for a, b in env if b > 0.9 * env[-1][1]):.2f} ms")


def settled(corner: str, temp: float, vdd: float, h: float = 2e-9) -> tuple[float, float]:
    """起振以后的频率（Hz），和石英自己消耗的功率（瓦）。仿真器遇到陡的地方会自动走小步，所以每一步的长短都要算进去。"""
    n = f"xtal_{corner}_{temp:g}_{vdd:g}"
    r = run(deck('.include "xtal.spice"', f"Vdd vdd 0 {vdd}", "x1 xin xout vdd xtal i0=1.7m", f".ic v(xin)={vdd / 2} v(xout)={vdd / 2}", corner=corner, temp=temp,
                 control=[f"tran {h} 500u 0 {h} uic", f"wrdata build/{n}.txt v(xin) i(l.x1.lm)"]), n)
    t, v, i = r.data(f"{n}.txt")
    a = next(k for k in range(len(t)) if t[k] > 440e-6)
    t, v = t[a:], v[a:]
    up = crossings(t, v, sum(v) / len(v))
    hs = [q - p for p, q in zip(t, t[1:]) if up[0] < q <= up[-1]]
    lo, hi = 0.9 * F0, 1.1 * F0                   # 找一个频率，让每一步转过的相位加起来正好是数到的圈数
    scale = (up[-1] - up[0]) / sum(hs)            # 头尾两步只各用了一部分
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if scale * sum(turned(2 * pi * mid, x) for x in hs) < 2 * pi * (len(up) - 1) else (lo, mid)
    return lo, max(i[a:]) ** 2 / 2 * 30


def xtal(js: bool) -> None:
    cases = (("tt，25 °C，3.3 V", ("tt", 25, 3.3)), ("ss，-40 °C，3.0 V", ("ss", -40, 3.0)), ("ff，125 °C，3.6 V", ("ff", 125, 3.6)))
    for (name, _), (f, p) in zip(cases, parallel(lambda c: settled(*c[1]), cases)):
        print(f"  {f / 1e6:.5f} MHz   {1e6 * (f / F0 - 1):+5.1f} ppm   石英自己消耗 {1e6 * p:.0f} µW   {name}")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "vco"
    table = {"vco": curve, "corners": corners, "step": step, "start": start, "xtal": xtal}
    if what not in table:
        sys.exit(__doc__)
    table[what]("--json" in sys.argv)
