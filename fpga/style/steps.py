"""综合器一步一步在做什么：把 synth_ice40 拆开跑，每走一步就数一数设计里有哪些单元。

    python3 steps.py tone            每一步之后的单元清单
    python3 steps.py tone --json     给网页画图用
"""
import json
import subprocess
import sys
from pathlib import Path

BUILD = Path("build")
# (从哪个标签, 到哪个标签, 这一步做什么)。标签的名字见 yosys -p "help synth_ice40"
STEPS = [("begin", "coarse", "读入，展开过程块"), ("coarse", "map_ram", "认出大件，化简"), ("map_ram", "map_ffram", "存储器 → 块 RAM"), ("map_ffram", "map_ffs", "运算 → 进位链和门"),
         ("map_ffs", "map_luts", "触发器 → SB_DFF"), ("map_luts", "", "门 → 查找表")]


def kind(cell: str) -> str:
    return "芯片上的单元" if cell.startswith("SB_") else "门" if cell.startswith("$_") else "抽象的元件"


def main() -> int:
    top = sys.argv[1]
    BUILD.mkdir(exist_ok=True)
    cmd = f"read_verilog -sv {top}.sv; "
    for i, (a, b, _) in enumerate(STEPS):
        cmd += f"synth_ice40 -device u -dsp -top {top} -run {a}:{b}; tee -q -o {BUILD}/step{i}.json stat -json; "
    p = subprocess.run(["yosys", "-q", "-p", cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(p.stdout[-2000:])
    out = []
    for i, (_, _, what) in enumerate(STEPS):
        c = json.loads((BUILD / f"step{i}.json").read_text(encoding="utf-8"))["design"]["num_cells_by_type"]
        out.append({"step": what, "cells": {k: v for k, v in sorted(c.items()) if k != "$scopeinfo"}})
    if "--json" in sys.argv:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    for i, s in enumerate(out):
        print(f"第 {i + 1} 步  {s['step']}")
        for k in ("抽象的元件", "门", "芯片上的单元"):
            hit = {c: n for c, n in s["cells"].items() if kind(c) == k}
            if hit:
                print(f"    {k}：" + "  ".join(f"{c} × {n}" for c, n in hit.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
