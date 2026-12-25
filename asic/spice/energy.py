#!/usr/bin/env python3
"""翻一次要花多少能量：从电源流出的电荷乘以电压，和 C·V² 对账，再和 .lib 里的 internal_power 对账。

    python3 energy.py load                inv_1 接不同的负载：一次上升加一次下降从电源取多少能量（make energy）
    python3 energy.py slew                负载不变，输入变得越来越缓：短路电流多花了多少（make energy-slew）
    python3 energy.py lib                 和 .lib 的 internal_power 表对照（make energy-lib）
    python3 energy.py vdd                 换电源电压：能量按 V² 变，延迟按另一条曲线变（make energy-vdd）
"""
from __future__ import annotations

import argparse
import json
import sys

from spicelib import LIB, deck, groups, lib_cell, lut, run


def cycle(points: list[tuple[float, float]], vdd: float = 1.8, corner: str = "tt", temp: float = 25, cell: str = "inv_1") -> list[dict[str, float]]:
    """points：(输入转换时间 ns, 负载 pF)。返回每一点：上升、下降时电源给出的能量，输入源给出的能量（fJ），以及直通电荷对应的能量。"""
    ctl = []
    for s, c in points:
        ramp = s / 0.6
        half = 2 * ramp + (25 * (1.8 / vdd) ** 3) * c + 0.6 * (1.8 / vdd) ** 3
        t0, t1, t2 = 0.05, 0.05 + half, 0.05 + 2 * half
        ctl += [f"alter @vin[pulse] = [ 0 {vdd} {t0}n {ramp}n {ramp}n {half - ramp}n {4 * half}n ]", f"alter cl = {c:.9f}p", f"tran {min(ramp / 200, 0.002)}n {t2}n",
                f"meas tran qf integ i(vdd) from=0 to={t1}n", f"meas tran qr integ i(vdd) from={t1}n to={t2}n",
                f"meas tran af integ i(vin) from=0 to={t1}n", f"meas tran ar integ i(vin) from={t1}n to={t2}n", 'echo "ROW $&qf $&qr $&af $&ar"', "destroy all"]
    net = deck(f"vin a 0 pulse(0 {vdd} 1n 0.1n 0.1n 1n 4n)", f"x1 0 vdd a vdd y 0 {LIB}{cell}", "cl y 0 1f", control=ctl, corner=corner, temp=temp, vdd=vdd, title=f"{cell} 翻转一次的能量")
    out = []
    for qf, qr, af, ar in run(net, f"energy_{cell}").rows("ROW"):
        out.append({"rise": -qr * vdd * 1e15, "fall": -qf * vdd * 1e15, "pin": -(af + ar) * vdd * 1e15, "pin_rise": -af * vdd * 1e15, "pin_fall": -ar * vdd * 1e15})
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["load", "slew", "lib", "vdd"])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.mode == "load":
        loads = [0, 2, 5, 10, 20, 50, 100]
        r = cycle([(0.05, max(c, 1e-3) / 1000) for c in loads])
        rows = [(c, x["rise"], x["fall"], x["rise"] + x["fall"]) for c, x in zip(loads, r)]
        k = (rows[-1][3] - rows[-2][3]) / (loads[-1] - loads[-2])          # fJ / fF = V²
        if a.json:
            print(json.dumps({"rows": rows, "slope": k}))
            return 0
        print("inv_1，1.8 V，输入转换时间 50 ps。电源在一次上升、一次下降里各给出多少能量（fJ）")
        print("  负载 fF     上升     下降     合计    其中 C·V²    多出来的")
        for c, up, down, tot in rows:
            print(f"  {c:6.0f}   {up:7.2f}  {down:7.2f}  {tot:7.2f}    {c * 3.24:7.2f}     {tot - c * 3.24:6.2f}")
        print(f"从 50 fF 到 100 fF，负载每多 1 fF，多花 {k:.3f} fJ；V² = {1.8 ** 2:.3f}")
    elif a.mode == "slew":
        slews = [10, 23, 53, 122, 282, 651, 1500]
        r = cycle([(s / 1000, 0.00952062) for s in slews])
        base = 9.52062 * 3.24
        rows = [(s, x["rise"] + x["fall"]) for s, x in zip(slews, r)]
        if a.json:
            print(json.dumps({"rows": rows, "cv2": base}))
            return 0
        print(f"inv_1，1.8 V，负载 9.52 fF（C·V² = {base:.1f} fJ）。一次来回从电源取的能量")
        print("  输入转换时间 ps    合计 fJ    比 C·V² 多")
        for s, e in rows:
            print(f"  {s:10d}        {e:7.1f}     {e - base:6.1f}  （{100 * (e / base - 1):.0f}%）")
    elif a.mode == "lib":
        pw = groups(lib_cell("inv_1"), "internal_power")[0]
        t = {k: lut(groups(pw, k)[0]) for k in ("rise_power", "fall_power")}
        i, picks = 2, [0, 2, 3, 4, 6]
        slew = t["rise_power"][0][i]
        r = cycle([(slew, t["rise_power"][1][j]) for j in picks])
        print(f"inv_1，1.8 V，输入转换时间 {1000 * slew:.0f} ps。内部能量 = 电源给出的 − ½·C·V²（时序工具另外算负载的那一份），fJ")
        print("  负载 fF     上升：仿真 / 库里       下降：仿真 / 库里")
        for j, x in zip(picks, r):
            c = 1000 * t["rise_power"][1][j]
            h = 0.5 * c * 3.24
            print(f"  {c:7.2f}    {x['rise'] - h:8.2f} / {1000 * t['rise_power'][2][i][j]:8.2f}      {x['fall'] - h:8.2f} / {1000 * t['fall_power'][2][i][j]:8.2f}")
    else:
        from chain import fo4
        volts = [0.8, 0.9, 1.0, 1.2, 1.4, 1.6, 1.8, 1.95]
        rows = []
        for v in volts:
            e = cycle([(0.05 * (1.8 / v) ** 2, 0.0092)], vdd=v)[0]
            rows.append((v, e["rise"] + e["fall"], fo4(vdd=v)["fo4"]))
        if a.json:
            print(json.dumps(rows))
            return 0
        e0, d0 = next((e, d) for v, e, d in rows if v == 1.8)
        print("inv_1 带 4 个反相器的负载，25 °C，tt")
        print("  电压 V   能量 fJ   是 1.8 V 的     V² 的比值    FO4 延迟 ps   是 1.8 V 的")
        for v, e, d in rows:
            print(f"  {v:4.2f}    {e:7.2f}     {e / e0:5.2f}        {(v / 1.8) ** 2:5.2f}       {d:8.1f}     {d / d0:6.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
