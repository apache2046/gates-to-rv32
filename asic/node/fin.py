#!/usr/bin/env python3
"""一片鳍和一只平面管，用同一把尺子量。

    make fin          阈值、斜率、DIBL、电流：ASAP7 的鳍（data/ 里存好的曲线）对 SKY130 的平面管（当场仿真）
    make fin-flavour  同一片鳍，三种阈值：快一点，漏得多得多

ASAP7 是预测工艺：曲线来自按“7 纳米”的样子编出来的晶体管模型，不是量出来的。
一片鳍高 32 nm、厚 6.5 nm，两个侧面加上顶面都是沟道，所以栅宽是 2 × 32 + 6.5 = 70.5 nm；
它在版图上只占一个鳍距，27 nm。
"""
from __future__ import annotations

import csv
import json
import sys

from curves import at, numbers
from ng import HERE
from tab import table

HIGH, THICK, PITCH, GATE = 32.0, 6.5, 27.0, 21.0            # 鳍高、鳍厚、鳍距、栅长，纳米
WIDTH = 2 * HIGH + THICK                                    # 一片鳍的栅宽，纳米


def stored() -> dict[str, list[float]]:
    with (HERE / "data" / "finfet_idvg.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {k: [float(r[k]) for r in rows] for k in rows[0]}


def fins() -> dict[str, dict]:
    d = stored()
    out = {}
    for kind, name in (("nmos_rvt", "ASAP7 N 鳍"), ("pmos_rvt", "ASAP7 P 鳍")):
        m = numbers(d["vg"], d[f"{kind}@0.05"], d[f"{kind}@0.7"], 0.05, 0.7, WIDTH / GATE)
        out[name] = {**m, "vdd": 0.7, "gate_um": WIDTH / 1000, "floor_um": PITCH / 1000}
    return out


def planes() -> dict[str, dict]:
    """标准单元 inv_1 里的两只管子，和“晶体管级仿真”一章量的是同样的尺寸。"""
    from short import sweep                                 # 只有这里要 ngspice 和 SKY130 的模型
    out = {}
    for kind, name, wide in (("nfet_01v8", "SKY130 N 管", 0.65), ("pfet_01v8_hvt", "SKY130 P 管", 1.0)):
        m = numbers(*sweep(0.15, kind, wide), 0.05, 1.8, wide / 0.15)
        out[name] = {**m, "vdd": 1.8, "gate_um": wide, "floor_um": wide}
    return out


def main(argv: list[str]) -> int:
    if argv[:1] == ["flavour"]:
        d, unit = stored(), 1e-7 * WIDTH / GATE
        base = d["nmos_rvt@0.7"]
        rows = [[name, f"{at(d['vg'], d[k], unit):.3f}", f"{d[k][-1] * 1e6:.1f}", f"{d[k][-1] / base[-1]:.2f}", f"{d[k][0] * 1e12:.0f}", f"{d[k][0] / base[0]:.0f}"]
                for name, k in (("常规 RVT", "nmos_rvt@0.7"), ("低 LVT", "nmos_lvt@0.7"), ("超低 SLVT", "nmos_slvt@0.7"))]
        print("ASAP7 的 N 鳍，一片，漏压 0.7 V，25 °C（预测工艺）")
        print(table(["阈值", "阈值 V", "导通 µA", "倍数", "关断 pA", "倍数"], rows))
        return 0
    got = {**planes(), **fins()}
    if argv[:1] == ["json"]:                                # 给网页上的图用：两条曲线，都折成每微米栅宽，再加各自的斜率
        from short import sweep
        vg, _, high = sweep(0.15)
        d = stored()
        out = {"SKY130": [vg[::4], [i / 0.65 for i in high[::4]], got["SKY130 N 管"]["slope"]],
               "ASAP7": [d["vg"][::2], [i / WIDTH * 1000 for i in d["nmos_rvt@0.7"][::2]], got["ASAP7 N 鳍"]["slope"]]}
        print(json.dumps(out))
        return 0
    print("25 °C，典型工艺角。ASAP7 是预测工艺，没有工厂能制造它")
    rows = []
    for n in ("SKY130 N 管", "ASAP7 N 鳍", "ASAP7 P 鳍"):
        m = got[n]
        rows.append([n, m["vdd"], f"{m['vt_high']:.2f}", f"{m['slope']:.0f}", f"{m['dibl']:.0f}", f"{m['ion'] * 1e6 / m['gate_um']:.0f}", f"{m['ion'] * 1e6 / m['floor_um']:,.0f}",
                     f"{m['ioff'] * 1e12 / m['gate_um']:.2g}" if m["ioff"] < 1e-12 else f"{m['ioff'] * 1e12 / m['gate_um']:.0f}"])
    print(table(["管子", "电源 V", "阈值 V", "斜率 mV", "DIBL mV/V", "每 µm 栅宽 µA", "每 µm 地面 µA", "关断 pA/µm"], rows))
    a, b = (got[f"{k} P {x}"]["ion"] / got[f"{k} P {x}"]["gate_um"] / (got[f"{k} N {x}"]["ion"] / got[f"{k} N {x}"]["gate_um"]) for k, x in (("SKY130", "管"), ("ASAP7", "鳍")))
    print(f"同样的栅宽，P 的电流是 N 的几成：SKY130 {a:.0%}，ASAP7 {b:.0%}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
