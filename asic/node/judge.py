#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-NAME 用的就是它。

每一项都先打印算出来的数，再说合不合格；全部合格最后一行是 PASS。
"""
from __future__ import annotations

import importlib.util
import re
import sys
import time
from math import sqrt
from pathlib import Path
from random import Random

from nodes import load
from tab import table

HERE = Path(__file__).resolve().parent
ok = True


def verdict(good: bool, text: str) -> None:
    global ok
    ok &= bool(good)
    print(("  ok    " if good else "  不对  ") + text)


def module(path: Path):
    spec = importlib.util.spec_from_file_location("answer", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def honest(path: Path) -> None:
    m, rows, good = module(path), [], [True, True]
    for r in load():
        if not r["metal_pitch"]:
            continue
        a = m.half_pitch(r["metal_pitch"])
        good[0] &= abs(a - r["metal_pitch"] / 2) < 0.01
        b = None
        if r["gate_pitch"]:
            b = m.from_density(r["gate_pitch"], r["metal_pitch"])
            good[1] &= abs(b - 130 * sqrt(r["gate_pitch"] * r["metal_pitch"] / 128800)) < 0.05
        rows.append([r["process"], f"{r['name_nm']:g}", f"{a:.1f}", None if b is None else f"{b:.1f}"])
    print(table(["工艺", "它自己叫", "金属间距的一半", "按密度算"], rows))
    verdict(good[0], "half_pitch：金属间距的一半")
    verdict(good[1], "from_density：面积缩成几分之一，名字就乘它的平方根")


def drive(path: Path) -> None:
    m, rows, good = module(path), [], [True, True, True]
    for high in (272, 240, 200, 160, 140, 120, 100, 80):
        n, w, s = m.fins(high, 24), m.fin_width(high, 24, 48, 5), m.sheet_width(high, 45, 22.5, 3, 6)
        want = max(0, int((high / 24 - 3) / 2 + 1e-9))
        wide = (high - 90) / 2
        good[0] &= n == want
        good[1] &= abs(w - want * 101) < 0.01
        good[2] &= abs(s - (6 * (wide + 6) if wide > 0 else 0)) < 0.01
        rows.append([high, n, f"{w:g}", f"{s:g}"])
    print("鳍距 24，鳍高 48、厚 5；片叠 3 层，厚 6，N 和 P 之间 45，上下边各 22.5")
    print(table(["单元高 nm", "几片鳍", "鳍的栅宽 nm", "片的栅宽 nm"], rows, left=0))
    verdict(good[0] and m.fins(270, 27) == 3 and m.fins(228, 32) == 2, "fins：放得下几片（ASAP7 应当是 3，中芯 N+3 应当是 2）")
    verdict(good[1], "fin_width：片数 × 两个侧面加一个顶面")
    verdict(good[2] and abs(m.sheet_width(120, 45, 22.5, 3, 6) - 126) < 0.01, "sheet_width：层数 × 四面的周长（单元高 120 时应当是 126）")


def split(path: Path) -> None:
    fn = module(path).split

    def fine(name: str, holes: list, near: float, possible: bool) -> None:
        t = time.time()
        got = fn(list(holes), near)
        used = time.time() - t
        if not possible:
            verdict(got is None, f"{name}：两张掩膜分不开，应当返回 None" + ("" if got is None else "，你返回了一种分法"))
            return
        if got is None or len(got) != len(holes) or any(v not in (0, 1) for v in got):
            verdict(False, f"{name}：分得开，应当返回 {len(holes)} 个 0 或 1")
            return
        clash = next(((i, j) for i in range(len(holes)) for j in range(i) if got[i] == got[j]
                      and abs(holes[i][0] - holes[j][0]) < near and abs(holes[i][1] - holes[j][1]) < near
                      and (holes[i][0] - holes[j][0]) ** 2 + (holes[i][1] - holes[j][1]) ** 2 < near ** 2), None)
        verdict(clash is None and used < 5, f"{name}：{len(holes)} 个孔" + (f"，第 {clash[1]} 个和第 {clash[0]} 个离得太近，却在同一张掩膜上" if clash else f"，两张掩膜各 {got.count(0)}、{got.count(1)} 个"))
    fine("一排孔，间隔 54", [(54 * k, 0) for k in range(8)], 80, True)
    fine("两排孔，错开半格", [(54 * k + 27 * (row % 2), 70 * row) for row in range(2) for k in range(5)], 60, True)
    fine("三个孔两两太近", [(0, 0), (50, 0), (25, 43)], 80, False)
    fine("五个孔围成一圈", [(0, 0), (60, 0), (78, 57), (30, 92), (-18, 57)], 70, False)
    fine("六个孔围成一圈", [(60, 0), (30, 52), (-30, 52), (-60, 0), (-30, -52), (30, -52)], 70, True)
    rnd = Random(7)
    grid = [(64 * x + rnd.uniform(-3, 3), 64 * y + rnd.uniform(-3, 3)) for x in range(40) for y in range(40) if rnd.random() < 0.8]
    rnd.shuffle(grid)
    fine("一大片打乱次序的孔", grid, 80, True)


def repeat(path: Path) -> None:
    import wire
    text = path.read_text(encoding="utf-8")
    v = {k: float(x) for k, x in re.findall(r"^(count|size)\s*=\s*([\d.]+)", text, re.M)}
    if set(v) != {"count", "size"} or not (1 <= v["count"] <= 30 and v["count"] == int(v["count"]) and 1 <= v["size"] <= 80):
        verdict(False, "count 要是 1 – 30 的整数，size 要在 1 – 80 之间")
        return
    w = next(x for x in load("wires") if x["layer"] == "M4")
    n, s, d = int(v["count"]), v["size"], wire.driver("ASAP7")
    t = wire.chain(w["ohm_per_um"], w["ff_per_um"], 1000, d, n, s)
    print(f"  {n} 段，每段 {1000 / n:.0f} µm，反相器 {s:g} 倍大")
    verdict(t <= 430, f"延迟 {t:.0f} ps，不能超过 430 ps")
    verdict(n * s <= 45, f"中继的总大小 {n * s:g} 倍，不能超过 45 倍")


def main(argv: list[str]) -> int:
    name, folder = argv[0], argv[1] if len(argv) > 1 else "ex"
    path = next(iter((HERE / folder).glob(name + ".*")), None)
    if path is None:
        sys.exit(f"没有找到 {folder}/{name}.*")
    {"honest": honest, "drive": drive, "split": split, "repeat": repeat}[name](path)
    print(f"PASS  {name}" if ok else f"FAIL  {name}：看上面标着“不对”的几行")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
