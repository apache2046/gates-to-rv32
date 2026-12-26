#!/usr/bin/env python3
"""画原理图时的尺子：一个符号的每只引脚在哪里。单位是格（2.54 mm），y 朝下，从符号的原点算起。

    pins.py Memory_Flash:W25Q128JVS              库:符号
    pins.py Transistor_FET:BSS138 90 y           转 90 度，再左右翻
"""

from lib import board, kicad
from lib import symbols as sym
from lib.part import G

SIDES = (((-1, 0), "左"), ((1, 0), "右"), ((0, -1), "上"), ((0, 1), "下"))


def main() -> None:
    ap = board.parser(__doc__)
    ap.add_argument("symbol")
    ap.add_argument("rot", nargs="?", type=int, default=0)
    ap.add_argument("mirror", nargs="?", default="")
    a = ap.parse_args()
    kicad.need("查符号库")
    d = sym.describe(a.symbol)
    print(f"{a.symbol}：{d['Description']}\n  封装 {d['Footprint'] or '没有指定'}")
    pins = sym.pins(a.symbol)
    for unit in sorted({p.unit for p in pins} - {0}) or [0]:
        x0, y0, x1, y1 = (v / G for v in sym.body(a.symbol, unit))
        print(f"  单元 {unit}：外框 x {x0:g} … {x1:g}，y {-y1:g} … {-y0:g}")
        for way, name in SIDES:
            row = []
            for p in pins:
                if p.unit in (0, unit) and sym.outward(p, a.rot, a.mirror) == way:
                    x, y = (v / G for v in sym.place(p.x, p.y, a.rot, a.mirror))
                    row.append((y, x, f"{p.num}:{p.name}({x:g}, {y:g}){'隐藏' if p.hidden else ''}"))
            if row:
                print(f"    {name}  " + "  ".join(t for _, _, t in sorted(row)))


if __name__ == "__main__":
    main()
