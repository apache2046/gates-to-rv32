"""我们板子上的 QSPI_SCK：一个驱动器，一只电阻，后面是一棵树。树从布好的板子上读（net.py）。

    python3 sck.py                   现在的板子：三种驱动器，各配三种电阻
    python3 sck.py --r 22            再加一种电阻
    python3 sck.py --redo            板子第一次布好时不合格：剪短枝、加电阻，各救回多少
    python3 sck.py --r50             R50 该取多大：两组 FPGA 模型，电容往小里和往大里各算一遍
"""
import sys

import line
import net
from show import answer, option, plant, rows, table

V, Z0, PS = 3.3, 76.3, 5.70                       # 0.15 mm 宽的走线：阻抗和每毫米的皮秒数
OVER, SLOW = 0.5, 1.5e-9                          # PSRAM 的数据手册：最多冲过头 0.5 V，边沿最慢 1.5 ns
PSRAM = "U3"


def build(tree, driver, series, load="usual"):
    """把一棵树搭成电路。R50 离 U1 不到 2 mm，信号走一趟才 10 ps，当成和驱动器串在一起。"""
    start = tree[0][0]
    nodes = {start: [line.Source(line.ramp(V, driver["edge"] * 1e-9), driver["r"] + series)]}
    for a, b, mm in tree:
        near, far = line.line(Z0, max(mm * PS, 1.0) * 1e-12)       # 再短也要走一步
        nodes.setdefault(a, []).append(near)
        nodes.setdefault(b, []).append(far)
    for ref in list(nodes)[1:]:
        if ref.startswith("岔口"):
            continue
        if ref not in net.PINS:
            raise SystemExit(f"SCK 上多了一个 {ref}：先在 data/pins.csv 里写上它的脚有多少电容")
        if net.PINS[ref][load]:
            nodes[ref].append(line.Cap(net.PINS[ref][load] * 1e-12))
        if ref.startswith("R"):
            nodes[ref].append(line.Source(V, net.ohms(ref)))       # 上拉电阻
    return nodes


def edge(ts, v):
    """20 % 到 80 % 要多久：数据手册就是这样量时钟边沿的。"""
    first = {x: next(t for t, y in zip(ts, v) if y >= x * V) for x in (0.2, 0.8)}
    return first[0.8] - first[0.2]


def judge(tree, driver, series, load="usual"):
    """PSRAM 的脚上：冲过头多少，边沿多慢，合不合格。"""
    ts, v = line.run(build(tree, driver, series, load), 8e-9)
    over, slow = max(v[PSRAM]) - V, edge(ts, v[PSRAM])
    return over, slow, over <= OVER and slow <= SLOW


def yes(ok):
    return "是" if ok else "否"


def redo(fast, lead, now, r50):
    """第一次布好的板子，只改一样，和现在的板子。lead 是 U1 到 R50 的那一小截。"""
    first = net.sck("first")[2]
    cut = [(a, b, 6.0 if b == "U9" else mm) for a, b, mm in first]
    out = [(name, more + sum(mm for *_, mm in tree), r, *judge(tree, fast, r)) for name, more, tree, r in (
        ("第一次布好", 0.0, first, 0.0), ("只加一只电阻", 0.0, first, r50),
        ("只把去 U9 的枝剪到 6 mm", 0.0, cut, 0.0), ("现在的板子", lead, now, r50))]
    print("FPGA（快的模型）在推，看 PSRAM 的脚：冲过头不能超过 0.5 V，边沿不能慢于 1.5 ns")
    table(("", "线一共 mm", "电阻 Ω", "冲过头 V", "边沿 ns", "合格"),
          [(n, f"{mm:.0f}", f"{r:g}", f"{o:+.2f}", f"{s * 1e9:.2f}", yes(ok)) for n, mm, r, o, s, ok in out])


def sweep(models, now):
    """每只电阻都挑最坏的情况：两组 FPGA 模型，电容往小里、往大里。"""
    out = []
    for r in (0, 4.7, 10, 12, 15, 22, 33):
        got = [judge(now, d, r, load) for d in models for load in ("light", "heavy")]
        out.append((r, max(g[0] for g in got), max(g[1] for g in got), all(g[2] for g in got)))
    print("两组 FPGA 模型都算；电容往小里、往大里各取一遍（data/pins.csv），只留最坏的")
    table(("R50 Ω", "最多冲过头 V", "最慢的边沿 ns", "都合格"),
          [(f"{r:g}", f"{o:+.2f}", f"{s * 1e9:.2f}", yes(ok)) for r, o, s, ok in out])


def main():
    plant(line, sys.modules[__name__])
    fast, slow, chip = rows("drivers.csv")
    lead, r50, now = net.sck()
    if "--redo" in sys.argv:
        return redo(fast, lead, now, r50)
    if "--r50" in sys.argv:
        return sweep((fast, slow), now)
    values = sorted({0.0, r50, 33.0, option("--r", 0.0)})
    out = [(d["label"], r, *judge(now, d, r)) for d in (fast, slow, chip) for r in values]
    out = [(n, f"{r:g}", f"{o:+.2f}", f"{s * 1e9:.2f}", yes(ok)) for n, r, o, s, ok in out]
    if "--json" in sys.argv:
        def wave(tree, d, r):
            return line.run(build(tree, d, r), 5e-9)[1][PSRAM][::5]
        first = net.sck("first")[2]
        answer({"rows": [q[:4] for q in out], "ohms": r50, "dt": 5 * line.DT, "waves": {
            "before": wave(first, fast, 0.0), "after": wave(now, fast, r50),
            "kept": wave(now, chip, r50), "zero": wave(now, chip, 0.0)}})
        return
    print(f"看 PSRAM 的脚：冲过头不能超过 {OVER} V，时钟边沿（20 – 80 %）不能慢于 {SLOW * 1e9:.1f} ns")
    table(("谁在推", "串联 Ω", "冲过头 V", "边沿 ns", "合格"), out)


if __name__ == "__main__":
    main()
