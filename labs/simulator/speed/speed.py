"""同一份 speed.sv，三个仿真器各要花多少 CPU 时间。

    python3 -B speed.py rate      每秒能仿真多少个周期：电路大小、忙和闲的影响
    python3 -B speed.py total     把编译的时间也算上，跑多长才划算

只计用户态的 CPU 时间，这样电脑上同时在跑别的程序影响较小；每个数取几次里最快的一次。
"""
import resource
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))      # lab.py 和 minisim.py 在上一层目录
from lab import icarus, pad, run, verilator  # noqa: E402
from minisim import Sim, posedge  # noqa: E402

FILES = ["speed.sv", "tb_speed.sv"]


def cpu(cmd):
    """运行一条命令，返回（CPU 秒数，输出）。"""
    before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime
    code, out = run(cmd)
    if code:
        sys.exit(out)
    return resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime - before, out


def rate(sim, cycles, *flags, times=5):
    """每秒多少个周期。先量一次“跑 0 个周期”，把启动的时间扣掉。"""
    start = min(cpu([*sim, "+cycles=0", *flags])[0] for _ in range(times))
    runs = [cpu([*sim, f"+cycles={cycles}", *flags]) for _ in range(times)]
    return cycles / max(min(t for t, _ in runs) - start, 1e-4), runs[0][1].split("sum=")[1][:8]


def mini(n, cycles, busy=True):
    """speed.sv 的 minisim 版本：n 路 LFSR 加累加器，再把累加器全部异或起来。"""
    sim = Sim()
    clk, en, total = sim.signal("clk", 1, 0), sim.signal("en", 1, int(busy)), sim.signal("sum", 32)
    lfsr = [sim.signal(f"lfsr{i}", 32, i + 1) for i in range(n)]
    acc = [sim.signal(f"acc{i}", 32, 0) for i in range(n)]

    @sim.initial
    def clock():
        while True:
            yield 5
            clk.set(clk.val ^ 1)

    def lane(s, a):
        @sim.always(posedge(clk))
        def step():
            if en.val:
                v = s.val
                s.nba(v << 1 | (v >> 31 ^ v >> 21 ^ v >> 1 ^ v) & 1)
                a.nba(a.val + v)
    for s, a in zip(lfsr, acc):
        lane(s, a)

    @sim.comb
    def fold():
        x = 0
        for a in acc:
            x = x ^ a.val
        total.set(x)

    t0 = time.process_time()
    sim.run(until=10 * cycles)
    return cycles / (time.process_time() - t0), f"{total.val:08x}"


def table():
    print("千周期 / 秒            minisim    Icarus  Verilator")
    for n in (4, 64):
        ic = icarus("tb_speed", FILES, f"build/speed{n}.vvp", f"-Ptb_speed.N={n}")
        vl = verilator("tb_speed", FILES, f"build/v_speed{n}", f"-GN={n}")
        for busy in (True, False):
            flags = [] if busy else ["+idle"]
            a = max(mini(n, 2000, busy) for _ in range(3))
            b, c = rate(ic, 2000, *flags), rate(vl, 200_000, *flags)
            same = {a[1], b[1], cpu([*vl, "+cycles=2000", *flags])[1].split("sum=")[1][:8]}
            if len(same) != 1:
                sys.exit(f"FAIL  speed：三个仿真器的结果不一样：{same}")
            name = f"{n} 路，{'每个周期都在变' if busy else '一直不变'}"
            print(pad(name, 22) + "".join(f"{x[0] / 1000:>{w},.0f}" for x, w in ((a, 7), (b, 10), (c, 11))))
    print("PASS  speed：三个仿真器跑 2000 个周期，最后的 sum 都一样")


def total():
    n = 64
    t_ic = min(cpu(["iverilog", "-g2012", f"-Ptb_speed.N={n}", "-s", "tb_speed", "-o", "build/speed64.vvp", *FILES])[0] for _ in range(3))
    run(["rm", "-rf", "build/v_total"])
    before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime
    vl = verilator("tb_speed", FILES, "build/v_total", f"-GN={n}")
    t_vl = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime - before
    print(" 周期数    Icarus   Verilator    （秒，编译加运行）")
    for cycles in (0, 50_000, 100_000, 150_000):
        a = t_ic + cpu(["vvp", "-n", "build/speed64.vvp", f"+cycles={cycles}"])[0]
        b = t_vl + min(cpu([*vl, f"+cycles={cycles}"])[0] for _ in range(3))
        print(f"{cycles:>7}{a:>10.2f}{b:>12.2f}")


if __name__ == "__main__":
    total() if "total" in sys.argv else table()
