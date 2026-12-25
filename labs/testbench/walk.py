"""固定的旋钮，从空的开始，平均要跑多少个周期，队列才第一次写满？算一遍，再量一遍。

    python3 -B walk.py

队列里的个数每个周期只会加 1、减 1 或者不变，就像在一条路上走，深度是 16，路就有 17 格：
    加 1 的概率 = 写 ×（1 − 读），减 1 的概率 = 读 ×（1 − 写）；空的时候读不出，所以只要写就加 1。
从 k 走到 k + 1 平均要几个周期，由 k − 1 那一步推出来，一格一格推到头，加起来就是答案。
量的那一列：100 个种子各跑一遍，取“第一次写满”的平均值。要等太久的，量不起，留空。
"""
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

CASES = [(16, 50, 75), (16, 50, 60), (16, 50, 50), (16, 75, 50), (16, 90, 10), (64, 50, 50)]


def computed(depth, push, pop):
    total, wait = 0.0, 0.0                      # wait：从 k 个走到 k + 1 个平均要几个周期
    for k in range(depth):
        up = push if k == 0 else push * (1 - pop)
        down = 0.0 if k == 0 else pop * (1 - push)
        wait = (1 + down * wait) / up           # 掉下去一格，就得先爬回来，再重新试
        total += wait
    return total


def first_full(seed, push, pop, n):
    out = subprocess.run(["vvp", "-n", "build/walk.vvp", f"+seed={seed}", f"+n={n}", f"+push={push}", f"+pop={pop}", "+cov"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, check=True).stdout.decode("utf-8")
    m = re.search(r"^ +\d+ +(\d+)  占用：满", out, re.M)
    return int(m[1]) - 2 if m else None         # 前两个周期还没有开始掷骰子


subprocess.run(["iverilog", "-g2012", "-s", "tb_random", "-o", "build/walk.vvp", "fifo.sv", "fifo_cov.sv", "tb_random.sv"], check=True)
print("从空的开始，平均要几个周期才第一次写满：")
print("  深度   写     读              算出来          量出来")
for depth, push, pop in CASES:
    want = computed(depth, push / 100, pop / 100)
    seen = ""
    if want < 1000:                             # 量的时候用的是默认深度 16
        with ThreadPoolExecutor(4) as pool:
            found = list(pool.map(lambda s: first_full(s, push, pop, int(12 * want)), range(1, 101)))
        seen = f"{sum(found) / len(found):>12,.0f}" if None not in found else "有的种子没有满过"
    print(f"{depth:>5}   {push:>3} %  {pop:>3} %  {want:>16,.0f}    {seen}")
