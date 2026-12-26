#!/usr/bin/env python3
"""电平转换：1.8 V 的信号怎样去推 3.3 V 的电路。

    python3 shift.py direct     直接接过去会怎样（make shift-direct）
    python3 shift.py cross      用两只互相咬住的 P 管（make shift）
    python3 shift.py low        核心电压换成 1.2 V，尺寸不变（make shift-low；WN= WP= LP= 换尺寸，微米）

加 --json 只输出数据，画图用。
"""
from __future__ import annotations

import json
import os
import sys

from anlib import at, crossings, deck, parallel, run, slim

SIZE = {k: float(os.environ.get(k.upper()) or v) for k, v in (("wn", 6), ("wp", 0.6), ("lp", 0.5))}


def direct(js: bool) -> None:
    r = run(deck('.include "shifter.spice"', "V33 v33 0 3.3", "Va a 0 0", "x1 y a v33 direct", control=["dc Va 0 3.3 0.02", "wrdata build/shift_direct.txt v(y) i(v33)"]), "shift_direct")
    a, y, i = r.data("shift_direct.txt")
    if js:
        print(json.dumps({"a": a, "y": y, "i": [-x for x in i]}))
        return
    print("  输入 a      输出 y   3.3 V 的电流")
    for x in (0, 1.2, 1.8, 3.3):
        amp = -at(a, i, x)
        print(f"  {x:.1f} V     {abs(at(a, y, x)):6.3f} V     " + (f"{1e6 * amp:7.1f} µA" if amp > 1e-8 else f"{1e12 * amp:7.1f} pA"))


def switch(core: float, corner: str = "tt", temp: float = 25, wn: float = 6, wp: float = 0.6, lp: float = 0.5):
    """a 在 10 ns 时升、50 ns 时降。返回：时间、a、y、yb 的波形，y 上升和下降各晚多少秒（没翻过去是 None），不翻转时 3.3 V 电源的电流。"""
    n = f"shift_{core:g}_{corner}_{temp:g}_{wn:g}_{wp:g}_{lp:g}"
    r = run(deck('.include "shifter.spice"', "V33 v33 0 3.3", f"V18 v18 0 {core}", f"Va a 0 PULSE(0 {core} 10n 0.1n 0.1n 40n 80n)",
                 f"x1 y a v18 v33 shifter wn={wn} wp={wp} lp={lp}", "CL y 0 20f", corner=corner, temp=temp,
                 control=["tran 0.02n 90n 0 0.05n", f"wrdata build/{n}.txt v(a) v(y) v(x1.yb) i(v33)"]), n)
    t, a, y, yb, i = r.data(f"{n}.txt")
    up = [x for x in crossings(t, y, 1.65) if 10e-9 < x < 50e-9]
    dn = [x for x in crossings(t, y, 1.65, up=False) if x > 50e-9]
    ok = at(t, y, 49e-9) > 3.1 and at(t, y, 89e-9) < 0.2
    rest = [-c for x, c in zip(t, i) if 40e-9 < x < 49e-9]
    return (t, a, y, yb), up[0] - 10.05e-9 if up and ok else None, dn[0] - 50.15e-9 if dn and ok else None, sum(rest) / len(rest)


def show(name: str, up, dn, amp) -> str:
    now = f"{1e6 * amp:.0f} µA" if amp > 1e-6 else "不到 1 nA" if amp < 1e-9 else f"{1e9 * amp:.0f} nA"
    return f"  {name}：" + (f"上升晚 {1e9 * up:.2f} ns，下降晚 {1e9 * dn:.2f} ns" if up and dn else "翻不过去") + f"；停着不动时 3.3 V 电源的电流 {now}"


def cross(js: bool) -> None:
    wave, up, dn, amp = switch(1.8)
    if js:
        print(json.dumps(dict(zip(("t", "a", "y", "yb"), slim(*wave, n=2500)))))
        return
    print(show("1.8 V → 3.3 V，tt，25 °C", up, dn, amp))
    print(show("最慢的一种：核心 1.62 V，ss，-40 °C", *switch(1.62, "ss", -40)[1:]))


def low(js: bool) -> None:
    cases = (("1.2 V，tt，25 °C", (1.2,)), ("1.08 V，ss，-40 °C", (1.08, "ss", -40)), ("1.08 V，fs，-40 °C", (1.08, "fs", -40)))
    print("N 管宽 {wn:g} µm，P 管宽 {wp:g}、长 {lp:g} µm".format(**SIZE))
    for (name, c), r in zip(cases, parallel(lambda c: switch(*c[1], **SIZE), cases)):
        print(show(name, *r[1:]))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "cross"
    table = {"direct": direct, "cross": cross, "low": low}
    if what not in table:
        sys.exit(__doc__)
    table[what]("--json" in sys.argv)
