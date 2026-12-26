#!/usr/bin/env python3
"""后端做完，报告里和“线”有关的数各用掉了上限的几成：最危险的排在最前面（make report）。只用标准库。

一半的数取自流程自己的报告（data/rv32_report.csv，从 metrics.json 和 OpenSTA 里抄出来），另一半是流程没有算的，由这一章的程序补上。
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from grid import crowded, solve
from pulse import VDD, droop, on_die
from tech import pad

DATA = Path(__file__).resolve().parent / "data"
PERIOD = 20.0
BUDGET = 0.1 * VDD                                         # 电源一共允许低 10%


def flow() -> dict[str, str]:
    with open(DATA / "rv32_report.csv") as f:
        return {r["key"]: r["value"] for r in csv.DictReader(f)}


def with_neighbours() -> float:
    """慢工艺角，窗口重叠的邻居乘 2 之后，全部的路里最差的余量（纳秒）。"""
    with open(DATA / "rv32_miller.csv") as f:
        return float(next(r["all_setup_slack_ns"] for r in csv.DictReader(f) if r["corner"].startswith("max_ss") and r["factor"] == "window"))


def items() -> list[tuple[float, str, str, str]]:
    """(用掉几成, 查什么, 现在 / 上限, 谁算的)。"""
    r = flow()
    two = [(0, 0.5), (1, 0.5)]
    top = crowded(*solve("VPWR", two))
    slew, slew_max, cap, cap_max = (float(r[k]) for k in ("worst_slew", "limit_slew", "worst_capacitance", "limit_capacitance"))
    dyn = VDD - min(droop(sum(on_die())))
    setup = PERIOD - float(r["timing__setup__ws"])
    seen, lone = PERIOD - with_neighbours(), float(r["ir__drop__worst"])
    return [
        (slew / slew_max, "最慢的一次跳变", f"{slew:.2f} / {slew_max:.2f} ns，共 {r['design__max_slew_violation__count']} 处", "流程"),
        (cap / cap_max, "时钟树的根，负载", f"{cap:.3f} / {cap_max:.3f} pF", "流程"),
        (top["via4"][0], "4 – 5 层通孔的电流", f"{top['via4'][1]:.2f} / {top['via4'][2]:.2f} mA（左右各一个入口）", "这一章"),
        (top["met5"][0], "第 5 层金属的电流", f"{top['met5'][1]:.2f} / {top['met5'][2]:.2f} mA（同上）", "这一章"),
        (seen / PERIOD, "最慢的路，算上反向的邻居", f"{seen:.2f} / {PERIOD:.0f} ns", "这一章"),
        (setup / PERIOD, "最慢的路，报告里的", f"{setup:.2f} / {PERIOD:.0f} ns", "流程"),
        (dyn / BUDGET, "电源最低的一瞬间", f"{dyn * 1e3:.0f} / {BUDGET * 1e3:.0f} mV", "这一章"),
        (lone / BUDGET, "压降，报告里的", f"{lone * 1e3:.2f} / {BUDGET * 1e3:.0f} mV", "流程"),
        (float(r["antenna__violating__nets"]), "天线", f"{r['antenna__violating__nets']} 根", "流程"),
    ]


def main() -> int:
    print(f"用掉上限的    {pad('查什么', 28)}{pad('现在 / 上限', 38)}谁算的")
    for use, what, now, who in sorted(items(), reverse=True):
        print(f"  {use * 100:4.0f}%  {pad('★' if use > 1 else '·' if use >= 0.9 else '', 6)}{pad(what, 28)}{pad(now, 38)}{who}")
    print("★ 超过上限    · 剩不到一成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
