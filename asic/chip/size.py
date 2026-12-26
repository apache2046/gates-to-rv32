"""芯片要多大：焊盘要一圈的长度，电路要中间的面积，两样里要得多的那一样说了算。只用标准库。

    python3 size.py                     几种焊盘数、几种电路大小，边长各是多少，被谁限制
    python3 size.py 56 1.0              56 个焊盘，电路要 1.0 mm²

尺寸和 ring.py、chip.yaml 里的是同一套：IO 单元宽 80 µm，角上 180 µm，单元外面留 140 µm 放打线焊盘和封口环；
IO 单元往里再让出 45 µm 给内核的两圈电源环，电路才开始。加起来，从芯片的边到电路每边 365 µm。
"""
from __future__ import annotations

import sys
from math import ceil, sqrt

import ring

PAD, CORNER, EDGE = ring.PAD_W, ring.CORNER, ring.EDGE
BORDER = EDGE + CORNER + 45                         # 140 + 180 + 45 = 365
EURO = 2800                                         # 每平方毫米多少欧元，见正文最后一节的出处


def for_pads(n: int) -> float:
    """n 个焊盘平均放在四边，边长至少多少 µm。"""
    return PAD * ceil(n / 4) + 2 * CORNER + 2 * EDGE


def for_core(mm2: float) -> float:
    """电路要 mm2 平方毫米（正方形），边长至少多少 µm。"""
    return sqrt(mm2) * 1000 + 2 * BORDER


def die(n: int, mm2: float) -> dict:
    a, b = for_pads(n), for_core(mm2)
    side = max(a, b)
    room = (side - 2 * BORDER) ** 2 / 1e6            # 环里面实际有多大地方
    return {"side": side, "pads": a, "core": b, "by": "焊盘" if a >= b else "电路", "area": side ** 2 / 1e6, "room": room, "share": 1 - room / (side ** 2 / 1e6)}


def main(args: list[str]) -> int:
    if len(args) == 2:
        n, mm2 = int(args[0]), float(args[1])
        d = die(n, mm2)
        print(f"{n} 个焊盘要边长 {d['pads']:.0f} µm，{mm2:g} mm² 的电路要边长 {d['core']:.0f} µm：由{d['by']}决定")
        print(f"芯片 {d['side']:.0f} × {d['side']:.0f} µm = {d['area']:.2f} mm²，环里面 {d['room']:.2f} mm²，用掉 {mm2 / d['room'] * 100:.0f} %；"
              f"焊盘环和边上的空地占 {d['share'] * 100:.0f} %")
        return 0
    if args:
        sys.exit(__doc__)
    areas = (0.1, 0.5, 1, 2, 5, 10)
    print("芯片的边长（µm）。P：被焊盘限制；C：被电路限制")
    print("  焊盘数   " + "".join(f"{a:>7g} mm² " for a in areas) + " ← 电路要多大")
    for n in (16, 32, 48, 56, 100, 160):
        ds = [die(n, a) for a in areas]
        print(f"  {n:>5}    " + "".join(f"  {d['side']:6.0f} {'P' if d['by'] == '焊盘' else 'C'} " + " " for d in ds))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
