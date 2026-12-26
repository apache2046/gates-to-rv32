#!/usr/bin/env python3
"""同一个处理器核，用四种工艺库各综合一次，比面积和速度。

    make core                      五级流水线 core_trap，图省面积
    make core RECIPE=speed         同一个核，图快
    make core-why                  SKY130 和 ASAP7 的面积差了几十倍，这个倍数由哪几项乘出来
    python3 -B core.py area --design core_sys      换一个设计，名字登记在 asic/designs.txt

综合用的是课程自己的 tools/asic.py，和“综合到标准单元”一章完全一样；这里只多登记了一种库（asap7.py）。
两件事要一直记着：ASAP7 是预测工艺，没有工厂能制造它；四行都只有单元，没有连线，所以频率都是够不着的上限。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import asap7  # noqa: F401    登记第四种库
import asic
import libview
import pdks
from tab import table

HERE = Path(__file__).resolve().parent
TABLE = HERE.parent / "designs.txt"
asic.ASIC, asic.OUT = HERE, HERE / "build"                 # 中间文件放在本目录的 build/ 里，不和 asic/build 混在一起
libview.CACHE = HERE / "build" / "libcache"
ORDER = ["sky130", "ihp", "ics55", "asap7"]
NAME = {"sky130": "SKY130", "ihp": "SG13G2", "ics55": "ICsprout55", "asap7": "ASAP7"}
TARGET = {"asap7": 100}                                     # 目标延迟，皮秒：都定得够不着，让工具一直往快里做
SITE = {"sky130": (460, 2720), "asap7": (54, 270)}          # 栅距和单元高，纳米：LEF 里的 SITE


def synth(design: str, pdk: str, recipe: str) -> dict | None:
    """综合一次。没有装这种库时返回 None。"""
    if not pdks.installed(pdks.get(pdk)):
        return None
    a = argparse.Namespace(pdk=pdk, corner="tt", recipe=recipe, target=TARGET.get(pdk, 1000), adder=None, icg=False, enflop=False, only=None, set=None, netlist=True)
    return asic.Job(asic.designs(TABLE)[design], a).run()


def cell_area(pdk: str, short: str) -> float:
    p = pdks.get(pdk)
    return next(c["area"] for c in libview.load(pdks.corner_file(p, "tt"))["cells"] if c["short"] == short)


def every(design: str, recipe: str) -> dict[str, dict]:
    out = {}
    for k in ORDER:
        s = synth(design, k, recipe)
        if s is None:
            print(f"{NAME[k]} 没有装，跳过：{pdks.get(k)['setup']}")
        else:
            out[k] = s
    return out


def show(design: str, recipe: str) -> None:
    got = every(design, recipe)
    print(f"{design}，配方 {recipe}，典型工艺角，只有单元、没有连线")
    print(table(["工艺", "面积 µm²", "单元", "触发器", "千门 GE", "最高频率 MHz"],
                [[NAME[k], f"{s['area']:,.0f}", f"{s['n_cells']:,}", f"{s['n_ff']:,}", f"{s['kge']:.1f}", f"{s['fmax_mhz']:,.0f}"] for k, s in got.items()]))
    if "sky130" in got and "asap7" in got:
        a, b = got["sky130"], got["asap7"]
        print(f"ASAP7 比 SKY130：面积是 1/{a['area'] / b['area']:.1f}，频率是 {b['fmax_mhz'] / a['fmax_mhz']:.1f} 倍。ASAP7 是预测工艺，没有工厂能制造它")


def why() -> None:
    """面积之比拆成四个因子，乘回去要和综合出来的一样。"""
    a, b = synth("core_trap", "sky130", "area"), synth("core_trap", "asap7", "area")
    if not a or not b:
        sys.exit("要先装好 SKY130 和 ASAP7 两种库：python3 tools/setup.py --pdk --asap7")
    (ga, ha), (gb, hb) = SITE["sky130"], SITE["asap7"]
    wa = cell_area("sky130", "nand2_1") * 1e6 / ga / ha                    # 一个二输入与非门占几个栅距
    wb = cell_area("asap7", "NAND2xp5") * 1e6 / gb / hb
    parts = [("栅距", f"{ga} nm", f"{gb} nm", ga / gb), ("单元高", f"{ha} nm", f"{hb} nm", ha / hb),
             ("一个与非门的宽", f"{wa:.0f} 个栅距", f"{wb:.0f} 个栅距", wa / wb), ("用掉的门", f"{a['kge']:.1f} 千门", f"{b['kge']:.1f} 千门", a["kge"] / b["kge"])]
    print(table(["", "SKY130", "ASAP7", "倍数"], [[n, x, y, f"{r:.2f}"] for n, x, y, r in parts]))
    total = 1.0
    for *_, r in parts:
        total *= r
    print(f"四项乘起来 {total:.1f}；综合出来的面积 {a['area']:,.0f} ÷ {b['area']:,.0f} = {a['area'] / b['area']:.1f}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["area", "speed", "why", "json"])
    ap.add_argument("--design", default="core_trap")
    o = ap.parse_args()
    if o.what == "why":
        why()
    elif o.what == "json":                                                  # 给网页上的图用：四种工艺、两种配方
        keep = ("area", "n_cells", "n_ff", "kge", "fmax_mhz", "period_ps", "levels")
        print(json.dumps({r: {k: {x: s[x] for x in keep} for k, s in every(o.design, r).items()} for r in ("area", "speed")}))
    else:
        show(o.design, o.what)
    return 0


if __name__ == "__main__":
    sys.exit(main())
