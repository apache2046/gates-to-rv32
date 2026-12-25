#!/usr/bin/env python3
"""borrow.sv 的三种摆法，在几个时钟周期下各还剩多少。

    python3 borrow.py [2.6 2.2 1.8]     每个周期一列；锁存器的那一行写借了多少时间
    python3 borrow.py --json 2.2        画时间图用：每一段逻辑的数据什么时候到

触发器的 slack 不够就是违例。锁存器不一样：数据在它开着的时候到，照样过得去，晚到的那一截算“借”下一段的，
OpenSTA 的报告里写作 time borrowed。借不起（关门之前还没有到）才算违例。
"""
from __future__ import annotations

import json
import re
import sys

import sta
from sta import HERE, P, ROOT, pdks

NAMES = {"pipe_ff": "触发器，放在加法之后", "pipe_rt": "触发器，挪到加法之前", "pipe_latch": "两排锁存器"}
LAST = {"pipe_ff": ["t_q", "y"], "pipe_rt": ["m_q", "y"], "pipe_latch": ["m_l", "t_h", "y"]}


def measure(top: str, period: float) -> dict:
    """每一排寄存器（锁存器）里，数据到得最晚的那一个：几点到、还剩多少、借了多少。"""
    a = sta.options([top, "--recipe", "speed", "--period", str(period)])
    s = sta.netlist(top, a)
    tcl = [f"read_liberty {pdks.corner_file(P, 'tt')}", f"read_verilog {ROOT / s['verilog']}", f"link_design {top}", f"create_clock -name clk -period {period} [get_ports clk]"]
    for g in LAST[top]:
        tcl += [f'puts "@@ {g}"', f"report_checks -path_delay max -to [get_cells {g}*_reg] -format full -digits 4"]
    out = {"period": period, "area": s["area"], "cells": {f["cell"]: f["count"] for f in s["flops"]}, "ends": {}}
    for part in sta.run(f"{top}_{period:g}", tcl).split("@@ ")[1:]:
        num = lambda rx: float(m.group(1)) if (m := re.search(rx, part, re.M)) else None
        out["ends"][part.split()[0]] = {"arrival": num(r"([\d.]+)   data arrival time"), "slack": num(r"(-?[\d.]+)   slack"), "borrow": num(r"([\d.]+) +[\d.]+   time borrowed from endpoint") or 0.0,
                                        "limit": num(r"^max time borrow +([\d.]+)"), "given": num(r"([\d.]+) +[\d.]+   time given to startpoint") or 0.0}
    out["slack"] = min(e["slack"] for e in out["ends"].values())
    return out


def main(argv: list[str]) -> int:
    periods = [float(x) for x in argv if re.fullmatch(r"[\d.]+", x)] or [2.6, 2.2, 1.8]
    data = {top: [measure(top, t) for t in periods] for top in NAMES}
    if "--json" in argv:
        print(json.dumps(data, ensure_ascii=False))
        return 0
    print(f"{'':<14}" + "".join(f"周期 {t:g} ns".ljust(24) for t in periods) + "面积 µm²")
    for top, rows in data.items():
        cells = []
        for r in rows:
            b = max(r["ends"].values(), key=lambda e: e["borrow"])
            text = f"slack {r['slack']:+.2f}" if b["borrow"] == 0 and r["slack"] != 0 else f"借 {b['borrow']:.2f}，最多 {b['limit']:.2f}" if r["slack"] >= 0 else f"借不起，差 {-r['slack']:.2f}"
            cells.append(("" if r["slack"] >= 0 else "✗ ") + text)
        print(f"{top:<14}" + "".join(c + " " * (26 - sum(2 if ord(ch) > 0x2E80 else 1 for ch in c)) for c in cells) + f"{rows[0]['area']:>8,.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
