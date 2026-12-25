#!/usr/bin/env python3
"""把自定义指令的执行单元和矩阵加速器放进一块 ECP5 FPGA：用多少资源，最高能跑多快。

    python3 -B fpga.py --area          只综合，数资源（一两分钟）
    python3 -B fpga.py                 再做布局布线，报告最高频率（十来分钟），结果记进 results/fpga.json
    python3 -B fpga.py unit n4         只做其中几样；--seeds 1 快一些（默认 3 个种子，报告中间的那个）

小的几样放进 LFE5U-25F。它只有 28 个乘法器块，8 × 8 的阵列要 64 个，所以 n8 用大一号的 LFE5U-85F。
pe 是阵列里的一个单元；pelut 是同一个单元，但是不许用乘法器块，乘法用查找表搭：两个一减，就是一个乘法器值多少逻辑。
数资源时，综合的就是模块本身。布局布线时端口太多，封装上没有这么多引脚，所以在外面套一层 synth_top.sv。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

RESULTS = HERE / "results/fpga.json"
FILES = [f"../rtl/{f}.sv" for f in ("mbus_pkg", "arb_rr", "mbus_port", "sfifo", "accel_pe", "accel_array", "accel_buf", "accel_load", "accel_feed",
                                    "accel_quant", "accel_out", "accel")] + ["../../cpu/sys/rtl/custom_unit.sv", "synth_top.sv"]
CASES = {   # 名字: (说明, 模块, 参数, synth_ecp5 的选项, 布局布线用的芯片（空的就不做），synth_top 的 WHAT)
    "pe": ("阵列里的一个单元", "accel_pe", "", "", "", 0),
    "pelut": ("同一个单元，乘法器用查找表搭", "accel_pe", "", "-nodsp", "", 0),
    "unit": ("点积指令的执行单元", "custom_unit", "", "", "25k", 1),
    "n4": ("加速器，4 × 4", "accel", "N 4", "", "25k", 4),
    "n8": ("加速器，8 × 8", "accel", "N 8", "", "85k", 8),
}
# 一个 CCU2C 是一小段进位链，占两个查找表
CELLS = {"LUT": {"LUT4": 1, "CCU2C": 2}, "FF": {"TRELLIS_FF": 1}, "DSP": {"MULT18X18D": 1}, "BRAM": {"DP16KD": 1}}


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        raise SystemExit(f"{' '.join(cmd)[:150]}\n{p.stdout[-2000:]}")
    return p.stdout


def version(case: tuple) -> str:
    """源文件和选项的指纹：没有变，就直接用上次的结果"""
    return hashlib.sha256(repr(case[1:]).encode() + b"".join((HERE / f).read_bytes() for f in FILES)).hexdigest()[:16]


def synth(tag: str, case: tuple, top: str, params: str) -> Path:
    """综合一次；build/fpga_<tag>.json 是网表，.stat 是用了哪些单元"""
    base = HERE / "build" / f"fpga_{tag}"
    stamp = base.with_suffix(".stamp")
    if not stamp.exists() or stamp.read_text() != version(case):
        out = run(["yosys", "-p", f"read_verilog -sv {' '.join(FILES)}; {f'chparam -set {params} {top};' if params else ''} "
                                  f"synth_ecp5 {case[3]} -top {top} -json {base}.json; stat"])
        base.with_suffix(".stat").write_text(out[out.rindex("Printing statistics"):])
        stamp.write_text(version(case))
    return base


def area(name: str) -> dict[str, int]:
    case = CASES[name]
    t = synth(name, case, case[1], case[2]).with_suffix(".stat").read_text()
    count = {m[2]: int(m[1]) for m in re.finditer(r"^\s*(\d+)\s+(\w+)\s*$", t, re.M)}
    return {k: sum(count.get(c, 0) * n for c, n in v.items()) for k, v in CELLS.items()}


def place(name: str, seed: int) -> float:
    case = CASES[name]
    base = synth(f"{name}_top", case, "synth_top", f"WHAT {case[5]}")
    log = run(["nextpnr-ecp5", f"--{case[4]}", "--package", "CABGA381", "--speed", "6", "--lpf-allow-unconstrained", "--freq", "100", "--timing-allow-fail",
               "--seed", str(seed), "--json", f"{base}.json"])
    base.with_name(f"{base.name}_s{seed}.log").write_text(log)
    return float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", log)[-1])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--area", action="store_true")
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()
    (HERE / "build").mkdir(exist_ok=True)
    known = json.loads(RESULTS.read_text()) if RESULTS.exists() else {}
    for name in a.names or CASES:
        case, use = CASES[name], area(name)
        text = f"{name:6} 查找表 {use['LUT']}，触发器 {use['FF']}，乘法器块 {use['DSP']}，块 RAM {use['BRAM']}　{case[0]}"
        if not a.area and case[4]:
            old = known.get(name, {})
            speeds = old["mhz"] if old.get("version") == version(case) and len(old["mhz"]) >= a.seeds else [place(name, s) for s in range(1, a.seeds + 1)]
            known[name] = {"version": version(case), "chip": case[4], "mhz": speeds, **use}
            RESULTS.parent.mkdir(exist_ok=True)
            RESULTS.write_text(json.dumps(known, indent=1) + "\n")
            text += f"；最高 {sorted(speeds)[len(speeds) // 2]:.0f} MHz（{len(speeds)} 个种子：{min(speeds):.0f} – {max(speeds):.0f}）"
        print(text, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
