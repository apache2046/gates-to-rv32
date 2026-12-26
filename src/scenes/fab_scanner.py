"""扫描式光刻机：光只照亮一条窄缝，掩膜和晶圆朝相反的方向扫过它。单位厘米。
真的尺寸：晶圆直径 30，一次曝光 2.6 x 3.3（IRDS 2024 Lithography，table LITH-1），掩膜上的图形大四倍，10.4 x 13.2，玻璃板 15.2 见方。
不按比例的：镜头真的有一米多高（ASML 的说明），这里缩短了，镜片只画了几片，剖开了一角；晶圆、掩膜画厚了；镜头和晶圆之间真的只有几毫米。缝的宽度没有公开的数，取 0.6。
印过的格子着了色，真的要显影以后才看得出来。"""
from kit import Scene

s = Scene(azim=-32, elev=20, size=(1050, 1350))
FX, FY = 3.3, 2.6                                               # 一次曝光：扫描方向 3.3，横着 2.6
GAPX, GAPY = 3.4, 2.7
SLIT = 0.6
LENS0, LENS1, MASK, LAMP = 7.0, 27.0, 34.0, 42.0                # 高度


def frustum(mat, a, b, until=None, alpha=None):
    """两个水平的长方形之间的光：(中心 x, 半宽 x, 半宽 y, 高度)。"""
    v = [(cx + i * hx, j * hy, z) for cx, hx, hy, z in (a, b) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    s.mesh(mat, v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7)], until=until, alpha=alpha)


def fields():
    """晶圆上整块的曝光格子：(列, 行)。"""
    r = 14.6
    return [(i, j) for i in range(-5, 6) for j in range(-6, 7)
            if all((i * GAPX + a * FX / 2) ** 2 + (j * GAPY + b * FY / 2) ** 2 <= r * r for a in (-1, 1) for b in (-1, 1))]


def wafer(cx, done, part, until=None):
    """晶圆的中心在 cx。done：印过的格子；part：(格子, 印了百分之几)。"""
    with s.group("wafer", "晶圆"):
        s.cyl("silicon", (cx, 0), 15.0, -0.35, 0.0, segments=96, bevel=0.05, until=until)
        s.boxes("resist", [(cx + i * GAPX - FX / 2, j * GAPY - FY / 2, 0.0, cx + i * GAPX + FX / 2, j * GAPY + FY / 2, 0.06) for i, j in fields() if (i, j) not in done and (i, j) != part[0]], bevel=0, until=until)
        s.boxes("uv", [(cx + i * GAPX - FX / 2, j * GAPY - FY / 2, 0.0, cx + i * GAPX + FX / 2, j * GAPY + FY / 2, 0.07) for i, j in done], bevel=0, until=until, alpha=1)
        (i, j), t = part
        x0, x1 = cx + i * GAPX - FX / 2, cx + i * GAPX + FX / 2
        mid = x1 - t * FX                                       # 从右往左印：晶圆往右走
        if t > 0:
            s.box("uv", (mid, j * GAPY - FY / 2, 0.0), (x1, j * GAPY + FY / 2, 0.07), bevel=0, until=until, alpha=1)
        if t < 1:
            s.box("resist", (x0, j * GAPY - FY / 2, 0.0), (mid, j * GAPY + FY / 2, 0.06), bevel=0, until=until)


def mask(cx, until=None):
    with s.group("mask", "掩膜", lift=4):
        s.box("glass", (cx - 7.6, -7.6, MASK), (cx + 7.6, 7.6, MASK + 0.64), bevel=0.05, until=until, alpha=0.16)
        s.boxes("dark", [(cx - 6.6 + a * 4.4 + 0.12, -5.2 + b * 5.2 + 0.12, MASK - 0.08, cx - 6.6 + a * 4.4 + 4.28, -5.2 + b * 5.2 + 5.08, MASK) for a in range(3) for b in range(2)], bevel=0, until=until)


ROW = [(i, 0) for i in range(-4, 5) if (i, 0) in fields()]
DONE = [f for f in fields() if f[1] > 0] + [f for f in ROW if f[0] > 0]


def scene(t, col, until=None):
    """扫到 t（0 到 1）：掩膜往左走，晶圆往右走，走的路是四比一。"""
    mask((0.5 - t) * 4 * FX, until)
    wafer(-col * GAPX - (0.5 - t) * FX, [f for f in DONE if f[0] > col or f[1] > 0], ((col, 0), t), until)


with s.group("lamp", "照明", lift=8):
    s.box("steel", (-3.2, -6.4, LAMP), (3.2, 6.4, LAMP + 2.4))
with s.group("light", "光"):
    frustum("uv", (0, 4 * SLIT / 2, 5.2, MASK + 0.64), (0, 1.0, 4.6, LAMP), alpha=0.42)
    frustum("uv", (0, 1.8, 4.2, LENS1), (0, 4 * SLIT / 2, 5.2, MASK - 0.08), alpha=0.30)
    frustum("uv", (0, SLIT / 2, FY / 2, 0.08), (0, 2.6, 2.8, LENS0), alpha=0.42)
with s.group("lens", "镜头", lift=2):
    with s.cutaway((-20, -20, LENS0 - 1), (0, 0, LENS1 + 1)):
        for r0, r1, z0, z1 in ((4.2, 7.6, LENS0, LENS0 + 3.6), (7.6, 7.6, LENS0 + 3.6, LENS0 + 12.0), (6.4, 6.4, LENS0 + 12.0, LENS1)):
            s.cyl("white", (0, 0), r0, z0, z1, r2=r1, segments=72)
    for z, r, h in ((LENS0 + 0.7, 3.0, 0.7), (LENS0 + 4.6, 5.4, 1.1), (LENS0 + 8.6, 6.0, 1.3), (LENS0 + 13.4, 5.0, 1.0), (LENS0 + 17.4, 5.0, 1.1)):
        s.cyl("glass", (0, 0), r * 1.02, z - h / 2, z + h / 2, segments=64, alpha=0.5)
s.step("从一头开始", "一条紫外光穿过掩膜，经过镜头缩小四倍，落在晶圆上")
scene(0.04, 0, until=1)
s.label("掩膜", (3.0, -7.6, MASK + 0.3), sub="图形比晶圆上的大四倍", side="R", steps=(1, 5))
s.label("照明", (3.2, -3.0, LAMP + 1.4), sub="激光整成一条缝", side="R", steps=(1, 5))
s.label("镜头", (4.4, -6.2, LENS0 + 8.0), sub="剖开了一角", side="R", steps=(1, 5))
s.label("晶圆", (8.0, -11.0, 0.0), sub="盖着光刻胶", side="R", steps=(1, 5))
s.label("还没有印", (-6.6, -5.4, 0.06), side="L", steps=(1, 5))
s.label("印过的", (-4.0, 8.1, 0.07), sub="真的要显影才看得出", side="L", steps=(1, 5))
s.step("扫过去", "掩膜往左，晶圆往右，速度四比一，差几纳米都不行")
scene(0.5, 0, until=3)
s.step("凑近看", "缝长 26 mm，扫过的一半已经印好，另一半还没有轮到", near=((-3.6, -3.0, -0.2), (3.6, 3.0, 3.4)))
s.label("这一刻的光", (0.0, -1.3, 0.1), sub="一条窄缝", side="R", steps=(3, 3))
s.step("印好一块", "整块 26 × 33 mm 的图形都扫过了窄缝")
scene(0.96, 0, until=4)
s.step("挪一格，再来", "晶圆挪到下一块，掩膜回到起点；一片晶圆要这样印将近一百次")
scene(0.04, -1)
s.done()
