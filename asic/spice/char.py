#!/usr/bin/env python3
"""给一个单元做延迟表：在 7 × 7 个（输入转换时间，输出负载）上各跑一次瞬态仿真，再和工艺库里的表逐格相比。

    python3 char.py inv_1                 反相器 A → Y（make char CELL=inv_1）
    python3 char.py nand2_1 --pin B       指定输入引脚
    python3 char.py inv_1 --corner ss     换工艺角（tt / ss / ff）
    python3 char.py inv_1 --point 0.0531329 0.00952062      只量一格（ns，pF）
    python3 char.py inv_1 --json          给画图的脚本用
    python3 char.py --compare             几个单元、三个工艺角各做一遍，只列出最大相差多少（make compare）

测量的定义取自 .lib 的开头：延迟从输入过 50% 算到输出过 50%；转换时间从 20% 算到 80%；输入是一条直线斜坡。
其余输入接在不挡路的电平上：与非门接 1，或非门接 0。
"""
from __future__ import annotations

import argparse
import json
import re
import sys

from spicelib import LIB, LIBFILE, deck, lib_text, parallel, run, table

SMALL = 0.02          # ns
KINDS = [("cell_fall", "下降延迟"), ("cell_rise", "上升延迟"), ("fall_transition", "下降转换时间"), ("rise_transition", "上升转换时间")]


def ports(cell: str) -> list[str]:
    import cells
    return re.search(rf"^\.subckt {LIB}{cell}\s+(.*)$", cells.cell(cell), re.M)[1].split()


def instance(cell: str, pin: str, out: str = "y") -> str:
    """把 pin 接到节点 a，输出接到 out，其余输入接到不挡路的电平。"""
    idle = "0" if cell.startswith("nor") else "vdd"
    net = {"VNB": "0", "VPB": "vdd", "VPWR": "vdd", "VGND": "0", pin: "a", "Y": out, "X": out}
    return f"x1 {' '.join(net.get(p, idle) for p in ports(cell))} {LIB}{cell}"


def characterise(cell: str, pin: str, slews: list[float], loads: list[float], corner: str = "tt", vdd: float | None = None, temp: float | None = None) -> dict:
    """返回 {表名: [[ns …] …]}，下标是 [转换时间][负载]。单位和 .lib 一样：ns、pF。"""
    volt = float(LIBFILE[corner].split("_")[2].replace("v", ".")) if corner in LIBFILE else 1.8
    vdd = vdd or volt
    temp = temp if temp is not None else {"tt": 25, "ss": 100, "ff": -40}.get(corner, 25)
    lo, mid, hi = 0.2 * vdd, 0.5 * vdd, 0.8 * vdd
    ctl = []
    for s in slews:
        for c in loads:
            ramp = s / 0.6                               # 20% – 80% 的转换时间 → 0 – 100% 的斜坡
            half = 2 * ramp + (25 if corner != "ss" else 60) * c + 0.5       # 留够时间，让最慢的输出走完
            step = max(0.002, min(ramp / 60, 0.001 + 0.05 * c))              # 步长的上限：边沿越缓、负载越重，可以越粗。ngspice 自己会在需要时缩小
            ctl += [f"alter @vin[pulse] = [ 0 {vdd} 0.05n {ramp}n {ramp}n {half - ramp}n {4 * half}n ]", f"alter cl = {c}p", f"tran {step}n {2 * half + 0.1}n",
                    f"meas tran f  trig v(a) val={mid} rise=1 targ v(y) val={mid} fall=1",
                    f"meas tran r  trig v(a) val={mid} fall=1 targ v(y) val={mid} rise=1",
                    f"meas tran tf trig v(y) val={hi} fall=1 targ v(y) val={lo} fall=1",
                    f"meas tran tr trig v(y) val={lo} rise=1 targ v(y) val={hi} rise=1",
                    'echo "ROW $&f $&r $&tf $&tr"', "destroy all"]
    net = deck(f"vin a 0 pulse(0 {vdd} 1n 0.1n 0.1n 1n 4n)", instance(cell, pin), "cl y 0 1f", control=ctl, corner=corner, temp=temp, vdd=vdd,
               title=f"{cell} {pin} 的延迟表")
    rows = run(net, f"char_{cell}_{pin}_{corner}").rows("ROW")
    if len(rows) != len(slews) * len(loads):
        sys.exit(f"{cell}：应当量到 {len(slews) * len(loads)} 组，实际 {len(rows)} 组")
    n = len(loads)
    return {name: [[rows[i * n + j][k] * 1e9 for j in range(n)] for i in range(len(slews))] for k, (name, _) in enumerate(KINDS)}


def show(cell: str, pin: str, corner: str, slews, loads, ours, ref) -> None:
    print(f"{cell}  {pin} → 输出，工艺角 {corner}（{LIBFILE[corner]}）。每格：仿真 / 库里（ps），下一行是相差的百分比")
    for name, zh in KINDS:
        print(f"\n{zh} {name}      负载（fF）→")
        print("  转换时间  " + "".join(f"{1000 * c:>13.2f}" for c in loads))
        worst = 0.0
        for i, s in enumerate(slews):
            a, b = ours[name][i], ref[name][i]
            print(f"  {1000 * s:7.1f} ps" + "".join(f"{1000 * x:7.1f}/{1000 * y:<5.0f}" for x, y in zip(a, b)))
            err = [100 * (x / y - 1) for x, y in zip(a, b)]
            worst = max([worst, *(abs(e) for e, y in zip(err, b) if abs(y) >= SMALL)])
            print("            " + "".join(f"{e:>+12.1f}%" for e in err))
        few = sum(abs(y) < SMALL for row in ref[name] for y in row)
        print(f"  最大相差 {worst:.1f}%" + (f"（库里不到 {1000 * SMALL:.0f} ps 的 {few} 格不算：分母太小，百分数没有意义）" if few else ""))


def compare(cases=(("inv_1", "A", "tt"), ("inv_4", "A", "tt"), ("nand2_1", "A", "tt"), ("nand2_1", "B", "tt"), ("nor2_1", "A", "tt"), ("inv_1", "A", "ff"), ("inv_1", "A", "ss"))) -> None:
    """每个单元的四张表各和库里比，打印相差最多的一格和平均相差（带正负号）。"""
    def one(case):
        cell, pin, corner = case
        ref = {k: table(cell, "Y", pin, k, corner) for k, _ in KINDS}
        slews, loads, _ = ref["cell_fall"]
        ours = characterise(cell, pin, slews, loads, corner)
        return [[100 * (x / y - 1) for a, b in zip(ours[k], ref[k][2]) for x, y in zip(a, b) if abs(y) >= SMALL] for k, _ in KINDS]
    print("每格：平均相差 / 最大相差（%），正数表示仿真比库里慢。库里不到 20 ps 的格子不算")
    print("单元     输入  工艺角        下降延迟       上升延迟      下降转换时间    上升转换时间")
    for (cell, pin, corner), errs in zip(cases, parallel(one, cases)):
        print(f"{cell:<8} {pin}     {corner}      " + "  ".join(f"{sum(e) / len(e):+6.1f} /{max(e, key=abs):+6.1f}" for e in errs))


def main(argv: list[str]) -> int:
    if "--compare" in argv:
        compare()
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cell")
    ap.add_argument("--pin", default="A")
    ap.add_argument("--corner", default="tt")
    ap.add_argument("--point", nargs=2, type=float)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if f'cell ("{LIB}{a.cell}")' not in lib_text(a.corner):
        sys.exit(f"库里没有 {a.cell}")
    out = "X" if a.cell.startswith("buf") else "Y"
    ref_all = {name: table(a.cell, out, a.pin, name, a.corner) for name, _ in KINDS}
    slews, loads, _ = ref_all["cell_fall"]
    ref = {k: v[2] for k, v in ref_all.items()}
    if a.point:
        i, j = min(range(7), key=lambda k: abs(slews[k] - a.point[0])), min(range(7), key=lambda k: abs(loads[k] - a.point[1]))
        ours = characterise(a.cell, a.pin, [slews[i]], [loads[j]], a.corner)
        print(f"{a.cell}  {a.pin} → {out}，输入转换时间 {1000 * slews[i]:.1f} ps，负载 {1000 * loads[j]:.2f} fF")
        for name, zh in KINDS:
            x, y = 1000 * ours[name][0][0], 1000 * ref[name][i][j]
            print(f"  {zh}　仿真 {x:6.1f} ps　库里 {y:6.1f} ps　相差 {100 * (x / y - 1):+5.1f}%")
        return 0
    ours = characterise(a.cell, a.pin, slews, loads, a.corner)
    if a.json:
        print(json.dumps({"slews": slews, "loads": loads, "spice": ours, "lib": ref}))
    else:
        show(a.cell, a.pin, a.corner, slews, loads, ours, ref)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
