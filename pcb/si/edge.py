"""多长才算一根线？和时钟多快没有关系，要看边沿有多长。

    python3 edge.py                  过冲随“线长 / 边沿长”怎样变；三条流行的规矩各说多长
    python3 edge.py --json           另外给出三种边沿走同一根 50 mm 的线的波形
"""
import sys

import line
from show import answer, plant, table

V, Z0, PS = 3.3, 76.3, 5.70                       # 我们板子上 0.15 mm 宽的走线（见 z0.py）


def far_end(rs, td, tr, t_end):
    """驱动器 rs，直边沿 tr，线走一趟 td，线尾开路：线尾的电压。"""
    a, b = line.line(Z0, td)
    return line.run({"近": [a, line.Source(line.ramp(V, tr), rs)], "远": [b]}, t_end)


def overshoot(rs, ratio, tr=1e-9):
    """线长是边沿长的 ratio 倍时，线尾冲过头多少（占摆幅的几分之几）。"""
    td = ratio * tr
    return max(far_end(rs, td, tr, tr + 6 * td)[1]["远"]) / V - 1


def main():
    plant(line, sys.modules[__name__])
    ratios = ((1 / 10, "1/10"), (1 / 6, "1/6"), (1 / 3, "1/3"), (1 / 2, "1/2"), (1.0, "1"))
    over = [(name, *(overshoot(rs, r) for rs in (20.0, 53.0))) for r, name in ratios]
    edges = (0.32, 1.75, 5.0)
    if "--json" in sys.argv:
        waves = {str(tr): far_end(20.0, 50 * PS * 1e-12, tr * 1e-9, 9e-9)[1]["远"][::10] for tr in edges}
        answer({"over": over, "waves": waves, "dt": 10 * line.DT})
        return
    print(f"一根 {Z0:g} Ω 的线，线尾开路：过冲占摆幅的多少")
    table(("线长 / 边沿长", "20 Ω 的驱动器", "53 Ω 的驱动器"),
          [(name, f"{100 * a:.0f} %", f"{100 * b:.0f} %") for name, a, b in over])
    print(f"\n信号走 1 mm 要 {PS:.2f} ps。多长算一根线（mm），三条规矩")
    table(("边沿 ns", "边沿长 mm", "按 1/6", "按 1/3", "按 1/2"),
          [(f"{tr:.2f}", f"{tr * 1e3 / PS:.0f}", *(f"{tr * 1e3 / PS / k:.0f}" for k in (6, 3, 2)))
           for tr in edges])


if __name__ == "__main__":
    main()
