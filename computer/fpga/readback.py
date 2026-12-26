#!/usr/bin/env python3
"""把位流读回来，变回电路，再套上 g1_chip 的端口：整台机器的仿真（sim/）就能拿它当芯片用。

    python3 -B fpga/readback.py build/g1.bin build/g1.pcf -o build/g1_back.v
    --flip      每一块有内容的 RAM，第一个字改错一位：启动 ROM 的第一条指令就错了，机器应当起不来。用来检查测试台

IceStorm 的 icebox_vlog 把配置位变成 Verilog：查找表是表达式，触发器是 always 块，块 RAM 是 SB_RAM40_4K。
它不认识 UP5K 的四块大 RAM（SPRAM），可是 IceStorm 的数据库里有：哪个地方的哪根线接到大 RAM 的哪只脚（spram_db）。
这里照着数据库把它们补回去。引脚是 oe ? 值 : 1'bz 的样子，拆成 x_o 和 x_oe。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "tools"), str(HERE.parents[1] / "fpga/cell")]
from env import tool_env  # noqa: E402
from pins import signals  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("bits", type=Path)
ap.add_argument("pcf", type=Path)
ap.add_argument("-o", type=Path, required=True)
ap.add_argument("--flip", action="store_true")
a = ap.parse_args()


def tool(*cmd: str) -> str:
    p = subprocess.run(cmd, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        sys.exit(f"{cmd[0]} 失败：{p.stderr[-1500:]}")
    return p.stdout


asc = a.o.with_suffix(".asc")
tool("iceunpack", str(a.bits), str(asc))
text = tool("icebox_vlog", "-p", str(a.pcf), str(asc))                       # 不加 -s：每个网络后面有注释，列出它经过的地方

# ── 每个地方（列，行，线名）属于哪个网络 ──
where: dict[tuple[int, int, str], str] = {}
net = None
for line in text.splitlines():
    m = re.match(r"(?:wire|reg) (\w+)(?: = 0)?;$", line)
    if m:
        net = m[1]
        continue
    m = re.match(r"// \((\d+), (\d+), '([^']+)'\)$", line)
    if m and net:
        where[int(m[1]), int(m[2]), m[3]] = net
    elif line.strip():
        net = None

# ── 四块大 RAM ──
import os  # noqa: E402
os.environ["PATH"] = tool_env()["PATH"]
from show import icebox  # noqa: E402
lib = icebox()
ic = lib.iceconfig()
ic.read_file(str(asc))
rams = []
for key, pins in sorted(lib.spram_db["5k"].items()):
    x, y, bit = pins["SPRAM_EN"]
    config = lib.tileconfig(ic.tile(x, y))
    if not any(e[1] == "IpConfig" and e[2] == bit and config.match(e[0]) for e in ic.tile_db(x, y)):
        continue

    def pin(name: str) -> str:
        return where.get(pins[name], "1'b0")                                 # 没有接线的输入是 0

    def bus(name: str, n: int) -> str:
        return "{" + ", ".join(pin(f"{name}_{i}") for i in range(n - 1, -1, -1)) + "}"

    out, wires = f"spram_{key[0]}_{key[1]}_{key[2]}", []
    for i in range(16):
        n = where.get(pins[f"DATAOUT_{i}"])
        if n:
            wires.append(f"assign {n} = {out}[{i}];")
    rams.append(f"wire [15:0] {out};\nSB_SPRAM256KA u_{out} (\n    .ADDRESS({bus('ADDRESS', 14)}), .DATAIN({bus('DATAIN', 16)}), .MASKWREN({bus('MASKWREN', 4)}),\n"
                f"    .WREN({pin('WREN')}), .CHIPSELECT({pin('CHIPSELECT')}), .CLOCK({pin('CLOCK')}), .STANDBY({pin('STANDBY')}), .SLEEP({pin('SLEEP')}), .POWEROFF({pin('POWEROFF')}), .DATAOUT({out})\n);\n"
                + " ".join(wires))

# ── 换上 g1_chip 的端口 ──
body = "\n".join(t for t in text.split(");\n", 1)[1].splitlines() if t.strip() and not t.startswith("//"))
body = body[:body.rindex("endmodule")]
ports, inside = ["input rst_n_i", "output done_oe"], ["assign done_oe = 1'b0;"]
for r in signals():
    n, p, d = r["net"], r["net"].lower(), r["dir"]
    body, dropped = re.subn(rf"^wire {n};\n", "", body, flags=re.M)
    if d in ("in", "io") or r["group"] == "ps2":
        ports.append(f"input {p}_i")
        inside.append(f"wire {n} = {p}_i;")
    z = re.search(rf"^assign {n} = (.+) \? (.+) : 1'bz;\n", body, re.M)
    if z:
        body = body.replace(z[0], "")
        ports.append(f"output {p}_oe")
        if d == "od":
            inside.append(f"assign {p}_oe = {z[1]} && !{z[2]};")               # 开漏：只有拉低才算
        else:
            ports.append(f"output {p}_o")
            inside += [f"assign {p}_oe = {z[1]};", f"assign {p}_o = {z[2]};"]
    elif d == "out":
        ports.append(f"output {p}_o")
        inside += ([f"wire {n};"] if dropped else []) + [f"assign {p}_o = {n};"]
    elif d != "in":
        sys.exit(f"网表里找不到 {n} 的输出")
if a.flip:
    body, n = re.subn(r"(\.INIT_0\(256'h[0-9a-f]*)([0-9a-f])\)", lambda m: f"{m[1]}{int(m[2], 16) ^ 1:x})", body)
    print(f"改错了 {n} 块 RAM 的第一个字")
a.o.write_text("// 由 fpga/readback.py 从位流读回来的网表\nmodule g1_chip (\n    " + ",\n    ".join(ports) + "\n);\n" + "\n".join(inside) + "\n"
               + body + "\n" + "\n".join(rams) + "\nendmodule\n", encoding="utf-8")
count = {what: len(re.findall(rf"^/\*[^*]*\*/ {what}", body, re.M)) for what in ("assign", "always")}
small = len(re.findall(r"^SB_RAM40_4K", body, re.M))
print(f"{a.o}：{count['assign'] + count['always']} 个逻辑单元，其中 {count['always']} 个用到触发器；"
      f"{small} 块 4 千位的 RAM，{len(rams)} 块大 RAM")
