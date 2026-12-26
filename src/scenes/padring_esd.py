"""静电打在 11 号脚上，电流在芯片上走哪条路。芯片取自真的 GDS（见 _padring.py）；红色的管子是画上去的示意，粗细不代表电流的大小，它抬高了一些，好让底下的环露出来。
两道 3.3 V 的环在离芯片边 206 – 259 µm，两道地的环在 147 – 200 µm：asic/chip/survey.py cut 量的。钳位管在三个 3.3 V 的电源单元里（1、22、33 号脚）；这里画了离得最近的两个。"""
# data: asic/chip/rec/shapes_scene_sram.json
# data: src/scenes/_padring.py
import _padring as P
from kit import Scene

c = P.Chip("sram")
w, h = c.w, c.h
IOVDD, IOVSS, Z, R = 0.2325, 0.1735, 0.034, 0.009
x_dd, x_ss, y_dd, y_ss = -w / 2 + IOVDD, -w / 2 + IOVSS, -h / 2 + IOVDD, -h / 2 + IOVSS
hit, one, gnd = c.mid(c.west[12]), c.mid(c.west[0]), c.mid(c.west[1])                 # 11 号脚，1 号脚（3.3 V），它下面那个地焊盘
far = c.mid(c.south[10])                                                              # 22 号脚（3.3 V）
out = c.mid(c.south[11])                                                              # 它右边的地焊盘
assert [r[0] for r in c.d["io"] if abs(r[2] * c.k + 0.04 - one[1]) < 0.03 and r[1] < 0] == ["IOVdd"]        # 引脚表改了，这里就会报错

s = Scene(azim=-32, elev=40, size=(1200, 824), margin=0.05, exposure=0.3)
s.step("打在一只脚上", "带电的手指碰到 11 号脚，板子上它接着一个按键。芯片没有插电，所有的环都是悬空的")
c.build(s)
with s.group("path", "电流的路"):
    s.tube("red", [(hit[0] - 0.17, hit[1] - 0.05, 0.30), (hit[0] - 0.05, hit[1] - 0.015, 0.13), (*hit[:2], P.TM2[1])], R * 1.3)
s.label("11 号脚", hit, side="L", sub="一只输入脚，按键 A", steps=(1, 4))
s.step("上到 3.3 V 的环", "单元里的大二极管正着导通，电流离开焊盘，上到绕着芯片走的 3.3 V 环")
with s.group("path", "电流的路"):
    s.tube("red", [(*hit[:2], Z), (x_dd, hit[1], Z)], R)
s.step("沿着环，两头一起找出口", "最近的两个钳位管，一个在 1 号脚，一个拐过弯在 22 号脚。环又宽又厚，走一毫米只有十分之一欧")
with s.group("path", "电流的路"):
    s.tube("red", [(x_dd, hit[1], Z), (x_dd, one[1], Z)], R)
    s.tube("red", [(x_dd, hit[1], Z), (x_dd, -h / 2 + 0.30, Z), (-w / 2 + 0.30, y_dd, Z), (far[0], y_dd, Z)], R)
s.label("钳位管在这里", (x_dd, one[1], Z), side="L", sub="1 号脚的电源单元", steps=(3, 4))
s.label("还有一个", (far[0], y_dd, Z), side="R", sub="22 号脚的电源单元", steps=(3, 4))
s.step("下到地，出去", "钳位管把 3.3 V 的环和地的环短在一起，电流从旁边的地焊盘离开芯片")
with s.group("path", "电流的路"):
    for a, b, g in (((x_dd, one[1]), (x_ss, one[1]), gnd), ((far[0], y_dd), (far[0], y_ss), out)):
        if g is gnd:
            s.tube("red", [(*a, Z), (*b, Z), (x_ss, g[1], Z), (*g[:2], Z), (g[0] - 0.16, g[1], 0.10)], R)
        else:
            s.tube("red", [(*a, Z), (*b, Z), (g[0], y_ss, Z), (*g[:2], Z), (g[0], g[1] - 0.16, 0.10)], R)
s.label("地焊盘", (gnd[0] - 0.16, gnd[1], 0.10), side="L", steps=(4, 4))
s.label("地焊盘", (out[0], out[1] - 0.16, 0.10), side="B", steps=(4, 4))
s.done()
