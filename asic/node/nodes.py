#!/usr/bin/env python3
"""名字里的“纳米”和真正的尺寸。数据在 data/nodes.csv 和 data/irds.csv，每一格的出处在 data/SOURCE.txt。

    make nodes            十二种工艺：名字，和真正的尺寸
    make nodes-area       名字说该小多少，两个间距说真的小了多少
    make nodes-sram       最小的 SRAM 位元，一代一代；逻辑单元越压越矮，它有没有跟上
    make nodes-plan       行业路线图（IRDS 2024）打算怎样往下走

短横表示我们没有查到可靠的数，不等于厂家没有公布。
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from tab import table

HERE = Path(__file__).resolve().parent
TEXT = ("process", "device", "source", "label", "size_name", "layer")


def load(name: str = "nodes") -> list[dict]:
    """一行一个字典；数字转成 float，空格转成 None。"""
    with (HERE / "data" / f"{name}.csv").open(encoding="utf-8") as f:
        return [{k: (v or None) if k in TEXT else (float(v) if v else None) for k, v in r.items()} for r in csv.DictReader(f)]


def fmt(v: float | None) -> str | None:
    return None if v is None else f"{v:g}"


def show() -> None:
    keys = ("name_nm", "gate_pitch", "metal_pitch", "cell_high", "fin_pitch", "fin_high", "fin_wide", "gate_len")
    rows = [[r["process"], fmt(r["year"]), r["device"], *(fmt(r[k]) for k in keys)] for r in load()]
    print("单位都是 nm，短横是我们没有查到可靠的数。ASAP7 是预测工艺，没有工厂照它生产")
    print(table(["工艺", "年份", "晶体管", "名字", "栅距", "金属间距", "单元高", "鳍距", "鳍高", "鳍厚", "栅长"], rows))


def ratio(a: dict, b: dict) -> tuple[float, float]:
    """从 a 到 b：(名字之比的平方, 栅距 × 金属间距之比)。"""
    return (a["name_nm"] / b["name_nm"]) ** 2, a["gate_pitch"] * a["metal_pitch"] / b["gate_pitch"] / b["metal_pitch"]


def show_area() -> None:
    have = [r for r in load() if r["gate_pitch"] and r["metal_pitch"]]
    base, rows = have[0], []
    for r in have:
        name, real = ratio(base, r)
        rows.append([r["process"], fmt(r["name_nm"]), f"G{r['gate_pitch']:g}M{r['metal_pitch']:g}", f"{r['metal_pitch'] / 2:g}", f"{name:,.0f}", f"{real:,.0f}", f"{name / real:.1f}"])
    print("密度是 SKY130 的几倍。名字算的：名字之比的平方；尺寸算的：栅距 × 金属间距之比")
    print(table(["工艺", "名字", "按尺寸写的名字", "金属间距的一半", "名字算的", "尺寸算的", "夸大了几倍"], rows))
    print("18A 的电源线在背面，正面的金属可以放松，单元反而更矮（160 nm），这把尺子量它要吃亏")


def show_sram() -> None:
    rows, last = [], None
    for r in load():
        a, whole = r["sram_um2"], r["sram_array"]
        if a:
            rows.append([r["process"], fmt(r["year"]), fmt(r["cell_high"]), fmt(r["sram_high"]), fmt(a), f"{last / a:.2f}" if last else None,
                         f"{1 / a:,.1f}", fmt(whole), f"{100 * whole * a:.0f}%" if whole else None])
            last = a
    print("最小的六管位元。最后三列是每平方毫米几百万位：只摆位元，连外围电路一起，位元占了几成")
    print(table(["工艺", "年份", "逻辑单元高", "位元高 nm", "位元 µm²", "比上一行小几倍", "只摆位元", "整块阵列", "占几成"], rows))


def show_plan() -> None:
    rows = [[fmt(r["year"]), r["label"], r["size_name"], r["device"], fmt(r["gate_len"]), fmt(r["cell_high"]), f"{r['vdd']:.2f}", f"{r['sram_um2']:.4f}", fmt(r["masks"])] for r in load("irds")]
    print("IRDS 2024 的计划（不是产品）。片：环栅的硅片；叠：N 管和 P 管上下叠起来")
    print(table(["年份", "标签", "按尺寸写的名字", "晶体管", "栅长", "单元高", "电源 V", "SRAM µm²", "掩膜数"], rows, left=4))


def main(argv: list[str]) -> int:
    job = {"": show, "area": show_area, "sram": show_sram, "plan": show_plan}.get(argv[0] if argv else "")
    if job is None:
        sys.exit(__doc__.split("\n\n短横")[0])
    job()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
