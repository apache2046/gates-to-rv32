"""一个台阶送进一根线。波在两头来回弹，先用手算，再和仿真器对。

    python3 bounce.py                  驱动器 20 Ω，线 50 Ω、走一趟 300 ps，线尾什么也不接
    python3 bounce.py --rs 50          换驱动器的电阻
    python3 bounce.py --rl 50          线尾接一只 50 Ω 的电阻到地
    python3 bounce.py --ng             换成我们板子上的线，再和 ngspice 比一遍
"""
import sys

import line
import ng
from show import answer, option, plant, table

V, TD = 3.3, 300e-12


def gamma(r, z0):
    """反射系数：来 1 伏的波，回去多少。开路是 +1，短路是 −1，r 等于 z0 就是 0。"""
    return (r - z0) / (r + z0) if r != float("inf") else 1.0


def by_hand(rs, z0, rl, trips):
    """一趟一趟地算：第一个波有多高，到了一头弹回去多少，这一头的电压又变成多少。"""
    wave = V * z0 / (rs + z0)                     # 刚出发，驱动器眼里这根线就是一只 z0 的电阻
    ends, out = [wave, 0.0], [(0, 0, wave, wave)]
    for k in range(1, trips):
        here = k % 2                              # 单数趟到线尾，双数趟回到源端
        back = wave * gamma(rl if here else rs, z0)
        ends[here] += wave + back                 # 这一头的电压：来的波加上回去的波
        out.append((k, here, wave, ends[here]))
        wave = back
    return out


def simulate(rs, z0, rl, trips):
    a, b = line.line(z0, TD)
    far = [b, line.Source(0.0, rl)] if rl != float("inf") else [b]
    nodes = {"源端": [a, line.Source(V, rs)], "线尾": far}
    return line.run(nodes, trips * TD)[1]


def against_ngspice():
    """我们板子上的线：76 Ω，50 mm 长，线尾是一个 6 pF 的输入脚；边沿 0.32 ns。"""
    z0, td, rs, c, tr = 76.3, 285e-12, 20.0, 6e-12, 0.32e-9
    a, b = line.line(z0, td)
    ts, v = line.run({"near": [a, line.Source(line.ramp(V, tr), rs)], "far": [b, line.Cap(c)]}, 4e-9)
    rows = ng.run([f"V1 s 0 PWL(0 0 {tr} {V})", f"R1 s near {rs}",
                   f"T1 near 0 far 0 Z0={z0} TD={td}", f"C1 far 0 {c}"],
                  "tran 0.25p 4n 0 0.25p", ["v(near)", "v(far)"])
    if rows is None:
        print(ng.MISSING)
        return
    gap = max(abs(x - ng.at(rows, t, col)) for col, name in ((1, "near"), (2, "far"))
              for t, x in zip(ts[1:], v[name][1:]))
    top = max(v["far"])
    if not answer({"t": ts, "near": v["near"], "far": v["far"], "gap": gap}):
        print(f"线尾最高到 {top:.3f} V；ngspice 说 {max(r[2] for r in rows):.3f} V")
        print(f"四千步里，两条曲线最多差 {gap * 1e6:.0f} µV")


def main():
    plant(line, sys.modules[__name__])
    if "--ng" in sys.argv:
        return against_ngspice()
    rs, z0, rl = option("--rs", 20.0), option("--z0", 50.0), option("--rl", float("inf"))
    trips = int(option("--trips", 8))
    volts = simulate(rs, z0, rl, trips)
    rows = []
    for k, here, wave, v in by_hand(rs, z0, rl, trips):
        name = ("源端", "线尾")[here]
        sim = volts[name][round((k + 0.5) * TD / line.DT)]            # 两次到达的正中间，看一眼
        rows.append((k, name, wave, v, sim))
    if answer({"rows": rows, "volts": volts, "dt": line.DT}):
        return
    print(f"驱动器 {rs:g} Ω，线 {z0:g} Ω，走一趟 {TD * 1e12:.0f} ps，台阶 {V} V")
    print(f"  反射系数：源端 {gamma(rs, z0):+.3f}，线尾 {gamma(rl, z0):+.3f}")
    print(f"  刚出发：线上 {rows[0][2]:.3f} V，{rows[0][2] / z0 * 1e3:.1f} mA")
    table(("时刻 ns", "波到了", "来的波 V", "手算 V", "仿真 V"),
          [(f"{k * TD * 1e9:.1f}", name, f"{w:+.3f}", f"{v:.3f}", f"{s:.3f}")
           for k, name, w, v, s in rows])


if __name__ == "__main__":
    main()
