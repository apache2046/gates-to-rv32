"""功能覆盖怎样随周期数收敛：三种旋钮，各跑 20 个种子，看跑到第几个周期时平均碰到了几个仓。

    python3 -B converge.py

测试台的 +cov 会打印每个仓第一次碰到是在第几个周期，所以每个种子只要跑一遍最长的，中间各点就都知道了。
"""
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

SEEDS = 20
POINTS = [20, 50, 100, 200, 500, 1000, 2000, 5000]
KNOBS = [("默认", []), ("+mix", ["+mix"]), ("+mix +reset", ["+mix", "+reset"])]


def firsts(seed, plus):
    out = subprocess.run(["vvp", "-n", "build/converge.vvp", f"+seed={seed}", f"+n={POINTS[-1]}", "+cov", *plus],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, check=True).stdout.decode("utf-8")
    return [int(f) for n, f in re.findall(r"^ +(\d+) +(\d+)  ", out, re.M) if int(n)]


subprocess.run(["iverilog", "-g2012", "-s", "tb_random", "-o", "build/converge.vvp", "fifo.sv", "fifo_cov.sv", "tb_random.sv"], check=True)
print("周期数      " + "".join(f"{p:>7}" for p in POINTS))
for label, plus in KNOBS:
    with ThreadPoolExecutor(4) as pool:
        runs = list(pool.map(lambda s: firsts(s, plus), range(1, SEEDS + 1)))
    means = [sum(sum(f <= p for f in r) for r in runs) / SEEDS for p in POINTS]
    print(f"{label:<12}" + "".join(f"{m:>7.1f}" for m in means))
