"""量一量整台计算器放进 iCE40 有多大：用掉多少查找表和进位单元，各块占多少，最长的一条路经过哪几块。

    python3 size.py 顶层模块 文件 文件 …

一个查找表、一个进位单元都算一级。每个模块单独综合，所以各块加起来正好是总数；
真的放进芯片时，工具还会在块与块之间再化简一遍，通常会更小一点。
"""
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from itertools import groupby
from pathlib import Path

top, files = sys.argv[1], " ".join(sys.argv[2:])
with tempfile.TemporaryDirectory() as tmp:
    net = Path(tmp) / "net.json"
    r = subprocess.run(["yosys", "-p", f"read_verilog -sv {files}; synth_ice40 -top {top} -noflatten; write_json {net}; flatten; ltp -noff"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        sys.exit(r.stdout[-800:])
    modules = {name: {k: c["type"] for k, c in m["cells"].items()} for name, m in json.loads(net.read_text())["modules"].items()}

copies = Counter()                                      # 每个模块一共例化了几份


def visit(module: str) -> None:
    copies[module] += 1
    for kind in modules[module].values():
        if kind in modules and kind not in ("SB_LUT4", "SB_CARRY"):
            visit(kind)


def block_of(cell: str) -> str:
    """展平以后的名字 u_arith.xxx 属于哪一个模块：沿着例化的名字一层一层往下找。"""
    module = top
    while True:
        for name, kind in modules[module].items():
            if kind in copies and cell.startswith(name + "."):
                module, cell = kind, cell[len(name) + 1:]
                break
        else:
            return module


visit(top)
total = Counter()
for module, n in copies.items():
    for kind in modules[module].values():
        total[kind] += n
print(f"  查找表 {total['SB_LUT4']} 个，进位单元 {total['SB_CARRY']} 个")
rows = []
for module, n in copies.items():
    one = sum(kind == "SB_LUT4" for kind in modules[module].values())
    if one:
        rows.append((one * n, module, f"   {n} 份，每份 {one} 个" if n > 1 else ""))
if len(copies) > 1:
    for luts, module, note in sorted(rows, reverse=True):
        print(f"    {module:12s} {luts:5d}{note}")

path = r.stdout[r.stdout.rindex("Longest topological path"):]
steps = [block_of(cell) for cell in re.findall(r"\(via (\S+)\)$", path, re.M)]
route = "，".join(f"{b} {len(list(g))}" for b, g in groupby(steps))
print(f"  最长的一条路 {len(steps)} 级" + (f"，依次经过：{route}" if len(copies) > 1 and steps else ""))
