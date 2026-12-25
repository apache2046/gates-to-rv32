#!/usr/bin/env python3
"""反相器的两只管子做多宽？N 管固定 0.65 µm，P 管从 0.42 扫到 4.2 µm。

    python3 sizing.py vtc                 传输曲线：翻转点和噪声容限怎样跟着 P 管走（make size-vtc）
    python3 sizing.py speed               每一级都带四个和自己一样的反相器时的延迟（make size-speed）
    python3 sizing.py --data              给网页部件用：各种宽度、各种电压下的传输曲线

这里不用库里的单元，而是自己搭：两只管子，扩散区按宽度估（伸出栅极 0.26 µm，和库里的 inv_1 一样），没有连线电阻。
"""
from __future__ import annotations

import json
import math
import sys

from spicelib import deck, parallel, run

WN = 0.65
WIDTHS = [0.42, 0.65, 1.0, 1.6, 2.6, 4.2]
GRID = [0.42, 0.52, 0.65, 0.8, 1.0, 1.6, 2.6, 4.2], [0.8, 0.9, 1.0, 1.1, 1.2, 1.35, 1.5, 1.65, 1.8]      # 给部件扫的宽度和电压
LEVELS = [0.2, 0.5, 1, 2, 3, 5, 7, 10, 15, 20, 30, 40, 50, 60, 70, 80, 85, 90, 93, 95, 97, 98, 99, 99.5, 99.8]      # 输出电平，占电源的百分比
STEPS = 36                                                                  # 电流按输入电压等分成这么多格来记


def inverter(wp: float, wn: float = WN) -> str:
    def fet(name, kind, s, w):
        return (f"x{name} y a {s} {s} sky130_fd_pr__{kind} w={w:g} l=0.15 sa=0.2 sb=0.2 "
                f"ad={0.26 * w:.4f} as={0.26 * w:.4f} pd={2 * w + 0.52:.3f} ps={2 * w + 0.52:.3f}")
    return f".subckt inv a y vdd\n{fet('n', 'nfet_01v8', '0', wn)}\n{fet('p', 'pfet_01v8_hvt', 'vdd', wp)}\n.ends"


def vtc(wp: float, vdd: float = 1.8, wn: float = WN) -> dict:
    """传输曲线上的几个特征量；输出降到每个电平时的输入电压；输入走过每一格时电源电流的对数。"""
    name = f"vtc_{1000 * wn:.0f}_{1000 * wp:.0f}_{1000 * vdd:.0f}"
    r = run(deck(inverter(wp, wn), "vin a 0 0", "x1 a y vdd inv",
                 control=["option gmin=1e-15 abstol=1e-16", f"dc vin 0 {vdd} {vdd / 720}", "let isup = -i(vdd)", f"wrdata build/{name}.txt v(y) isup"], vdd=vdd, title=f"P 管 {wp} µm，{vdd} V"), name)
    x, y, i = r.data(f"{name}.txt")
    slope = [(y[k + 1] - y[k - 1]) / (x[k + 1] - x[k - 1]) for k in range(1, len(x) - 1)]
    steep = [k + 1 for k, s in enumerate(slope) if s <= -1]
    a, b = steep[0], steep[-1]

    def at(level):                                   # 输出降到 level 时的输入
        k = next(k for k in range(len(y) - 1) if y[k] >= level >= y[k + 1])
        return x[k] + (y[k] - level) / ((y[k] - y[k + 1]) or 1) * (x[k + 1] - x[k])
    m = next(k for k in range(len(y)) if y[k] <= x[k])
    f = (y[m - 1] - x[m - 1]) / ((y[m - 1] - x[m - 1]) - (y[m] - x[m]))
    return {"wp": wp, "vdd": vdd, "vm": x[m - 1] + f * (x[m] - x[m - 1]), "vil": x[a], "voh": y[a], "vih": x[b], "vol": y[b], "imax": max(i),
            "curve": [at(vdd * p / 100) for p in LEVELS], "amps": [math.log10(max(i[k * 720 // STEPS], 1e-15)) for k in range(STEPS + 1)]}


def speed(wp: float, wn: float = WN, vdd: float = 1.8) -> dict:
    """和 chain.py 的 FO4 一样的测法，换成自己搭的反相器。"""
    n, m, load = 6, vdd / 2, 4 * 1.55 * (wn + wp)              # 栅极电容大约每微米宽 1.55 fF
    lines = [inverter(wp, wn)] + [f"x{k} n{k} n{k + 1} vdd inv" for k in range(n)] + [f"cend n{n} 0 {load:.2f}f"]
    lines += [f"xl{k}{j} n{k} l{k}{j} vdd inv\ncl{k}{j} l{k}{j} 0 {load:.2f}f" for k in range(1, n) for j in range(3)]
    net = deck(f"vin n0 0 pulse(0 {vdd} 0.1n 0.05n 0.05n 1.4n 8n)", *lines, vdd=vdd, title=f"P 管 {wp} µm 的 FO4",
               control=["tran 0.5p 3.2n", f"meas tran r trig v(n3) val={m} fall=1 targ v(n4) val={m} rise=1", f"meas tran f trig v(n4) val={m} rise=1 targ v(n5) val={m} fall=1", 'echo "ROW $&r $&f"'])
    r, f = (1e12 * x for x in run(net, f"size_{1000 * wn:.0f}_{1000 * wp:.0f}").rows("ROW")[0])
    return {"wp": wp, "rise": r, "fall": f, "fo4": (r + f) / 2}


def main(argv: list[str]) -> int:
    if "--data" in argv:
        grid = [(w, v) for w in GRID[0] for v in GRID[1]]
        print(json.dumps({"widths": GRID[0], "volts": GRID[1], "levels": LEVELS, "rows": parallel(lambda p: vtc(*p), grid)}))
    elif argv[:1] == ["vtc"]:
        rows = parallel(vtc, WIDTHS)
        if "--json" in argv:
            print(json.dumps(rows))
            return 0
        print(f"N 管 {WN} µm，电源 1.8 V")
        print("  P 管宽    翻转点     低电平噪声容限   高电平噪声容限   直通电流峰值")
        for r in rows:
            print(f"  {r['wp']:4.2f} µm   {r['vm']:.3f} V      {r['vil'] - r['vol']:.3f} V          {r['voh'] - r['vih']:.3f} V        {1e6 * r['imax']:5.1f} µA")
    elif argv[:1] == ["speed"]:
        rows = parallel(speed, [0.42, 0.65, 0.8, 1.0, 1.3, 1.6, 2.0, 2.6, 4.2])
        if "--json" in argv:
            print(json.dumps(rows))
            return 0
        print(f"N 管 {WN} µm，每一级带四个和自己一样的反相器")
        print("  P 管宽     上升       下降       平均（FO4）")
        for r in rows:
            print(f"  {r['wp']:4.2f} µm  {r['rise']:6.1f} ps  {r['fall']:6.1f} ps  {r['fo4']:6.1f} ps")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
