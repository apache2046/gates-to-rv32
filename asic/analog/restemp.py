#!/usr/bin/env python3
"""两种多晶硅电阻，冷和热的时候差多少：ngspice 算的，和模型文件里的公式对一遍（make res-temp）。

每种电阻量两遍，只换电阻那一个模型文件：
    原样    厂家的 models_resistors.spice。2000 欧那种，阻值写成带 v() 的式子，ngspice 47 会把 .model 里的 tc1、tc2 丢掉，不报错
    改过    resistors_fixed.spice，tools/setup_spice.py 生成的，把同一组系数写进了式子。这一章的电路用的都是它
公式：阻值 = 25 度时的阻值 × (1 + tc1 × (温度 - tnom) + tc2 × (温度 - tnom)²) ÷ 25 度时的同一个式子；两头接触的那一小段系数不同，分开算。
"""
from __future__ import annotations

import re
import sys

from anlib import B, MODELS, need_models, parallel, run

KIT = "models/combined_models/continuous/models_resistors.spice"
TEMPS = (-40, 0, 25, 85, 125)
PARTS = (("res_high_po", 1.0, 32), ("res_xhigh_po", 0.35, 300))                 # 名字，宽，长：带隙基准里的 R1，复位电路里的 XR1


def ohms(job: tuple[str, float, float, bool]) -> list[float]:
    """一只电阻两端加 1 V，在五个温度下各量一次。"""
    part, w, l, as_shipped = job
    text = re.sub(r'\.include "', '.include "../../../.tools/pdk/sky130_spice/', (MODELS / "analog_tt.spice").read_text(encoding="utf-8"))
    if as_shipped:
        text = text.replace("resistors_fixed.spice", KIT)
    name = f"res_{part}_{'kit' if as_shipped else 'fixed'}"
    (B / f"{name}_models.spice").write_text(text, encoding="utf-8")
    steps = [x for t in TEMPS for x in (f"set temp = {t}", "op", 'echo "ROW $&i(v1)"')]
    deck = [f"* {name}", f'.include "build/{name}_models.spice"', "V1 a 0 1", f"XR a 0 0 sky130_fd_pr__{part} w={w} l={l}", ".control", *steps, ".endc", ".end", ""]
    return [-1 / x[0] for x in run("\n".join(deck), name).rows("ROW")]


def formula(part: str, w: float, l: float) -> list[float]:
    """照模型文件手算：中间一段加两头，各用各的系数。返回每个温度的阻值。"""
    def f(t, tc1, tc2, tnom):
        return 1 + tc1 * (t - tnom) + tc2 * (t - tnom) ** 2
    if part == "res_high_po":
        return [325 * (l + 0.247) / (w - 0.001) * f(t, 0.514e-3, 0.122e-5, 30) + 345.8312 / (w - 0.001 + 0.1558) for t in TEMPS]
    x = w - 0.056 - 0.0672 * (0.69 - w)
    return [2000 * (l - 0.0592) / x * f(t, -2.47e-3, 2.7e-6, 25) + 2 * 188.2 / (x + 1.41) * f(t, -4.3e-4, -1.3e-5, 25) for t in TEMPS]


def main() -> int:
    need_models()
    B.mkdir(exist_ok=True)
    got = parallel(ohms, [(*p, shipped) for p in PARTS for shipped in (True, False)])
    print("比 25 °C 时大（+）或小（-）百分之几")
    print("  温度 °C                " + "".join(f"{t:>9}" for t in TEMPS))
    ok = True
    for k, part in enumerate(PARTS):
        want = formula(*part)
        rows = {"厂家的文件原样": got[2 * k], "改过的": got[2 * k + 1], "按文件里的公式": want}
        print(f"  {part[0]}，25 °C 时 {rows['改过的'][2] / 1000:.1f} kΩ")
        for name, r in rows.items():
            pad = " " * (18 - 2 * len(name))
            print(f"    {name}{pad}   " + "".join(f"{y:+9.1f}" if abs(y) >= 0.05 else "        0" for y in (100 * (x / r[2] - 1) for x in r)))
        ok &= all(abs(a / rows["改过的"][2] - b / want[2]) < 1e-3 for a, b in zip(rows["改过的"], want))
    print("PASS  改过的和公式相差不到 0.1%" if ok else "FAIL  改过的和公式对不上")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
