"""全套工艺库里有什么：每个文件夹给谁用，几个文件，多大。数在 data/census.csv 里（sample.py 数的），没装也能看。"""
from __future__ import annotations

import csv

from kit import DATA, table

WHO = {   # 文件夹 → (给谁用, 是什么)
    "libs.ref/sky130_fd_pr": ("画版图的人", "一个一个的器件：晶体管、电阻、电容、二极管"),
    "libs.ref/sky130_fd_sc_hd": ("综合、布局布线、签核", "标准单元，每个单元好几种视图"),
    "libs.ref/sky130_sram_macros": ("布局布线、签核", "几块现成的存储器"),
    "libs.tech/magic": ("Magic", "画版图、查规则、从版图提取电路"),
    "libs.tech/klayout": ("KLayout", "看版图的颜色、另一份检查规则、另一份比对网表的规则"),
    "libs.tech/librelane": ("LibreLane、OpenROAD", "流程的设置、走线的轨道、OpenRCX 的电容表"),
    "libs.tech/netgen": ("Netgen", "比对网表时，哪些器件算同一种"),
    "libs.tech/ngspice": ("ngspice", "器件的模型，按工艺角分"),
    "libs.tech/combined": ("ngspice、Xyce", "器件的模型，每种管子一份连续的"),
    "libs.tech/xschem": ("Xschem", "画原理图用的符号"),
    "libs.tech/irsim": ("IRSIM", "只看开和关的快速仿真"),
    "libs.tech/qflow": ("Qflow", "一套老的流程"),
    "libs.tech/xcircuit": ("XCircuit", "画原理图用的符号"),
}


def main() -> None:
    rows, n, size = {}, 0, 0
    for r in csv.DictReader(open(DATA / "census.csv")):
        key = "/".join(r["folder"].split("/")[:2])
        a, b = rows.get(key, (0, 0))
        rows[key] = (a + int(r["files"]), b + int(r["bytes"]))
        n, size = n + int(r["files"]), size + int(r["bytes"])
    print(f"sky130A：{n:,} 个文件，{size / 1e6:.0f} MB")
    print(table(["文件夹", "给谁用", "是什么", "文件", "MB"], [[k, *WHO[k], f"{rows[k][0]:,}", f"{rows[k][1] / 1e6:.1f}"] for k in WHO], 3))


if __name__ == "__main__":
    main()
