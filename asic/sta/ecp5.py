#!/usr/bin/env python3
"""同一份 RTL 放进一块 FPGA（ECP5-85），看最慢的路是哪一条，好和标准单元上的比。

    python3 ecp5.py core_trap [--seed 1] [--json]

处理器的端口有两百多个，所以用引脚最多的封装；存储器都在外面。设计登记在 designs.txt 里。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "tools")]
import asic  # noqa: E402
from env import tool_env  # noqa: E402
from netgraph import ALIAS, INSN  # noqa: E402
from svstruct import Structs  # noqa: E402


def sh(cmd: list[str]) -> str:
    r = subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env(), stdin=subprocess.DEVNULL)
    if r.returncode:
        sys.exit(r.stdout[-1200:])
    return r.stdout


def main(argv: list[str]) -> int:
    name, seed = argv[0], argv[argv.index("--seed") + 1] if "--seed" in argv else "1"
    d = asic.designs(HERE / "designs.txt")[name]
    files, js = d.paths("sky130"), HERE / f"build/{name}_ecp5.json"
    js.parent.mkdir(exist_ok=True)
    sh(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(d.defs)} {' '.join(map(str, files))}; synth_ecp5 -top {d.top} -json {js}"])
    log = sh(["nextpnr-ecp5", "--85k", "--package", "CABGA756", "--speed", "6", "--lpf-allow-unconstrained", "--freq", "100", "--timing-allow-fail", "--json", str(js), "--seed", seed])
    mhz = float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", log)[-1])
    part = log[log.rindex("Critical path report for clock"):]
    part = part[:part.index("ns logic")]
    names = Structs(files)

    def reg(cell: str) -> str:
        """dut.mem_wb_TRELLIS_FF_Q_381 这类名字里没有位号，能认出是哪个寄存器就够了"""
        s = re.sub(r"_(?:TRELLIS|LUT4|PFUMX|L6MUX|CCU2C|DP16).*$", "", cell)
        return ALIAS.get(s, re.sub(r"^dut\.", "", s))

    src = re.findall(r"Source (\S+)", part)
    snk = re.findall(r"Sink (\S+)", part)
    nets = [names.decode(n) for n in re.findall(r"Net (\S+)", part)]
    m = re.match(r"(id_ex|ex_mem|mem_wb)(?:\.ret)?\.insn\[(\d+)\]", nets[0])
    first = f"{m.group(1)}.{INSN[int(m.group(2))]}" if m and int(m.group(2)) in INSN else nets[0]
    steps = {k: sum(float(x) for x in re.findall(rf"Info:\s+{k}\s+([\d.]+)", part)) for k in ("clk-to-q", "logic", "routing", "setup")}
    carry = len({s.rsplit(".", 1)[0] for s in snk if "CCU2" in s})
    out = {"mhz": mhz, "ns": 1000 / mhz, "from": first, "to": reg(snk[-1]), "logic": steps["logic"] + steps["clk-to-q"] + steps["setup"], "wire": steps["routing"], "carry": carry, "source": src[0]}
    if "--json" in argv:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    print(f"ECP5-85，速度等级 6：{mhz:.1f} MHz，最慢的路 {out['ns']:.1f} ns")
    print(f"  {out['from']} → {out['to']}")
    print(f"  单元 {out['logic']:.1f} ns，连线 {out['wire']:.1f} ns；路上经过 {carry} 格专用的进位链")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
