#!/usr/bin/env python3
"""把处理器连同一小片存储器（depth_top.sv，64 个字）放进一块 FPGA：用了多少资源，最高能跑多快。

用法（由 make fpga-ecp5 / fpga-ice40 调用，在处理器自己的目录里运行）：
  python3 ../tb/fpga.py ecp5 --files "a.sv …" --defs "-DCORE=core_single" --name core_single [--seeds 3]
布局布线从随机的初始摆法开始，种子不同，结果就不同，所以默认跑 3 个种子，报告中间的那个。
"""
from __future__ import annotations

import argparse
import re
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from env import tool_env  # noqa: E402

HERE = Path(__file__).resolve().parent
CHIP = {
    "ecp5": ("synth_ecp5", ["nextpnr-ecp5", "--25k", "--package", "CABGA256", "--speed", "6", "--lpf-allow-unconstrained"], "ECP5-25，速度等级 6"),
    "ice40": ("synth_ice40", ["nextpnr-ice40", "--hx8k", "--package", "ct256", "--pcf-allow-unconstrained"], "iCE40 HX8K"),
}
USED = {       # nextpnr 报告“用了几个 / 共有几个”，这里是它用的名字
    "ecp5": [("查找表", "TRELLIS_COMB"), ("触发器", "TRELLIS_FF"), ("LUT RAM", "TRELLIS_RAMW"), ("块 RAM", "DP16KD")],
    "ice40": [("逻辑单元", "ICESTORM_LC"), ("块 RAM", "ICESTORM_RAM")],
}


def run(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env(), stdin=subprocess.DEVNULL)
    return p.returncode, p.stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("family", choices=list(CHIP))
    ap.add_argument("--files", required=True)
    ap.add_argument("--defs", default="")
    ap.add_argument("--name", required=True)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--top", default="depth_top")
    a = ap.parse_args()
    synth, pnr, chip = CHIP[a.family]
    base = Path("build") / f"{a.family}_{a.name}"
    base.parent.mkdir(exist_ok=True)
    files = " ".join(a.files.split() + [str(HERE / f"{a.top}.sv")])
    rc, out = run(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(shlex.split(a.defs))} {files}; {synth} -top {a.top} -json {base}.json"])
    if rc:
        print(f"FAIL  综合没有成功：\n{out[-1500:]}")
        return 1

    def place(seed: int) -> tuple[float | None, str]:
        rc, log = run([*pnr, "--json", f"{base}.json", "--seed", str(seed), "--freq", "50", "--timing-allow-fail"])
        Path(f"{base}_s{seed}.log").write_text(log)
        f = re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", log)
        return (float(f[-1]) if rc == 0 and f else None), log

    with ThreadPoolExecutor(3) as pool:
        got = list(pool.map(place, range(1, a.seeds + 1)))
    use = {m.group(1): (int(m.group(2)), int(m.group(3))) for m in re.finditer(r"(\w+):\s+(\d+)/\s*(\d+)\s+\d+%", got[0][1])}
    print(f"{chip}：" + "，".join(f"{zh} {use[name][0]} / {use[name][1]}" for zh, name in USED[a.family] if use.get(name, (0, 0))[0]))
    if any(f is None for f, _ in got):
        log = next(t for f, t in got if f is None)
        over = [f"要 {n} 个{zh}，这块芯片只有 {total} 个" for zh, name in USED[a.family] for n, total in [use.get(name, (0, 1))] if n > total]
        if over:
            print("放不下：" + "；".join(over))
            return 3
        print("FAIL  布局布线没有成功：\n" + log[-1200:])
        return 1
    mhz = sorted(f for f, _ in got)
    print(f"最高频率：{mhz[len(mhz) // 2]:.1f} MHz（{len(mhz)} 个种子：{'、'.join(f'{f:.1f}' for f in mhz)}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
