"""count.sv 的 minisim 版本：一个计数器、一级寄存器、一个加法器，加上时钟和激励。

    python3 -B count.py          打印每个上升沿之后各信号的值
"""
from minisim import Sim, negedge, posedge


def build(seed=None):
    sim = Sim(seed)
    clk = sim.signal("clk", 1, 0)
    rst = sim.signal("rst")
    q    = sim.signal("q", 4)
    prev = sim.signal("prev", 4)
    sum_ = sim.signal("sum", 4)

    @sim.initial
    def clock():
        while True:
            yield 5
            clk.set(clk.val ^ 1)

    @sim.initial
    def stimulus():
        rst.set(1)
        for _ in range(2):
            yield negedge(clk)
        rst.set(0)

    @sim.always(posedge(clk))
    def counter():
        if rst.val: q.nba(0)
        else:       q.nba(q.val + 1)

    @sim.always(posedge(clk))
    def delay():
        prev.nba(q.val)

    @sim.comb
    def add():
        sum_.set(q.val + prev.val)

    return sim


if __name__ == "__main__":
    sim = build()
    sim.run(until=200)
    print(f"跑到 {sim.now} ns")
    for name in ("q", "prev", "sum"):
        wave = sim.signals[name].wave
        print(f"{name:<5}" + " ".join(f"{t}:{v}" for t, v in list(wave.items())[:10]) + " …")
