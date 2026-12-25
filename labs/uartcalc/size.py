#!/usr/bin/env python3
"""设计有多大，能跑多快。

    python3 size.py 设计文件...               iCE40 HX1K、HX8K 和 ECP5 25F 各放一次，再按模块列出用量
    python3 size.py --fit hx1k 设计文件...    只问放不放得进 HX1K，够不够 12 MHz
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = HERE / "build"
CLOCK, BAUD = 12_000_000, 115_200
CPB = (CLOCK + BAUD // 2) // BAUD
CHIPS = {  # 名字，综合命令，布局布线命令，逻辑单元、触发器、块 RAM 在报告里叫什么
    "hx1k": ("iCE40 HX1K", "synth_ice40", ["nextpnr-ice40", "--hx1k", "--package", "tq144", "--pcf-allow-unconstrained"]),
    "hx8k": ("iCE40 HX8K", "synth_ice40", ["nextpnr-ice40", "--hx8k", "--package", "ct256", "--pcf-allow-unconstrained"]),
    "ecp5": ("ECP5 25F", "synth_ecp5", ["nextpnr-ecp5", "--25k", "--package", "CABGA381", "--lpf-allow-unconstrained"]),
}


def sh(cmd: list[str]) -> str:
    r = subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("utf-8", "replace")
    if r.returncode:
        print(out[-2500:])
        sys.exit(f"FAIL  uartcalc：{cmd[0]} 没有通过")
    return out


def place(chip: str, files: list[str]) -> tuple[int, int, float]:
    """返回：用了多少逻辑单元，一共多少，最高频率（MHz）。"""
    name, synth, pnr = CHIPS[chip]
    js = B / f"size_{synth}.json"
    sh(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(files)}; chparam -set CLKS_PER_BIT {CPB} uartcalc; {synth} -top uartcalc -json {js}"])
    out = sh([*pnr, "--json", str(js), "--seed", "1", "--freq", str(CLOCK / 1e6)])
    m = re.search(r"(?:ICESTORM_LC|TRELLIS_COMB):\s*(\d+)/\s*(\d+)", out)
    f = re.findall(r"Max frequency for clock[^:]*: ([\d.]+) MHz", out)
    if not m or not f:
        sys.exit(out[-2000:] + "\nFAIL  uartcalc：没有找到布局布线的结果")
    return int(m[1]), int(m[2]), float(f[-1])


def by_module(files: list[str]) -> None:
    js = B / "size_modules.json"
    sh(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(files)}; chparam -set CLKS_PER_BIT {CPB} uartcalc; synth_ice40 -noflatten -top uartcalc; write_json {js}"])
    mods = json.loads(js.read_text())["modules"]
    top = next(k for k, m in mods.items() if int(m["attributes"].get("top", "0"), 2))
    print("\n每个实例在 iCE40 里占多少（不跨模块优化，加起来比上面多一些）：")
    print(f"  {'':<26}{'查找表':>5}{'触发器':>7}{'进位':>8}")

    def walk(mod: str, depth: int, label: str) -> None:
        cells = mods[mod]["cells"]
        own = [sum(c["type"].startswith(p) for c in cells.values()) for p in ("SB_LUT4", "SB_DFF", "SB_CARRY")]
        name = "  " * depth + label
        w = sum(2 if ord(c) > 0x2E7F else 1 for c in name)
        print(f"  {name}{' ' * (28 - w)}{own[0]:6}{own[1]:10}{own[2]:10}")
        for inst, c in cells.items():
            if c["type"] in mods and not c["type"].startswith("SB_"):
                kind = [p for p in re.sub(r"^\$paramod(\$[0-9a-f]+)?", "", c["type"]).split("\\") if p][0]
                walk(c["type"], depth + 1, f"{inst}（{kind}）")
    walk(top, 0, "顶层自己")


def main() -> None:
    args = sys.argv[1:]
    B.mkdir(exist_ok=True)
    if args[0] == "--fit":
        chip, files = args[1], args[2:]
        used, room, mhz = place(chip, files)
        ok = mhz >= CLOCK / 1e6
        print(f"{'PASS' if ok else 'FAIL'}  uartcalc：放进 {CHIPS[chip][0]}，用了 {used} / {room} 个逻辑单元，最高 {mhz:.0f} MHz（R13）")
        sys.exit(0 if ok else 1)
    print(f"时钟 12 MHz，波特率 115200，每一位 {CPB} 个周期：")
    for chip in CHIPS:
        used, room, mhz = place(chip, args)
        print(f"  {CHIPS[chip][0]:<12}{used:6} / {room:<6}逻辑单元（{100 * used / room:.0f}%）  最高 {mhz:6.1f} MHz")
    by_module(args)


main()
