#!/usr/bin/env python3
"""一片晶圆走过封装线：能切出多少颗，知道速度的几道工序各要多久。

    python3 -B line.py                   我们的裸片铺满一片 200 mm 晶圆，一台机器各做多久
    python3 -B line.py street [1.0]      划片槽从 50 加宽到 150 µm，少多少颗；后面可以写裸片的边长（mm）
    python3 -B line.py bend              线长一倍、细一半，塑封的时候被冲弯多少

这是假想：真的流片，一片晶圆上挤着很多人的设计，我们只占一格。没有查到公开速度的工序（研磨、塑封一模几颗、测试一颗几秒）不算，也不猜。
"""
from __future__ import annotations

import json
import math
import sys

import bond

WAFER, EDGE = 200.0, 3.0            # 晶圆直径；最外一圈不用，mm
STREET = 0.08                       # 划片槽，取
SAW = 50.0                          # 刀走多快，mm/s；硅片用镍基刀 25 – 75 [ADT]
ATTACH = 20000                      # 粘片机，颗 / 小时，最多 [BESI]
WIRES = 17                          # 打线机，根 / 秒，最多 [UW-EQ]
HANDLER = 30000                     # 测试、外观检查、编带的一台机器，颗 / 小时，最多 [COHU]
REEL = 2500                         # 一盘 [TI-PM]


def dies(w: float, h: float, street: float = STREET, wafer: float = WAFER, edge: float = EDGE) -> int:
    """四个角都落在晶圆里的裸片有几颗。网格的起点试四种，取最多的。"""
    a, b, r = w + street, h + street, wafer / 2 - edge

    def whole(ox: float, oy: float) -> int:
        n = 0
        for i in range(-math.ceil(r / a) - 1, math.ceil(r / a) + 1):
            x = max(abs((i + ox) * a), abs((i + 1 + ox) * a))
            if x < r:
                y = math.sqrt(r * r - x * x)                                      # 这一列里，上下各到这么远
                n += math.floor(y / b - oy + 1e-9) + math.floor(y / b + oy + 1e-9)
        return n
    return max(whole(ox, oy) for ox in (0, 0.5) for oy in (0, 0.5))


def cuts(w: float, h: float, street: float = STREET, wafer: float = WAFER) -> tuple[int, float]:
    """横竖一共切几刀，刀在硅里走多少米。"""
    n, total = 0, 0.0
    for step in (w + street, h + street):
        for i in range(-int(wafer / 2 / step), int(wafer / 2 / step) + 1):
            n += 1
            total += 2 * math.sqrt((wafer / 2) ** 2 - (i * step) ** 2)
    return n, total / 1000


def stations(dia: bond.Diagram | None = None) -> dict:
    dia = dia or bond.ours()
    w, h = dia.die
    n, wires = dies(w, h), len(dia.bonded)
    k, metres = cuts(w, h)
    return dict(die=[w, h], dies=n, wires=wires, cuts=k, metres=metres, saw=metres * 1000 / SAW / 3600, attach=n / ATTACH, bond=n * wires / WIRES / 3600, test=n / HANDLER, reels=n / REEL, ratio=(n * wires / WIRES / 3600) / (n / ATTACH))


def main(argv: list[str]) -> int:
    what = next((a for a in argv if a != "--json"), "")
    if what == "street":
        size = next((float(a) for a in argv[1:] if a != "--json"), 0.0)
        w, h = (size, size) if size else bond.ours().die
        rows = [(s, dies(w, h, s / 1000)) for s in (50, 80, 100, 150)]
        if "--json" in argv:
            print(json.dumps(rows))
            return 0
        print(f"裸片 {w:.2f} × {h:.2f} mm")
        for s, n in rows:
            print(f"划片槽  {s:3d} µm  {n:5d} 颗  比最窄的少 {100 * (1 - n / rows[0][1]):2.0f}%")
    elif what == "bend":
        # 两头固定的细梁，均匀受力：弯曲 = w l⁴ / (384 E I)。I 和直径的四次方成正比，料流的推力 w 和直径成正比
        print(f"线长一倍，弯 {2 ** 4} 倍；线径减半，弯 {2 ** 3} 倍")
    else:
        s = stations()
        if "--json" in argv:
            print(json.dumps(s))
            return 0
        print(f"200 mm 晶圆，{s['die'][0]:.2f} × {s['die'][1]:.2f} mm 的裸片，划片槽 80 µm：{s['dies']} 颗")
        print(f"切割　　　　{s['saw']:5.1f} 小时　{s['cuts']} 刀，在硅里走 {s['metres']:.0f} m，每秒 {SAW:.0f} mm")
        print(f"粘片　　　　{s['attach']:5.1f} 小时　每小时最多 {ATTACH} 颗")
        print(f"打线　　　　{s['bond']:5.1f} 小时　每颗 {s['wires']} 根，每秒最多 {WIRES} 根")
        print(f"测试和编带　{s['test']:5.1f} 小时　每小时最多 {HANDLER} 颗，装 {s['reels']:.1f} 盘")
        print(f"一台粘片机，要 {s['ratio']:.0f} 台打线机才跟得上")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
