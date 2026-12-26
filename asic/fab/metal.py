#!/usr/bin/env python3
"""从公开的厚度和薄层电阻，推断两个开源工艺的连线是什么金属。

    python3 -B metal.py

一片正方形的薄膜，从左边流到右边，电阻只和厚度有关，和正方形多大没有关系：R = 电阻率 / 厚度。
工艺文档给出每层的 R（欧姆每方，Ω/□）和厚度，乘起来就是电阻率，而电阻率是材料自己的性质。
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
COPPER, ALUMINIUM = 1.7, 2.8                                          # 纯金属，µΩ·cm；来源见 data/SOURCE.txt
WIRES = {"stack_sky130.csv": ("SKY130", ["li1", "met1", "met2", "met3", "met4", "met5"]), "stack_sg13g2.csv": ("IHP SG13G2", ["Metal1", "Metal2", "Metal5", "TopMetal1", "TopMetal2"])}


def layers(name: str) -> list[tuple[str, float, float, float]]:
    """[(层, 厚度 µm, 薄层电阻 Ω/□, 最小线宽 µm)]"""
    out = []
    with open(DATA / name, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["layer"] in WIRES[name][1]:
                out.append((r["layer"], float(r["thickness_um"]), float(re.match(r"([\d.]+) ohm/sq", r["resistance"])[1]), float(r["min_width_um"])))
    return out


def resistivity(thick_um: float, sheet: float) -> float:
    """µΩ·cm。1 µm = 1e-4 cm，1 Ω = 1e6 µΩ，所以乘 100。"""
    return sheet * thick_um * 100


def guess(rho: float) -> str:
    return "铜" if rho < (COPPER + ALUMINIUM) / 2 else "铝合金" if rho < 6 else "不是铝也不是铜"


def main() -> None:
    print(f"纯铜 {COPPER} µΩ·cm，纯铝约 {ALUMINIUM} µΩ·cm")
    for name, (title, _) in WIRES.items():
        print(f"\n{title}\n层          厚 µm   Ω/□     µΩ·cm   最细的线 1 mm 长")
        for layer, thick, sheet, width in layers(name):
            rho = resistivity(thick, sheet)
            print(f"{layer:<10}{thick:7.3f}{sheet:8.3f}{rho:9.1f}{sheet * 1000 / width:12.0f} Ω   {guess(rho)}")
    _, thick, sheet, _ = layers("stack_sky130.csv")[1]
    print(f"\nmet1 要是铜的，薄层电阻应当是 {COPPER / thick / 100:.3f} Ω/□，实际是 {sheet:.3f}")


if __name__ == "__main__":
    main()
