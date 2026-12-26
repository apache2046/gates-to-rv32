"""PN 结里的一小条，截面 44 x 44 纳米，从 P 区 230 纳米处到 N 区 44 纳米处。单位：纳米。
每个小方块是一个杂质离子，每个小球是一个载流子，数目都是真的：P 区每立方厘米 1e17 个受主，N 区 1e18 个施主；
载流子在每个位置剩下几成，由 asic/device 的仿真器现场算出来（0 V 和反向 1.8 V）。位置在横截面里随机。
方块和小球画大了：真的原子只有 0.2 纳米。
# data: asic/device/diode.py
# data: asic/device/pn.py
# data: asic/device/solver.py
# data: asic/device/silicon.py"""
import random
import sys
from bisect import bisect
from pathlib import Path

from kit import Scene

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "asic" / "device"))
from diode import junction                                              # noqa: E402
from pn import edges                                                    # noqa: E402

NA, ND, S, LEFT, RIGHT = 1e17, 1e18, 44.0, 230.0, 44.0
rnd = random.Random(5)
d = junction(NA, ND)


def left_over(bias):
    """返回一个函数：位置（纳米）→ 那里的多数载流子还剩几成。"""
    d.solve(bias)
    wide.append(edges(d)[0] * 1e7)
    xs, keep = [x * 1e7 for x in d.x], [(p if c < 0 else n) / abs(c) for p, n, c in zip(d.p, d.n, d.net)]

    def at(x):
        k = min(max(bisect(xs, x), 1), len(xs) - 1)
        t = (x - xs[k - 1]) / (xs[k] - xs[k - 1])
        return keep[k - 1] + t * (keep[k] - keep[k - 1])
    return at


wide = []                                                               # 两种电压下，P 区一侧的耗尽层有多宽
still, pulled = left_over(0.0), left_over(-1.8)


def scatter(n, x0, x1, gap):
    """n 个互相不挨着的随机位置。"""
    out = []
    while len(out) < n:
        p = (rnd.uniform(x0, x1), rnd.uniform(3, S - 3), rnd.uniform(3, S - 3))
        if all(sum((a - b) ** 2 for a, b in zip(p, q)) > gap ** 2 for q in out):
            out.append(p)
    return out


minus = scatter(round(NA * 1e-21 * S * S * LEFT), -LEFT + 3, -1.5, 9)
plus = scatter(round(ND * 1e-21 * S * S * RIGHT), 1.5, RIGHT - 2, 5.2)
s = Scene(azim=-28, elev=26, size=(1500, 760))
with s.group("bar", "硅条"):
    s.box("pwell", (-LEFT, 0, 0), (0, S, S), bevel=0, alpha=0.16, tint="#efc27c")
    s.box("nwell", (0, 0, 0), (RIGHT, S, S), bevel=0, alpha=0.16, tint="#7accc4")


def cubes(pts, h):
    return [(x - h, y - h, z - h, x + h, y + h, z + h) for x, y, z in pts]


def carriers(mat, pts, r):
    """每个离子旁边配一个载流子。抽一根签：剩下几成，就有几成的机会留下来；电压越高，留下的越少。"""
    life = {1: [], 2: [], 3: []}
    for x, y, z in pts:
        luck = rnd.random()
        q = (x + rnd.uniform(-2.2, 2.2), min(S - 2, max(2, y + rnd.uniform(2, 4))), min(S - 2, max(2, z + rnd.uniform(2.4, 4))))
        life[3 if luck < pulled(x) else 2 if luck < still(x) else 1].append(q)
    for k, some in life.items():
        if some:
            s.balls(mat, some, r, detail=2, until=None if k == 3 else k)
    return life


s.step("刚刚接上", "每个离子身边都有一个载流子，处处不带电。N 区的电子比 P 区密得多，马上要往左边散")
with s.group("ions", "钉住的杂质离子"):
    s.boxes("boron", cubes(minus, 1.7), bevel=0, tint="#9c5a0c")
    s.boxes("phos", cubes(plus, 1.3), bevel=0, tint="#0b6f67")
with s.group("free", "能动的载流子"):
    holes = carriers("hole", minus, 2.1)
    electrons = carriers("electron", plus, 1.7)
s.label("P 区", (-150, 0, S), side="T", sub="1 份受主，1 份空穴", steps=(1, 1))
s.label("N 区", (28, 0, S), side="T", sub="10 份施主，10 份电子", steps=(1, 1))
s.label("受主离子", minus[min(range(len(minus)), key=lambda k: abs(minus[k][0] + 215) + minus[k][1])], side="L", sub="带负电，不能动", steps=(1, 3))
s.step("不加电压，停下来以后", "结附近的电子和空穴碰面消失，剩下两边不能动的离子。离子之间的电场把后来的载流子挡回去")
s.label("耗尽层", (-46, 0, S), side="T", sub="只剩离子", steps=(2, 2))
s.dim(f"P 区一侧 {wide[0]:.0f} nm", (-wide[0], 0, 0), (0, 0, 0), off=20, steps=(2, 2))
s.label("电子", (24, 0, S * 0.8), side="R", sub="比空穴密十倍", steps=(1, 3))
s.step("反着加 1.8 V", "电压把两边的载流子又往外拉了一截，耗尽层变宽，电流还是几乎没有")
s.label("耗尽层变宽", (-86, 0, S), side="T", sub="仍然只剩离子", steps=(3, 3))
s.dim(f"P 区一侧 {wide[1]:.0f} nm", (-wide[1], 0, 0), (0, 0, 0), off=20, steps=(3, 3))
print("ions", len(minus), len(plus), "holes per step", len(minus), len(holes[2]) + len(holes[3]), len(holes[3]), "electrons", len(plus), len(electrons[2]) + len(electrons[3]), len(electrons[3]), flush=True)
s.done()
