#!/usr/bin/env python3
"""练习 slim 的后一半：换上你的 vga_text.sv，把整个变体 F 综合、布局布线，看装不装得下、跑不跑得够快。

    python3 -B judge/fit.py --out build ex/slim/vga_text.sv

综合的选项和 make fit 一样。种子从 1 试到 3，有一个种子两个时钟都够就算通过。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMP, ROOT = HERE.parent, HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(COMP / "sim")]
from build import listed  # noqa: E402
from env import tool_env  # noqa: E402

CELLS = 5280                                                       # iCE40UP5K 有多少个逻辑单元

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("mine", type=lambda s: Path(s).resolve())
ap.add_argument("--out", type=lambda s: Path(s).resolve(), default=COMP / "build")
a = ap.parse_args()

work = a.out / "slim"
work.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, "-B", str(HERE / "plumb.py"), "-o", str(work)], check=True)
files = listed("f", [str(a.mine), *(str(work / f"{n}.sv") for n in ("ps2_kbd", "g1_soc", "term"))]) + ["computer/rtl/g1_fpga.sv"]


def run(cmd: list[str], log: Path) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=ROOT, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    log.write_text(p.stdout, encoding="utf-8")
    return p.returncode, p.stdout


json_ = work / "g1.json"
rc, text = run(["yosys", "-q", "-w", "limited support for tri-state", "-l", str(work / "yosys.log"), "-p",
                f"read_verilog -sv -defer {' '.join(files)}; synth_ice40 -device u -dsp -abc9 -top g1_fpga -json {json_}; stat"], work / "yosys.out")
if rc:
    sys.exit("\n".join([t for t in text.splitlines() if "ERROR" in t][:3]) + "\nFAIL  综合没有做完")
luts = re.search(r"(\d+)\s+SB_LUT4\b|SB_LUT4\s+(\d+)", (work / "yosys.log").read_text(encoding="utf-8", errors="replace")[-20000:])
print(f"综合以后 {luts[1] or luts[2]} 个查找表" if luts else "综合做完了", flush=True)

for seed in (1, 2, 3):
    pnr = work / f"s{seed}.pnr"
    rc, text = run(["nextpnr-ice40", "--up5k", "--package", "sg48", "--json", str(json_), "--pcf", str(a.out / "g1.pcf"), "--asc", str(work / "g1.asc"), "--seed", str(seed),
                    "--log", str(pnr), "--quiet"], work / f"s{seed}.out")
    text = pnr.read_text(encoding="utf-8", errors="replace") if pnr.exists() else text
    used = re.search(r"ICESTORM_LC:\s+(\d+)/\s*(\d+)", text)
    if used and int(used[1]) > CELLS or re.search(r"^ERROR:.*(place|legalis|legaliz|bels)", text, re.M):
        sys.exit(f"FAIL  装不下：要 {used[1] if used else '更多'} 个逻辑单元，只有 {CELLS} 个")
    speed = re.findall(r"Max frequency for clock\s+'([^']+)': ([\d.]+) MHz \((PASS|FAIL) at ([\d.]+) MHz\)", text)[-2:]
    said = "；".join(f"{re.sub(r'[^A-Za-z0-9_.].*', '', n).rstrip('_')} 能跑 {f} MHz，要 {w}" for n, f, _, w in speed)
    good = len(speed) == 2 and all(r == "PASS" for _, _, r, _ in speed)
    print(f"种子 {seed}：{used[1] if used else '?'} / {CELLS} 个逻辑单元；{said}{'' if good else '，不够快'}", flush=True)
    if good:
        print("PASS  slim：装得下，两个时钟都够快")
        sys.exit(0)
sys.exit("FAIL  装得下，可是三个种子都跑不够快")
