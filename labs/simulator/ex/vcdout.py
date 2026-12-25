"""练习 vcdout：用 minisim 描述 vcdref.sv 里的电路，再把波形写成标准的 VCD 文件。

信号名和 vcdref.sv 里的一样：clk rst en q last。时钟和激励已经写好了，要补的有三处（搜 TODO）。
检查：make ex-vcdout。通过之后，可以用波形查看器打开 build/ex_vcdout.vcd。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from minisim import Sim, X, negedge, posedge  # noqa: E402,F401


def build():
    sim = Sim()
    clk = sim.signal("clk", 1, 0)
    rst, en = sim.signal("rst"), sim.signal("en")
    q = sim.signal("q", 4)
    last = sim.signal("last")

    @sim.initial
    def clock():
        while True:
            yield 5
            clk.set(clk.val ^ 1)

    # TODO 1：always_ff，同步复位优先，其次看 en，数到 9 绕回 0
    @sim.always(posedge(clk))
    def counter():
        q.nba(q.val + 1)

    # TODO 2：always_comb last = (q == 9)。q 是 X 的时候，last 也应当是 X
    @sim.comb
    def is_last():
        last.set(0)

    @sim.initial
    def stimulus():
        rst.set(1)
        en.set(0)
        for _ in range(2):
            yield negedge(clk)
        rst.set(0)
        for _ in range(30):
            yield negedge(clk)
            en.set(en.val ^ 1)
        en.set(1)
        for _ in range(2):
            yield negedge(clk)
        rst.set(1)
        yield negedge(clk)
        rst.set(0)

    return sim


def write_vcd(sim, path):
    """把 sim 里全部信号的波形写成 VCD。

    sim.signals 是 {名字: 信号}，信号的 wave 是 {时刻: 值}。
    """
    with open(path, "w", encoding="ascii") as f:
        # TODO 3：先写文件头（$timescale、$scope、每个信号一行 $var），再按时间先后写每个时刻的变化
        f.write("$enddefinitions $end\n")


if __name__ == "__main__":
    sim = build()
    sim.run(until=450)
    write_vcd(sim, "build/ex_vcdout.vcd")
