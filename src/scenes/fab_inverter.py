"""反相器 inv_1 的制造过程，十二步。图形取自 GDS（和 asic/fab/data/inv_1.txt 相同），厚度取自 asic/fab/recipes/inverter.txt，横竖同一个比例。
和 tapeout 一章的 inv_cell 角度相同：那一张看做好的单元，这一张看怎样做：胶、沟、侧墙、开了孔的玻璃。
简化：阱的胶真的有 1.14 微米厚，画成一半；P 阱、N 阱画成边界分明的两块；垫氧、栅氧（约 3.2 纳米）看不见，没有画；孔壁画成垂直。"""
# data: src/scenes/_sky130.py
# data: asic/fab/recipes/inverter.txt
from pathlib import Path

import _sky130 as sky
from kit import Scene

s = Scene(azim=58, elev=32, size=(1400, 933))
sh = sky.shapes(sky.load(), "sky130_fd_sc_hd__inv_1")
F = (0.0, -0.24, 1.38, 2.96)
X0, Y0, X1, Y1 = F
SPLIT = 1.305                                                   # N 阱从这里开始
BASE, STI, GATE, SIDE, GLASS, MET = -0.72, -0.325, 0.184, 0.05, 0.61, 1.05
recipe = " ".join((Path(__file__).resolve().parents[2] / "asic/fab/recipes/inverter.txt").read_text(encoding="utf-8").split())
for line in ("etch 325 Si", "grow SiO2 3.2", "deposit poly 180", "deposit SiO2 6 deposit Si3N4 43", "polish to 610", "polish to 1050", "deposit Al 360"):
    assert line in recipe, f"配方里没有“{line}”了，这张图的高度要跟着改"
act = sky.active(sh, F)
poly = sky.union(sh[(66, 20)], F)
wall = sky.minus(sky.union([[(a - SIDE, b - SIDE), (c + SIDE, b - SIDE), (c + SIDE, d + SIDE), (a - SIDE, d + SIDE)] for a, b, c, d in poly], F), poly)
holes = [[(a, b), (c, b), (c, d), (a, d)] for a, b, c, d in sky.union(sh[(66, 44)], F)]


def split(rects):
    """长方形按 N 管、P 管分成两堆。"""
    return [r for r in rects if r[3] < SPLIT], [r for r in rects if r[1] >= SPLIT]


def ground(low, high, tops, until=None):
    """有源区的硅柱和下面的硅片。low、high：左右两半的材料；tops：[(长方形, 顶面多高)]。"""
    with s.group("sub", "硅片和阱"):
        for mat, y0, y1, k in ((low, Y0, SPLIT, 0), (high, SPLIT, Y1, 1)):
            s.box(mat, (X0, y0, BASE), (X1, y1, STI), bevel=0, until=until)
            s.boxes(mat, [(a, b, STI, c, d, z) for rects, z in tops for a, b, c, d in split(rects)[k]], bevel=0, until=until)


k = s.step("刻浅槽", "两块氮化硅盖住以后放晶体管的地方，别处往下刻 325 nm")
ground("psub", "psub", [(act["all"], 0.0)], until=1)
with s.group("mask", "氮化硅和胶", lift=0.7):
    s.boxes("nitride", [(a, b, 0.0, c, d, 0.13) for a, b, c, d in act["all"]], until=1)
s.label("氮化硅", (0.6, 0.55, 0.13), sub="盖住 N 管的位置", side="L", steps=(1, 1))
s.label("氮化硅", (0.7, 2.0, 0.13), sub="盖住 P 管的位置", side="R", steps=(1, 1))
s.label("浅槽", (1.2, 1.2, -0.325), sub="深 325 nm", side="R", steps=(1, 1))

s.step("填氧化硅，磨平", "槽里填满，磨到氮化硅露出来为止，再把氮化硅洗掉")
ground("psub", "psub", [(act["all"], 0.0)], until=2)
with s.group("sti", "隔离沟"):
    s.boxes("sti", [(a, b, STI, c, d, 0.0) for a, b, c, d in sky.minus([F], act["all"])], bevel=0)
s.label("有源区", (0.75, 0.5, 0.0), sub="露出来的硅", side="L", steps=(2, 2))
s.label("氧化硅", (1.38, 1.2, -0.16), sub="把管子隔开", side="R", steps=(2, 2))

s.step("N 阱", "胶只盖住左半边，磷离子从右半边打进去")
ground("psub", "nwell", [(act["all"], 0.0)], until=3)
with s.group("mask", "氮化硅和胶", lift=0.7):
    s.box("resist", (X0, Y0, 0.0), (X1, SPLIT, 0.55), until=3)
s.label("光刻胶", (1.38, 0.5, 0.3), sub="挡住离子", side="L", steps=(3, 3))
s.label("N 阱", (1.38, 2.3, -0.5), sub="深约 1.1 µm，没有画完", side="R", steps=(3, 3))

s.step("P 阱", "同一块掩膜反过来用：盖住右半边，把硼打进左半边")
ground("pwell", "nwell", [(act["all"], 0.0)], until=7)
with s.group("mask", "氮化硅和胶", lift=0.7):
    s.box("resist", (X0, SPLIT, 0.0), (X1, Y1, 0.55), until=4)
s.label("P 阱", (1.38, 0.3, -0.5), side="L", steps=(4, 12))
s.label("光刻胶", (1.38, 2.2, 0.3), side="R", steps=(4, 4))
s.label("N 阱", (1.38, 2.3, -0.5), side="R", steps=(5, 12))

s.step("铺多晶硅", "先长约 3.2 nm 的栅氧，再铺满 180 nm 的多晶硅")
with s.group("film", "多晶硅膜", lift=0.5):
    s.box("poly", (X0, Y0, 0.004), (X1, Y1, GATE), until=6)
s.label("多晶硅", (1.38, 1.3, 0.1), sub="整片都有，厚 180 nm", side="R", steps=(5, 5))

s.step("曝光，显影", "整颗芯片上最细的一次光刻：胶留成栅极的形状")
with s.group("mask", "氮化硅和胶", lift=0.7):
    sky.solid(s, "resist", sh[(66, 20)], F, GATE, GATE + 0.3, until=6)
s.label("留下的胶", (0.75, 0.7, GATE + 0.3), sub="150 nm 宽", side="L", steps=(6, 6))

s.step("刻掉，去胶", "没有胶的地方刻光，气体停在薄薄的栅氧上")
with s.group("gate", "栅极", lift=0.5):
    sky.solid(s, "poly", sh[(66, 20)], F, 0.004, GATE)
s.label("栅极", (0.72, 2.5, GATE), sub="两只管子共用一条", side="R", steps=(7, 8))

s.step("浅注入，侧墙", "先贴着栅极打浅浅一层；再铺氮化硅、垂直刻掉，栅极两壁上自动留下 50 nm")
nd, pd = split(act["nd"] + act["pd"])
ground("pwell", "nwell", [(sky.minus(act["all"], nd + pd), 0.0), (nd + pd, -0.025)], until=8)
with s.group("diff", "源极和漏极"):
    s.boxes("ldd_n", [(a, b, -0.025, c, d, 0.0) for a, b, c, d in nd], bevel=0, until=8)
    s.boxes("ldd_p", [(a, b, -0.025, c, d, 0.0) for a, b, c, d in pd], bevel=0, until=8)
with s.group("wall", "侧墙", lift=0.5):
    for pts, inner in sky.outline(wall):
        s.prism("nitride", pts, 0.004, GATE - 0.004, holes=inner, bevel=0.01)
with s.group("wall"):
    s.label("侧墙", (0.80, 1.2, GATE), sub="没有用掩膜", side="L", steps=(8, 9))
s.label("浅注入", (0.95, 2.1, 0.0), sub="深约 25 nm", side="R", steps=(8, 8))

s.step("源漏注入，退火", "栅极和侧墙挡在中间，源极和漏极自动和它们对齐")
under = [w for w in sky.minus(nd + pd, sky.minus(nd + pd, wall))]
deep = sky.minus(nd + pd, wall)
ground("pwell", "nwell", [(sky.minus(act["all"], nd + pd), 0.0), (under, -0.025), (deep, -0.10)])
with s.group("diff", "源极和漏极"):
    for tip, full, half in (("ldd_n", "ndiff", 0), ("ldd_p", "pdiff", 1)):
        s.boxes(tip, [(a, b, -0.025, c, d, 0.0) for a, b, c, d in split(under)[half]], bevel=0)
        s.boxes(full, [(a, b, -0.10, c, d, 0.0) for a, b, c, d in split(deep)[half]], bevel=0)
s.label("N 管", (0.95, 0.6, 0.0), sub="源漏是 N 型，青色", side="L", steps=(9, 9))
s.label("P 管", (0.95, 2.1, 0.0), sub="源漏是 P 型，橙色", side="R", steps=(9, 9))

s.step("盖玻璃，刻孔", "铺厚厚一层玻璃，磨平，再刻出 11 个孔，刻到硅或者多晶硅为止")
with s.group("glass", "绝缘层", lift=1.0):
    s.prism("oxide", [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)], 0.004, GLASS, holes=holes, bevel=0, alpha=0.34, until=10)
with s.group("glass"):
    s.label("接触孔", (0.9, 1.66, GLASS), sub="170 nm 见方，深 610", side="R", steps=(10, 10))
    s.label("磷硅玻璃", (1.38, 0.0, 0.3), sub="掺了磷的氧化硅", side="L", steps=(10, 10))

s.step("填钨，局部互连", "孔里填满钨，磨平；再铺一层氮化钛，刻成单元里面的短线")
with s.group("glass", "绝缘层", lift=1.0):
    s.box("oxide", (X0, Y0, 0.004), (X1, Y1, GLASS - 0.002), bevel=0, alpha=0.13)
sky.metal(s, sh, "li1", F, lift=1.3)
with s.group("li1"):
    s.label("钨", (0.97, 0.4, 0.4), sub="从硅一直通到上面", side="L", steps=(11, 11))
s.label("输出 Y", (1.0, 1.2, 0.71), sub="接起两只管子的漏极", side="R", steps=(11, 12))
s.label("输入 A", (0.48, 1.2, 0.71), sub="接到栅极", side="L", steps=(11, 12))

s.step("第 1 层金属", "再盖一层绝缘（没有画）、刻孔、填钨，最后铺铝，刻出两条电源线")
sky.metal(s, sh, "met1", F, lift=1.6)
s.label("地线", (1.38, 0.0, 1.25), side="L", steps=(12, 12))
s.label("电源线", (1.38, 2.72, 1.25), side="R", steps=(12, 12))
s.done()
