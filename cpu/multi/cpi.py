"""几种多周期处理器，存储器每次多等 0 – 4 个周期，平均每条指令各要几个周期（make cpi 调用）。

程序是 41 个官方测试，仿真用 Verilator，每条指令都和模拟器核对过。用法：python3 cpi.py [--json]
"""
import json
import re
import subprocess
import sys

VARIANTS = [("正文里的", ""), ("合并 EXEC 和 MEM", "sol/merge/core_multi.sv"), ("预取", "alt/prefetch/core_multi.sv"), ("两样都有", "alt/both/core_multi.sv")]
LATS = [0, 1, 2, 3, 4]


def run(dut: str, lat: int) -> float:
    p = subprocess.run(["make", "-s", "vsim-rvtests", f"DUT={dut}", f"PLUS=+lat={lat}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    m = re.search(r"PASS .*?(\d+) 条指令，(\d+) 个周期", p.stdout)
    if p.returncode or not m:
        sys.exit(p.stdout)
    return int(m.group(2)) / int(m.group(1))


rows = [(name, [run(dut, lat) for lat in LATS]) for name, dut in VARIANTS]
if "--json" in sys.argv:
    print(json.dumps({"lats": LATS, "rows": rows}, ensure_ascii=False))
else:
    def pad(s, w):
        return s + " " * (w - sum(2 if ord(c) > 0x2e80 else 1 for c in s))
    print(pad("每次访问多等几个周期", 22) + "".join(f"{x:>7}" for x in LATS))
    for name, vals in rows:
        print(pad(name, 22) + "".join(f"{v:>7.2f}" for v in vals))
