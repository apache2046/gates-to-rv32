#!/usr/bin/env python3
"""全加器串成进位链，用 ngspice 量每一位多慢、多费电。三种做法同一把尺子，网表都从版图里提取（单元之间的连线没有算）。

    python3 chain.py [角 …]          不写就是 tt

    fa_1          库里的全加器，16 格
    五个门        nor2、a21oi、nand2、o21ai、o21ai，进位低有效，18 格：用库里的单元，这是进位最快的一种小搭法（见“标准单元库逛一遍”那一章）
    hand__fan_1   自己画的，输出反相：偶数位收正的、吐反的，奇数位收反的、吐正的。a、b、s 有一半是反的，不能直接换掉上面两种
    配齐反相器    同一个单元，加上补极性的反相器：偶数位的 s 一个，奇数位的 a、b 两个。这才是和上面两种做同一件事的
a、b 在这里不动，所以 a、b 上的反相器只占地方，不费电；真的加法器里它们也会翻。
"""
from __future__ import annotations

import re
import sys

from extract import netlist
from pnr_sites import sites
from sim import CORNER, run

N = 8
LIB = "sky130_fd_sc_hd__"


def slices(k: int) -> dict[str, list[tuple]]:
    """第 k 位：[(单元, {脚: 线})]。a、b 一个是 1、一个是 0，进位一路传下去。odd：这一位的输入是反的。"""
    a, b = ("vc", "0") if k % 2 == 0 else ("0", "vc")
    c, d, s = f"c{k}", f"c{k + 1}", f"s{k}"
    return {
        "fa_1": [("fa_1", {"A": a, "B": b, "CIN": c, "COUT": d, "SUM": s})],
        "五个门": [("nor2_1", {"A": a, "B": b, "Y": f"r{k}"}), ("a21oi_1", {"A1": a, "A2": b, "B1": f"r{k}", "Y": f"p{k}"}), ("nand2_1", {"A": f"p{k}", "B": c, "Y": f"n{k}"}),
                ("o21ai_1", {"A1": f"p{k}", "A2": c, "B1": f"n{k}", "Y": s}), ("o21ai_1", {"A1": a, "A2": b, "B1": f"n{k}", "Y": d})],
        "hand__fan_1": [("hand__fan_1", {"A": a, "B": b, "CI": c, "CON": d, "SN": s})],
        "配齐反相器": [("hand__fan_1", {"A": a, "B": b, "CI": c, "CON": d, "SN": f"sn{k}"}), ("inv_1", {"A": f"sn{k}", "Y": s})] if k % 2 == 0 else
                      [("inv_1", {"A": b, "Y": f"an{k}"}), ("inv_1", {"A": a, "Y": f"bn{k}"}), ("hand__fan_1", {"A": f"an{k}", "B": f"bn{k}", "CI": c, "CON": d, "SN": s})],          # a、b 正好相反，反过来接就是取反
    }


def measure(kind: str, corner: str) -> dict:
    v, _ = CORNER[corner]
    texts, o, n = {}, ["vcell vc 0 {vdd}"], 0
    for k in range(N):
        for cell, pins in slices(k)[kind]:
            if cell not in texts:
                texts[cell] = netlist(cell)
            text, ports = texts[cell]
            sub = re.search(r"^\.subckt (\S+)", text, re.M)[1]
            net = {**pins, "VPWR": "vc", "VPB": "vc", "VGND": "0", "VNB": "0"}
            o.append(f"x{n} {' '.join(net[p] for p in ports)} {sub}")
            n += 1
        o.append(f"cs{k} s{k} 0 2f")
    slow = 1 if corner != "ss" else 2.5
    T = 5 * slow
    o += [f"vin c0 0 pulse(0 {v} 0.2n 0.05n 0.05n {T - 0.05:g}n {4 * T:g}n)", f"cl c{N} 0 3f"]
    h = v / 2
    r = run(f"chain_{corner}_{re.sub(r'[^a-z0-9_]', 'x', kind)}", [t for t, _ in texts.values()] + o,
            [f"tran 0.004n {2 * T:g}n", f"meas tran up trig v(c2) val={h} rise=1 targ v(c6) val={h} rise=1", f"meas tran dn trig v(c2) val={h} fall=1 targ v(c6) val={h} fall=1",
             f"meas tran s1 trig v(c4) val={h} rise=1 targ v(s4) val={h} cross=1", f"meas tran s2 trig v(c4) val={h} fall=1 targ v(s4) val={h} cross=last", f"meas tran q integ i(vcell) from=0.1n to={2 * T - 0.05:g}n"], corner)
    return {"rise": 1e12 * r["up"] / 4, "fall": 1e12 * r["dn"] / 4, "sum": 1e12 * max(r["s1"], r["s2"]), "energy": -1e15 * r["q"] * v / N, "sites": sum(sites(c) for k in (0, 1) for c, _ in slices(k)[kind]) / 2}


if __name__ == "__main__":
    print("角  做法            格数  面积 µm²  进位每位 ps：上升  下降  平均   进位到和 ps   每位一来一回 fJ")
    for corner in sys.argv[1:] or ["tt"]:
        for kind in slices(0):
            r = measure(kind, corner)
            pad = 16 - sum(2 if ord(c) > 255 else 1 for c in kind)
            print(f"{corner}  {kind}{' ' * pad}{r['sites']:>4g}{r['sites'] * 1.2512:>9.1f}{r['rise']:>17.0f}{r['fall']:>7.0f}{(r['rise'] + r['fall']) / 2:>6.0f}{r['sum']:>13.0f}{r['energy']:>15.1f}")
