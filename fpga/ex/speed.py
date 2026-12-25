"""把一份设计放进 iCE40 HX8K，布三颗种子，看最高频率的中位数够不够。

    python3 ex/speed.py ex/halfcycle.sv 150
"""
import re
import statistics
import subprocess
import sys
from pathlib import Path


def main() -> int:
    src, want = Path(sys.argv[1]), float(sys.argv[2])
    net = Path("build") / f"speed_{src.stem}.json"
    p = subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv {src}; synth_ice40 -top {src.stem} -json {net}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        print(p.stdout[-800:] + "\nFAIL  综合不过")
        return 1
    f = []
    for seed in ("1", "2", "3"):
        q = subprocess.run(["nextpnr-ice40", "--hx8k", "--package", "ct256", "--pcf-allow-unconstrained", "--json", str(net), "--freq", str(want), "--seed", seed, "--timing-allow-fail"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        found = re.findall(r"Max frequency for clock[^:]*: ([\d.]+) MHz", q.stdout)
        if not found:
            print(q.stdout[-800:] + "\nFAIL  布局布线没有给出频率")
            return 1
        f.append(float(found[-1]))
    m = statistics.median(f)
    print(f"三颗种子：{'  '.join(f'{x:.1f}' for x in f)} MHz，中位数 {m:.1f}，要求 {want:.0f}")
    print(f"PASS  练习 {src.stem}" if m >= want else f"FAIL  练习 {src.stem}：还不够快")
    return 0 if m >= want else 1


if __name__ == "__main__":
    sys.exit(main())
