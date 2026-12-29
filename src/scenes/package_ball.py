"""打一根线：烧球、压球、拉弧、压脚、扯断。单位 µm，三个方向同一个比例；只有一处不真：脚画近了（离裸片 0.2 mm，实际约 2 mm），不然球小得看不见。
从正中切开看，切面朝着我们，劈刀因此只剩后面一半。
劈刀：SPT 目录 SBN 系列，配 20 µm 线的一种（排在焊盘间距 80 µm 那一档；我们的间距是 122，更宽裕）：尖端直径 100，孔 26（20 µm 的线配 25 – 28），倒角口径 41、倒角 90 度，外圆角 12，端面 11 度，瓶颈锥 10 度，高 275。
空气里的球：线径的 1.65 倍（同一家的说明书写 1.6 – 1.7 倍），直径 34。压扁以后直径 46（2.25 倍线径，取），厚 8：这样体积不变，见 _bond.py。
焊盘：3 µm 的铝，底下 10.8 µm 的绝缘层和金属层，焊盘四周盖着 1.9 µm 的保护层：src/scenes/data/stack_sg13g2.csv，来自 IHP 的工艺说明。裸片厚 254，胶 20，框架 203。"""
import math

import _bond as B
from kit import Scene

s = Scene(azim=-24, elev=17, size=(1400, 1050), margin=0.045, exposure=0.25)
R = 10.15                                                      # 线的半径
PAD, LEAD, GROUND = -105, 430, -272.0                          # 焊盘中心、脚上的落点（x）；框架顶面的高度
LEFT, BACK, TALL = -330, 280, 330                              # 左边、后面画到哪里；劈刀画出来的高度
V = 4 / 3 * math.pi * 16.75 ** 3                               # 球的体积；压扁以后：圆饼加上倒角里的一截圆锥
assert abs((math.pi * 22.8 ** 2 * 8 + math.pi * 7.5 / 3 * (20.5 ** 2 + 20.5 * 13 + 169)) / V - 1) < 0.02, "压扁前后体积对不上"


def half(profile, n=28):
    """轮廓 (r, z) 绕竖直的轴转半圈，只留 y > 0 的一半，两边的切面补上。"""
    m, vs, fs = len(profile), [], []
    for j in range(n + 1):
        a = math.pi * j / n
        vs += [(r * math.cos(a), r * math.sin(a), z) for r, z in profile]
    for j in range(n):
        fs += [(j * m + k, (j + 1) * m + k, (j + 1) * m + (k + 1) % m, j * m + (k + 1) % m) for k in range(m)]
    return vs, [*fs, tuple(range(m)), tuple(range(len(vs) - 1, len(vs) - m - 1, -1))]


face = [(20.5, 0), (38, 17.5 * math.tan(math.radians(11)))]
z1 = face[1][1]
curve = [(38 + 12 * math.sin(a), z1 + 12 - 12 * math.cos(a)) for a in (math.radians(t) for t in (25, 50, 75, 90))]
neck = 50 + (275 - z1 - 12) * math.tan(math.radians(5))
TIP = [(13, TALL), (13, 7.5), *face, *curve, (neck, 275), (neck + (TALL - 275) * math.tan(math.radians(15)), TALL)]


def tool(x, z, until, grip=26):
    """劈刀（尖端在 (x, z)）和它上面的线夹。grip：线夹离线的中心多远。"""
    vs, fs = half(TIP)
    with s.group("tool", "劈刀"):
        s.mesh("ceramic", [(px + x, py, pz + z) for px, py, pz in vs], fs, smooth=False, until=until)
    with s.group("clamp", "线夹"):
        for k in (-1, 1):
            s.box("steel", (x + k * grip, -22, z + TALL + 34), (x + k * (grip + 46), 30, z + TALL + 78), bevel=2, until=until)


def wire(path, rad, until=None, sides=16):
    with s.group("wire", "键合线"):
        s.mesh("copper", *B.sweep(path, rad, sides), smooth=True, until=until, tint="#d98a55")


def ball(x, y=0.0):
    """压扁的球和线颈：（中心线，半径）。"""
    return [(x, y, z) for z in (0, 1.2, 7.0, 8.0, 15.5, 19)], [20.5, 22.8, 22.8, 20.5, 13.0, R]


def arc(x, y, tx, ty, top=150.0, bend=45.0):
    """球以后的整条线弧，一直到脚上。"""
    d = math.hypot(tx - x, ty - y)
    ux, uy = (tx - x) / d, (ty - y) / d
    flat = 88
    slope = math.atan2(top - GROUND - R, d - flat)
    q = [(bend - bend * math.cos(a), top - bend + bend * math.sin(a)) for a in (math.pi / 2 * k / 6 for k in range(7))]
    t = 90 * math.tan(slope / 2)
    q += [(flat - t + 90 * math.sin(slope * k / 6), top - 90 + 90 * math.cos(slope * k / 6)) for k in range(7)]
    a = q[-1]
    q += [(a[0] + (d - 14 - a[0]) * k, a[1] + (GROUND + 0.45 * R - a[1]) * k) for k in (0.5, 1)]
    return [(x + ux * u, y + uy * u, z) for u, z in q]


class End:                                                     # 鱼尾用的是 _bond.stitch，那里的单位是 mm
    def __init__(self, x, y, tx, ty):
        self.x, self.y, self.tx, self.ty = (v / 1000 for v in (x, y, tx, ty))


def tail(x, y, tx, ty, until=None):
    vs, fs = B.stitch(End(x, y, tx, ty), land=GROUND / 1000)
    with s.group("wire", "键合线"):
        s.mesh("copper", [tuple(1000 * v for v in p) for p in vs], fs, smooth=True, until=until, tint="#d98a55")


# ───────── 台子：加热块、框架、胶、裸片，从头到尾不动 ─────────
k1 = s.step("打火：烧出一个球", "劈刀中间有个细孔，线从孔里穿下来。旁边的电极放一道火花，线头熔化，表面张力把它收成一个小球")
with s.group("heater", "加热块"):
    s.box("steel", (LEFT, 0, -535), (600, BACK, -476), bevel=3, tint="#8a9099")
with s.group("frame", "引线框架"):
    s.box("copper", (LEFT, 0, -475), (110, BACK, GROUND), bevel=0)
    s.boxes("copper", [(310, 0, -475, 600, 112, GROUND), (310, 212, -475, 600, BACK, GROUND)], bevel=0)
with s.group("die", "裸片"):
    s.box("epoxy", (LEFT, 0, GROUND), (6, BACK, GROUND + 20), bevel=0)
    s.box("die", (LEFT, 0, GROUND + 20), (0, BACK, -13.8), bevel=0)
    s.box("sti", (LEFT, 0, -13.8), (0, BACK, -3), bevel=0, tint="#c9d6e4")
    pads = [(PAD - 35, y - 35, PAD + 35, y + 35) for y in (0, 122, 244)]
    s.boxes("aluminium", [(a, max(0, b), -3, c, d, 0) for a, b, c, d in pads], bevel=0)
    holes = [[(PAD - 32.9, y - 32.9), (PAD + 32.9, y - 32.9), (PAD + 32.9, y + 32.9), (PAD - 32.9, y + 32.9)] for y in (122, 244)]
    s.prism("nitride", [(LEFT, 0), (PAD - 32.9, 0), (PAD - 32.9, 32.9), (PAD + 32.9, 32.9), (PAD + 32.9, 0), (0, 0), (0, BACK), (LEFT, BACK)], -3, 1.9, holes=holes, bevel=0, tint="#a9c9bd")

# 1 打火
z = 190
tool(PAD, z, k1, grip=11.5)
wire([(PAD, 0, z - 10), (PAD, 0, z + TALL + 110)], [R, R], until=k1)
with s.group("wire", "键合线"):
    s.ball("copper", (PAD, 0, z - 24), 16.75, detail=4, until=k1, tint="#d98a55")
with s.group("spark", "打火杆"):
    s.cyl("steel", (0, z - 62), 9, PAD + 62, PAD + 330, axis="x", until=k1)
    s.cyl("steel", (0, z - 62), 1.5, PAD + 44, PAD + 62, r2=9, axis="x", until=k1)
    zig = [(PAD + 44, 0, z - 62), (PAD + 34, 0, z - 50), (PAD + 30, 0, z - 54), (PAD + 14, 0, z - 34)]
    s.tube("yellow", zig, 1.6, smooth=False, sides=3, until=k1)
s.label("劈刀", (PAD - 30, 0, z + 150), side="L", sub="陶瓷，尖端粗 0.1 mm", steps=(1, 1))
s.label("空气里的球", (PAD - 12, -8, z - 26), side="L", sub="直径约 34 µm", steps=(1, 1))
s.label("打火杆", (PAD + 210, -9, z - 60), side="R", sub="放一道电火花", steps=(1, 1))
s.label("线夹", (PAD + 40, -22, z + TALL + 56), side="R", steps=(1, 1))
s.label("脚", (540, 0, -330), side="R", sub="画近了，实际隔着约 2 mm", steps=(1, 1))
s.label("裸片", (-240, 0, -140), side="L", sub="粘在底部焊盘上", steps=(1, 1))

# 2 压球
k2 = s.step("压球：第一个焊点", "劈刀带着球落到焊盘上。压力、超声、底下的加热块一起使劲，铜和铝长到了一起")
tool(PAD, 7.6, k2 + 1)
a = ball(PAD)
wire(a[0] + [(PAD, 0, 7.6 + TALL + 110)], a[1] + [R], until=k2 + 1)
s.label("劈刀压住球", (PAD - 34, 0, 60), side="L", sub="超声，每秒振动十几万次", steps=(k2, k2))
s.label("加热块", (-200, 0, -515), side="L", sub="整个框架放在上面", steps=(k2, k2))
s.label("还空着的焊盘", (PAD, 244, 0), side="T", sub="间距 122 µm", steps=(k2, k2))

# 3 凑近看
k3 = s.step("凑近看：球填满了劈刀的倒角", "34 µm 的球压成 46 µm 的饼，厚 8 µm，体积不变。压得太重，底下的绝缘层会裂",
            near=((PAD - 62, 0, -26), (PAD + 62, 0, 62)))
s.label("压扁的球", (PAD - 17, -15, 3.5), side="L", sub="直径 46 µm", steps=(k3, k3))
s.label("铝焊盘", (PAD + 30, 0, -1.5), side="R", sub="厚 3 µm", steps=(k3, k3))
s.label("布线层", (PAD + 45, 0, -9), side="R", sub="金属和玻璃，厚 11 µm", steps=(k3, k3))
s.label("硅", (PAD - 45, 0, -20), side="L", steps=(k3, k3))
s.label("劈刀的端面", (PAD + 34, 0, 14), side="R", sub="切开了，只剩后一半", steps=(k3, k3))
s.label("线穿过细孔", (PAD, -10, 46), side="T", steps=(k3, k3))

# 4 拉弧
k4 = s.step("拉弧：线从孔里放出来", "劈刀抬起来，往脚那边走，线夹松开，线自己从孔里抽出来。走的路线决定了线弧的形状")
tx, tz = 150, 175
tool(tx, tz, k4)
p = [*B.smooth([(PAD, 0, 60), (PAD + 1, 0, 105), (PAD + 14, 0, 140), (PAD + 52, 0, 166), (PAD + 120, 0, 176), (tx - 60, 0, 176), (tx - 20, 0, 180), (tx - 4, 0, 196), (tx, 0, 222)]), (tx, 0, tz + TALL + 110)]
wire(a[0] + p, a[1] + [R] * len(p), until=k4)
s.label("线夹松开", (tx + 45, -22, tz + TALL + 56), side="R", steps=(k4, k4))
s.label("劈刀往脚那边走", (tx + 40, 0, tz + 170), side="R", steps=(k4, k4))
s.label("放出来的线", (PAD + 75, -9, 172), side="L", sub="粗 20 µm", steps=(k4, k4))

# 5 压脚
k5 = s.step("压脚：第二个焊点", "这一头没有球，劈刀用外圈把线直接压扁在脚上，压力和超声再来一次")
b = arc(PAD, 0, LEAD, 0)
tool(LEAD + 27, GROUND + 3, k5)
wire(a[0] + b, a[1] + [R] * len(b))
tail(PAD, 0, LEAD, 0)
wire([(LEAD + 27, 0, GROUND + 6), (LEAD + 27, 0, GROUND + 3 + TALL + 110)], [R, R], until=k5)
s.label("线弧", (PAD + 40, -9, 150), side="L", sub="比裸片高出 0.15 mm", steps=(k5, k5 + 1))
s.label("外圈压住线", (LEAD - 4, -14, GROUND + 6), side="R", steps=(k5, k5))

# 6 扯断
k6 = s.step("扯断：留一截线头", "线夹夹紧，往上一拉，线从最薄的地方断开。露在外面的一小截，就是下一个球的材料")
z = GROUND + 190
tool(LEAD + 27, z, k6, grip=11.5)
wire([(LEAD + 27, 0, z - 62), (LEAD + 27, 0, z - 58), (LEAD + 27, 0, z + TALL + 110)], [3.0, R, R], until=k6)
s.label("线夹夹紧", (LEAD + 60, -22, z + TALL + 56), side="R", steps=(k6, k6))
s.label("留下的线头", (LEAD + 27, -9, z - 35), side="R", sub="下一个球就是它", steps=(k6, k6))
s.label("压扁的线尾", (LEAD, -10, GROUND + 5), side="R", sub="像一片鱼尾", steps=(k6, k6))
s.done()
