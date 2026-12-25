#!/usr/bin/env python3
"""几只管子串起来会怎样：与非门的下拉串、或非门的上拉串，越长越慢；同一串里，谁先翻也有讲究。

    python3 stack.py            inv、nand2 – 4、nor2 – 4 在同一个工作点（输入 53 ps，负载 9.5 fF）的延迟（make stack）
    python3 stack.py --json

每个门量两个输入：离输出最近的那只管子，和离电源或地最近的那只。其余输入先接好不挡路的电平。
"""
from __future__ import annotations

import json
import re
import sys

import cells
from char import characterise
from spicelib import LIB, lookup, parallel, table

SLEW, LOAD = 0.0531329, 0.00952062


def order(cell: str) -> list[str]:
    """串联那一串管子的输入，从离输出最近的排到最远的：顺着网表里的连接走一遍。"""
    text = cells.cell(cell)
    body = text[text.index(f".subckt {LIB}{cell} "):]
    model = "nfet" if cell.startswith("nand") else "pfet"
    fets = [m.groups() for m in re.finditer(rf"^X\S+ (\S+) N_(\w+?)_M\d+_g (\S+) \S+ sky130_fd_pr__{model}", body, re.M)]
    def short(n):                                    # N_Y_M1001_d → Y；A_113_47_ 是两只管子之间的节点
        m = re.match(r"N_(\w+?)_M\d+_[ds]$", n)
        return m[1] if m else n
    at, seq = "Y", []
    left = [(short(d), g, short(s)) for d, g, s in fets]
    while left:
        k = next(i for i, (d, g, s) in enumerate(left) if at in (d, s))
        d, g, s = left.pop(k)
        seq.append(g)
        at = s if at == d else d
    return seq


def main(argv: list[str]) -> int:
    jobs = [("inv_1", "A", "只有一只")]
    for kind in ("nand", "nor"):
        for n in (2, 3, 4):
            o = order(f"{kind}{n}_1")
            jobs += [(f"{kind}{n}_1", o[0], "靠输出"), (f"{kind}{n}_1", o[-1], "靠" + ("地" if kind == "nand" else "电源"))]
    res = parallel(lambda j: characterise(j[0], j[1], [SLEW], [LOAD]), jobs)
    rows = []
    for (cell, pin, where), r in zip(jobs, res):
        ours = [1000 * r[k][0][0] for k in ("cell_fall", "cell_rise")]
        ref = [1000 * lookup(table(cell, "Y", pin, k), SLEW, LOAD) for k in ("cell_fall", "cell_rise")]
        rows.append({"cell": cell, "pin": pin, "where": where, "spice": ours, "lib": ref})
    if "--json" in argv:
        print(json.dumps(rows))
        return 0
    print(f"输入转换时间 {1000 * SLEW:.0f} ps，负载 {1000 * LOAD:.1f} fF。每格：仿真 / 库里（ps）")
    print("单元      翻转的输入     输出下降（N 管拉）    输出上升（P 管拉）")
    for r in rows:
        print(f"{r['cell']:<9} {r['pin']}（{r['where']}）" + " " * (10 - 2 * len(r["where"])) + f"{r['spice'][0]:7.1f} / {r['lib'][0]:<7.1f}      {r['spice'][1]:7.1f} / {r['lib'][1]:<7.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
