#!/usr/bin/env python3
"""SKY130 的 N 管从长到短，斜率和 DIBL 各是多少。用的是工艺库里真正的晶体管模型。

    make short        沟道从 8 µm 缩到 0.15 µm

宽 0.65 µm，和标准单元 inv_1 里的 N 管一样；25 °C，典型工艺角。
0.15 µm 是这套工艺允许的最短沟道，再短模型就没有定义了；想看再短会怎样，用 field.py。
"""
from __future__ import annotations

import json
import sys

from curves import numbers
from ng import run, sky130
from tab import table

LENGTHS = (8, 2, 1, 0.5, 0.25, 0.18, 0.15)


def sweep(length: float, name: str = "nfet_01v8", width: float = 0.65) -> tuple[list[float], ...]:
    """栅压从 0 扫到 1.8 V，返回 (栅压, 漏压 0.05 V 时的电流, 漏压 1.8 V 时的电流)。P 管的电压全部反过来。"""
    s, job = -1 if name.startswith("p") else 1, f"short_{name}_{length}"
    fet = f"sky130_fd_pr__{name} w={width} l={length} sa=0.2 sb=0.2"     # sa、sb：栅极到有源区边上多远
    lines = [sky130(), ".temp 25", ".option gmin=1e-18", "Vg g 0 0", f"Eg gg 0 g 0 {s}",
             f"V1 d1 0 {0.05 * s}", f"V2 d2 0 {1.8 * s}", f"X1 d1 gg 0 0 {fet}", f"X2 d2 gg 0 0 {fet}"]
    r = run(job, lines, ["dc Vg 0 1.8 0.005", f"let id1 = {-s}*i(V1)", f"let id2 = {-s}*i(V2)",
                         f"wrdata {job}.txt id1 id2"])
    return tuple(r["data"][f"{job}.txt"])


def main(argv: list[str]) -> int:
    got = {n: numbers(*sweep(n), 0.05, 1.8, 0.65 / n) for n in LENGTHS}
    if argv[:1] == ["json"]:
        print(json.dumps(got))
        return 0
    rows = [[n, f"{m['vt']:.3f}", f"{m['slope']:.0f}", f"{m['dibl']:.0f}", f"{m['ion'] * 1e6 / 0.65:.0f}"]
            for n, m in got.items()]
    print("sky130_fd_pr__nfet_01v8，宽 0.65 µm，25 °C，典型工艺角")
    print(table(["沟道 µm", "阈值 V", "斜率 mV", "DIBL mV/V", "导通 µA/µm"], rows, left=0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
