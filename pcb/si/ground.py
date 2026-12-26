"""U 形走线下面，电流从平面的哪里回来？从直流算到“无穷快”。

    python3 ground.py                         两层板：走线离平面 1.5 mm，平面是 35 µm 的铜
    python3 ground.py --h 0.21 --cu 15.2      四层板：离平面 0.21 mm，内层铜 15.2 µm
    python3 ground.py --cut                   只看“无穷快”：横着切一刀，和公式比
"""
import math
import sys

import plane
from show import answer, option, plant, table

NX, NY = 40, 30                                   # 板子多大（mm）
U = [(8, 4), (8, 24), (32, 24), (32, 4)]          # 走线：从左上角下去，横着走，再上来。单位是格点
MID, ROW = 20, 24                                 # 切一刀的地方：横着那一段的正中间，它在第 24 行
FREQS = (0, 10e3, 100e3, 1e6, plane.INF)


def name(f):
    return {0: "直流", plane.INF: "无穷快"}.get(f) or (f"{f / 1e6:g} MHz" if f >= 1e6 else f"{f / 1e3:g} kHz")


def cut(flow):
    """横着走的那一段，正中间切一刀：每一行格点流过多少（A/mm）。是复数：各处的电流不一定同步。"""
    return [flow.across[j][MID] for j in range(NY + 1)]


def johnson(d, h):
    """无限长的直走线、无限大的平面、电流变得足够快：离走线 d 处的电流密度。"""
    return 1 / (math.pi * h) / (1 + (d / h) ** 2)


def main():
    plant(plane, sys.modules[__name__])
    h, copper = option("--h", 1.5), option("--cu", 35.0)
    board = plane.Plane(NX, NY, h * 1e-3, copper=copper * 1e-6)
    freqs = FREQS[-1:] if "--cut" in sys.argv else FREQS
    flows = [(f, board.solve(U, f)) for f in freqs]
    if answer({"cut": {name(f): [abs(v) for v in cut(s)] for f, s in flows},
               "psi": {name(f): [[abs(v) for v in r] for r in s.psi] for f, s in flows}}):
        return
    if "--cut" not in sys.argv:
        print(f"U 形走线离平面 {h:g} mm，平面铜厚 {copper:g} µm")
        rows = []
        for f, s in flows:
            under = abs(sum(cut(s)[ROW - 4:ROW + 5]))
            rows.append((name(f), f"{100 * under:.0f} %", f"{s.area() * 1e6:.0f}",
                         f"{s.henry() * 1e9:.1f}", f"{s.ohms() * 1e3:.2f}"))
        table(("电流多快", "走线下 9 mm 宽里", "绕出去 mm²", "回路 nH", "平面 mΩ"), rows)
        return
    line = cut(flows[-1][1])
    print(f"电流足够快，离走线正下方多远，平面里流多少（h = {h:g} mm）")
    table(("距离 mm", "格子算的 A/mm", "公式 A/mm"),
          [(d, f"{abs(line[ROW - d]):.4f}", f"{johnson(d, h):.4f}") for d in (0, 1, 2, 3, 5, 8)])


if __name__ == "__main__":
    main()
