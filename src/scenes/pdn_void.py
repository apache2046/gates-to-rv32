"""电迁移的示意图：一根铝线，两端各有一个钨通孔，电子从左往右流，几年以后左边那个通孔旁边裂出一个空洞。
这张图不是哪一次测量的样子：线画短了、画粗了，晶粒的分界、空洞和鼓包的形状是画出来的；四周的绝缘层没有画。有根据的是：两端的钨挡住铝原子；上游受拉、下游受压；空洞开在上游的通孔旁边。
第 2 步的颜色按 asic/pdn/em.py 的终态画：应力沿着线从正到负是一条直线。"""
import math

from kit import Scene

L, H, D = 7.0, 0.9, 1.1                                    # 线的长、高、宽；没有单位，只看样子
CUTS = [0.0, 1.25, 2.3, 3.45, 4.5, 5.85, L]                # 晶粒的分界
LEAN = [0, 0.16, -0.12, 0.1, 0.18, -0.1, 0]                # 分界歪多少
ORANGE = ["#ea6420", "#f07a3c", "#e05a18", "#ef7233", "#e56022", "#f1814a"]
STRESS = ["#d63a2a", "#e4644c", "#efa088", "#b9c6dc", "#7f9fd2", "#4a78c4"]        # 红：受拉，蓝：受压
s = Scene(azim=-26, elev=20, margin=0.07)


def slab(mat, outline, y0, y1, **kw):
    """xz 平面上的一个多边形，沿 y 拉开。"""
    n = len(outline)
    verts = [(x, y, z) for y in (y0, y1) for x, z in outline]
    s.mesh(mat, verts, [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1)), *((i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n))], **kw)


def grain(k, tint, until, bite=None, bump=None):
    """第 k 粒晶粒。bite：左下角缺掉的一块，(宽, 高)；bump：右上角鼓出来多高。"""
    a, b = CUTS[k], CUTS[k + 1]
    pts = [(a + LEAN[k] * 0.5, 0), (b + LEAN[k + 1] * 0.5, 0), (b - LEAN[k + 1] * 0.5, H), (a - LEAN[k] * 0.5, H)]
    if bite:
        w, h = bite
        if h >= H:                                         # 整个断开：左边这一头不见了
            pts = [(a + w * 0.72, 0), pts[1], pts[2], (a + w, H)]
            pts[1:1] = []
            pts = [*pts, (a + w * 0.86, H * 0.62), (a + w * 0.66, H * 0.3)]
        else:
            arc = [(a + w * math.cos(t * math.pi / 2 / 8), h * math.sin(t * math.pi / 2 / 8)) for t in range(8, -1, -1)]
            pts = [(a, h), *arc[1:], *pts[1:]]
    if bump:
        arc = [(b - 0.15 - 0.95 * (1 - math.cos(t * math.pi / 10)) / 2, H + bump * math.sin(t * math.pi / 10)) for t in range(11)]
        pts = [*pts[:2], (b, H), *arc, pts[-1]]
    slab("met2", pts, -D / 2, D / 2, tint=tint, until=until)


def wire(tints, until, bite=None, bump=None):
    with s.group("wire", "铝线", lift=(0, 0, 1.3)):
        for k, t in enumerate(tints):
            grain(k, t, until, bite if k == 0 else None, bump if k == len(tints) - 1 else None)


def arrow(mat, x0, x1, z, r, until):
    s.cyl(mat, (-D / 2 - 0.35, z), r, x0, x1 - 4 * r, axis="x", until=until, segments=20)
    s.cyl(mat, (-D / 2 - 0.35, z), 2.6 * r, x1 - 4 * r, x1, r2=0.01, axis="x", until=until, segments=28)


s.step("两端是钨通孔", "电子从左边的通孔上来，沿着铝线往右流，再从右边下去。电子过得去，铝原子过不了钨。")
with s.group("lower", "下面一层金属"):
    s.box("met1", (-1.5, -D / 2, -1.7), (1.0, D / 2, -0.9))
    s.box("met1", (L - 1.0, -D / 2, -1.7), (L + 1.5, D / 2, -0.9))
with s.group("via", "钨通孔", lift=(0, 0, 0.6)):
    for x in (0.05, L - 0.75):
        s.box("tungsten", (x, -0.36, -0.9), (x + 0.7, 0.36, 0))
with s.group("flow", "电子的方向"):
    arrow("electron", 1.5, 5.5, 0.45, 0.055, 4)           # 断开以后就没有电流了
wire(ORANGE, 1)
s.step("上游缺，下游挤", "铝原子被电子推着往右走。左边越来越稀，金属被拉紧；右边越来越挤。")
wire(STRESS, 2)
s.step("裂开一个小口", "拉力大到一定程度，左边通孔的顶上裂开一个空洞。铝和钨还有一大半接着，线还通。")
wire(ORANGE, 3, bite=(0.30, 0.30))
s.step("空洞越长越大", "接着的地方只剩一窄条，那里电流更密，更热，原子走得更快。多出来的铝在右边鼓起来。")
wire(ORANGE, 4, bite=(0.60, 0.70), bump=0.22)
s.step("断开", "最后一点也离开了钨，这条路断了，电流没有了。")
wire(ORANGE, None, bite=(1.05, 1.0), bump=0.3)
s.label("铝线", (3.0, -D / 2, H), sub="长度、粗细都不按比例", side="T", steps=(1, 1))
s.label("钨通孔", (0.05, -0.36, -0.45), sub="电子的上游", side="L", steps=(1, 1))
s.label("钨通孔", (L - 0.05, -0.36, -0.45), sub="电子的下游", side="R", steps=(1, 1))
s.label("电子往这边流", (4.2, -D / 2 - 0.4, 0.45), side="B", steps=(1, 4))
s.label("受拉", (0.6, -D / 2, 0.6), sub="原子少了", side="L", steps=(2, 2))
s.label("受压", (L - 0.4, -D / 2, 0.6), sub="原子多了", side="R", steps=(2, 2))
s.label("空洞", (0.12, -D / 2, 0.14), side="L", steps=(3, 3))
s.label("空洞", (0.25, -D / 2, 0.3), side="L", steps=(4, 4))
s.label("只剩这一窄条", (0.68, -D / 2, 0.01), side="B", steps=(4, 4))
s.label("断了", (0.45, -D / 2, 0.45), side="L", steps=(5, 5))
s.label("鼓包", (L - 0.6, -D / 2, H + 0.2), side="R", steps=(4, 5))
s.done()
