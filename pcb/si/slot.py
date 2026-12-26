"""平面上切一道缝，走线从缝上跨过去：回流电流得绕多远？

    python3 slot.py                  四层板；缝从板边切进来，切过走线再往前 0 – 20 mm
    python3 slot.py --row 6          把缝挪到别的地方（第几行；走线从第 4 行走到第 26 行）
"""
import sys

import plane
from show import answer, option, plant, table

NX, NY, H, COPPER = 40, 30, 0.2104e-3, 15.2e-6    # 我们的四层板
COL, TOP, END = 12, 4, 26                         # 走线是一条竖线：第 12 列，从第 4 行到第 26 行
STEP, EDGE = 3.3 / (20 + 76.3), 0.32e-9           # FPGA 的一个快边沿：34 mA，在 0.32 ns 里流起来


def cross(past, row=15):
    """缝宽 1 mm，从左边板边一直切到走线右边 past 毫米。past = 0 表示没有缝。返回解出来的电流。"""
    slot = [(row, i) for i in range(COL + past)] if past else []
    board = plane.Plane(NX, NY, H, copper=COPPER, slot=slot)
    return board.solve([(COL, TOP), (COL, END)], plane.INF)


def main():
    plant(plane, sys.modules[__name__])
    row = int(option("--row", 15))
    flows = {p: cross(p, row) for p in (0, 5, 10, 20)}
    if answer({"psi": {p: s.psi for p, s in flows.items()},
               "area": {p: s.area() for p, s in flows.items()}}):
        return
    base, rows = flows[0].henry(), []
    for past, s in flows.items():
        more = s.henry() - base
        rows.append((past, f"{s.area() * 1e6:.0f}", f"{s.henry() * 1e9:.1f}", f"{more * 1e9:.1f}",
                     f"{more * STEP / EDGE:.2f}"))
    print(f"四层板，走线长 {END - TOP} mm，电流足够快")
    table(("缝越过走线 mm", "绕出去 mm²", "回路 nH", "多出 nH", "缝两边差 V"), rows)
    print(f"最后一列：{STEP * 1e3:.0f} mA 在 {EDGE * 1e9:g} ns 里流起来，多出的电感上有多少电压")


if __name__ == "__main__":
    main()
