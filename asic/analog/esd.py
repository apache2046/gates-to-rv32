#!/usr/bin/env python3
"""静电：一个带电的人碰到没有通电的芯片的一个引脚。只看原理：这些模型不是为安培级的电流做的，数只能当大概。

    python3 esd.py pulse      同样的一下，换三种保护（make esd；HV=4000 换电压，单位伏）
    python3 esd.py power      正常上电的时候，钳位管会不会误动作（make esd-power）

加 --json 只输出数据，画图用。
"""
from __future__ import annotations

import json
import os
import sys

from anlib import at, deck, parallel, run, slim

HV = float(os.environ.get("HV") or 2000)
KINDS = (("什么都没有", [], HV), ("只有两只二极管", ["xd pad vdd pad_diodes"], HV), ("二极管 + 钳位管", ["xd pad vdd pad_diodes", "xc vdd clamp"], HV),
         ("二极管 + 钳位管，负的", ["xd pad vdd pad_diodes", "xc vdd clamp"], -HV))


def zap(parts: list[str], hv: float, name: str):
    """芯片没有通电：vdd 只接着自己的电容（阱、栅极，一共按 100 pF 算）。引脚后面是一个 100 fF 的栅极。返回时间、引脚、vdd、电流。"""
    n = f"esd_{name}"
    r = run(deck('.include "esd.spice"', f"xh pad human hv={hv}", "Cg pad 0 100f", "Cd vdd 0 100p", "Rd vdd 0 1e9", *parts,
                 control=["tran 20p 600n 0 20p uic", f"wrdata build/{n}.txt v(pad) v(vdd) i(l.xh.l1)"]), n)
    return r.data(f"{n}.txt")


def pulse(js: bool) -> None:
    waves = parallel(lambda k: zap(KINDS[k][1], KINDS[k][2], str(k)), range(len(KINDS)))
    if js:
        print(json.dumps([{"name": k[0], **dict(zip(("t", "pad", "vdd", "i"), slim(*w, n=3000)))} for k, w in zip(KINDS, waves)]))
        return
    print(f"人体模型：100 pF 充到 {HV:.0f} V，经过 1500 Ω 碰上去")
    for (name, _, _), (t, pad, vdd, i) in zip(KINDS, waves):
        peak = max(pad, key=abs)
        print(f"  {name}：引脚最高到 {peak:7.1f} V，芯片内部的 vdd 最高 {max(vdd):5.1f} V，电流最大 {max(abs(x) for x in i):.2f} A")
    t, _, _, i = waves[2]
    print("  电流怎样变小：" + "，".join(f"{ns} ns 时 {at(t, i, ns * 1e-9):.2f} A" for ns in (10, 150, 300, 450)))


def power(js: bool) -> None:
    def one(ramp):
        n = f"esd_power_{ramp:g}"
        r = run(deck('.include "esd.spice"', f"Vdd vdd 0 PWL(0 0 {ramp} 3.3)", "xc vdd clamp", control=[f"tran {ramp / 500} {3 * ramp} uic", f"wrdata build/{n}.txt i(vdd)"]), n)
        return -min(r.data(f"{n}.txt")[1])
    ramps = (1e-6, 3e-6, 10e-6, 100e-6)
    for ramp, amp in zip(ramps, parallel(one, ramps)):
        now = f"{amp:.2f} A，钳位管把它当成了静电" if amp > 0.01 else f"{1e6 * amp:.1f} µA"
        print(f"  {1e6 * ramp:>4.0f} µs 升到 3.3 V：电源的电流最大 {now}")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "pulse"
    table = {"pulse": pulse, "power": power}
    if what not in table:
        sys.exit(__doc__)
    table[what]("--json" in sys.argv)
