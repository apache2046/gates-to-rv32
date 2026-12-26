"""四条流传很广的说法，各算一笔。

    python3 myths.py
"""
import math
import sys

import field
import line
import net
import sck
from show import answer, plant, rows

W, H, T, ER = 0.35, 0.2104, 0.035, 4.4            # 50 Ω 的外层走线
V, FAST = 3.3, 0.32e-9


def bump(z0, farads, tr=FAST):
    """线的正中间多出一点电容，两头都匹配：近端看见多大的反射（伏）。"""
    a, b = line.line(z0, 400e-12)
    c, d = line.line(z0, 400e-12)
    nodes = {"近": [a, line.Source(line.ramp(2 * V, tr), z0)], "中": [b, c, line.Cap(farads)],
             "远": [d, line.Source(0.0, z0)]}
    ts, v = line.run(nodes, 2e-9)
    return max(abs(x - V * min(t / tr, 1.0)) for t, x in zip(ts, v["近"]))


def main():
    plant(field, line, sys.modules[__name__])
    z0, _, c, _ = field.one(W, H, T, ER)
    corner = W * c * 1e-3                         # 拐角那个方块全部算成多出来的电容，这已经是往大了算
    back = bump(z0, corner)
    ohms = 1.68e-8 * 50e-3 / (W * 1e-3 * T * 1e-3)
    via = 1.6 / 5 * (1 + math.log(4 * 1.6 / 0.4)) * 1e-9
    # 我们的板子：从 U1 到 PSRAM，时钟和四根数据线各走多远
    reach = [net.far("SCK_U1", "R50") + net.far("QSPI_SCK", sck.PSRAM)] + [net.far(f"QSPI_IO{k}", sck.PSRAM) for k in range(4)]
    apart, quick = max(reach) - min(reach), max(d["mhz"] for d in rows("drivers.csv"))
    if answer({"corner": corner, "back": back, "via": via, "ohms": ohms, "reach": reach}):
        return
    print("直角拐弯会毁掉信号")
    print(f"    多 {corner * 1e15:.0f} fF，反射 {back * 1e3:.0f} mV，是 {V} V 的 {100 * back / V:.1f} %")
    print("过孔会毁掉信号")
    print(f"    {via * 1e9:.1f} nH；边沿 {FAST * 1e9:g} ns 时反射 {100 * via / (2 * z0 * FAST):.1f} %")
    print("QSPI 的几根线必须一样长")
    print(f"    我们的板子：到 PSRAM 最短 {min(reach):.0f} mm，最长 {max(reach):.0f} mm，差 {apart * sck.PS:.0f} ps；"
          f"SCK 最快 {quick:g} MHz，半个周期 {5e5 / quick:.0f} ps")
    print("50 Ω 可以用万用表量出来")
    print(f"    50 mm 的走线，直流电阻 {ohms * 1e3:.0f} mΩ")


if __name__ == "__main__":
    main()
