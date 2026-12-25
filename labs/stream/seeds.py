"""同一个网表换几个种子各布一次局，取中间那个频率：只跑一次的话，差别可能只是运气。

    python3 seeds.py build/chain_top.json 说明 [种子个数]
"""
import re
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

netlist, name = sys.argv[1], sys.argv[2]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 5


def place(seed: int) -> tuple[float, int]:
    r = subprocess.run(["nextpnr-ice40", "--hx8k", "--package", "ct256", "--json", netlist, "--pcf-allow-unconstrained", "--seed", str(seed)],
                       capture_output=True, text=True)
    text = r.stdout + r.stderr
    f = re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", text)
    if r.returncode or not f:
        sys.exit(f"nextpnr 失败（种子 {seed}）：\n{text[-600:]}")
    return float(f[-1]), int(re.search(r"ICESTORM_LC:\s+(\d+)/", text).group(1))


with ThreadPoolExecutor(3) as ex:
    got = list(ex.map(place, range(1, n + 1)))
fs = [f for f, _ in got]
print(f"{name}：最高 {statistics.median(fs):.0f} MHz（{n} 个种子的中位数，{min(fs):.0f} – {max(fs):.0f}），{got[0][1]} 个逻辑单元")
