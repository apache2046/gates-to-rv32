#!/usr/bin/env python3
"""make check：每个实验的结论各抽查一项，并确认 bugs/ 里弄坏的零件确实会被看出来。

    python3 check.py                  全部
    python3 check.py --bug 名字       换上弄坏的零件，只查仿真器；这时应当失败
"""
from __future__ import annotations

import subprocess
import sys
from math import log, log10

import barrier
import iv
import mosfet
import pn
import short
import speed
import temp
from diode import junction
from mos import Mos
from show import HERE, at, columns, crossing, plant
from silicon import Q, carriers, ni, resistivity, vt
from textbook import breakdown, depletion, threshold

bad = 0


def expect(good: bool, what: str) -> None:
    global bad
    bad += not good
    print(("ok    " if good else "FAIL  ") + what)


def simulator() -> None:
    """只查仿真器自己：和公式对，和“结果不该随网格变”对。"""
    na, nd, v = 1e17, 1e18, vt()
    d, t = junction(na, nd), depletion(na, nd)
    e, vbi = -min(d.field()), d.psi[-1] - d.psi[0]
    expect(abs(vbi - v * log(na * nd / ni() ** 2)) < 1e-4,
           f"PN 结：两边差 {vbi:.4f} V，公式 {t['vbi']:.4f}")
    expect(abs(e / t["emax"] - 1) < 0.01, f"PN 结：最大电场 {e / 1e3:.1f} kV/cm，公式 {t['emax'] / 1e3:.1f}")
    left, right = pn.edges(d)
    expect(abs(right / left - na / nd) < 0.01,
           f"PN 结：两边的宽度 {left * 1e7:.1f} 和 {right * 1e7:.1f} nm，和掺杂成反比")
    try:
        rows = list(iv.sweep([0.1, 0.3, 0.5])) + list(iv.sweep([-1.0]))
        miss = max(abs(j / want - 1) for _, j, want in rows)
        expect(miss < 0.01, f"二极管：四个电压的电流和理想公式最多差 {miss:.1%}")
    except ArithmeticError as err:
        expect(False, f"二极管：{err}")
    m, t = Mos(4.148e-7, 4e17), threshold(4.148e-7, 4e17)
    a, b = m.solve(t["vth"] - 0.25).sheet(), m.solve(t["vth"] - 0.15).sheet()
    n, ten = m.solve(t["vth"]).n[0], 0.1 / log10(b / a)
    expect(abs(n / 4e17 - 1) < 0.05, f"MOS 电容：栅压到公式的阈值时，表面电子 {n:.2e}，掺杂 4.00e+17")
    expect(abs(ten / t["swing"] - 1) < 0.06,
           f"MOS 电容：每小十倍降 {ten * 1e3:.1f} mV，公式 {t['swing'] * 1e3:.1f}")
    dv = 1e-3
    c = m.solve(1.0).cap()
    more, less = (m.solve(1.0 + s).cox * (1.0 + s - m.vfb - m.psi[0]) for s in (dv, -dv))
    expect(abs((more - less) / 2 / dv / c - 1) < 1e-3, "MOS 电容：小信号电容等于栅极电荷的变化率")


def experiments() -> None:
    n, p = carriers(1e17)
    expect(abs(n - p - 1e17) < 1e10 and abs(n * p / ni() ** 2 - 1) < 1e-9,
           "载流子：正负电荷相抵，n p = ni^2")
    expect(abs(resistivity(0) / 3.2e5 - 1) < 0.05, f"纯硅的电阻率 {resistivity(0):,.0f} ohm cm，资料上 3.2e5")

    d = columns("ihp_diode.csv")
    for t in (-40, 27, 70, 125):
        ten = (crossing(d["V"], d[str(t)], 1e-5) - crossing(d["V"], d[str(t)], 1e-7)) / 2
        want = vt(t + 273.15) * log(10)
        expect(abs(ten / want - 1) < 0.01,
               f"真二极管 {t} °C：大十倍要 {ten * 1e3:.2f} mV，公式 {want * 1e3:.2f}")

    d, m = columns("ihp_moscap.csv"), Mos(2.65e-7, 2e17, vfb=-0.95, depth=8e-5)
    miss = [m.solve(v, 9.0).cap() * 1.2e-3 / c - 1 for v, c in zip(d["Vg"], d["C"]) if v > 0]
    expect(max(map(abs, miss)) < 0.08, f"真 MOS 电容：正栅压下最多差 {max(map(abs, miss)):.1%}，沟道没有出现")

    for real, name in ((False, "SKY130 的模型"), (True, "IHP 的真管子")):
        t = mosfet.load(real)
        f = mosfet.fit(t["volts"], t["body"], t["tox"], t["temp"], t["ratio"])
        k, ratios = f["mu"] * t["ratio"], []
        for v in (0.6, 0.8, 1.0, 1.2):
            ratios.append(k * mosfet.current(f["mos"], v, t["top"]) / at(t["volts"], t["high"], v))
        expect(all(0.85 < r < 1.1 for r in ratios),
               f"长沟道，{name}：预测是对方的 " + "、".join(f"{r:.2f}" for r in ratios) + " 倍")
        r = short.measure(real)
        expect(all(a["vt"] > b["vt"] for a, b in zip(r, r[1:])),
               f"沟道越短阈值越高，{name}：{r[0]['vt']:.2f} V → {r[-1]['vt']:.2f} V")

    volts = [breakdown(na, 1e20) for na in (1e16, 1e17, 1e18)]
    expect(volts[0] > volts[1] > volts[2] and 10 < breakdown(1.5e17, 1e20) < 14,
           "击穿：掺得越淡越耐压，" + "、".join(f"{v:.0f}" for v in volts) + " V；IHP 那种结标着 12 V，公式 "
           f"{breakdown(1.5e17, 1e20):.1f}")

    rows = short.measure(False)
    free, slow, left = [], [], []
    for r in rows:
        mos, span = speed.transistor(r, rows[-1])
        walk = speed.channel(mos, 1.8, 1.8, span)
        flows = [n * v for _, n, v in walk]
        left.append(walk[-1][1] / walk[0][1])
        slow.append(Q * flows[0] / r["on"] / 1e4)
        free.append(speed.MU / span * mosfet.current(mos, 1.8, 1.8) / r["on"] / 1e4)
        if max(flows) / min(flows) > 1.001 or walk[-1][2] > 1.03 * speed.VSAT:
            expect(False, f"限速：{r['length']} um 的沟道里，电流不是处处一样，或者有电子超速")
    expect(all(0.78 < s < 1.1 for s in slow) and free[0] > 1.7,
           f"限速：九种长度是 ngspice 的 {min(slow):.2f} 到 {max(slow):.2f} 倍；不限速，最短的是 {free[0]:.2f} 倍")
    expect(left[0] > 0.5 and left[-1] < 0.02,
           f"漏极那头的电子：最短的还剩 {left[0]:.0%}，最长的只剩 {left[-1]:.0%}（夹断）")
    for halo, name in ((barrier.PLAIN, "掺得一样多"), (barrier.HALO, "两头掺浓")):
        mark = barrier.flow(20e-4, rows[-1]["vt"], 0.05, halo)
        miss = max(abs(barrier.threshold(r["length"] * 1e-4, 0.05, halo, mark) - r["vt"])
                   for r in rows)
        expect((miss < 0.03) == (halo is barrier.HALO), f"坝：{name}，九个阈值最多差 {miss * 1e3:.0f} mV")

    for real, name, low in ((False, "SKY130 的模型", 1.8), (True, "IHP 的真管子", 0.6)):
        t = temp.load(real)
        cold, hot = (at(t["volts"], t["i"]["P", c], low) for c in (t["temps"][0], t["temps"][-1]))
        expect(hot > cold, f"P 管在 {low} V：热的时候电流是冷的 {hot / cold:.2f} 倍，{name}")


def main() -> int:
    if plant():
        simulator()
        return 1 if bad else 0
    simulator()
    experiments()
    for bug in ("flux_plain", "mesh_even", "half_cells"):
        r = subprocess.run([sys.executable, "-B", "check.py", "--bug", bug], cwd=HERE,
                           stdout=subprocess.PIPE, universal_newlines=True)
        lines = [t for t in r.stdout.splitlines() if t.startswith("FAIL")]
        expect(r.returncode == 1 and len(lines) > 0, f"故意弄坏的 {bug}：{len(lines)} 项对不上")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
