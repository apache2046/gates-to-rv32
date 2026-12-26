"""端接：让回来的波没有东西可弹。同一根线，几种接法放在一起比。

    python3 term.py                  200 mm、76 Ω 的线，20 Ω 的驱动器，边沿 0.5 ns
    python3 term.py --mm 50          换线长
"""
import sys

import line
from show import answer, option, plant, table

V, Z0, PS, RS, TR = 3.3, 76.3, 5.70, 20.0, 0.5e-9


def wire(mm, series=0.0, load=0.0):
    """驱动器 –（串联电阻）– 半根线 – 中间的接收脚 – 半根线 – 线尾（load 是接到地的电阻，0 表示不接）。"""
    td = mm / 2 * PS * 1e-12
    a, b = line.line(Z0, td)
    c, d = line.line(Z0, td)
    far = [d, line.Source(0.0, load)] if load else [d]
    drive = line.Source(line.ramp(V, TR), RS + series)
    ts, v = line.run({"近": [a, drive], "中间": [b, c], "线尾": far}, 50 * td + 2 * TR)
    return ts, v


def held(ts, v, lo=0.3, hi=0.7):
    """电压从 30 % 爬到 70 % 摆幅，用了多久：波停在半路，这个数就大。"""
    first = next(t for t, x in zip(ts, v) if x >= lo * V)
    return next((t for t, x in zip(ts, v) if x >= hi * V), ts[-1]) - first


def main():
    plant(line, sys.modules[__name__])
    mm = option("--mm", 200.0)
    ways = (("什么也不加", 0.0, 0.0), ("串联 56 Ω", Z0 - RS, 0.0), ("线尾并联 76 Ω", 0.0, Z0))
    rows, waves = [], {}
    for name, series, load in ways:
        ts, v = wire(mm, series, load)
        rows.append((name, max(v["线尾"]), v["线尾"][-1], held(ts, v["中间"]) * 1e9,
                     held(ts, v["线尾"]) * 1e9, 1e3 * V / (RS + load) if load else 0.0))
        waves[name] = {k: x[:9000:5] for k, x in v.items()}
    if answer({"rows": rows, "waves": waves, "dt": 5 * line.DT}):
        return
    print(f"{mm:g} mm 的线，{Z0:g} Ω，驱动器 {RS:g} Ω，边沿 {TR * 1e9:g} ns")
    table(("接法", "线尾最高 V", "停在 V", "中间过半 ns", "线尾过半 ns", "高电平时 mA"),
          [(n, f"{a:.2f}", f"{b:.2f}", f"{c:.2f}", f"{d:.2f}", f"{i:.0f}") for n, a, b, c, d, i in rows])
    print("“过半”是电压从 30 % 爬到 70 % 花的时间")


if __name__ == "__main__":
    main()
