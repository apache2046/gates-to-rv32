#!/usr/bin/env python3
"""把我们自己的芯片（变体 C）装进 U1 的那个座子：生成一个模块，名字、引脚都和 sim/parts/ice40up5k_sg48.sv 一样，里面换了一颗芯。

    python3 -B sim/own_chip.py -o build/g1c_sg48.v

板子的仿真用 Icarus，而变体 C 的处理器有几处写法 Icarus 不认，所以先请 Yosys 把整颗芯片翻译成最普通的 Verilog。
真的 SRAM 和触发器上电时是乱的：每一位不是 0 就是 1，只是不知道是哪个。仿真器却写成 x，而 x 会传染：分支预测器读到一个 x，
取指的地址跟着是 x，机器就再也起不来。所以这里给每块存储器、每个触发器都填上随机数，真的芯片就是这样醒过来的。
真的触发器看的是复位的电平，仿真器只看沿，所以一开始要让复位落一次。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

COMP = Path(__file__).resolve().parents[1]
ROOT = COMP.parent
sys.path[:0] = [str(COMP / "fpga"), str(ROOT / "tools")]
from env import tool_env  # noqa: E402
from pins import port, signals, table  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("-o", type=Path, required=True)
out = ap.parse_args().o.resolve()

files = [t.strip() for t in (COMP / "rtl/g1_c.f").read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("//")]
script = f"read_verilog -sv -defer {' '.join(files)}; hierarchy -top g1_chip; proc; opt_clean; memory_collect; write_verilog -noattr {out}"
p = subprocess.run(["yosys", "-q", "-p", script], cwd=ROOT, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
if p.returncode:
    sys.exit(p.stdout[-2000:])


def noise(m: re.Match) -> str:                               # 够宽的随机数。m[1]、m[2]：最高位、最低位
    bits = int(m[1]) - int(m[2]) + 1 if m[1] else 1
    return "{" + ", ".join(["$random"] * ((bits + 31) // 32)) + "}"


# ── 随机数。有初值的存储器（启动 ROM、字库、扫描码表）不动 ──
MEMORY = re.compile(r"^  reg (?:\[(\d+):(\d+)\] )?(\S+) \[(\d+):0\];$", re.M)
SINGLE = re.compile(r"^  reg (?:\[(\d+):(\d+)\] )?(\\\S+ |[^\s;\\]+);$", re.M)
lines, n, flops = [], 0, 0
for part in re.split(r"(?=^module )", out.read_text(encoding="utf-8"), flags=re.M):
    for m in list(MEMORY.finditer(part)):
        if re.search(rf"^\s+{re.escape(m[3])}\[\d+\] = ", part, re.M):
            continue
        n += 1
        loop = f"fill_{n} = 0; fill_{n} <= {m[4]}; fill_{n} = fill_{n} + 1"
        part = part.replace(m[0], f"{m[0]}\n  integer fill_{n};\n  initial for ({loop}) {m[3]} [fill_{n}] = {noise(m)};", 1)
    part, k = SINGLE.subn(lambda m: f"{m[0]}\n  initial {m[3]} = {noise(m)};", part)
    flops += k
    lines.append(part)

# ── 焊盘 ──
rows, w = table(), 0
w = max(len(port(r)) for r in rows)
top = ["// U1 的座子里装着我们自己的芯片。由 sim/own_chip.py 生成。24 号（VPP）、29 号（VCCPLL）里面是空的", "`timescale 1ns/1ps", "module ice40up5k_sg48 ("]
for i, r in enumerate(rows):
    top.append(f"    {'input' if r['dir'] == 'power' else 'inout'} wire {port(r)}{',' if i + 1 < len(rows) else ''}")
need = [r for r in rows if r["dir"] == "power" and r["pin"] not in ("24", "29")]
top += [");", "    wire power = " + " && ".join(f"{port(r)} === 1'b{0 if r['net'] == 'GND' else 1}" for r in need) + ";",
        "    reg  cold = 1'b1;                                    // 仿真器只看复位的沿：第 1 ns 让它落一次。那时还没有电，外面看不见",
        "    initial #1 cold = 1'b0;",
        "    wire rst_n = cold || (power && p8_creset_b === 1'b1);", "    wire done_oe;", "    assign p7_cdone = (power && done_oe !== 1'b0) ? 1'b0 : 1'bz;"]
cons = [".rst_n_i(rst_n)", ".done_oe(done_oe)"]
for r in signals():
    x, pin, d = r["net"].lower(), port(r), r["dir"]
    if d in ("in", "io") or r["group"] == "ps2":
        cons.append(f".{x}_i({pin})")
    if d == "od":
        top += [f"    wire {x}_oe;", f"    assign {pin} = (power && {x}_oe) ? 1'b0 : 1'bz;"]
        cons.append(f".{x}_oe({x}_oe)")
    elif d == "io" or x in ("qspi_sck", "flash_cs_n", "psram_cs_n"):
        top += [f"    wire {x}_o, {x}_oe;", f"    assign {pin} = (power && {x}_oe) ? {x}_o : 1'bz;"]
        cons += [f".{x}_o({x}_o)", f".{x}_oe({x}_oe)"]
    elif d == "out":
        top += [f"    wire {x}_o;", f"    assign {pin} = power ? {x}_o : 1'bz;"]
        cons.append(f".{x}_o({x}_o)")
top.append("    g1_chip u_chip (\n        " + ",\n        ".join(", ".join(cons[i:i + 4]) for i in range(0, len(cons), 4)) + "\n    );\nendmodule\n")
out.write_text("\n".join(top) + "\n" + "".join(lines), encoding="utf-8")
print(f"{out.name}：{len(files)} 个源文件；{n} 块存储器、{flops} 个寄存器填了随机数")
