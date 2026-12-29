"""硅片上量到的四根金属线，和两份文件算出来的比。只用标准库，数据在 data/metal_lines.csv。

    python3 measured.py             四根线各多少欧姆；照 LEF 算、照“比画的窄 0.039 µm”算，各是多少
    python3 measured.py solve       不信任何文件：从一宽一窄两根线，解出每方块电阻和“窄了多少”

四线法：两个引脚送电流，另外两个引脚只量电压。量电压的引脚几乎没有电流，探针和引线的电阻就不会混进来。
"""
from __future__ import annotations

import csv
import sys

from kit import DATA, table
from wire import layer


def slope(x: list[float], y: list[float]) -> float:
    """最小二乘直线的斜率。"""
    mx, my = sum(x) / len(x), sum(y) / len(y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)


def lines() -> list[dict]:
    """[{layer, w, l, i: […], v: […], ohm}]"""
    out: dict = {}
    for r in csv.DictReader(open(DATA / "metal_lines.csv")):
        q = out.setdefault((r["layer"], float(r["width_um"]), float(r["length_um"])), ([], []))
        q[0].append((float(r["i_high_A"]) - float(r["i_low_A"])) / 2)     # 两头的电流一进一出，取平均
        q[1].append(float(r["sense_high_V"]) - float(r["sense_low_V"]))
    return [{"layer": k[0], "w": k[1], "l": k[2], "i": i, "v": v, "ohm": abs(slope(i, v))} for k, (i, v) in out.items()]


def cmd_table() -> None:
    rows = []
    for q in lines():
        _, sq, less = layer(q["layer"])
        mid = [k for k, i in enumerate(q["i"]) if abs(i) < 3e-4]          # 电流小的那一段，看有没有因为发热而变大
        small = abs(slope([q["i"][k] for k in mid], [q["v"][k] for k in mid]))
        rows.append([q["layer"], f"{q['w']:g}", f"{q['l']:g}", f"{q['ohm']:.1f}", f"{small:.1f}", f"{sq * q['l'] / q['w']:.1f}", f"{sq * q['l'] / (q['w'] - less):.1f}"])
    print(table(["层", "文档写的宽 µm", "长 µm", "量到 Ω", "只用小电流", "照 LEF 算", "照窄 0.039 算"], rows))


def cmd_solve() -> None:
    """R = 每方块 × 长 ÷（宽 − 窄掉的）。两根线，两个方程，两个未知数。"""
    every = lines()
    for name in ("met1", "met2"):
        thin, wide = sorted((q for q in every if q["layer"] == name), key=lambda q: q["w"])
        ratio = (thin["l"] / thin["ohm"]) / (wide["l"] / wide["ohm"])    # （细线实际的宽）÷（宽线实际的宽）
        less = (thin["w"] - ratio * wide["w"]) / (1 - ratio)
        sq = wide["ohm"] * (wide["w"] - less) / wide["l"]
        print(f"{name}：每方块 {sq:.4f} Ω，比文档写的窄 {less:.3f} µm，细线通电的宽度 {thin['w'] - less:.3f} µm")


if __name__ == "__main__":
    a = sys.argv[1:] or ["table"]
    if a[0] not in ("table", "solve"):
        sys.exit(__doc__)
    {"table": cmd_table, "solve": cmd_solve}[a[0]]()
