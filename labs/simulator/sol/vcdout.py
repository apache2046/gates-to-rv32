"""练习 vcdout 的参考答案：带复位、使能的模 10 计数器，和 VCD 输出。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from minisim import Sim, X, negedge, posedge  # noqa: E402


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

    @sim.always(posedge(clk))
    def counter():
        if rst.val: q.nba(0)
        elif en.val: q.nba(0 if last.val else q.val + 1)

    @sim.comb
    def is_last():
        last.set(X if q.val is X else int(q.val == 9))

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
    codes = {name: chr(33 + i) for i, name in enumerate(sim.signals)}  # 代号：! " # …
    with open(path, "w", encoding="ascii") as f:
        f.write("$timescale 1ns $end\n$scope module minisim $end\n")
        for name, sig in sim.signals.items():
            f.write(f"$var reg {sig.mask.bit_length()} {codes[name]} {name} $end\n")
        f.write("$upscope $end\n$enddefinitions $end\n")
        for t in sorted({t for sig in sim.signals.values() for t in sig.wave}):
            f.write(f"#{t}\n")
            for name, sig in sim.signals.items():
                if t in sig.wave:
                    value = "x" if sig.wave[t] is X else f"{sig.wave[t]:b}"
                    if sig.mask == 1: f.write(f"{value}{codes[name]}\n")    # 一位：1!
                    else:             f.write(f"b{value} {codes[name]}\n")  # 多位：b0101 #


if __name__ == "__main__":
    sim = build()
    sim.run(until=450)
    write_vcd(sim, "build/ex_vcdout.vcd")
