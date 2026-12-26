"""四层板 core 上的两个过孔，沿着它们的连线剖开：左边一个送时钟信号，右边一个接地，中间是电阻 R7 的一个焊盘。
图形来自生产文件（pcb/basics 读出来的 Gerber 和钻孔文件），厚度来自 .gbrjob。横竖同一个比例，什么都没有夸大；
孔壁的铜 18 µm 是嘉立创公布的平均值，焊盘上的镍金 6 µm。没有画的：板材里的玻璃布、被药水掏成斜坡的铜边、流进孔里的绿油。"""
# data: src/scenes/_pcb.py
# data: pcb/basics/bitmap.py
# data: pcb/basics/gerber.py
# data: pcb/basics/files.py
# data: pcb/flow/out/core/fab/core-F_Cu.gtl
# data: pcb/flow/out/core/fab/core-In1_Cu.g1
# data: pcb/flow/out/core/fab/core-In2_Cu.g2
# data: pcb/flow/out/core/fab/core-B_Cu.gbl
import math

import _pcb as P
from kit import Scene

s = Scene(azim=-24, elev=20, size=(1500, 860), margin=0.03, exposure=0.1)
A, B = (34.7, 29.5), (36.4, 30.9)                                      # 时钟的过孔，接地的过孔
LEFT, W, D, RES = 0.75, 3.7, 1.15, 400                                 # 剖面左端在 A 左边多远；块的宽和深；每毫米几个像素
WALL, GOLD = 0.018, 0.006
art = P.files.Files("core", 40)
assert all(any(math.dist(q, h[:2]) < 0.01 for h in art.holes) for q in (A, B))
turn = math.atan2(B[1] - A[1], B[0] - A[0])
cos, sin = math.cos(turn), math.sin(turn)


def tr(q):
    """转一个角度，让两个过孔的连线正好是剖面，左边那个在 (LEFT, 0)。"""
    x, y = q[0] - A[0], q[1] - A[1]
    return x * cos + y * sin + LEFT, -x * sin + y * cos


def layer(function):
    b = P.Bitmap(W, D, RES)
    for q in art.shapes(function):
        for p in q.parts:
            b.fill([tr(v) for v in p], q.dark)
    return b


holes = [(*tr((x, y)), d) for x, y, d in art.holes]
holes = [h for h in holes if -0.3 < h[0] < W + 0.3 and -0.01 < h[1] < D + 0.3]


def drilled(b):
    for x, y, d in holes:
        b.fill(P.bitmap.circle(x, y, d + 2 * WALL, 64), False)
    return b


def put(mat, b, z0, z1):
    P.plate(s, mat, P.trace(b, 0.004), z0, z1)


full = P.Bitmap(W, D, RES).full()
L1, L2, L3, L4 = (layer(f) for f in art.copper())
open1, open4 = layer("SolderMask,Top"), layer("SolderMask,Bot")
t = {q["Name"]: q["Thickness"] for q in art.stack if q.get("Thickness")}
z4 = 0.0
z4t = z4 + t["B.Cu"]
z3 = z4t + t["In2.Cu/B.Cu"]
z3t = z3 + t["In2.Cu"]
z2 = z3t + t["In1.Cu/In2.Cu"]
z2t = z2 + t["In1.Cu"]
z1 = z2t + t["F.Cu/In1.Cu"]
z1t = z1 + t["F.Cu"]
MASK = t["Top Solder Mask"]


def build():
    """整块东西。每一步画的都是它，只是看的地方不一样。"""
    with s.group("board", "板材"):
        put("prepreg", drilled(full & full), z2t, z1)
        put("laminate", drilled(full & full), z3t, z2)
        put("prepreg", drilled(full & full), z4t, z3)
        put("prepreg", drilled(~L2), z2, z2t)
        put("prepreg", drilled(~L3), z3, z3t)
    with s.group("copper", "铜"):
        for b, a, z in ((L1, z1, z1t), (L2, z2, z2t), (L3, z3, z3t), (L4, z4, z4t)):
            put("copper", drilled(b & full), a, z)
        for x, y, d in holes:
            r0, r1, n = d / 2, d / 2 + WALL, 40
            if abs(y) < 0.01:                                          # 剖面正好穿过它：只有后面一半
                a = [math.pi * k / n for k in range(n + 1)]
                ring = [([(x + r1 * math.cos(q), y + r1 * math.sin(q)) for q in a] + [(x + r0 * math.cos(q), y + r0 * math.sin(q)) for q in reversed(a)], [])]
            else:
                ring = P.ring(x, y, r1, r0, n)
            P.plate(s, "copper", ring, z4, z1t)
    with s.group("mask", "阻焊", lift=(0, 0, 0.5)):
        put("mask", ~open1 - L1, z1, z1t + MASK)
        put("mask", (~open1) & L1, z1t, z1t + MASK)
        put("mask", ~open4 - L4, z4 - MASK, z4t)
        put("mask", (~open4) & L4, z4 - MASK, z4)
    with s.group("gold", "镍金", lift=(0, 0, 0.8)):
        put("enig", open1 & L1, z1t, z1t + GOLD)


xa, xb = LEFT, LEFT + math.dist(A, B)
pad = tr(min((p for p in art.points if p.part == "R7-2"), key=lambda p: 0)[2:4])
top = z1t + MASK
s.step("剖开两个过孔", "一块 3.7 毫米宽的板子，从两个孔的正中间切开。两根管子都从正面通到背面，可是只有右边一根碰到了地平面")
build()
s.label("时钟的过孔", (xa + .15, 0, 0.75), side="L", sub="一根空心的铜管")
s.label("接地的过孔", (xb - .15, 0, 0.62), side="R", sub="碰到第 2 层")
s.label("焊盘", (*pad, z1t + GOLD), side="T", sub="没有阻焊，镀了镍金", steps=(1, 1))
s.label("阻焊", (W - .35, .75, top), side="R", sub="15 µm", steps=(1, 1))
s.label("地平面", (W - .2, 0, z2 + .007), side="R", sub="离正面 0.21 mm", steps=(1, 1))
s.label("电源平面", (W - .2, 0, z3 + .007), side="R", steps=(1, 1))
s.label("芯板", (1.75, 0, 0.8), side="B", sub="1.065 mm", steps=(1, 1))
s.label("半固化片", (.12, 0, z2t + .1), side="L", sub="0.21 mm", steps=(1, 1))
s.step("凑近看孔口", "同一个孔，画面只有 0.7 毫米宽。孔壁的铜比表面的铜箔还薄一半：过孔是管子，不是柱子", near=((xa - .35, 0, z1 - .2), (xa + .35, .2, top)))
s.label("孔壁", (xa + .159, 0, z1 - .1), side="R", sub="18 µm", steps=(2, 2))
s.label("铜箔", (xa - .25, 0, z1 + .017), side="L", sub="35 µm", steps=(2, 2))
s.label("阻焊盖住孔口", (xa, 0, z1t + .008), side="T", steps=(2, 2))
s.step("凑近看地平面", "时钟的管子穿过地平面，那里的铜让开了一圈，谁也不碰谁。想接上哪一层，就在哪一层不让", near=((xa - .5, 0, z2 - .17), (xa + .5, .2, z2 + .17)))
s.label("让开的一圈", (xa + .40, 0, z2 + .007), side="R", sub="里面填着树脂", steps=(3, 3))
s.label("地平面", (xa - .56, 0, z2 + .007), side="L", sub="15 µm", steps=(3, 3))
s.done()
