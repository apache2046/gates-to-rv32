"""小电脑的整颗芯片，从做好的 GDS 搭起来。画了什么、没有画什么、数从哪里来，都写在 _padring.py 开头。"""
# data: asic/chip/rec/shapes_scene_computer.json
# data: src/scenes/_padring.py
import _padring as P
from kit import Scene

c = P.Chip("computer")
w, h, k = c.w, c.h, c.k
s = Scene(azim=-32, elev=38, size=(1240, 852), margin=0.04, exposure=0.35)
s.step("整颗芯片", f"{w:.1f} 毫米见方。一圈亮的是焊盘，线就焊在上面；中间是十二块存储器和六万多个标准单元")
c.build(s)
s.label("第 1 脚的焊盘", c.mid(c.west[0]), side="L", sub="和封装上的次序一样", steps=(1, 1))
s.label("打线焊盘", c.mid(c.south[4]), side="L", sub="70 µm 见方", steps=(1, 1))
s.label("IO 单元和电源环", (c.mid(c.south[9])[0], -h / 2 + 0.235, P.TM2[1]), side="R", steps=(1, 1))
rams = {}
for n, *b in c.d["ram"]:
    rams.setdefault("右" if b[0] > 0 else "左", []).append(b)
left, right = sorted(rams["左"], key=lambda b: b[1]), sorted(rams["右"], key=lambda b: b[1])
assert (len(left), len(right)) == (10, 2)                                     # 布局改了，下面的文字就要重新对一遍
s.label("存储器", c.mid(left[-2], P.M5[1]), side="T", sub="SRAM 宏，一共十二块", steps=(1, 1))
s.dim(f"{w:.1f} mm", (-w / 2, -h / 2, -P.THICK), (w / 2, -h / 2, -P.THICK), off=16, steps=(1, 1))

r = w / 2 - 0.325
s.step("中间的电路", "中间 1.7 毫米见方的一块。橙色的是存储器，蓝色的是标准单元，横竖的亮条从上面给它们送电", near=((-r, -r, 0), (r, r, 0.008)))
s.label("I-cache", c.mid(left[1], P.M5[1]), side="L", sub="4 KB", steps=(2, 2))
s.label("D-cache", c.mid(left[-1], P.M5[1]), side="L", sub="4 KB", steps=(2, 2))
s.label("分支预测", c.mid(left[4], P.M5[1]), side="L", steps=(2, 2))
s.label("终端的字符内存", c.mid(right[1], P.M5[1]), side="T", sub="4 KB，两个口", steps=(2, 2))
s.label("片上 RAM", c.mid(right[0], P.M5[1]), side="R", sub="4 KB，一个口", steps=(2, 2))
cell = min(c.d["cells"], key=lambda q: abs(q[0] * k - 0.42) + abs(q[1] * k + 0.05))
s.label("处理器和外设的逻辑", (cell[0] * k, cell[1] * k, P.M1), side="R", steps=(2, 2))

s.step("一个角", "0.6 毫米宽。从外往里：封口环，打线焊盘，IO 单元上的电源环。角上没有焊盘，线拐不过来", near=((-w / 2, -h / 2, -0.03), (-w / 2 + 0.60, -h / 2 + 0.45, 0.02)))
s.label("封口环", (-w / 2 + 0.034, -h / 2 + 0.2, P.TM2[1]), side="L", sub="4.2 µm 宽的金属墙", steps=(3, 3))
s.label("打线焊盘", c.mid(c.south[1]), side="B", sub="玻璃在这里开了窗", steps=(3, 3))
s.label("3.3 V 的环", (-w / 2 + 0.41, -h / 2 + 0.232, P.TM2[1]), side="R", steps=(3, 3))
s.label("地的环", (-w / 2 + 0.41, -h / 2 + 0.172, P.TM2[1]), side="R", steps=(3, 3))
s.done()
