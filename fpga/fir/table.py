"""三种接法各用了多少、多快，排成一张表。资源由 Yosys 数；频率来自 ../pnr/results/，没有量过的写“待测”。

    python3 table.py             打印
    python3 table.py --json      给网页用
"""
from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

FORMS = {"fir_direct": "直接型", "fir_tree": "加法树", "fir_transposed": "转置型"}


def main() -> int:
    log = Path("build/sim.txt").read_text(encoding="utf-8")
    out = {}
    for name, text in FORMS.items():
        net = Path(f"build/{name}.json")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv fir_pkg.sv {name}.sv; synth_ecp5 -top {name} -json {net}"], check=True)
        cells = [c for m in json.loads(net.read_text(encoding="utf-8"))["modules"].values() if "cells" in m and m.get("attributes", {}).get("top") for c in m["cells"].values()]
        n = {t: sum(c["type"] == t for c in cells) for t in ("LUT4", "CCU2C", "TRELLIS_FF", "MULT18X18D")}
        inside = sum(1 for c in cells if c["type"] == "MULT18X18D" for k, v in c["parameters"].items() if re.match(r"REG_.*_CLK", k) and v != "NONE")
        f = Path(f"../pnr/results/{name}.json")
        fmax = [r["fmax"] for r in json.loads(f.read_text(encoding="utf-8"))["runs"].values()] if f.exists() else []
        out[name] = {"text": text, "latency": int(re.search(rf"^{name} .*延迟 (\d+) 个周期", log, re.M)[1]), "lut": n["LUT4"], "carry": 2 * n["CCU2C"], "ff": n["TRELLIS_FF"], "dsp": n["MULT18X18D"], "inside": inside, "fmax": fmax}
    if "--json" in sys.argv:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    for r in out.values():
        speed = f"{statistics.median(r['fmax']):.0f} MHz（{len(r['fmax'])} 颗种子的中位数）" if r["fmax"] else "待测"
        print(f"{r['text']}  延迟 {r['latency']} 个周期  LUT4 {r['lut']:4d}  进位 {r['carry']:3d} 位  触发器 {r['ff']:4d}  乘法块 {r['dsp']:2d}（里面的寄存器用了 {r['inside']} 组）  最高频率 {speed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
