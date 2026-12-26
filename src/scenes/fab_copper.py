"""铝线和铜线的做法，左右各一份，五步。线宽、间隔 0.14 微米，厚 0.36 微米，取自 SKY130 第 1 层金属的规则和厚度；铜线照同样的尺寸画，好比较（SKY130 用的是铝）。
步骤和 asic/fab/recipes/aluminium.txt、copper.txt 一样。阻挡层真的约 15 纳米，画成 20；左边的绝缘层填完以后表面有起伏，画得很浅。"""
from kit import Scene

s = Scene(azim=-28, elev=26, size=(1600, 900))
P, W, T, LEN = 0.28, 0.14, 0.36, 0.95                           # 周期、线宽、厚度、画多长
N, LOW, GAP = 4, 0.20, 0.55                                     # 几根线、底下绝缘层多厚、左右两块隔多远
WIDE = N * P + 0.14
R = WIDE + GAP                                                  # 右边那一块从这里开始
LINES = [0.14 + k * P for k in range(N)]
TA = 0.020
GREY = "#79828e"                                                # 铝画得比实物深一点，好和旁边的氧化硅分开


def slab(mat, x, z0, z1, until=None):
    s.box(mat, (x, 0, z0), (x + WIDE, LEN, z1), bevel=0, until=until)


with s.group("base", "下面的绝缘层"):
    slab("sti", 0, 0, LOW)
    slab("sti", R, 0, LOW)

s.step("先铺一层", "左边先铺铝，右边先铺绝缘层")
with s.group("al", "铝"):
    s.box("aluminium", (0, 0, LOW), (WIDE, LEN, LOW + T), bevel=0, until=1, tint=GREY)
with s.group("ins", "绝缘层"):
    slab("sti", R, LOW, LOW + T, until=1)
s.label("铝", (0.3, 0, LOW + 0.2), sub="铺满", side="L", steps=(1, 1))
s.label("氧化硅", (R + 1.0, 0, LOW + 0.2), sub="铺满", side="R", steps=(1, 1))

s.step("刻", "左边把不要的铝刻掉，留下线；右边在绝缘层里刻出沟")
with s.group("al", "铝"):
    s.boxes("aluminium", [(x, 0, LOW, x + W, LEN, LOW + T) for x in LINES], bevel=0.006, tint=GREY)
with s.group("ins", "绝缘层"):
    edges = [0.0] + [v for x in LINES for v in (x, x + W)] + [WIDE]
    s.boxes("sti", [(R + a, 0, LOW, R + b, LEN, LOW + T) for a, b in zip(edges[::2], edges[1::2])], bevel=0)
s.label("铝线", (LINES[0] + 0.07, 0, LOW + 0.25), sub="宽 140 nm", side="L", steps=(2, 3))
s.label("沟", (R + LINES[-1] + 0.07, 0.25, LOW), sub="以后是线", side="R", steps=(2, 2))

s.step("垫一层", "铜会钻进绝缘层和硅里，先在沟里垫一层钽挡住；铝不用")
with s.group("ta", "钽"):
    for x in LINES:
        a, b = R + x, R + x + W
        s.boxes("dark", [(a, 0, LOW, a + TA, LEN, LOW + T), (b - TA, 0, LOW, b, LEN, LOW + T), (a + TA, 0, LOW, b - TA, LEN, LOW + TA)], bevel=0)
    s.boxes("dark", [(R + a, 0, LOW + T, R + b, LEN, LOW + T + TA) for a, b in zip(edges[::2], edges[1::2])], bevel=0, until=4)
s.label("钽", (R + LINES[-1] + W - 0.01, 0, LOW + 0.2), sub="约 15 nm", side="R", steps=(3, 4))

s.step("填", "左边填绝缘层，右边填铜，都填得过头，表面不平")


def rough(mat, x, z, amp, until):
    """表面跟着下面的线微微起伏的一层。"""
    import math
    n = 60
    top = [z + amp * math.cos(2 * math.pi * (WIDE * i / n - 0.14 - W / 2) / P) for i in range(n + 1)]
    v = [(x + WIDE * i / n, y, top[i]) for y in (0, LEN) for i in range(n + 1)] + [(x + WIDE * i / n, y, LOW + T + (TA if mat == "copper" else 0)) for y in (0, LEN) for i in range(n + 1)]
    m = n + 1
    f = [(i, i + 1, m + i + 1, m + i) for i in range(n)] + [(2 * m + i, i + 2 * m + 1, i + 1, i) for i in range(n)] + [(m + i, m + i + 1, 3 * m + i + 1, 3 * m + i) for i in range(n)]
    f += [(0, m, 3 * m, 2 * m), (2 * m - 1, m - 1, 3 * m - 1, 4 * m - 1)]
    s.mesh(mat, v, f, until=until)


with s.group("ins", "绝缘层"):
    gaps = [0.0] + [v for x in LINES for v in (x, x + W)] + [WIDE]
    s.boxes("sti", [(a, 0, LOW, b, LEN, LOW + T) for a, b in zip(gaps[::2], gaps[1::2])], bevel=0)
    rough("sti", 0, LOW + T + 0.17, 0.022, 4)
with s.group("cu", "铜"):
    s.boxes("copper", [(R + x + TA, 0, LOW + TA, R + x + W - TA, LEN, LOW + T) for x in LINES], bevel=0)
    rough("copper", R, LOW + T + 0.17, -0.022, 4)
s.label("氧化硅", (0.3, 0, LOW + T + 0.1), sub="填满缝", side="L", steps=(4, 4))
s.label("铜", (R + 1.0, 0, LOW + T + 0.1), sub="从液体里镀上去", side="R", steps=(4, 4))

s.step("磨平", "结果几乎一样，金属不同，次序正好相反")
s.label("铝线", (LINES[0] + 0.07, 0, LOW + 0.25), sub="先有线，后有绝缘", side="L", steps=(5, 5))
s.label("铜线", (R + LINES[1] + 0.07, 0.4, LOW + T), sub="先有绝缘，后有线", side="R", steps=(5, 5))
s.done()
