"""一次回流焊的几种结局：印锡膏，放零件，熔化，再凑近看好的焊点和四种坏的。单位 mm，三个方向同一个比例。

焊盘：G1 板上 C41（0603，0.9 × 0.95，中心相距 1.55）和 U4（LQFP-64，0.3 × 1.55，间距 0.5）的真实尺寸，来自 pcb/g1/out/board.json。
锡膏：钢网厚 0.12。熔化以后只剩一半体积（论重量九成是金属，论体积一半多一点），所以每个焊盘上的锡是算好的。
锡的表面是解出来的：表面张力让它的面积尽量小（平均曲率处处相等），边贴着焊盘的边，体积等于锡膏的一半。爬到零件上多高是取的：
电容的端头 0.38（一半多一点），引脚的后跟 0.26。没有沾上的那一颗画成同样体积的球。连锡的两只脚多给了四成锡膏，不然够不着。"""
# data: pcb/g1/out/board.json
import json
import math
from pathlib import Path

import numpy as np
from kit import Scene

pads = json.loads((Path(__file__).resolve().parents[2] / "pcb/g1/out/board.json").read_text(encoding="utf-8"))["pads"]
cap = sorted(q["at"][1] for q in pads if q["ref"] == "C41")
CW, CL = next(q["size"] for q in pads if q["ref"] == "C41")                 # 沿着电容、横着电容
CD = (cap[1] - cap[0]) / 2                                                  # 焊盘中心离电容正中多远
one, two = (next(q for q in pads if q["ref"] == "U4" and q["pad"] == n) for n in "12")
LL, LW, PITCH = *one["size"], two["at"][1] - one["at"][1]
STENCIL, HALF, Z = 0.12, 0.5, 0.045                                         # Z：焊盘顶面的高度

s = Scene(azim=-27, elev=30, size=(1500, 900), margin=0.03, exposure=0.12)


def film(xs, ys, inside, fixed, volume):
    """锡的表面：xs × ys 的格点上，inside 是有锡的地方，fixed 是高度已经定了的格点 {(i, j): z}。返回高度，使体积等于 volume。"""
    nx, ny = len(xs), len(ys)
    free = [(i, j) for i in range(nx) for j in range(ny) if inside[i][j] and (i, j) not in fixed]
    num = {p: k for k, p in enumerate(free)}
    z = np.zeros((nx, ny))
    for (i, j), v in fixed.items():
        z[i, j] = v
    dx, dy = xs[1] - xs[0], ys[1] - ys[0]
    for _ in range(12):
        A, b = np.zeros((len(free), len(free))), np.zeros(len(free))
        for (i, j), k in num.items():
            for di, dj, d in ((1, 0, dx), (-1, 0, dx), (0, 1, dy), (0, -1, dy)):
                p = (i + di, j + dj)
                if not (0 <= p[0] < nx and 0 <= p[1] < ny and inside[p[0]][p[1]]):
                    continue
                g = 1 / math.sqrt(1 + ((z[p] - z[i, j]) / d) ** 2) / d ** 2  # 陡的地方，表面积随高度涨得慢
                A[k, k] += g
                if p in num:
                    A[k, num[p]] -= g
                else:
                    b[k] += g * z[p]
        flat, push = np.linalg.solve(A, b), np.linalg.solve(A, np.ones(len(free)))
        rest = sum(v for v in fixed.values()) * dx * dy
        P = (volume - rest - flat.sum() * dx * dy) / (push.sum() * dx * dy)
        new = flat + P * push
        for p, k in num.items():
            z[p] = 0.5 * z[p] + 0.5 * new[k]
    return np.maximum(z, 0)


def skin(xs, ys, inside, z, move, until=None, shift=None):
    """把高度变成一张面。move：(x, y, z) → 场景里的位置。shift：{(i, j): y}，弯的边上，格点挪到弯线上。"""
    num, vs, fs = {}, [], []
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            if inside[i][j]:
                num[i, j] = len(vs)
                vs.append(move(x, (shift or {}).get((i, j), y), Z + z[i, j]))
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if all(p in num for p in q):
                fs.append(tuple(num[p] for p in q))
    with s.group("solder", "焊锡"):
        s.mesh("solder", vs, fs, smooth=True, until=until)


def span(a, b, n):
    return [a + (b - a) * k / n for k in range(n + 1)]


def joint(w, d, hole, heights, volume, move, nx, ny):
    """一个 w × d 的焊盘上的锡。hole：零件踩着的地方 (x0, y0, x1, y1)，heights(x, y)：锡贴着零件的边爬多高。没有零件就是一个小丘。"""
    xs, ys = span(-w / 2, w / 2, nx), span(-d / 2, d / 2, ny)
    e = 1e-6
    under = [[bool(hole) and hole[0] + e < x < hole[2] - e and hole[1] + e < y < hole[3] - e for y in ys] for x in xs]
    inside = [[not u for u in col] for col in under]
    fixed = {}
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            if hole and hole[0] - e <= x <= hole[2] + e and hole[1] - e <= y <= hole[3] + e and inside[i][j]:
                fixed[i, j] = heights(x, y)
            elif i in (0, nx) or j in (0, ny):
                fixed[i, j] = 0.0
    skin(xs, ys, inside, film(xs, ys, inside, fixed, volume), move)


def snap(v, a, b, n):
    """把一个数挪到最近的格点上：零件的边正好落在格点上，面才接得上。"""
    return a + round((v - a) / (b - a) * n) * (b - a) / n


# ───────── 位置：左边两只 0603，右边一排引脚 ─────────
GOOD, STONE, X0 = -1.40, -4.05, 0.55                                        # 两只电容的中心；第一只脚的 x
LEADS = [X0 + PITCH * k for k in range(7)]                                  # 0、1 好；2、3 连锡；4 没有沾上；5 翘脚；6 好
capmove = lambda c, side: lambda x, y, z: (c + side * (CD + x), y, z)       # noqa: E731
leadmove = lambda k: lambda x, y, z: (LEADS[k] + x, y, z)                   # noqa: E731

k1 = s.step("印上锡膏", "钢网上开着和焊盘一样大的口，锡膏从口里刮下去，留下 0.12 mm 厚的一层：锡的小球拌在助焊剂里")
with s.group("board", "电路板"):
    holes = []
    for c in (GOOD, STONE):
        for side in (-1, 1):
            x = c + side * CD
            holes.append([(x - CW / 2 - .05, -CL / 2 - .05), (x + CW / 2 + .05, -CL / 2 - .05), (x + CW / 2 + .05, CL / 2 + .05), (x - CW / 2 - .05, CL / 2 + .05)])
    holes += [[(x - LW / 2 - .05, -LL / 2 - .05), (x + LW / 2 + .05, -LL / 2 - .05), (x + LW / 2 + .05, LL / 2 + .05), (x - LW / 2 - .05, LL / 2 + .05)] for x in LEADS]
    s.box("fr4", (-5.6, -1.25, -0.42), (4.15, 2.05, 0.0), bevel=0)
    s.prism("mask", [(-5.6, -1.25), (4.15, -1.25), (4.15, 2.05), (-5.6, 2.05)], 0.0, 0.03, holes=holes, bevel=0)
    s.boxes("enig", [(c + side * CD - CW / 2, -CL / 2, 0, c + side * CD + CW / 2, CL / 2, Z) for c in (GOOD, STONE) for side in (-1, 1)], bevel=0.01)
    s.boxes("enig", [(x - LW / 2, -LL / 2, 0, x + LW / 2, LL / 2, Z) for x in LEADS], bevel=0.01)
with s.group("paste", "锡膏"):
    paste = [(c + side * CD - CW / 2, -CL / 2, Z, c + side * CD + CW / 2, CL / 2, Z + STENCIL) for c in (GOOD, STONE) for side in (-1, 1)]
    paste += [(x - LW / 2 - (0.05 if k in (2, 3) else 0), -LL / 2, Z, x + LW / 2 + (0.05 if k in (2, 3) else 0), LL / 2, Z + STENCIL) for k, x in enumerate(LEADS)]
    s.boxes("epoxy", paste, bevel=0.03, until=2, tint="#959ba4")
s.label("0603 电容的焊盘", (STONE - CD, -CL / 2, Z + STENCIL), sub="0.9 × 0.95 mm", side="L", steps=(1, 1))
s.label("锡膏", (GOOD + CD, 0, Z + STENCIL), sub="灰色的，像牙膏", side="T", steps=(1, 1))
s.label("芯片脚的焊盘", (LEADS[4], -LL / 2, Z + STENCIL), sub="宽 0.3，间距 0.5 mm", side="R", steps=(1, 1))
s.label("阻焊", (4.0, 1.6, 0.03), sub="锡不沾它", side="R", steps=(1, 1))


# ───────── 零件 ─────────
def chip(c, dz, tilt=0.0, until=None):
    """一只 0603：陶瓷的身子，两头镀锡。tilt：绕左边那一头的下棱抬起多少度；站起来以后，锡的表面张力把它拉到焊盘正中。"""
    a, (cx, cz), on = math.radians(tilt), (c - 0.8, Z + dz), 0.425 if tilt else 0.0
    turn = lambda x, y, z: (cx + on + (x - cx) * math.cos(a) - (z - cz) * math.sin(a), y, cz + (x - cx) * math.sin(a) + (z - cz) * math.cos(a))     # noqa: E731
    with s.group("parts", "零件", lift=(0, 0, 1.2)):
        for mat, x0, x1, g, tint in (("ceramic", c - 0.5, c + 0.5, 0.012, "#b08f63"), ("tin", c - 0.8, c - 0.48, 0.0, None), ("tin", c + 0.48, c + 0.8, 0.0, None)):
            v = [turn(x, y, z) for x in (x0, x1) for y in (-0.4 + g, 0.4 - g) for z in (cz + g, cz + 0.8 - g)]
            s.mesh(mat, v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], bevel=0.035, until=until, tint=tint)


FOOT = (-0.33, 0.27)                                                        # 脚掌从哪里到哪里（y），厚 0.15，宽 0.22


def lead(k, dz, up=0.0, until=None):
    """一只鸥翼脚：脚掌、斜坡、肩膀，伸进塑封里。up：脚尖翘起多高。"""
    t, x, w = 0.15, LEADS[k], 0.11
    line = [(FOOT[0], dz + up), (FOOT[1], dz + up * 0.45), (0.42, 0.62), (0.80, 0.66)]
    lower = [(y, Z + z) for y, z in line]
    upper = [(FOOT[0], Z + dz + up + t), (FOOT[1] - 0.05, Z + dz + up * 0.45 + t), (0.36, Z + 0.62 + t), (0.80, Z + 0.66 + t)]
    ring = lower + upper[::-1]
    n = len(ring)
    vs = [(x - w, y, z) for y, z in ring] + [(x + w, y, z) for y, z in ring]
    fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    fs += [(j, 2 * 4 - 1 - j, 2 * 4 - 2 - j, j + 1) for j in range(3)] + [(n + j, n + j + 1, n + 6 - j, n + 7 - j) for j in range(3)]
    with s.group("parts", "零件", lift=(0, 0, 1.2)):
        s.mesh("tin", vs, fs, bevel=0.018, until=until)


k2 = s.step("放上零件", "锡膏是黏的，零件放上去就站得住。脚尖压进锡膏里一点点")
SIT, SUNK = 0.075, 0.022                                                    # 压在锡膏上、熔化以后，零件底面离焊盘多高
for c in (GOOD, STONE):
    chip(c, SIT, until=2)
for k in range(7):
    lead(k, SIT, 0.13 if k == 5 else 0.0, until=2)
with s.group("body", "芯片的塑封", lift=(0, 0, 1.2)):
    s.box("mold", (0.12, 0.74, 0.16), (4.0, 1.95, 1.45), bevel=0.03)
s.label("0603 电容", (STONE, 0, 0.9), sub="右边那头连着大片铜", side="L", steps=(2, 2))
s.label("另一只", (GOOD, 0, 0.9), sub="长 1.6 mm", side="T", steps=(2, 2))
s.label("芯片的一排脚", (LEADS[6], -0.3, 0.2), sub="LQFP-64，宽 0.22 mm", side="R", steps=(2, 2))

# ───────── 熔化以后 ─────────
k3 = s.step("加热：锡膏熔化，再凝固", "助焊剂化开氧化膜，锡球连成一片，体积只剩一半。同一次加热，有好的，也有坏的")
CV, LV = CW * CL * STENCIL * HALF, LW * LL * STENCIL * HALF
NX, NY = 27, 19
hx = [snap(v, -CW / 2, CW / 2, NX) for v in (0.48 - CD, 0.80 - CD)]
hy = [snap(v, -CL / 2, CL / 2, NY) for v in (-0.4, 0.4)]
end = lambda x, y: 0.38 if x > hx[1] - 1e-6 else 0.02 if x < hx[0] + 1e-6 else 0.02 + 0.22 * (x - hx[0]) / (hx[1] - hx[0])                  # noqa: E731
under = 0.32 * 0.8 * SUNK
for side in (-1, 1):
    joint(CW, CL, (hx[0], hy[0], hx[1], hy[1]), end, CV - under, capmove(GOOD, side), NX, NY)
chip(GOOD, SUNK)
# 立碑：左边的锡先化，把电容拉得站起来；右边的焊盘上只剩一个小丘
sx = [snap(v, -CW / 2, CW / 2, NX) for v in (-0.38, 0.38)]
joint(CW, CL, (sx[0], hy[0], sx[1], hy[1]), lambda x, y: 0.34 if x < sx[0] + 1e-6 else 0.22, CV, capmove(STONE, -1), NX, NY)
joint(CW, CL, None, None, CV, capmove(STONE, 1), 18, 18)
chip(STONE, SUNK + 0.03, tilt=87)
MX, MY = 15, 62
fx, fy = [snap(v, -LW / 2, LW / 2, MX) for v in (-0.11, 0.11)], [snap(v, -LL / 2, LL / 2, MY) for v in FOOT]


def climb(x, y):
    """锡贴着脚爬多高：脚尖和两边到脚背的一半，后跟顺着斜坡往上。"""
    return 0.26 if y > fy[1] - 1e-6 else 0.10


for k in (0, 1, 6):
    joint(LW, LL, (fx[0], fy[0], fx[1], fy[1]), climb, LV, leadmove(k), MX, MY)
    lead(k, SUNK)
# 连锡：两只焊盘和它们中间的阻焊，被同一片锡盖住
wide, NB = PITCH + LW, 40
xs, ys = span(-LW / 2, PITCH + LW / 2, NB), span(-LL / 2, LL / 2, MY)
gap = lambda x: LW / 2 + 1e-6 < x < PITCH - LW / 2 - 1e-6                   # noqa: E731
feet = [[snap(v + d, xs[0], xs[-1], NB) for v in (-0.11, 0.11)] for d in (0, PITCH)]
reach = (-0.66, 0.60)
treads = lambda x, y, m=-1e-6: any(f[0] - m < x < f[1] + m for f in feet) and fy[0] - m < y < fy[1] + m        # noqa: E731
bow = lambda x: 0.16 * (1 - ((x - PITCH / 2) / 0.1) ** 2)                   # 锡在两只脚中间往里缩一点     # noqa: E731
inside = [[not treads(x, y) and not (gap(x) and not reach[0] + bow(x) <= y <= reach[1] - bow(x)) for y in ys] for x in xs]
fixed, shift = {}, {}
for i, x in enumerate(xs):
    if gap(x):                                                              # 中间那几列，头尾两个格点挪到弯线上
        mine = [j for j in range(len(ys)) if inside[i][j]]
        shift[i, mine[0]], shift[i, mine[-1]] = reach[0] + bow(x), reach[1] - bow(x)
    for j, y in enumerate(ys):
        if not inside[i][j]:
            continue
        side = any(not (0 <= i + a < len(xs) and 0 <= j + b < len(ys)) or (not inside[i + a][j + b] and not treads(xs[i + a], ys[j + b])) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        if treads(x, y, 1e-6):
            fixed[i, j] = climb(x, y)
        elif side:
            fixed[i, j] = 0.0
skin(xs, ys, inside, film(xs, ys, inside, fixed, 2 * LV * 1.4), leadmove(2), shift=shift)
lead(2, SUNK)
lead(3, SUNK)
# 没有沾上：锡缩成一个球，抱着脚尖，焊盘还是金色的
r = (3 * LV * 0.9 / 4 / math.pi) ** (1 / 3)
lead(4, SUNK + 0.02)
with s.group("solder", "焊锡"):
    s.ball("solder", (LEADS[4], FOOT[0] + 0.02, Z + r * 0.94), r, detail=4)
# 翘脚：锡在焊盘上成了一条小丘，脚悬在上面
joint(LW, LL, None, None, LV, leadmove(5), 10, 40)
lead(5, 0.12, 0.13)
s.label("好的", (GOOD - CD - 0.25, -0.2, 0.1), sub="锡爬上端头", side="B", steps=(3, 3))
s.label("立碑", (STONE - 0.8, -0.3, 1.2), sub="站起来了，一头断开", side="L", steps=(3, 3))
s.label("连锡", (LEADS[2] + PITCH / 2, -0.45, 0.13), sub="两只脚成了一根线", side="B", steps=(3, 3))
s.label("没有沾上", (LEADS[4], -0.45, 0.25), sub="锡缩成了球", side="R", steps=(3, 3))
s.label("翘脚", (LEADS[5], -0.33, 0.3), sub="悬在锡的上面", side="R", steps=(3, 3))

k4 = s.step("凑近看：好的焊点", "锡从焊盘的边铺到端头上，表面是凹的，越往边上越薄。这样的弯，说明两边它都沾",
            near=((GOOD + 0.15, -0.62, 0), (GOOD + 1.4, 0.45, 0.85)))
s.label("爬上端头一半", (GOOD + 0.82, -0.25, 0.36), side="L", steps=(k4, k4))
s.label("凹的弧面", (GOOD + 1.0, -0.12, 0.16), side="R", steps=(k4, k4))
s.label("铺满了焊盘", (GOOD + 1.2, -0.3, 0.06), sub="边上薄得像没有", side="R", steps=(k4, k4))

k5 = s.step("凑近看：立碑", "左边先化，锡的表面往里收，把零件拉了起来。右边的焊盘上只剩一个光滑的小丘",
            near=((STONE - 1.45, -0.6, 0), (STONE + 1.3, 0.5, 1.75)))
s.label("拉它起来的一边", (STONE - 1.19, -0.2, 0.12), side="L", steps=(k5, k5))
s.label("断开的一边", (STONE + CD, -0.2, 0.12), sub="锡在，零件不在", side="R", steps=(k5, k5))

k6 = s.step("凑近看：好的脚，和连锡的脚", "好的脚，后跟和脚尖都有斜坡，中间的阻焊露着。连锡的两只，一片锡把它们都盖住",
            near=((LEADS[0] - 0.22, -0.85, 0), (LEADS[3] + 0.22, 0.45, 0.6)))
s.label("好的脚", (LEADS[1], -0.42, 0.1), sub="前后都有斜坡", side="L", steps=(k6, k6))
s.label("后跟的坡", (LEADS[0], 0.40, 0.24), side="L", steps=(k6, k6))
s.label("连成一片", (LEADS[2] + PITCH / 2, -0.25, 0.14), sub="阻焊也盖住了", side="R", steps=(k6, k6))

k7 = s.step("凑近看：没有沾上，和翘脚", "左边的锡抱住了脚，焊盘还是金色的，碰一下就断。右边的脚悬着，底下的锡是一条完整的小丘",
            near=((LEADS[4] - 0.24, -0.85, 0), (LEADS[5] + 0.3, 0.45, 0.6)))
s.label("锡缩成了球", (LEADS[4] - 0.08, -0.45, 0.22), side="L", steps=(k7, k7))
s.label("焊盘还露着", (LEADS[4], -0.68, Z), sub="镀的金还在", side="L", steps=(k7, k7))
s.label("脚悬着", (LEADS[5], -0.33, 0.26), side="R", steps=(k7, k7))
s.label("底下是小丘", (LEADS[5], -0.62, 0.1), side="R", steps=(k7, k7))
s.done()
