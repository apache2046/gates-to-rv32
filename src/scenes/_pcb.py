"""电路板的真实形状：把 pcb/basics 里的程序读出来（或者“做”出来）的黑白图描成多边形，再拉成有厚度的片。pcb_* 几个场景共用。

单位 mm，x、y 和生产文件一样，原点在板子左下角。"""
from __future__ import annotations

import math
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[2] / "pcb" / "basics"
sys.path.insert(0, str(LAB))
import bitmap  # noqa: E402,F401
import factory  # noqa: E402,F401
import files  # noqa: E402,F401

sys.path.remove(str(LAB))
Bitmap = bitmap.Bitmap
# 大片的平面像镜子，会把灯照成一团白：换成粗糙一些的材料，颜色不变
LOOK = {"foil": ("tin_nitride", "#c9713f"), "oil": ("mold", "#0e6b45"), "film": ("mold", "#3f78c9")}


def crop(b: Bitmap, x0: float, y0: float, x1: float, y1: float) -> Bitmap:
    """剪下一块。剪下来的图原点在 (x0, y0)。"""
    r = b.res
    c0, c1, top, bot = round(x0 * r), round(x1 * r), b.H - round(y1 * r), b.H - round(y0 * r)
    keep = (1 << (c1 - c0)) - 1
    return Bitmap(x1 - x0, y1 - y0, r, [b.rows[i] >> (b.W - c1) & keep for i in range(top, bot)])


def simplify(p: list, tol: float) -> list:
    """首尾相接的一圈点，去掉离连线不到 tol 的（Douglas–Peucker）。"""
    n = len(p)
    if n < 5:
        return p
    far = max(range(n), key=lambda i: (p[i][0] - p[0][0]) ** 2 + (p[i][1] - p[0][1]) ** 2)
    out = []
    for part in (p[:far + 1], p[far:] + p[:1]):
        keep, todo = {0, len(part) - 1}, [(0, len(part) - 1)]
        while todo:
            a, z = todo.pop()
            (ax, ay), (zx, zy) = part[a], part[z]
            L = math.hypot(zx - ax, zy - ay) or 1e-9
            best, at = tol, None
            for i in range(a + 1, z):
                d = abs((zx - ax) * (part[i][1] - ay) - (zy - ay) * (part[i][0] - ax)) / L
                if d > best:
                    best, at = d, i
            if at is not None:
                keep.add(at)
                todo += [(a, at), (at, z)]
        out += [part[i] for i in sorted(keep)][:-1]
    return out


def trace(b: Bitmap, tol: float = 0.012, dx: float = 0.0, dy: float = 0.0, least: float = 0.0) -> list[tuple[list, list]]:
    """把黑的地方描成多边形：[(外圈, [洞, …]), …]。外圈逆时针，洞顺时针。沿着像素的边走，黑的总在左手边。小于 least mm² 的外圈和洞不要。"""
    nxt: dict = {}

    def runs(v):
        return [m.span() for m in bitmap.re.finditer("1+", format(v, f"0{b.W}b"))] if v else []
    above = 0
    for r in range(b.H + 1):
        now = b.rows[r] if r < b.H else 0
        for x0, x1 in runs(now):                                       # 每一段的左边往下走，右边往上走
            nxt.setdefault((x0, r), []).append((x0, r + 1))
            nxt.setdefault((x1, r + 1), []).append((x1, r))
        for x0, x1 in runs(now & ~above):                              # 上面空、下面黑：往左走
            nxt.setdefault((x1, r), []).append((x0, r))
        for x0, x1 in runs(above & ~now):                              # 上面黑、下面空：往右走
            nxt.setdefault((x0, r), []).append((x1, r))
        above = now
    loops = []
    while nxt:
        start = next(iter(nxt))
        ring, p, old = [], start, None
        while True:
            ways = nxt[p]
            k = 0
            if len(ways) == 2 and old:                                 # 两个黑格子只有一个角碰着：往左拐，不让它们连起来
                ux, uy = p[0] - old[0], p[1] - old[1]
                k = 0 if ux * (ways[0][1] - p[1]) - uy * (ways[0][0] - p[0]) < 0 else 1
            q = ways.pop(k)
            if not ways:
                del nxt[p]
            ring.append(p)
            old, p = p, q
            if p == start:
                break
        loops.append(ring)
    outer, inner = [], []
    for ring in loops:
        pts = simplify([(x / b.res, b.h - y / b.res) for x, y in ring], tol)
        if len(pts) < 3:
            continue
        area = sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts))) / 2
        if abs(area) <= least:
            continue
        (outer if area > 0 else inner).append((abs(area), pts))
    outer.sort()                                                       # 小的在前：洞归给装得下它的最小的一块
    out = [(p, []) for _, p in outer]
    for _, h in inner:
        x, y = (h[0][0] + h[1][0]) / 2, (h[0][1] + h[1][1]) / 2
        for p, holes in out:
            if inside(x, y, p):
                holes.append(h)
                break
    return [([(x + dx, y + dy) for x, y in p], [[(x + dx, y + dy) for x, y in h] for h in hs]) for p, hs in out]


def inside(x: float, y: float, p: list) -> bool:
    hit = False
    for i in range(len(p)):
        (xa, ya), (xb, yb) = p[i - 1], p[i]
        if (ya > y) != (yb > y) and x < xa + (y - ya) / (yb - ya) * (xb - xa):
            hit = not hit
    return hit


def size(p: list) -> float:
    return abs(sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) / 2)


def plate(s, mat: str, polys: list, z0: float, z1: float, *, bottom: bool = False, sides: float = 0.0, name: str = "", until=None, tint=None, alpha=None):
    """一张有厚度的片：每个多边形一个顶面、一圈侧面。bottom：要不要底面。sides：小于这么多 mm² 的不画侧面。看不见的都不画，省三角形。"""
    from mathutils import Vector
    from mathutils.geometry import tessellate_polygon
    mat, tint = LOOK.get(mat, (mat, tint))
    vs, fs = [], []
    for p, holes in polys:
        rings = [p, *holes]
        flat = [q for r in rings for q in r]
        tris = tessellate_polygon([[Vector((x, y, 0)) for x, y in r] for r in rings])
        n, m = len(vs), len(flat)
        vs += [(x, y, z1) for x, y in flat] + [(x, y, z0) for x, y in flat]
        for a, b, c in tris:
            (ax, ay), (bx, by), (cx, cy) = flat[a], flat[b], flat[c]
            if (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) < 0:
                b, c = c, b
            fs.append((n + a, n + b, n + c))
            if bottom:
                fs.append((n + m + a, n + m + c, n + m + b))
        k = n
        for r in rings:
            for i in range(len(r)) if size(r) >= sides else ():
                j = (i + 1) % len(r)
                fs.append((k + i, k + m + i, k + m + j, k + j))
            k += len(r)
    if vs:
        s.mesh(mat, vs, fs, name=name, until=until, tint=tint, alpha=alpha)


def ring(x: float, y: float, r1: float, r0: float, n: int = 24, half: bool = False) -> list:
    """孔壁的截面：一个圆环；half：只要 x 更大的那半边。"""
    if not half:
        return [([(x + r1 * math.cos(2 * math.pi * k / n), y + r1 * math.sin(2 * math.pi * k / n)) for k in range(n)],
                 [[(x + r0 * math.cos(-2 * math.pi * k / n), y + r0 * math.sin(-2 * math.pi * k / n)) for k in range(n)]])]
    a = [-math.pi / 2 + math.pi * k / (n // 2) for k in range(n // 2 + 1)]
    return [([(x + r1 * math.cos(t), y + r1 * math.sin(t)) for t in a] + [(x + r0 * math.cos(t), y + r0 * math.sin(t)) for t in reversed(a)], [])]
