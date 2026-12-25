"""tb_drive.sv 的 minisim 版本。每种写法用 200 种随机的次序各跑一遍，看能数出几种结果。

语言标准没有规定 active 区里先跑哪个进程，所以这里每一步都随便挑一个。

    python3 -B race.py
"""
from collections import Counter

from minisim import Sim, negedge, posedge

WAYS = ["上升沿，en = …", "上升沿，en <= …", "上升沿后 1 ns，en = …", "下降沿，en = …"]


def count(how, seed):
    sim = Sim(seed)
    clk, rst, en = sim.signal("clk", 1, 0), sim.signal("rst", 1, 1), sim.signal("en", 1, 0)
    q = sim.signal("q", 4)

    @sim.initial
    def clock():
        while True:
            yield 5
            clk.set(clk.val ^ 1)

    @sim.always(posedge(clk))
    def counter():
        if rst.val: q.nba(0)
        elif en.val: q.nba(q.val + 1)

    @sim.initial
    def stimulus():
        for _ in range(2):
            yield negedge(clk)
        rst.set(0)
        for _ in range(8):
            yield negedge(clk) if how == 3 else posedge(clk)
            if how == 2:
                yield 1
            if how == 1: en.nba(en.val ^ 1)
            else: en.set(en.val ^ 1)

    sim.run(until=200)
    return q.val


if __name__ == "__main__":
    for how, way in enumerate(WAYS):
        results = Counter(count(how, seed) for seed in range(200))
        print(f"{how}  {way}")
        print("   数到几（几次）：" + "  ".join(f"{v}（{n}）" for v, n in sorted(results.items())))
