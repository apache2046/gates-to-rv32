"""芯片左下角 0.56 mm 见方的一块，一层一层搭起来，也可以拆开。单位 µm，竖着放大了六倍。图形取自第二颗芯片的 GDS（填充以前），由 asic/chip/survey.py 量出来；
各层的高度取自 src/scenes/data/stack_sg13g2.csv。挨得不到 1.8 µm 的图形并成了一片，细过 1.2 µm 的线没有画；过孔只画了封口环里连成线的那些。"""
# data: asic/chip/rec/shapes_scene_sram.json
# data: src/scenes/_sky130.py
import json
from pathlib import Path

import _sky130 as cut2d
from kit import Scene

D = json.loads((Path(__file__).resolve().parents[2] / "asic/chip/rec/shapes_scene_sram.json").read_text(encoding="utf-8"))["corner"]
K, F = 0.1, D["side"]
Z = {"Activ": (-0.4, 0.02), "Cont": (0, .64), "Metal1": (.64, 1.06), "Via1": (1.06, 1.6), "Metal2": (1.6, 2.09), "Via2": (2.09, 2.63), "Metal3": (2.63, 3.12), "Via3": (3.12, 3.66), "Metal4": (3.66, 4.15),
     "Via4": (4.15, 4.69), "Metal5": (4.69, 5.18), "TopVia1": (5.18, 6.03), "TopMetal1": (6.03, 8.03), "TopVia2": (8.03, 10.83), "TopMetal2": (10.83, 13.83), "Passiv": (13.83, 15.73)}
MAT = {"Activ": "pdiff", "Metal1": "met1", "Metal2": "met2", "Metal3": "met3", "Metal4": "met4", "Metal5": "met5", "TopMetal1": "aluminium", "TopMetal2": "aluminium"}

s = Scene(azim=-32, elev=34, size=(1400, 980), margin=0.05, zscale=6.0, exposure=0.2)


def put(*names, tint=None):
    for n in names:
        lo, hi = Z[n]
        mat = MAT.get(n, "tungsten")
        s.boxes(mat, [(a * K, b * K, lo, c * K, d * K, hi) for a, b, c, d in D[n]["r"]], bevel=0, tint=tint)
        for p in D[n]["p"]:
            s.prism(mat, [(x * K, y * K) for x, y in zip(p[::2], p[1::2])], lo, hi, bevel=0, tint=tint)


s.step("硅面", "橙色的是扩散区。外圈一条细线是封口环的脚，中间宽宽的一带是 IO 单元，再往里是一排排标准单元")
with s.group("si", "硅面"):
    s.box("die", (0, 0, -5), (F, F, -0.4), bevel=0)
    put("Activ")
s.label("封口环的脚", (34.3, 260, 0), side="L", steps=(1, 1))
s.label("IO 单元", (520, 262, 0), side="R", sub="晶体管、二极管、保护环", steps=(1, 1))
s.label("标准单元", (450, 480, 0), side="T", steps=(1, 1))
s.step("五层薄金属", "封口环一层也不缺。焊盘底下已经有了框，IO 单元里的电源线从头通到尾")
with s.group("thin", "五层薄金属", lift=(0, 0, 22)):
    put("Cont", "Metal1", "Via1", "Metal2", "Via2", "Metal3", "Via3", "Metal4", "Via4", "Metal5")
s.label("封口环", (34.3, 200, 5.18), side="L", sub="每一层都绕芯片一圈", steps=(2, 3))
s.step("两层厚金属", "焊盘、绕着芯片走的电源环，和内核自己的电源环，都在这两层")
with s.group("tm1", "TopMetal1", lift=(0, 0, 46)):
    put("TopVia1", "TopMetal1", tint="#c3c8d0")
with s.group("tm2", "TopMetal2", lift=(0, 0, 72)):
    put("TopVia2", "TopMetal2", tint="#aab3c0")
pads = sorted((r for r in D["Passiv"]["r"] if 500 < r[2] - r[0] < 800 and 500 < r[3] - r[1] < 800), key=lambda r: r[0])
low = [r for r in pads if r[1] < 1000]
q = low[0]
s.label("打线焊盘", ((q[0] + q[2]) / 2 * K, (q[1] + q[3]) / 2 * K, 13.83), side="B", steps=(3, 4))
s.label("引脚的电源环", (510, 232, 13.83), side="R", sub="3.3 V 和地，各两道宽的", steps=(3, 3))
s.label("内核的电源环", (530, 341, 8.03), side="R", sub="1.2 V 和地", steps=(3, 3))
s.step("盖上玻璃", "最后盖一层两微米厚的玻璃，只在焊盘上开窗。最外面断开的那道沟，不让裂纹顺着玻璃爬进来")
with s.group("glass", "钝化层", lift=(0, 0, 100)):
    hole = [tuple(v * K for v in r) for r in D["Passiv"]["r"]]
    for pts, holes in cut2d.outline(cut2d.minus([(0.0, 0.0, float(F), float(F))], hole)):
        s.prism("nitride", pts, *Z["Passiv"], holes=holes, bevel=0, alpha=0.2, tint="#9cc3d6")
s.label("断开的沟", (27.1, 230, 13.83), side="L", steps=(4, 4))
s.label("窗", ((low[2][0] + low[2][2]) / 2 * K, (low[2][1] + low[2][3]) / 2 * K, 13.83), side="R", sub="线从这里焊上去", steps=(4, 4))
s.done()
