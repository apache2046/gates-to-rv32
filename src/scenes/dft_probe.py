"""晶圆上测芯片：一圈探针压在焊盘上。单位是 0.1 mm，横竖同一个比例。尺寸的出处：
芯片 1.76 mm 见方、每边 14 个焊盘、间距 80 µm、开窗 65.8 µm、离边 105 µm：抄自 asic/chip/pads.csv（书里那颗带焊盘的芯片，2026-12-26 的版本；它以后改了，这里不必跟着改）。硅片厚 725 µm：200 mm 晶圆的标准厚度。
针粗 101 µm，针尖直径 20 µm：Synergie CAD Probe 产品手册里 SCP 9 那一档（钨铼合金，最多再往下压 90 µm）。三排针尖长 250、450、650 µm，梁长 3,500 µm：专利 US 7,518,386 的表 1。
梁的斜度（约 8°）和变粗的一段有多长，量自 Kulicke & Soffa 在 SWTC 2005 上那篇论文的图。切割道的宽度各家不同，这里画 100 µm。梁只画了靠近针尖的 1.6 mm。"""
import math

from kit import Scene

s = Scene(azim=-28, elev=33, size=(1400, 930))
DIE, GAP, THICK, N = 17.6, 1.0, 7.25, 14               # 芯片边长，切割道，硅片厚度，每边几个焊盘
PITCH, OPEN, EDGE, FIRST = 0.8, 0.658, 1.05, 3.6       # 焊盘的间距、边长、离边多远、第一个离角多远
TIPS = (2.5, 4.5, 6.5)                                 # 三排针尖的长度
WIRE, TIP, KNEE, SLOPE, SHOWN, TAPER = 1.01, 0.20, 0.42, math.radians(8), 16.0, 15.0
STEP, TOP = DIE + GAP, 0.05

at = [FIRST + PITCH * k for k in range(N)]
SIDES = {"front": ((0, -1), [(x, EDGE) for x in at]), "back": ((0, 1), [(x, DIE - EDGE) for x in at]), "left": ((-1, 0), [(EDGE, y) for y in at]), "right": ((1, 0), [(DIE - EDGE, y) for y in at])}


def needle(x, y, out, tip):
    """一根针：从针尖往上，拐一个圆角，再顺着 out 的方向斜着伸出去。返回顶点和面。"""
    c, d = math.cos(SLOPE), math.sin(SLOPE)
    r = 0.6                                            # 拐角的半径
    turn = math.pi / 2 - SLOPE                         # 从竖直转到梁的方向，一共转这么多
    path = [(0, 0, TIP), (0, tip * 0.5, (TIP + KNEE) / 2)]
    path += [(r - r * math.cos(a), tip - r + r * math.sin(a), KNEE) for a in (turn * k / 4 for k in range(5))]
    u0, z0 = path[-1][:2]
    path += [(u0 + c * t, z0 + d * t, KNEE + (WIRE - KNEE) * min(1, t / TAPER)) for t in (SHOWN * k / 5 for k in range(1, 6))]
    side, m, vs, fs = (-out[1], out[0]), 10, [], []
    for k, (u, z, dia) in enumerate(path):
        a, b = path[max(k - 1, 0)], path[min(k + 1, len(path) - 1)]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        nu, nz = -(b[1] - a[1]) / L, (b[0] - a[0]) / L  # 这一点上和针垂直、又在竖直平面里的方向
        for j in range(m):
            p, q = dia / 2 * math.cos(2 * math.pi * j / m), dia / 2 * math.sin(2 * math.pi * j / m)
            w = u + nu * q
            vs.append((x + out[0] * w + side[0] * p, y + out[1] * w + side[1] * p, TOP + z + nz * q))
    for k in range(len(path) - 1):
        fs += [(k * m + j, k * m + (j + 1) % m, (k + 1) * m + (j + 1) % m, (k + 1) * m + j) for j in range(m)]
    return vs, [*fs, tuple(range(m - 1, -1, -1)), tuple(range(len(vs) - m, len(vs)))]


s.step("晶圆还没有切开", "芯片一颗挨着一颗，每颗边上一圈焊盘。哪颗好、哪颗坏，从外面看不出来")
with s.group("wafer", "晶圆"):
    s.box("silicon", (-STEP - GAP / 2, -STEP - GAP / 2, -THICK), (2 * STEP - GAP / 2, 2 * STEP - GAP / 2, 0), bevel=0)
dies = [(i * STEP, j * STEP) for i in (-1, 0, 1) for j in (-1, 0, 1)]
with s.group("die", "芯片"):
    s.boxes("die", [(x, y, 0, x + DIE, y + DIE, 0.04) for x, y in dies], bevel=0)
    s.boxes("die", [(x + 3.6, y + 3.6, 0.04, x + DIE - 3.6, y + DIE - 3.6, 0.045) for x, y in dies], bevel=0, tint="#66758b")
with s.group("pad", "焊盘"):
    h = OPEN / 2
    s.boxes("aluminium", [(x + a - h, y + b - h, 0.04, x + a + h, y + b + h, TOP) for x, y in dies for _, pads in SIDES.values() for a, b in pads], bevel=0)
s.label("切割道", (-GAP / 2, -STEP + 6, 0), side="L", sub="以后从这里锯开")
s.label("焊盘", (DIE - EDGE, at[2], TOP), side="R", sub="一圈 56 个", steps=(1, 1))
s.label("一颗芯片", (DIE - 4.5, DIE - 5.5, 0.05), side="R", steps=(1, 1))
s.dim("1.76 mm", (0, -STEP - GAP / 2, -THICK), (DIE, -STEP - GAP / 2, -THICK), off=16)
s.step("探针压上焊盘", "每个焊盘一根针，压紧，通电。测完松开，把晶圆挪一格，再测下一颗")
with s.group("needle", "探针"):
    for out, pads in SIDES.values():
        vs, fs = [], []
        for k, (x, y) in enumerate(pads):
            v, f = needle(x, y, out, TIPS[k % 3])
            fs += [tuple(i + len(vs) for i in q) for q in f]
            vs += v
        s.mesh("steel", vs, fs, smooth=True, tint="#d5dae1")
reach = SHOWN * math.cos(SLOPE)
s.label("探针", (EDGE - reach + 1, at[7], TIPS[1] + 2.3), side="L", sub="粗 0.1 mm，另一头接测试机", steps=(2, 2))
s.label("针尖", (at[11], DIE - EDGE, 0.8), side="R", sub="直径 20 µm", steps=(2, 2))
s.done()
