"""四代晶体管排成一行，同一个比例，尺寸都是公布过的。朝着读者的一面，是从栅极正中间切开的截面；电流从读者这边往里流。
只画了后半只管子（半个栅极、一头的源漏）。侧墙、接触孔没有画；栅极一律画成红色，后三种里它其实是金属。

SKY130     栅长 150，多晶硅高 180，栅氧 4.1，源漏深 100（见 _sky130.py）。真的管子至少 420 宽，这里只切了 110 宽的一片
ASAP7      鳍厚 6.5、高 32、间距 27，栅长 21，侧墙 9，栅介质连同界面层 2.1（晶体管卡片里的 toxp）；栅极顶 57 是从论文图 2 上量的
环栅的片   IRDS 2024 路线图 2025 年那一列：3 层，30 宽、6 厚，上下间距 18，栅长 14，侧墙 6，栅距 48，栅极高出 15
上下叠     同一张表 2031 年那一列：每种 3 层，30 宽、5 厚，间距 15，栅长 12，侧墙 4，栅距 44，N 和 P 之间上下隔 30，栅极高出 10
隔离沟的深度都没有公布，画了 60。单位 nm。"""
from kit import Scene

s = Scene(azim=30, elev=23, size=(1700, 860), exposure=0.15, ortho=True)
W, GAP, DEEP, TRENCH, HK = 110, 58, 124, 60, 2.1       # 每一格多宽、两格之间空多少、硅片画多厚、隔离沟多深、栅介质多厚
CX = [k * (W + GAP) for k in range(4)]
E = 0.5                                                # 截面上，沟道比栅极凸出一点点，免得两个面重合
BACK = 135                                             # SKY130 那一片往里画多深


def slab(cx, back, fins):
    """硅片和隔离沟；fins：从隔离沟里穿上来的硅，每一段 (左, 右)。"""
    a, b = cx - W / 2, cx + W / 2
    with s.group("sub", "硅片"):
        s.box("psub", (a, 0, -DEEP), (b, back, -TRENCH), bevel=0)
        s.boxes("psub", [(cx + l, 0, -TRENCH, cx + r, back, 0) for l, r in fins], bevel=0)
    edges = [a, *[cx + v for f in fins for v in f], b]
    with s.group("sti", "隔离沟"):
        s.boxes("sti", [(edges[k], 0, -TRENCH, edges[k + 1], back, 0) for k in range(0, len(edges), 2)], bevel=0)


def wrap(cx, chans, half, gate, epi):
    """chans：沟道的截面 (左, 右, 底, 顶)；half：半个栅长；gate：栅极的截面；epi：[(材料, 前, 后, 左, 右, 底, 顶)]。"""
    l, r, lo, hi = gate
    with s.group("gate", "栅极"):
        s.box("poly", (cx + l, 0, lo), (cx + r, half, hi), bevel=0.6)
    with s.group("hk", "栅介质"):
        s.boxes("highk", [(cx + a - HK, -E / 2, max(lo, b - HK), cx + c + HK, half - 0.2, d + HK) for a, c, b, d in chans], bevel=0)
    front = min(e[1] for e in epi)
    with s.group("ch", "沟道"):
        s.boxes("channel", [(cx + a, -E, b, cx + c, front, d) for a, c, b, d in chans], bevel=0)
    with s.group("sd", "源极和漏极"):
        for mat, y0, y1, a, c, b, d in epi:
            s.box(mat, (cx + a, y0, b), (cx + c, y1, d), bevel=1.2)


# ── SKY130：平面 ──
c = CX[0]
with s.group("sub", "硅片"):
    s.box("psub", (c - W / 2, 0, -DEEP), (c + W / 2, BACK, -100), bevel=0)
    s.box("psub", (c - W / 2, 0, -100), (c + W / 2, 75, -4), bevel=0)
with s.group("sd", "源极和漏极"):
    s.box("ndiff", (c - W / 2, 75, -100), (c + W / 2, BACK, 0), bevel=0)
with s.group("ch", "沟道"):
    s.box("channel", (c - W / 2, 0, -4), (c + W / 2, 75, 0), bevel=0)
with s.group("hk", "栅介质"):
    s.box("gateox", (c - W / 2, 0, 0), (c + W / 2, 75, 4.1), bevel=0)
with s.group("gate", "栅极"):
    s.box("poly", (c - W / 2, 0, 4.1), (c + W / 2, 75, 184), bevel=1.2)
# ── ASAP7：三片鳍 ──
c = CX[1]
F = [(x - 3.25, x + 3.25) for x in (-27, 0, 27)]
slab(c, 35, F)
wrap(c, [(a, b, 0, 32) for a, b in F], 10.5, (-42, 42, 0, 57), [("ndiff", 19.5, 35, -36, 36, 0, 39)])
# ── 环栅：三层片 ──
c = CX[2]
SH = [(-15, 15, 12 + 18 * k, 18 + 18 * k) for k in range(3)]
slab(c, 35, [(-15, 15)])
wrap(c, SH, 7, (-30, 30, 0, 72), [("ndiff", 13, 35, -20, 20, 0, 58)])
# ── 上下叠：P 在下，N 在上 ──
c = CX[3]
P = [(-15, 15, 10 + 15 * k, 15 + 15 * k) for k in range(3)]
N = [(-15, 15, 75 + 15 * k, 80 + 15 * k) for k in range(3)]
slab(c, 34, [(-15, 15)])
wrap(c, P + N, 6, (-25, 25, 0, 130), [("pdiff", 10, 34, -20, 20, 0, 50), ("ndiff", 10, 34, -20, 20, 68, 116)])
with s.group("sti", "隔离沟"):
    s.box("sti", (c - 20, 10, 50), (c + 20, 34, 68), bevel=0)

s.step("四代晶体管，同一把尺子", "正面是从栅极中间切开的样子：黄色是沟道，红色是栅极。栅极贴住沟道的面越来越多")
s.label("平面：SKY130", (CX[0] - 30, 0, 120), side="L", sub="只切了 0.11 µm 宽的一片", steps=(1, 1))
s.label("沟道", (CX[0] - 35, 0, -2), side="L", sub="薄薄一层，只有上面是栅极", steps=(1, 1))
s.label("离栅极远的硅", (CX[0] - 20, 0, -60), side="L", sub="沟道一短，漏电走这里", steps=(1, 1))
s.label("鳍：ASAP7", (CX[1], 0, 50), side="T", sub="三片，贴着三面", steps=(1, 1))
s.label("片：路线图 2025", (CX[2], 0, 66), side="T", sub="三层，四面都贴着", steps=(1, 1))
s.label("上下叠：2031", (CX[3] + 20, 0, 124), side="R", sub="N 在上，P 在下", steps=(1, 1))


def near(cx, back, top, low):
    return ((cx - W / 2, 0, low), (cx + W / 2, back, top))


s.step("鳍：贴着三面", "硅立起来，只有 6.5 nm 厚，左右和上面都是栅极，里面没有一处离栅极超过 6 nm", near=near(CX[1], 35, 62, -30))
s.dim("27 nm", (CX[1] - 27, -E, 32), (CX[1], -E, 32), off=22, steps=(2, 2))
s.label("鳍", (CX[1] - 27, -E, 14), side="L", sub="厚 6.5，高 32 nm", steps=(2, 2))
s.label("栅介质", (CX[1] - 27 - 4.3, 0, 26), side="L", sub="约 2 nm", steps=(2, 2))
s.label("栅极", (CX[1] + 30, 0, 48), side="R", sub="金属", steps=(2, 2))
s.label("漏极", (CX[1] + 36, 31, 22), side="R", sub="三片长成一块", steps=(2, 2))
s.step("片：贴着四面", "把鳍放倒、切成几层，每一条缝里都填进栅极。片有多宽，由画版图的人定", near=near(CX[2], 35, 77, -22))
s.dim("30 nm", (CX[2] - 15, -E, 54), (CX[2] + 15, -E, 54), off=16, steps=(3, 3))
s.label("一层片", (CX[2] - 8, -E, 33), side="L", sub="厚 6 nm", steps=(3, 3))
s.label("缝里也是栅极", (CX[2] - 6, 0, 24), side="L", sub="上下每隔 18 nm 一层", steps=(3, 3))
s.label("漏极", (CX[2] + 20, 31, 30), side="R", steps=(3, 3))
s.step("上下叠：N 压在 P 上", "两只管子共用一个栅极、同一块地面。它还在实验室里，路线图把它放在 2031 年", near=near(CX[3], 34, 135, -12))
s.label("N 管的三层片", (CX[3] - 8, -E, 92.5), side="L", steps=(4, 4))
s.label("P 管的三层片", (CX[3] - 8, -E, 27.5), side="L", steps=(4, 4))
s.label("共用的栅极", (CX[3] - 12, 0, 60), side="L", steps=(4, 4))
s.label("N 管的漏极", (CX[3] + 20, 29, 92), side="R", steps=(4, 4))
s.label("P 管的漏极", (CX[3] + 20, 29, 25), side="R", steps=(4, 4))
s.done()
