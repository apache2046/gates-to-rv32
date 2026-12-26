#!/usr/bin/env python3
"""全部接到一起：3.3 V 从 0 升上来，看基准、1.8 V、时钟、复位各在什么时候好。

    python3 powerup.py                   make powerup
    环境变量 BANDGAP=bugs/bandgap_nostart.spice    基准换成没有启动电路的（make powerup NOSTART=1）
    环境变量 RESET=por_rc                          复位换成只有电阻电容的（make powerup RC=1）

要求：撤销复位的那一刻，1.8 V 已经在 ±5% 以内，时钟至少走过 50 个周期。
加 --json 只输出数据，画图用。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from anlib import at, crossings, deck, run, slim

BANDGAP = os.environ.get("BANDGAP") or "bandgap.spice"
RESET = os.environ.get("RESET") or "por"
NAME = f"powerup_{Path(BANDGAP).stem}_{RESET}"      # 每种接法用自己的文件，几种可以同时跑
RAMP, STOP = 50e-6, 80e-6                        # 真的电源开关要一两毫秒；这里快 30 倍，好让仿真半分钟内做完
N5, P5 = "sky130_fd_pr__nfet_g5v0d10v5", "sky130_fd_pr__pfet_g5v0d10v5"

CHIP = [
    f'.include "{BANDGAP}"', '.include "ldo.spice"', f'.include "{RESET}.spice"', '.include "vco.spice"',
    f"V33 v33 0 PWL(0 0 {RAMP} 3.3)",
    "xref ref v33 bandgap",                      # 基准
    "xldo v18 v33 ref ldo",                      # 稳压器，输出上有一只电容和一点负载
    "Cout v18 0 100n", "Rload v18 0 3.6k",
    "Rc1 v18 vc 160k", "Rc2 vc 0 100k",          # 时钟：控制电压从 1.8 V 分出来，约 0.69 V
    "xclk clk v18 vc vco",
    f"xpor rst33 v33 {RESET}",                   # 复位，输出是 3.3 V 的电平
    f"XPa n rst33 v18 v18 {P5} w=2 l=0.5", f"XNa n rst33 0 0 {N5} w=2 l=0.5",          # 两个厚栅氧的反相器，换成 1.8 V：从高往低换就这么容易
    f"XPb rst_n n v18 v18 {P5} w=4 l=0.5", f"XNb rst_n n 0 0 {N5} w=2 l=0.5", "Cr rst_n 0 20f",
]


def main(js: bool) -> int:
    r = run(deck(*CHIP, control=[f"tran 5n {STOP} 0 2n uic", f"wrdata build/{NAME}.txt v(v33) v(ref) v(v18) v(clk) v(rst_n)"]), NAME)
    t, v33, ref, v18, clk, rst = r.data(f"{NAME}.txt")
    ticks = [x for x in crossings(t, clk, 0.9)]
    if js:
        print(json.dumps({**dict(zip(("t", "v33", "ref", "v18", "rst"), slim(t, v33, ref, v18, rst, n=800))), "first": ticks[0] if ticks else None}))
        return 0
    print("  时间 µs     3.3 V    基准     1.8 V    时钟走过    rst_n")
    for us in (10, 20, 30, 35, 40, 50, 60, 70, 80):
        x = min(us * 1e-6, t[-1])
        print(f"  {us:>6}     {at(t, v33, x):5.2f}    {abs(at(t, ref, x)):5.3f}    {abs(at(t, v18, x)):5.3f}   {sum(1 for y in ticks if y <= x):>5} 个      {'1' if at(t, rst, x) > 0.9 else '0'}")
    go = crossings(t, rst, 0.9)
    if not go:
        print("FAIL  一直没有撤销复位：3.3 V 好好的，里面什么也没有动")
        return 1
    v, n = at(t, v18, go[-1]), sum(1 for y in ticks if y <= go[-1])
    ok = abs(v / 1.8 - 1) < 0.05 and n >= 50
    print(f"{'PASS' if ok else 'FAIL'}  {1e6 * go[-1]:.1f} µs 撤销复位，那时 1.8 V 是 {v:.3f} V，时钟已经走过 {n} 个周期")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main("--json" in sys.argv))
