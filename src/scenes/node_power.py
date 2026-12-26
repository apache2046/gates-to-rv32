"""电从正面送下来，和电从背面送上去。结构示意，不按比例：真的正面有十几层金属，这里画了七层；硅片在左边画薄了几百倍；
线的粗细、层与层的间隔只表示“越往上越粗”。右边的硅片磨到不足 0.1 µm、再贴一片支撑片，是台积电 2026 年介绍 A16 时的说法。绝缘层都没有画。"""
# data: src/scenes/_sky130.py
import _sky130 as sky
from kit import Scene

s = Scene(azim=31, elev=19, size=(1600, 1060))
X, Y = 4.6, 3.0                                        # 每一块的宽和深；单元一行高 1.5，三条轨在 y = 0、1.5、3
VDD, VSS, SIG = "gold", "tungsten", "met1"
RAIL = [(0.0, VDD), (1.5, VSS), (3.0, VDD)]
# 正面的金属：名字, 底, 顶, 走向, 线宽, 间距
FRONT = [("M0", 0.62, 0.76, "x", 0.10, 0.24), ("M1", 0.98, 1.12, "y", 0.11, 0.27), ("M2", 1.34, 1.50, "x", 0.12, 0.28), ("M3", 1.76, 1.98, "y", 0.17, 0.42),
         ("M4", 2.28, 2.56, "x", 0.24, 0.60), ("M5", 2.92, 3.30, "y", 0.36, 0.92), ("M6", 3.74, 4.34, "x", 0.74, 1.50)]


def clip(r):
    return (max(r[0], 0), max(r[1], 0), min(r[2], X), min(r[3], Y))


def lines(way, width, pitch, start=None):
    span = Y if way == "x" else X
    v, out = pitch / 2 if start is None else start, []
    while v < span - width * 0.3:
        out.append(clip((0, v - width / 2, X, v + width / 2) if way == "x" else (v - width / 2, 0, v + width / 2, Y)))
        v += pitch
    return out


def put(mat, rs, lo, hi, dx, **kw):
    s.boxes(mat, [(a + dx, b, lo, c + dx, d, hi) for a, b, c, d in rs if c - a > 0.03 and d - b > 0.03], bevel=0.012, **kw)


def devices(dx):
    """一排排晶体管：每行一半 N、一半 P，栅极横过去。"""
    n, p, g = [], [], []
    for row in range(2):
        for k in range(9):
            x = 0.12 + 0.5 * k
            n.append((x, 1.5 * row + 0.95, x + 0.36, 1.5 * row + 1.32) if row == 0 else (x, 1.5 * row + 0.18, x + 0.36, 1.5 * row + 0.55))
            p.append((x, 1.5 * row + 0.18, x + 0.36, 1.5 * row + 0.55) if row == 0 else (x, 1.5 * row + 0.95, x + 0.36, 1.5 * row + 1.32))
            g.append((x + 0.13, 1.5 * row + 0.12, x + 0.23, 1.5 * row + 1.38))
    with s.group("dev", "晶体管"):
        put("ndiff", n, 0, 0.12, dx)
        put("pdiff", p, 0, 0.12, dx)
        put("poly", g, 0.0, 0.26, dx)


def rails(width):
    return {v: [clip((0, y - width / 2, X, y + width / 2)) for y, w in RAIL if w == v] for v in (VDD, VSS)}


# ───────── 左：电从正面下来 ─────────
s.step("电从正面下来", "电源和地从最上面的焊球进来，穿过所有的金属层，才到晶体管。粗的给电，蓝的走信号，都挤在同一叠线里")
TOWER = {VDD: (0.62, 0.0, 1.0, 0.34), VSS: (X - 0.36, 1.32, X, 1.68)}
KEEP = [(a - 0.12, b - 0.12, c + 0.12, d + 0.12) for a, b, c, d in TOWER.values()]
devices(0)
with s.group("sub", "硅片"):
    s.box("psub", (0, 0, -3.0), (X, Y, 0), bevel=0)
r0 = rails(0.44)
with s.group("sig", "信号线"):
    for name, lo, hi, way, w, pitch in FRONT[:-1]:
        rs = sky.minus(lines(way, w, pitch), KEEP)
        if name in ("M0", "M2"):
            rs = sky.minus(rs, [(a, b - 0.06, c, d + 0.06) for v in r0.values() for a, b, c, d in v])
        if name == "M4":
            rs = [r for r in rs if not (0.9 < (r[1] + r[3]) / 2 < 2.0)]
        put(SIG, rs, lo, hi, 0)
with s.group("pwr", "电源和地"):
    for v, rs in r0.items():
        put(v, rs, FRONT[0][1], FRONT[0][2], 0)
        put(v, [clip((0, y - 0.17, X, y + 0.17)) for y, w in RAIL if w == v], FRONT[2][1], FRONT[2][2], 0)
    put(VSS, [(0, 1.18, X, 1.82)], FRONT[4][1], FRONT[4][2], 0)
    put(VDD, [(0, 0, X, 0.42)], FRONT[4][1], FRONT[4][2], 0)
    put(VDD, [(0, 0.0, X, 0.9)], FRONT[6][1], FRONT[6][2], 0)
    put(VSS, [(0, 1.2, X, 2.1)], FRONT[6][1], FRONT[6][2], 0)
    for v, (a, b, c, d) in TOWER.items():
        s.box(v, (a, b, 0.12), (c, d, FRONT[6][1]), bevel=0.015)
        for _, lo, hi, *_ in FRONT[1:-1]:
            s.box(v, (a - 0.05, max(0, b - 0.05), lo), (min(X, c + 0.05), d + 0.05, hi), bevel=0.012)
with s.group("bump", "焊球"):
    for v, x, y in ((VDD, 0.95, 0.52), (VSS, 3.5, 1.65)):
        s.cyl("copper", (x, y), 0.34, FRONT[6][2], FRONT[6][2] + 0.16)
        s.ball("solder", (x, y, FRONT[6][2] + 0.52), 0.46, squash=0.86)
s.label("焊球", (0.95, 0.1, 5.0), side="L", sub="电从这里进来", steps=(1, 9))
s.label("一串通孔", (0.62, 0.0, 2.7), side="L", sub="15 层，约 550 Ω", steps=(1, 9))
s.label("晶体管", (0.3, 0.12, 0.1), side="L", sub="电最后才到这里", steps=(1, 9))
s.label("硅片", (0.6, 0, -1.5), side="L", sub="几百微米厚，画薄了", steps=(1, 9))

# ───────── 右：电从背面上来 ─────────
s.step("电从背面上来", "整片翻过来贴在支撑片上，硅磨到不足 0.1 µm，从背面打孔，直接接到源极（台积电 A16 的做法）。正面的线全部还给信号")
D = 6.6
THIN = -0.24
BACK = [(-0.62, THIN, "x", 0.62), (-1.22, -0.74, "y", 0.66), (-2.02, -1.36, "x", 0.94)]      # 背面三层粗金属：底, 顶, 走向, 线宽
devices(D)
with s.group("sub", "硅片"):
    holes = [(0.5 * k + 0.2 - 0.09, max(0, y - 0.14), 0.5 * k + 0.2 + 0.09, min(Y, y + 0.14)) for y, _ in RAIL for k in range(0, 9, 2)]
    put("psub", sky.minus([(0, 0, X, Y)], holes), THIN, 0, D)
with s.group("sig", "信号线"):
    for name, lo, hi, way, w, pitch in FRONT:
        put(SIG, lines(way, w * (0.62 if name == "M6" else 1.1), {"M0": 0.30, "M2": 0.30, "M6": 1.0}.get(name, pitch)), lo, hi, D)
with s.group("back", "背面的电源和地"):
    for y, v in RAIL:
        put(v, [(0.5 * k + 0.2 - 0.09, max(0, y - 0.14), 0.5 * k + 0.2 + 0.09, min(Y, y + 0.14)) for k in range(0, 9, 2)], THIN, 0.12, D)
        put(v, [clip((0, y - 0.31, X, y + 0.31))], BACK[0][0], BACK[0][1], D)
    for k in range(4):
        x = 0.62 + 1.12 * k
        v = VDD if k % 2 == 0 else VSS
        put(v, [(x - 0.33, 0, x + 0.33, Y)], BACK[1][0], BACK[1][1], D)
        ys = [y for y, w in RAIL if w == v]
        put(v, [clip((x - 0.14, y - 0.14, x + 0.14, y + 0.14)) for y in ys], BACK[1][1], BACK[0][0], D)
        yb = 0.62 if v == VDD else 2.1
        put(v, [(x - 0.18, yb - 0.18, x + 0.18, yb + 0.18)], BACK[2][1], BACK[1][0], D)
    put(VDD, [(0, 0.1, X, 1.14)], BACK[2][0], BACK[2][1], D)
    put(VSS, [(0, 1.6, X, 2.64)], BACK[2][0], BACK[2][1], D)
with s.group("bump", "焊球"):
    for x, y in ((0.95, 0.62), (3.6, 0.62), (2.3, 2.1)):
        s.cyl("copper", (x + D, y), 0.34, BACK[2][0] - 0.16, BACK[2][0])
        s.ball("solder", (x + D, y, BACK[2][0] - 0.52), 0.46, squash=0.86)
with s.group("carrier", "支撑片", lift=(0, 0, 1.2)):
    s.box("silicon", (D, 0, FRONT[6][2] + 0.12), (D + X, Y, FRONT[6][2] + 0.95), bevel=0)
s.label("支撑片", (D + X, 1.5, FRONT[6][2] + 0.55), side="R", sub="只管托住，不通电", steps=(2, 9))
s.label("只剩信号线", (D + X, 1.6, 3.1), side="R", steps=(2, 9))
s.label("穿过硅的孔", (D + X - 0.4, 0, -0.1), side="R", sub="又短又直", steps=(2, 9))
s.label("背面的粗线", (D + X, 0.6, -1.7), side="R", sub="只走电源和地", steps=(2, 9))
s.label("焊球", (D + 3.9, 0.3, -2.6), side="R", steps=(2, 9))
s.done()
