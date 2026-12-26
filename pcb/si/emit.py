"""SCK 会不会吵到收音机？把它的电流拆成谐波，每个谐波乘上回路面积，再和法规的限值比。

    python3 emit.py                  板子上焊得出来的几对：谁在推，SCK 多快，R50 焊几欧；第一对还列出谐波
    python3 emit.py --edge 2         第一对的边沿换成 2 ns
    python3 emit.py --r 22           第一对的 R50 换成 22 Ω
    python3 emit.py --mhz 25         第一对的时钟快一倍（没有这样的板子，只是看看差多少）
每一对都算两遍：平面完整，和平面上切了一道 20 mm 的缝。
"""
import cmath
import math
import sys

import line
import net
import sck
import slot
from show import answer, option, plant, rows, table

FAR, LOWEST = 3.0, 30e6                           # 天线在 3 m 外；法规从 30 MHz 管起
LIMITS = ((88e6, 40.0), (216e6, 43.5), (960e6, 46.0), (1e12, 54.0))     # FCC 15.109，3 m，住宅用


def limit(f):
    return next(db for top, db in LIMITS if f < top)


def pairs(r50):
    """焊得出来的几对：谁在推，R50 焊几欧。SCK 跟着处理器的时钟走，多快写在 drivers.csv 里。"""
    fast, slow, chip = rows("drivers.csv")
    return [(fast, r50), (fast, 0.0), (slow, r50), (chip, 0.0)]


def areas(lead, tree):
    """回路面积：平面完整，和切了缝。

    平面完整的时候，圈是走线和平面之间的窄缝，平面里还有一个镜像。整张网的铜都算上，处处当成流着全部的电流：往大了算。
    """
    return 2 * slot.H * (lead + sum(mm for *_, mm in tree)) * 1e-3, slot.cross(20).area()


def current(tree, driver, series):
    """SCK 走一个完整的周期，U1 送出去的电流（A）。每 10 ps 取一个点。"""
    tr, r, half = driver["edge"] * 1e-9, driver["r"] + series, 0.5e-6 / driver["mhz"]

    def clock(t):
        return sck.V * (min(t / tr, 1.0) - min(max((t - half) / tr, 0.0), 1.0))
    nodes, start = sck.build(tree, driver, series), tree[0][0]
    nodes[start][0] = line.Source(clock, r)
    ts, v = line.run(nodes, 2 * half)
    return [(clock(t) - u) / r for t, u in zip(ts[::10], v[start][::10])]


def harmonics(wave, count):
    """第 1 到 count 个谐波的有效值。"""
    n = len(wave)
    return [math.sqrt(2) * abs(sum(x * cmath.exp(-2j * math.pi * k * i / n)
                                   for i, x in enumerate(wave))) / n for k in range(1, count + 1)]


def field(f, area, amps):
    """小回路在 3 m 外的电场，dBµV/m。263e-16 已经算进了地面的反射（TI SLVAEX2 的公式 1）。"""
    return 20 * math.log10(263e-16 * f * f * area * amps / FAR * 1e6)


def spectrum(tree, driver, series, loops):
    """30 MHz 到 1 GHz，一个谐波一行：频率，电流，平面完整时的电场，切了缝的电场，限值。"""
    step, out = driver["mhz"] * 1e6, []
    for k, amps in enumerate(harmonics(current(tree, driver, series), int(1e9 / step)), 1):
        f = k * step
        if f >= LOWEST:
            out.append((f, amps, *(field(f, a, amps) for a in loops), limit(f)))
    return out


def worst(out, col):
    """离限值最近的那个谐波：超过多少 dB（负数是还剩多少），在哪个频率。"""
    return max((r[col] - r[4], r[0]) for r in out)


def main():
    plant(sys.modules[__name__], slot, line)
    lead, r50, tree = net.sck()
    who, loops = pairs(r50), areas(lead, tree)
    first = who[0][0]
    who[0] = dict(first, **{k: option("--" + k, first[k]) for k in ("edge", "mhz")}), option("--r", r50)
    out = [spectrum(tree, d, r, loops) for d, r in who]
    if answer({"pairs": [{"who": d["label"], "mhz": d["mhz"], "rows": got} for (d, _), got in zip(who, out)]}):
        return
    print(f"回路面积：完整的平面 {loops[0] * 1e6:.0f} mm²，切了缝 {loops[1] * 1e6:.0f} mm²")
    print(f"{who[0][0]['label']}推，SCK {who[0][0]['mhz']:g} MHz，挑几个谐波：")
    table(("谐波 MHz", "电流 mA", "完整 dBµV/m", "切了缝 dBµV/m", "限值"),
          [(f"{f / 1e6:g}", f"{a * 1e3:.2f}", f"{x:.0f}", f"{y:.0f}", f"{lim:g}")
           for f, a, x, y, lim in out[0] if round(f / who[0][0]["mhz"] / 1e6) in (3, 5, 9, 15, 25, 35, 45, 55, 65, 75)])
    print("每一对离限值最近的谐波。负数：还剩多少；正数：超了多少")
    table(("谁在推", "SCK MHz", "边沿 ns", "R50 Ω", "完整的平面", "切了缝"),
          [(d["label"], f"{d['mhz']:g}", f"{d['edge']:g}", f"{r:g}",
            *("{:+.1f} dB，{:g} MHz".format(db, f / 1e6) for db, f in (worst(got, 2), worst(got, 3))))
           for (d, r), got in zip(who, out)])


if __name__ == "__main__":
    main()
