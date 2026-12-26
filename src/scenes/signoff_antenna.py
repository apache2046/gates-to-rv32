"""天线效应和两种修法，按制造的先后分步。各层的高度取自 SKY130 的工艺文档（见 _sky130.py）；横着的方向不按比例：真的长线有几百微米，这里只画了几微米。
栅氧画厚了约二十倍，不然看不见。绝缘层没有画。"""
# data: src/scenes/_sky130.py
import _sky130 as sky
from kit import Scene

s = Scene(azim=24, elev=22, size=(1500, 900))
H = {k: v[1:] for k, v in sky.STACK.items()}
X1, Y1, BASE, OX = 13.6, 3.0, 0.8, 0.085
YW, W = 2.05, 0.44                                     # 线走在 y = YW 上；线宽
DX, NX, GX = 1.5, 8.6, 11.3                            # 发送端的漏极、二极管、栅极各在哪里
A, B = 4.0, GX + W / 2                                 # 长线的两头
C0, C1 = 9.75, 10.45                                   # 办法一：断开的一段
G = 0.48                                               # 栅极半边有多长
TOP = H["met2"][1]
PALE, CHARGE = "#ecd3b4", "#ffd21f"


def bar(mat, x0, x1, z0, z1, **kw):
    s.box(mat, (x0, YW - W / 2, z0), (x1, YW + W / 2, z1), bevel=0.02, **kw)


def pillar(x, layers, **kw):
    """从硅面（或多晶硅）一层一层接上去：孔，和每层的一小块垫片。"""
    for n in layers:
        lo, hi = H[n]
        r = 0.12 if n in ("licon", "mcon", "via", "via2") else W / 2
        s.box("via" if r < 0.2 else n, (x - r, YW - r, lo), (x + r, YW + r, hi), bevel=0.015, **kw)


def etching(pieces, down=(), **kw):
    """正在刻第 2 层：线的顶上还盖着光刻胶，电荷落在侧面上。down：电荷顺着哪几根柱子往下走。"""
    with s.group("resist", "光刻胶"):
        for x0, x1 in [*pieces, (DX - W / 2, DX + W / 2)]:
            bar("resist", x0, x1, TOP, TOP + 0.42, tint=PALE, alpha=1, **kw)
    with s.group("ion", "电荷"):
        at = []
        for x0, x1 in pieces:
            n = max(1, round((x1 - x0) / 0.62) - 1)
            at += [(x0 + (x1 - x0) * (k + 0.5) / n, YW - W / 2 - 0.05, H["met2"][0] + (0.10, 0.25, 0.17)[k % 3]) for k in range(n)]
        for x in down:
            at += [(x + 0.06 * (-1) ** k, YW - W / 2 - 0.08, z) for k, z in enumerate((1.5, 1.12, 0.78, 0.45))]
        s.balls("yellow", at, 0.09, detail=2, tint=CHARGE, **kw)


s.step("毛病出在刻第 2 层的时候", "长线从侧面收进电荷。这一刻它只接着一个栅极，电荷没有别的去处，就把薄薄的栅氧打穿")
drv, dio, mos = (DX - 0.75, 1.45, DX + 0.75, 2.65), (NX - 0.55, 1.5, NX + 0.55, 2.6), (GX - 1.5, 0.0, GX + 1.5, 1.25)
J, T = -sky.JUNCTION, -sky.STI
with s.group("si", "硅片"):
    s.box("psub", (0, 0, -BASE), (X1, Y1, T), bevel=0)
    s.boxes("sti", [(a, b, T, c, d, 0) for a, b, c, d in sky.minus([(0, 0, X1, Y1)], [drv, dio, mos])], bevel=0)
    s.boxes("psub", [(a, b, T, c, d, J) for a, b, c, d in (drv, dio, mos)] + [(GX - G, 0, J, GX + G, mos[3], 0)], bevel=0)
    s.boxes("ndiff", [(drv[0], drv[1], J, drv[2], drv[3], 0), (mos[0], 0, J, GX - G, mos[3], 0), (GX + G, 0, J, mos[2], mos[3], 0)], bevel=0)
    s.box("sti", (dio[0], dio[1], J), (dio[2], dio[3], 0), bevel=0, until=4)
with s.group("gate", "栅极和栅氧"):
    s.box("gateox", (GX - G, 0, 0), (GX + G, mos[3], OX), bevel=0)
    s.box("poly", (GX - G, 0, OX), (GX + G, YW + 0.32, OX + 0.18), bevel=0.02)
    s.ball("heat", (GX, 0.0, OX / 2), 0.15, tint="#ff3b1f", alpha=1, until=2)
with s.group("wire", "第 1、2 层金属"):
    pillar(DX, ("licon", "li1", "mcon", "met1", "via", "met2"))
    pillar(GX, ("licon", "li1", "mcon", "met1", "via"))
    bar("met2", A, B, *H["met2"], until=2)
etching([(A, B)], down=(GX,), until=1)

s.step("做完以后看不出来", "第 3 层一搭上，长线就接通了左边的发送端，电荷有了去处。可是栅氧在这以前就坏了")
with s.group("m3", "第 3 层金属"):
    for x in (DX, A + W / 2):
        pillar(x, ("via2",), until=2)
    bar("met3", DX - W / 2, A + W, *H["met3"], until=2)

s.step("办法一：靠近栅极处断开", "同样是刻第 2 层的时候：长的一段收了再多电荷，也到不了栅极")
with s.group("wire", "第 1、2 层金属"):
    bar("met2", A, C0, *H["met2"], until=4)
    bar("met2", C1, B, *H["met2"], until=4)
etching([(A, C0), (C1, B)], until=3)

s.step("缺口从第 3 层跨过去", "长线接上栅极的同时，也接上了左边的发送端，电荷能从那里流走。这叫跳线")
with s.group("m3", "第 3 层金属"):
    for x in (DX, A + W / 2, C0 - W / 2, C1 + W / 2):
        pillar(x, ("via2",), until=4)
    bar("met3", DX - W / 2, A + W, *H["met3"], until=4)
    bar("met3", C0 - W, C1 + W, *H["met3"], until=4)

s.step("办法二：加一个二极管", "线的形状不用改。紧挨着栅极接一块 N 型区，电荷从它漏进硅片，栅极没事")
with s.group("wire", "第 1、2 层金属"):
    bar("met2", A, B, *H["met2"])
with s.group("dio", "二极管"):
    s.box("ndiff", (dio[0], dio[1], J), (dio[2], dio[3], 0), bevel=0)
    pillar(NX, ("licon", "li1", "mcon", "met1", "via"))
etching([(A, B)], down=(NX,))

ZM = sum(H["met2"]) / 2
s.label("电荷", (A + 0.33, YW - W / 2 - 0.05, H["met2"][0] + 0.10), side="L", sub="等离子体带来的", steps=(1, 1))
s.label("发送端", (DX - 0.55, 1.6, 0), side="L", sub="另一个门的漏极", steps=(1, 5))
s.label("光刻胶", (B, YW, TOP + 0.25), side="R", sub="刻的时候盖着线", steps=(1, 1))
s.label("第 2 层的长线", (B, YW, ZM), side="R", steps=(1, 2))
s.label("第 2 层的长线", (B, YW, ZM), side="R", steps=(5, 5))
s.label("栅极", (GX + 0.2, 0.9, OX + 0.18), side="R", steps=(1, 5))
s.label("栅氧", (GX, -0.1, OX / 2), side="R", sub="在这里打穿", steps=(1, 2))
s.label("第 3 层金属", (DX, YW - W / 2, H["met3"][0] + 0.4), side="L", sub="后来才做上去", steps=(2, 2))
s.label("长的一段", (A, YW, ZM), side="L", sub="没有接着栅极", steps=(3, 3))
s.label("接着栅极的一截", (B, YW, ZM), side="R", sub="很短，收不了多少", steps=(3, 3))
s.label("第 3 层的跳线", (C1 + W, YW, H["met3"][0] + 0.4), side="R", steps=(4, 4))
s.label("二极管", (NX + 0.4, 1.6, 0), side="L", sub="P 型硅里的 N 型区", steps=(5, 5))
s.done()
