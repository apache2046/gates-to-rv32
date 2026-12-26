#!/usr/bin/env python3
"""选做：在自己的机器上重跑 FinFET 的曲线，和 data/ 里存的比一比。

    make fin-live

ngspice 本身没有 FinFET 的模型。模型是一份 Verilog-A 源代码（BSIM-CMG），要先用 OpenVAF 编译成 ngspice 能装载的文件。
这个编译器 2026 年 12 月 26 日才发布，只在一种机器上试过，所以这一章的实验都读存好的曲线，不依赖它。
要自己跑，照 data/SOURCE.txt 里写的五条命令准备两个文件，放进 .tools/finfet/：bsimcmg111.osdi 和 7nm_TT_160803.pm。
没有这两个文件，本程序说一声就正常退出。
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

from ng import B, HERE, ROOT, program, run, sky130

OSDI = ROOT / ".tools" / "finfet" / "bsimcmg111.osdi"
CARD = ROOT / ".tools" / "finfet" / "7nm_TT_160803.pm"
DATA = HERE / "data"
CURVES = [("nmos_rvt", 0.05), ("nmos_rvt", 0.7), ("pmos_rvt", 0.05), ("pmos_rvt", 0.7), ("nmos_lvt", 0.7), ("nmos_slvt", 0.7)]


def models() -> list[str]:
    """ASAP7 的晶体管卡片是写给 HSPICE 的（level = 72）；换成 Verilog-A 模块的名字，N 管、P 管用参数 TYPE 区分。"""
    text = re.sub(r"^\.model (\w+) (n|p)mos level = 72", lambda m: f".model {m[1]} bsimcmg_va TYPE={1 if m[2] == 'n' else -1}", CARD.read_text(), flags=re.M)
    text = re.sub(r"version = 107\s*", "", text)
    return [t for t in text.splitlines() if t.strip() and not t.startswith("*")]


def curve(name: str, vds: float) -> tuple[list[float], list[float]]:
    """一片鳍、栅长 21 nm：栅压从 0 扫到 0.7 V 时的漏极电流。P 管的电压全部反过来。"""
    s = -1 if name.startswith("p") else 1
    r = run(f"fin_{name}_{vds}", [*models(), ".temp 25", ".option gmin=1e-18", "Vg g 0 0", f"Vd d 0 {s * vds}", f"Eg gg 0 g 0 {s}", f"N1 d gg 0 0 {name} L=21n NFIN=1"],
            [f"pre_osdi {OSDI}", "dc Vg 0 0.7 0.005", f"let idr = {-s}*i(Vd)", f"wrdata fin_{name}_{vds}.txt idr"])
    return tuple(r["data"][f"fin_{name}_{vds}.txt"])


def fo4(kind: str, vdd: float, stop: float, step: float) -> dict[str, float]:
    """五级反相器，每一级带四个和自己一样的，量第三级。只有晶体管，没有连线。返回 ps 和 fJ。"""
    if kind == "ASAP7":
        head = [*models(), ".subckt inv a y vdd vss", "NP y a vdd vdd pmos_rvt L=21n NFIN=3", "NN y a vss vss nmos_rvt L=21n NFIN=3", ".ends"]
    else:
        head = [sky130(), ".subckt inv a y vdd vss", "XP y a vdd vdd sky130_fd_pr__pfet_01v8_hvt w=1 l=0.15 sa=0.26 sb=0.26 ad=0.26 as=0.26 pd=2.52 ps=2.52",
                "XN y a vss vss sky130_fd_pr__nfet_01v8 w=0.65 l=0.15 sa=0.26 sb=0.26 ad=0.169 as=0.169 pd=1.82 ps=1.82", ".ends"]
    lines = [*head, ".temp 25", f"Vdd vdd 0 {vdd}", f"Vdut vdut 0 {vdd}", f"Vin n0 0 PULSE(0 {vdd} {stop * 0.1} {step * 20} {step * 20} {stop * 0.4} {stop * 0.8})"]
    for i in range(5):
        for c in range(4 if i else 1):
            lines.append(f"X{i}_{c} n{i} {f'n{i + 1}' if c == 0 else f'd{i}_{c}'} {'vdut' if i == 2 and c == 0 else 'vdd'} 0 inv")
    lines += [f"X5_{c} n5 e{c} vdd 0 inv" for c in range(4)]
    h = vdd / 2
    m = run(f"fo4_{kind}_{vdd}", lines, [f"pre_osdi {OSDI}"] * (kind == "ASAP7") + [f"tran {step} {stop * 0.9}", f"meas tran tphl trig v(n2) val={h} rise=1 targ v(n3) val={h} fall=1",
            f"meas tran tplh trig v(n2) val={h} fall=1 targ v(n3) val={h} rise=1", f"meas tran qdd integ i(vdut) from={stop * 0.1} to={stop * 0.9}"])["meas"]
    return {"tphl_ps": m["tphl"] * 1e12, "tplh_ps": m["tplh"] * 1e12, "energy_fj": -m["qdd"] * vdd * 1e15}


def write(path: Path, head: list[str], rows: list[list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([head, *rows])


def read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main(argv: list[str]) -> int:
    if not OSDI.exists() or not CARD.exists() or not program():
        print("没有装 FinFET 的模型（或者没有 ngspice），跳过。怎样准备：看 data/SOURCE.txt。别的实验都不需要它。")
        return 0
    out = DATA if argv[:1] == ["store"] else B               # store：作者重新生成 data/ 里的两张表时用
    got = [curve(*c) for c in CURVES]
    write(out / "finfet_idvg.csv", ["vg", *(f"{n}@{v}" for n, v in CURVES)], [[f"{vg:.3f}", *(f"{c[1][k]:.4e}" for c in got)] for k, vg in enumerate(got[0][0])])
    todo = [("SKY130", 1.8, 8e-9, 1e-12), ("SKY130", 1.2, 16e-9, 4e-12), ("ASAP7", 0.7, 0.8e-9, 0.1e-12), ("ASAP7", 0.5, 3e-9, 0.4e-12)]
    write(out / "fo4.csv", ["process", "vdd", "tphl_ps", "tplh_ps", "energy_fj"], [[k, v, *(f"{x:.3f}" for x in fo4(k, v, a, b).values())] for k, v, a, b in todo])
    if out == DATA:
        print("已经写进 data/")
        return 0
    worst = 0.0
    for name in ("finfet_idvg.csv", "fo4.csv"):
        for a, b in zip(read(out / name), read(DATA / name)):
            worst = max([worst] + [abs(float(a[k]) / float(b[k]) - 1) for k in a if k not in ("vg", "process", "vdd") and float(b[k])])
    print(f"重跑了 {len(CURVES)} 条曲线和 {len(todo)} 次反相器链；和 data/ 里存的相比，最大相差 {100 * worst:.2f}%")
    print("PASS  fin-live" if worst < 0.02 else "FAIL  fin-live：和存的曲线差得太多，也许模型或编译器的版本不同")
    return 0 if worst < 0.02 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
