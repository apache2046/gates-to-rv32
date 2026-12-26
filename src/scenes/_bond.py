"""键合线的三维形状，和 QFN-48 的引线框架。package_*.py 几个场景共用。单位 mm，原点在封装正中，框架的底面是 z = 0。

线的两端来自 asic/package/bond.py 按 pads.csv 排出来的打线图；线弧照它的四点弧，把拐角磨圆。
球的样子照 SPT 劈刀目录里的说明：压扁的一片，上面是劈刀倒角压出来的一截圆锥，再往上是线颈。球径 2.25 倍线径是取的；片厚 8 µm 由体积不变算出来（空气里的球是线径的 1.65 倍）。
引线框架：脚和底部焊盘的尺寸照 Lattice 图纸。里端悬出来的一层（框架从下面腐蚀掉一半厚，让塑封料抓住它）和四角的连筋，图纸没有给，
尺寸是取的；材料申报表里多出来的 2 mm³ 铜说明它们存在。
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[2] / "asic" / "package"
sys.path.insert(0, str(LAB))
import bond  # noqa: E402
import shapes  # noqa: E402

sys.path.remove(str(LAB))
P, TOP, FRAME, WIRE = shapes.QFN48, shapes.TOP, shapes.FRAME, shapes.WIRE
HALF = 0.10                                                         # 半腐蚀以后剩下的厚度从这里开始


def loop(w, base=TOP, rise=shapes.LOOP, land=FRAME, bend=0.045):
    """一根线的中心线和每一点的半径：从球顶竖直升起，拐弯，平着走八分之一，斜着落到脚上，末端压扁。"""
    r, d = WIRE / 2, math.hypot(w.tx - w.x, w.ty - w.y)
    ux, uy = (w.tx - w.x) / d, (w.ty - w.y) / d
    flat, high = max(d / 8, 1.4 * bend), base + rise
    slope = math.atan2(high - land - r, d - flat)
    pts = [(0, base), (0, base + .0012), (0, base + .0070), (0, base + .0080), (0, base + .0155), (0, base + .0190)]       # （离球多远，高）
    rad = [.0205, .0228, .0228, .0205, .0130, r]
    turn = [math.pi / 2 * k / 4 for k in range(5)]
    pts += [(bend - bend * math.cos(a), high - bend + bend * math.sin(a)) for a in turn]
    b2 = 2 * bend                                                    # 第二个弯缓一些
    t = b2 * math.tan(slope / 2)
    pts += [(flat - t + b2 * math.sin(slope * k / 3), high - b2 + b2 * math.cos(slope * k / 3)) for k in range(4)]
    end = (d, land + .5 * r)
    a = pts[-1]
    pts += [(a[0] + (end[0] - a[0]) * k, a[1] + (end[1] - a[1]) * k) for k in (.35, .7, 1 - .05 / d)]
    pts += [(d - .012, land + .4 * r)]
    rad += [r] * (len(pts) - len(rad))
    return [(w.x + ux * s, w.y + uy * s, z) for s, z in pts], rad


def sweep(path, rad, sides=8):
    """沿着路线扫出一根粗细可变的管子，返回顶点和面。截面始终和路线垂直，路线在一个竖直平面里。"""
    (x0, y0, _), (x1, y1, _) = path[0], path[-1]
    d = math.hypot(x1 - x0, y1 - y0)
    side = (-(y1 - y0) / d, (x1 - x0) / d, 0) if d > 1e-9 else (0, 1, 0)            # 笔直向上的一段：随便选一个方向
    vs, fs, n = [], [], sides
    for k, (p, r) in enumerate(zip(path, rad)):
        a, b = path[max(k - 1, 0)], path[min(k + 1, len(path) - 1)]
        t = [v - u for u, v in zip(a, b)]
        L = math.sqrt(sum(v * v for v in t)) or 1
        t = [v / L for v in t]
        up = (side[1] * t[2] - side[2] * t[1], side[2] * t[0] - side[0] * t[2], side[0] * t[1] - side[1] * t[0])
        for j in range(n):
            c, s = r * math.cos(2 * math.pi * j / n), r * math.sin(2 * math.pi * j / n)
            vs.append(tuple(p[i] + c * side[i] + s * up[i] for i in range(3)))
    for k in range(len(path) - 1):
        fs += [(k * n + j, k * n + (j + 1) % n, (k + 1) * n + (j + 1) % n, (k + 1) * n + j) for j in range(n)]
    return vs, [*fs, tuple(range(n - 1, -1, -1)), tuple(range(len(vs) - n, len(vs)))]


def smooth(pts, n=5):
    """在相邻两点之间补上 n − 1 个点，走一条光滑的曲线（Catmull-Rom），拐弯处就没有折角。"""
    out, p = [], [pts[0], *pts, pts[-1]]
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2 * v + (w - u) * t + (2 * u - 5 * v + 4 * w - x) * t * t + (3 * v - u - 3 * w + x) * t ** 3) for u, v, w, x in zip(a, b, c, d)))
    return [*out, tuple(pts[-1])]


def stitch(w, land=FRAME):
    """线尾：劈刀的外沿把线压成一片鱼尾，比线宽一倍多，薄薄地贴在脚上。宽度在标准允许的 1.2 – 5 倍线径之内，具体的数是取的。"""
    d = math.hypot(w.tx - w.x, w.ty - w.y)
    ux, uy = (w.tx - w.x) / d, (w.ty - w.y) / d
    vs, fs, n = [], [], 7
    cuts = ((-.055, .0102, .0150), (-.030, .0135, .0125), (-.008, .0215, .0085), (.010, .0265, .0050), (.022, .0240, .0028), (.030, .0140, .0012))        # 离落点，半宽，高
    for s, hw, h in cuts:
        for j in range(n):
            a = math.pi * j / (n - 1)
            vs.append((w.tx + ux * s - uy * hw * math.cos(a), w.ty + uy * s + ux * hw * math.cos(a), land + h * math.sin(a)))
    for k in range(len(cuts) - 1):
        fs += [(k * n + j, (k + 1) * n + j, (k + 1) * n + j + 1, k * n + j + 1) for j in range(n - 1)]
    return vs, [*fs, tuple(range(n)), tuple(range(len(vs) - 1, len(vs) - n - 1, -1))]


def merge(parts):
    """很多小网格合成一个，场景里就只有一个物体。"""
    vs, fs = [], []
    for v, f in parts:
        fs += [tuple(i + len(vs) for i in q) for q in f]
        vs += v
    return vs, fs


def wires(dia=None, sides=8, keep=lambda w: True):
    dia = dia or bond.ours()
    some = [w for w in dia.bonded if keep(w)]
    return merge([sweep(*loop(w), sides) for w in some] + [stitch(w) for w in some])


def leads(pkg=P, dx=0.0, dy=0.0, inner=0.14):
    """每只脚两个长方体：上半层连着里端悬出来的一截，下半层只有露在底面的那一段。"""
    out = []
    for n in range(1, pkg.leads + 1):
        x, y, s = pkg.lead(n)
        r, a, w = pkg.body / 2, pkg.lead_l, pkg.lead_w / 2
        for lo, hi, z, top in ((r - a - inner, r, HALF, FRAME), (r - a, r, 0.0, HALF)):
            box = {"W": (-hi, y - w, -lo, y + w), "E": (lo, y - w, hi, y + w), "S": (x - w, -hi, x + w, -lo), "N": (x - w, lo, x + w, hi)}[s]
            out.append((box[0] + dx, box[1] + dy, z, box[2] + dx, box[3] + dy, top))
    return out


def pad_outline(half, cut=0.30, dx=0.0, dy=0.0):
    """底部焊盘的外形：第 1 脚那个角（左上）切掉 0.30 × 45 度。"""
    h = half
    return [(x + dx, y + dy) for x, y in ((-h, -h), (h, -h), (h, h), (-h + cut, h), (-h, h - cut))]


def bars(pkg=P, width=0.20, dx=0.0, dy=0.0):
    """四角的连筋：塑封以前，底部焊盘靠它们挂在框架上。返回四个多边形。"""
    out, a, b, w = [], pkg.pad / 2 - 0.12, pkg.body / 2, width / math.sqrt(2)
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        q = [(a - w, a), (a, a - w), (b, b - w), (b, b), (b - w, b)]
        q = [(sx * x + dx, sy * y + dy) for x, y in q]
        out.append(q if sx * sy > 0 else q[::-1])
    return out
