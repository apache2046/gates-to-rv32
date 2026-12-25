#!/usr/bin/env python3
"""放进一块 ECP5 FPGA：用多少资源，最高能跑多快。

    python3 fpga.py mul1 mul2                  本目录里的小电路（mul1.sv、mul2.sv）
    python3 fpga.py --core off off_m …         整颗 core_sys，配置的写法见 cpu/sys/flow.py list
    加 --json 输出给画图脚本用的数据

布局布线从随机的摆法开始，种子不同结果就不同。默认跑 5 个种子，报告中间的那个。
core_sys 有八百多个端口，外面套一层 cpu/sys/tb/synth_sys.sv 才放得进去；外壳自己的资源另外量出来减掉。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "cpu/sys")]
import flow  # noqa: E402
from env import tool_env  # noqa: E402

USED = [("LUT", "TRELLIS_COMB"), ("FF", "TRELLIS_FF"), ("DSP", "MULT18X18D"), ("BRAM", "DP16KD"), ("LUTRAM", "TRELLIS_RAMW")]


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env(), stdin=subprocess.DEVNULL, cwd=HERE)
    if p.returncode:
        raise SystemExit(f"{' '.join(cmd)[:200]}\n{p.stdout[-2500:]}")
    return p.stdout


def place(tag: str, seed: int, freq: int) -> tuple[float, dict[str, int]]:
    log = run(["nextpnr-ecp5", "--25k", "--package", "CABGA256", "--speed", "6", "--lpf-allow-unconstrained", "--json", f"build/{tag}.json",
               "--seed", str(seed), "--freq", str(freq), "--timing-allow-fail"])
    used = {m.group(1): int(m.group(2)) for m in re.finditer(r"(\w+):\s+(\d+)/\s*\d+\s+\d+%", log)}
    return float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", log)[-1]), {k: used.get(v, 0) for k, v in USED}


def measure(name: str, core: bool, seeds: int, freq: int, pool: ThreadPoolExecutor) -> dict:
    tag = ("core_" if core else "unit_") + re.sub(r"\W+", "_", name)
    if core:
        params = {"EMPTY": 1} if name == "empty" else flow.parse(name)[1]
        files = " ".join(f"../../cpu/sys/{f}" for f in flow.RTL) + " ../../cpu/sys/tb/synth_sys.sv"
        script = f"read_verilog -sv -DSYNTHESIS {files}; {flow.chparams(params, 'synth_sys')} synth_ecp5 -top synth_sys -json build/{tag}.json"
    else:
        script = f"read_verilog -sv {name}.sv; synth_ecp5 -top {name} -json build/{tag}.json"
    run(["yosys", "-q", "-p", script])
    got = list(pool.map(lambda s: place(tag, s, freq), range(1, seeds + 1)))
    speeds = sorted(f for f, _ in got)
    return {"name": name, "mhz": speeds[len(speeds) // 2], "all": speeds, **got[0][1]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="+")
    ap.add_argument("--core", action="store_true")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--freq", type=int, default=0, help="布局布线朝着多少 MHz 去努力；默认小电路 200，整颗核 80")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    (HERE / "build").mkdir(exist_ok=True)
    freq = a.freq or (80 if a.core else 200)
    with ThreadPoolExecutor(3) as pool:
        rows = [measure(n, a.core, a.seeds, freq, pool) for n in a.names]
        if a.core:                                         # 减掉外壳
            shell = measure("empty", True, 1, freq, pool)
            for r in rows:
                for k in ("LUT", "FF"):
                    r[k] -= shell[k]
    if a.json:
        print(json.dumps(rows))
        return 0
    width = max(len(r["name"]) for r in rows)
    for r in rows:
        parts = [f"{r[k]} 个{zh}" for k, zh in (("LUT", "查找表"), ("FF", "触发器"), ("DSP", "乘法器块（DSP）"), ("BRAM", "块 RAM")) if r[k]]
        print(f"{r['name']:<{width}}  最高 {r['mhz']:.1f} MHz（{len(r['all'])} 个种子：{r['all'][0]:.1f} – {r['all'][-1]:.1f}）；" + "，".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
