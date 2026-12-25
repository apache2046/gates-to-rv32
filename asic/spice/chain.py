#!/usr/bin/env python3
"""一串反相器：FO4 延迟和环形振荡器，再和“只查延迟表”的估算比一比。

    python3 chain.py fo4                 每一级都带四个和自己一样的反相器（make fo4）
    python3 chain.py ring 11             11 个反相器首尾相接，量振荡周期（make ring N=11）
    python3 chain.py fo4 --corner ss --vdd 1.6 --temp 100        换条件
    python3 chain.py cin                 inv_1 的输入脚到底有多大的电容（make cin）
    python3 chain.py pvt                 五个工艺角、几个电压和温度下的 FO4（make pvt）
    python3 chain.py vt                  不同电压下，温度的影响正好相反（make vt）
"""
from __future__ import annotations

import argparse
import json
import sys

from spicelib import LIB, attr, deck, groups, lib_cell, lookup, parallel, run, table

INV = LIB + "inv_1"


def pin_cap(cell: str = "inv_1", pin: str = "A") -> float:
    """Liberty 里写的输入电容（pF）。"""
    return next(float(attr(p, "capacitance")) for p in groups(lib_cell(cell), "pin") if p.startswith(f'pin ("{pin}")'))


def fo4(corner: str = "tt", vdd: float = 1.8, temp: float = 25, save: str = "") -> dict[str, float]:
    """六级反相器串成一串，每个节点上除了下一级还挂三个同样的反相器（它们各带约 4 个反相器的电容）。量第 4、5 级：前几级把边沿整理成真实的样子。"""
    n, lines = 6, []
    for k in range(n):
        lines.append(f"x{k} 0 vdd n{k} vdd n{k + 1} 0 {INV}")
        if k:
            lines += [f"xl{k}{j} 0 vdd n{k} vdd l{k}{j} 0 {INV}\ncl{k}{j} l{k}{j} 0 9.2f" for j in range(3)]
    lines.append(f"cend n{n} 0 9.2f")
    m = vdd / 2
    for slow in [s for s in (1, 5, 25, 125, 625) if s >= (1 if vdd >= 1.5 else 5 if vdd > 1.05 else 25 if vdd > 0.75 else 125)]:      # 电压低时慢得多：窗口先按电压估，不够就放宽五倍再来
        half = 1.2 * slow
        ctl = [f"tran {slow}p {2 * half + 0.2}n", "let r = 0", "let f = 0", "let sr = 0", "let sf = 0",
               f"meas tran r trig v(n3) val={m} fall=1 targ v(n4) val={m} rise=1", f"meas tran f trig v(n4) val={m} rise=1 targ v(n5) val={m} fall=1",
               f"meas tran sr trig v(n4) val={0.2 * vdd} rise=1 targ v(n4) val={0.8 * vdd} rise=1", f"meas tran sf trig v(n5) val={0.8 * vdd} fall=1 targ v(n5) val={0.2 * vdd} fall=1",
               'echo "ROW $&r $&f $&sr $&sf"'] + ([f"wrdata build/{save} " + " ".join(f"v(n{k})" for k in range(n))] if save else [])
        net = deck(f"vin n0 0 pulse(0 {vdd} 0.1n 0.05n 0.05n {half - 0.05}n {4 * half}n)", *lines, control=ctl, corner=corner, vdd=vdd, temp=temp, title="FO4：每一级带四个反相器")
        r, f, sr, sf = (1e12 * x for x in run(net, f"fo4_{corner}_{1000 * vdd:.0f}_{temp:g}", may_miss=True).rows("ROW")[0])
        if min(r, f, sr, sf) > 0:
            return {"rise": r, "fall": f, "fo4": (r + f) / 2, "slew_rise": sr, "slew_fall": sf}
    sys.exit(f"FO4 量不出来：{corner} {vdd:g} V {temp:g} °C 下反相器翻得太慢")


def by_table(load: float) -> dict[str, float]:
    """只查 Liberty 的表：这一级的输出转换时间就是下一级的输入转换时间，来回算到不再变化。"""
    t = {k: table("inv_1", "Y", "A", k) for k in ("cell_rise", "cell_fall", "rise_transition", "fall_transition")}
    up = down = 0.05
    for _ in range(50):
        up, down = lookup(t["rise_transition"], down, load), lookup(t["fall_transition"], up, load)
    r, f = 1000 * lookup(t["cell_rise"], down, load), 1000 * lookup(t["cell_fall"], up, load)
    return {"rise": r, "fall": f, "fo4": (r + f) / 2, "slew_rise": 1000 * up, "slew_fall": 1000 * down}


def ring(n: int, save: str = "", corner: str = "tt", vdd: float = 1.8, temp: float = 25) -> dict[str, float]:
    lines = [f"x{k} 0 vdd n{k} vdd n{(k + 1) % n} 0 {INV}" for k in range(n)]
    # “所有节点都停在 0.85 V”也是一组解，只是不稳定。开头 60 ps 用一股小电流把第一个节点往下拉，它才会转起来
    lines.append("ikick n0 0 pulse(0 0.2m 0 1p 1p 60p)")
    span = 6 * n * 0.075 * (1.8 / vdd) ** 3 * {"ss": 1.6}.get(corner, 1)      # 六个周期以上
    m = vdd / 2
    ctl = [f"tran 1p {span + 0.2}n", f"meas tran t1 when v(n0)={m} rise=3", f"meas tran t2 when v(n0)={m} rise=4",
           "let period = t2 - t1", 'echo "ROW $&period"'] + ([f"wrdata build/{save} v(n0) v(n1) v(n2)"] if save else [])
    net = deck(*lines, control=ctl, corner=corner, vdd=vdd, temp=temp, title=f"{n} 级环形振荡器")
    period = 1e12 * run(net, f"ring{n}_{corner}").rows("ROW")[0][0]
    return {"n": n, "period": period, "stage": period / (2 * n), "mhz": 1e6 / period}


def input_charge(slews: list[float]) -> list[tuple[float, float]]:
    """把 inv_1 的输入从 0 拉到 1.8 V，流进去多少电荷，除以电压就是等效电容（fF）：(整个 1.8 V 的平均, 只算前一半 0 – 0.9 V)。"""
    ctl = []
    for s in slews:
        r = s / 0.6
        ctl += [f"alter @vin[pulse] = [ 0 1.8 0.1n {r}n {r}n 5n 20n ]", f"tran 0.2p {r + 0.6}n", f"meas tran q1 integ i(vin) from=0 to={r + 0.6}n", f"meas tran q2 integ i(vin) from=0 to={0.1 + r / 2}n",
                'echo "ROW $&q1 $&q2"', "destroy all"]
    net = deck("vin a 0 pulse(0 1.8 1n 0.1n 0.1n 1n 4n)", f"x1 0 vdd a vdd y 0 {INV}", "cl y 0 9.2f", control=ctl, title="inv_1 的输入电容")
    return [(-q1 / 1.8 * 1e15, -q2 / 0.9 * 1e15) for q1, q2 in run(net, "cin").rows("ROW")]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["fo4", "ring", "cin", "pvt", "vt"])
    ap.add_argument("n", nargs="?", type=int, default=11)
    ap.add_argument("--corner", default="tt")
    ap.add_argument("--vdd", type=float, default=1.8)
    ap.add_argument("--temp", type=float, default=25)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.mode == "fo4":
        s, cap = fo4(a.corner, a.vdd, a.temp, save="fo4.txt"), pin_cap()
        print(f"inv_1 每级带 4 个 inv_1，工艺角 {a.corner}，{a.vdd:g} V，{a.temp:g} °C")
        print(f"  仿真　上升 {s['rise']:5.1f} ps　下降 {s['fall']:5.1f} ps　平均（FO4）{s['fo4']:5.1f} ps　转换时间 上升 {s['slew_rise']:.0f} ps、下降 {s['slew_fall']:.0f} ps")
        if (a.corner, a.vdd, a.temp) == ("tt", 1.8, 25):
            t = by_table(4 * cap)
            print(f"  查表　上升 {t['rise']:5.1f} ps　下降 {t['fall']:5.1f} ps　平均（FO4）{t['fo4']:5.1f} ps　转换时间 上升 {t['slew_rise']:.0f} ps、下降 {t['slew_fall']:.0f} ps（负载 4 × {1000 * cap:.3f} fF）")
    elif a.mode == "ring":
        s, t = ring(a.n, save="ring.txt", corner=a.corner, vdd=a.vdd, temp=a.temp), by_table(pin_cap())
        print(f"{a.n} 级环形振荡器：周期 {s['period']:.0f} ps，{s['mhz']:.0f} MHz；每级平均 {s['stage']:.1f} ps（周期 ÷ 2 ÷ {a.n}）")
        print(f"  查表估算每级 {t['fo4']:.1f} ps（负载 = 一个 inv_1 的输入电容），周期 {2 * a.n * t['fo4']:.0f} ps")
    elif a.mode == "cin":
        slews = [0.01, 0.05, 0.2]
        print("把 inv_1 的输入从 0 拉到 1.8 V，数流进去的电荷，再除以电压")
        print("  输入转换时间    整个过程的平均    只看前一半（到 0.9 V）")
        for s, (full, half) in zip(slews, input_charge(slews)):
            print(f"  {1000 * s:6.0f} ps         {full:.2f} fF            {half:.2f} fF")
        print(f"库里只写一个数：{1000 * pin_cap():.2f} fF")
    elif a.mode == "vt":
        temps = [-40, 25, 100]
        print("inv_1 的 FO4 延迟（ps），工艺角 tt")
        print("  电源      −40 °C     25 °C    100 °C")
        for v in (1.8, 1.4, 1.2, 1.0):
            print(f"  {v:.1f} V" + "".join(f"  {r['fo4']:8.1f}" for r in parallel(lambda t: fo4(vdd=v, temp=t), temps)))
    else:
        base = fo4()["fo4"]
        cases = [("tt", 1.8, 25), ("ss", 1.8, 25), ("ff", 1.8, 25), ("sf", 1.8, 25), ("fs", 1.8, 25), ("tt", 1.6, 25), ("tt", 1.95, 25), ("tt", 1.8, -40), ("tt", 1.8, 100), ("ss", 1.6, 100), ("ff", 1.95, -40)]
        rows = parallel(lambda c: fo4(*c), cases)
        if a.json:
            print(json.dumps([[*c, r] for c, r in zip(cases, rows)]))
            return 0
        print("工艺角  电压    温度      上升     下降     FO4    是 tt / 1.8 V / 25 °C 的几倍")
        for (c, v, t), r in zip(cases, rows):
            print(f"  {c}   {v:4.2f} V  {t:4.0f} °C  {r['rise']:6.1f}   {r['fall']:6.1f}  {r['fo4']:6.1f} ps   {r['fo4'] / base:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
