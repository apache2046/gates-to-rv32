#!/usr/bin/env python3
"""把设计放进一块 iCE40 HX8K，报告逻辑单元、触发器、块 RAM，以及 5 个随机种子布局布线后的最高频率（取中位数）。

    python3 size.py icache_dm icache_2way          改参数写成 icache_dm:LINES=128
    python3 size.py --no-x icache_dm               读写碰在同一格时不给 'x 了：看综合器要补多少电路
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

OUT = HERE / "build"


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        raise SystemExit(f"{' '.join(cmd)}\n{p.stdout[-1500:]}")
    return p.stdout


def fmax(js: Path, seed: int) -> tuple[float, str]:
    log = run(["nextpnr-ice40", "--hx8k", "--package", "ct256", "--json", str(js), "--pcf-allow-unconstrained", "--seed", str(seed)])
    return float(re.findall(r"Max frequency for clock '[^']*': ([\d.]+) MHz", log)[-1]), log


def main() -> int:
    OUT.mkdir(exist_ok=True)
    no_x = "--no-x" in sys.argv
    with ThreadPoolExecutor(2) as pool:
        for item in (a for a in sys.argv[1:] if a != "--no-x"):
            top, _, params = item.partition(":")
            source = HERE / f"{top}.sv"
            if no_x:                                             # 把“撞上了就给 'x”去掉，只剩读 RAM
                text, n = re.subn(r"(?:clash|\(last && [^?]*\)) \? 'x : ", "", source.read_text())
                assert n == 2, "没有找到那两处 'x"
                source = OUT / f"{top}_nox.sv"
                source.write_text(text)
            js = OUT / f"size_{item.replace(':', '_').replace('=', '')}{'_nox' if no_x else ''}.json"
            chp = "".join(f"chparam -set {p.split('=')[0]} {p.split('=')[1]} {top}; " for p in params.split(",") if p)
            run(["yosys", "-q", "-p", f"read_verilog -sv {source}; {chp}synth_ice40 -top {top} -json {js}"])
            got = list(pool.map(lambda s: fmax(js, s), range(1, 6)))
            log = got[0][1]
            lc = re.search(r"ICESTORM_LC:\s+(\d+)/", log).group(1)
            ram = re.search(r"ICESTORM_RAM:\s+(\d+)/", log).group(1)
            run(["yosys", "-q", "-p", f"read_json {js}; tee -q -o {js.with_suffix('.stat')} stat"])
            stat = js.with_suffix(".stat").read_text()
            ff = sum(int(n) for n in re.findall(r"^\s+(\d+)\s+SB_DFF\w*$", stat, re.M))
            mhz = sorted(f for f, _ in got)
            print(f"{item:<14} 逻辑单元 {lc:>4}，触发器 {ff:>4}，块 RAM {ram:>2}；最高 {mhz[2]:.1f} MHz"
                  f"（5 个种子：{' '.join(f'{f:.0f}' for f, _ in got)}）", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
