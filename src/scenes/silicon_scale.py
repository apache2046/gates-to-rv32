"""SKY130 最短的 N 管，按真实比例画的一片：沟道长 150 纳米，只取 180 纳米宽的一段（inv_1 里那只宽 650）。单位：纳米。
尺寸出自 SkyWater 的工艺文档，逐项抄在 src/scenes/data/stack_sky130.csv：多晶硅高 180，栅氧约 3.2（掩模表里的“32 A CMOS”），侧墙宽 50，源漏深 100，往栅极底下伸进 10。
算电子的时候用模型里的电学厚度 4.148：多晶硅和硅自己也占一点。
源漏的边画成直角，真的是圆的；接触孔、隔离沟没有画。前面一截栅极切掉了，露出沟道。

沟道里的杂质离子和电子一个一个都画出来，数目是算的（asic/device/speed.py，读者用 make speed 看到的是同一份）：掺杂 4.4e17，阈值取这只管子在
两种漏压下的 0.72 和 0.63 V；漏压 1.8 V 时电子最快每秒 80 公里，所以漏极那头还剩一半多。长管子才会稀到几乎没有（夹断），这里不是。
位置在这个分布里随机。每一个都画成 2 – 3 纳米的小方块，比原子大得多，否则看不见。
最后一步的硅原子按真实的位置和间距画，只画了表面一层；电子在那里改成小球，每平方纳米几个和第 4 步的沟道中间一样。
# data: asic/device/mos.py
# data: asic/device/solver.py
# data: asic/device/silicon.py
# data: asic/device/textbook.py
# data: asic/device/barrier.py
# data: asic/device/short.py
# data: asic/device/speed.py
# data: asic/device/data/sky130.csv"""
import random
import sys
from pathlib import Path

from kit import Scene

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "asic" / "device"))
import ng                                                               # noqa: E402

ng.live = lambda: False                                                 # 只用存好的曲线，不从 Blender 里启动 ngspice
from barrier import NA, TEMP, TOX, VFB                                  # noqa: E402
from mos import Mos                                                     # noqa: E402
from short import measure                                               # noqa: E402
from silicon import Q                                                   # noqa: E402
from speed import channel, crowd, drip, transistor                      # noqa: E402
from textbook import threshold                                          # noqa: E402

OXIDE = 3.2
W, CUT, G, TIP, SPACER, POLY, XJ, END, FLOOR = 180, 106, 75, 10, 50, 180, 100, 178, -132
wd = threshold(TOX, NA, VFB)["wd"] * 1e7
rnd, X = random.Random(3), G - TIP                                      # 沟道从 -X 到 X
real = measure(False)
mos, span = transistor(real[0], real[-1])
walk = channel(mos, 1.8, 1.8, span)                                     # 漏压 1.8 V：每一处离源极多远、多密、跑多快
wait, trip = drip(real[0]["off"] * W * 1e-3, span)
low = Mos(TOX, NA, vfb=VFB + real[0]["vt"] - real[-1]["vt"], temp=TEMP)  # 漏压几乎是 0 时的阈值高一些
even = [rnd.uniform(-X, X) for _ in range(round(low.solve(1.8).sheet() / Q * span * W * 1e-7))]
share = [(a[1] + b[1]) / 2 * (b[0] - a[0]) for a, b in zip(walk, walk[1:])]
thin = []
for _ in range(round(crowd(walk) * W * 1e-7)):
    k = rnd.choices(range(len(share)), share)[0]
    thin.append(-X + rnd.uniform(walk[k][0], walk[k + 1][0]) * 1e7)
ions = [(rnd.uniform(-X, X), rnd.uniform(1.5, W - 1.5), -rnd.uniform(1.5, wd)) for _ in range(round(NA * 1e-21 * 2 * X * W * wd))]
print(f"ions {len(ions)}  off: one every {wait * 1e6:.1f} us, {trip * 1e12:.1f} ps, {trip / wait:.1e}  on {len(even)}  at 1.8 V {len(thin)}  "
      f"drain end {walk[-1][1] / walk[0][1]:.2f}  depletion {wd:.1f} nm", flush=True)


def cubes(pts, h):
    return [(x - h, y - h, z - h, x + h, y + h, z + h) for x, y, z in pts]


def sheet(xs):
    return cubes([(x, rnd.uniform(2, W - 2), -1.0) for x in xs], 1.25)


s = Scene(azim=-30, elev=30, size=(1500, 1000))
a = s.step("真实的比例", "栅极高 180、长 150 纳米。它和硅之间那条浅色的细线就是栅氧，真正长出来的约 3.2 纳米")
with s.group("sub", "P 型硅"):
    s.box("psub", (-END, 0, FLOOR), (END, W, -XJ), bevel=0)
    s.box("psub", (-X, 0, -XJ), (X, W, -wd), bevel=0)
    s.box("psub", (-X, 0, -wd), (X, W, 0), bevel=0, until=a)
with s.group("sd", "源极和漏极"):
    s.box("ndiff", (-END, 0, -XJ), (-X, W, 0), bevel=0)
    s.box("ndiff", (X, 0, -XJ), (END, W, 0), bevel=0)
with s.group("ox", "栅氧"):
    s.box("gateox", (-G, CUT, 0), (G, W, OXIDE), bevel=0)
with s.group("gate", "栅极", lift=120):
    s.box("poly", (-G, CUT, OXIDE), (G, W, OXIDE + POLY), bevel=0)
with s.group("spacer", "侧墙", lift=60):
    for x0, x1 in ((-G - SPACER, -G), (G, G + SPACER)):
        s.box("spacer", (x0, CUT, 0), (x1, W, POLY), bevel=0)
s.dim("150 nm", (-G, CUT, POLY + 4), (G, CUT, POLY + 4), off=22, steps=(1, 4))
s.label("栅极", (G, W - 30, POLY - 30), side="R", sub="多晶硅，高 180 nm", steps=(1, 1))
s.label("栅氧", (-40, CUT, 2), side="L", sub="约 3.2 nm，图上一条线", steps=(1, 1))
s.label("源极", (-END, W * 0.4, -40), side="L", sub="N 型，深 100 nm", steps=(1, 3))
s.label("漏极", (END, W * 0.3, -40), side="R", sub="N 型", steps=(1, 3))
s.label("P 型硅", (20, 0, -118), side="B", steps=(1, 1))
s.step("关着：只剩不能动的离子", f"栅压 0 V。空穴被推走，剩下 {len(ions)} 个带负电的硼离子。电子每 {wait * 1e6:.0f} 微秒才溜过去一个，画面里一个也没有")
with s.group("ions", "杂质离子"):
    s.box("depletion", (-X, 0, -wd + 0.2), (X, W, -0.2), bevel=0, alpha=0.14, until=4)
    s.boxes("boron", cubes(ions, 1.7), bevel=0, tint="#a2540a", until=4)
s.label("耗尽层", (30, 0, -wd * 0.55), side="R", sub=f"深 {wd:.0f} nm", steps=(2, 3))
s.label("硼离子", (-24, 0, -wd * 0.62), side="B", sub="每个小方块一个", steps=(2, 2))
s.step("全开，漏压几乎是 0", f"栅压 1.8 V。表面铺了 {len(even)} 个电子，从源极到漏极一样密，薄得只有一两纳米")
with s.group("e", "电子"):
    s.boxes("electron", sheet(even), bevel=0, until=3)
s.label("电子", (-34, 34, 0), side="L", sub=f"{len(even)} 个", steps=(3, 3))
b = s.step("全开，漏压也是 1.8 V", f"越靠近漏极跑得越快，电子也越稀；每秒 80 公里就到顶了，所以漏极那头还剩一半多，一共 {len(thin)} 个")
with s.group("e", "电子"):
    s.boxes("electron", sheet(thin), bevel=0, until=4)
s.label("源极这头", (-52, 34, 0), side="L", sub=f"每秒 {walk[0][2] / 1e5:.0f} 公里", steps=(4, 4))
s.label("漏极这头", (54, 34, 0), side="R", sub="每秒 80 公里，封顶", steps=(4, 4))
A, px, py = 0.5431, (0.866, -0.5), (0.25, 0.433)                         # 晶格常数；表面上一点在画面里的横竖位置（相机转 -30 度、抬 30 度）
grid = [(i * A + d, CUT + 0.05 - j * A - e, -0.11) for i in range(-26, 27) for j in range(0, 40) for d, e in ((0, 0), (A / 2, A / 2))]


def inside(p):
    """凑近看的那一步里看得见的才画。"""
    x, y = p[0], p[1] - CUT
    return abs(px[0] * x + px[1] * y) < 7.6 and py[0] * x + py[1] * y > -5.2


atoms, near = [p for p in grid if inside(p)], []
dense = min(walk, key=lambda p: abs(p[0] - span / 2))[1] * 1e-14        # 沟道中间，每平方纳米几个电子
patch = [(rnd.uniform(-14, 14), CUT - rnd.uniform(0.3, 21), 0.12) for _ in range(round(dense * 28 * 20.7))]
near = [p for p in patch if inside(p)]
print("atoms", len(atoms), "electrons near", len(near), flush=True)
s.step("凑近看：栅氧和硅原子", "放大三十倍。灰色小球是硅表面的一层原子，间距是真的；栅氧的厚度还不到六个晶胞。蓝色是电子",
       near=((-5.6, CUT - 3.4, -0.4), (5.6, CUT + 0.5, 6.4)))
with s.group("sub", "P 型硅"):
    s.box("silicon", (-X, 0, -wd), (X, W, -0.2), bevel=0)
with s.group("atoms", "表面一层硅原子"):
    s.balls("silicon", atoms, 0.14, detail=1, tint="#a9b6c9")
with s.group("e", "电子"):
    s.balls("electron", near, 0.3, detail=3)
s.dim("3.2 nm", (3.4, CUT, 0), (3.4, CUT, OXIDE), off=14, steps=(5, 5))
s.label("栅极", (-2.6, CUT, 4.6), side="L", sub="多晶硅", steps=(5, 5))
s.label("栅氧", (-2.6, CUT, 1.7), side="L", sub="二氧化硅，不通电", steps=(5, 5))
show = max((p for p in near if p[0] > 0), key=lambda p: p[1], default=near[0])
s.label("电子", (show[0], show[1], 0.4), side="R", sub=f"平均 {1 / dense:.0f} nm² 一个", steps=(5, 5))
s.label("硅原子", min(atoms, key=lambda p: abs(p[0] + 3) + abs(p[1] - CUT + 5)), side="L", sub="两行相隔 0.27 nm", steps=(5, 5))
s.done()
