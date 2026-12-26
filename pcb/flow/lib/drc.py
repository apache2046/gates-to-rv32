"""自己写的一份设计规则检查，只查最要紧的几件事：该连的连上了没有，不该连的隔得够不够远，
器件有没有叠在一起。

它和布线器互不相干：布线器在格点上想问题，这里用真正的线段、圆和多边形量距离。
没有 KiCad 也能用。KiCad 的 DRC 查得更多（孔、丝印、铺铜、阻焊……），有 KiCad 就以它为准。
"""
from __future__ import annotations

import math

from .walls import class_of, outline, to_ring, to_segment

CELL = 2.0                                             # 分格子找邻居：只比较附近的东西，毫米
NEAR = 0.5                                             # 隔得比这更远，间距一定够


def _cross(p, q, u, v) -> bool:
    """两条线段是不是真的穿过彼此。"""
    def side(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    return side(p, q, u) * side(p, q, v) < 0 and side(u, v, p) * side(u, v, q) < 0


def _segments(p, q, u, v) -> float:
    """两条线段之间多远；相交就是 0。"""
    if _cross(p, q, u, v):
        return 0.0
    return min(to_segment(*p, *u, *v), to_segment(*q, *u, *v),
               to_segment(*u, *p, *q), to_segment(*v, *p, *q))


class Copper:
    """一块铜：线段（过孔是长度为 0 的线段）或者焊盘。"""

    def __init__(self, net, sides, name, a=None, b=None, half=0.0, pad=None):
        self.net, self.sides, self.name, self.pad = net, sides, name, pad
        self.a, self.b, self.half = a, b, half
        if pad:
            (x0, y0, x1, y1), self.dist = outline(pad)
        else:
            x0, y0 = min(a[0], b[0]) - half, min(a[1], b[1]) - half
            x1, y1 = max(a[0], b[0]) + half, max(a[1], b[1]) + half
        self.box = x0, y0, x1, y1
        self.wide = x0 - NEAR, y0 - NEAR, x1 + NEAR, y1 + NEAR

    def gap(self, o: Copper) -> float:
        """两块铜的边缘隔多远，碰上了就是 0 或负数。"""
        if not self.pad and not o.pad:
            return _segments(self.a, self.b, o.a, o.b) - self.half - o.half
        if self.pad and o.pad:                         # 两块焊盘：一块的边上隔几步取一点，量到另一块
            return min(o.dist(x, y) for x, y in _rim(self.pad))
        pad, line = (self, o) if self.pad else (o, self)
        n = max(1, math.ceil(math.dist(line.a, line.b) / 0.02))            # 沿着线，每 0.02 mm 量一次
        return min(pad.dist(*_along(line.a, line.b, k / n)) for k in range(n + 1)) - line.half


def _along(p, q, t: float) -> tuple[float, float]:
    """从 p 到 q 走了几成（t 从 0 到 1）的那一点。"""
    return p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t


def _rim(p: dict, step=0.03) -> list:
    """焊盘的边上一圈点。"""
    if "ring" in p:
        ring = p["ring"]
    else:
        (cx, cy), (w, h), a = p["at"], p["size"], math.radians(p["angle"])
        c, s, r = math.cos(a), math.sin(a), p["radius"]
        ring = []
        for sx, sy, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
            for k in range(7):
                t = math.radians(a0 + 15 * k)
                x, y = sx * (w / 2 - r) + r * math.cos(t), sy * (h / 2 - r) + r * math.sin(t)
                ring.append((cx + x * c + y * s, cy - x * s + y * c))
    out = []
    for p0, p1 in zip(ring, ring[1:] + ring[:1]):
        n = max(1, math.ceil(math.dist(p0, p1) / step))
        out += [_along(p0, p1, k / n) for k in range(n)]
    return out


def overlaps(board: dict) -> list[str]:
    """器件叠在一起。每个封装都画着自己要占的地方（courtyard），比外壳大一圈，留给焊盘和烙铁。"""
    bad = []
    parts = [(p, [tuple(q) for q in ring]) for p in board.get("parts", ()) for ring in p["court"]]
    for i, (p, a) in enumerate(parts):
        for q, b in parts[i + 1:]:
            if p["side"] != q["side"] or p["ref"] == q["ref"]:
                continue
            edges = [zip(r, r[1:] + r[:1]) for r in (a, b)]
            if (any(to_ring(x, y, b) < -0.01 for x, y in a) or any(to_ring(x, y, a) < -0.01 for x,
                                                                   y in b)
                    or any(_cross(*s, *t) for s in edges[0] for t in zip(b, b[1:] + b[:1]))):
                bad.append(f"叠在一起：{p['ref']} 和 {q['ref']}")
    return bad


def judge(board: dict, routes: dict, classes: dict, patterns: list, planes=None) -> list[str]:
    """参数的意思和 walls.Walls 一样，routes 是布线的结果。返回毛病，一条一句，空的就是好板。"""
    def clearance(net):
        return classes[class_of(net, patterns)]["clearance"]

    things = [Copper(p["net"], "FB" if p["through"] else p["side"], f"{p['ref']}.{p['pad']}", pad=p)
              for p in board["pads"]]
    things += [Copper(t["net"], t["side"], "线", t["a"], t["b"], t["width"] / 2)
               for t in routes["tracks"]]
    things += [Copper(v["net"], "FB", "过孔", v["at"], v["at"], v["size"] / 2)
               for v in routes["vias"]]
    cells: dict = {}
    for i, t in enumerate(things):
        x0, y0, x1, y1 = (math.floor(v / CELL) for v in t.wide)
        for c in ((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)):
            cells.setdefault(c, []).append(i)
    pairs = {(i, j) for c in cells.values() for k, i in enumerate(c) for j in c[k + 1:]}

    boss = list(range(len(things)))                    # 并查集：连在一起的铜跟着同一个头

    def head(i):
        while boss[i] != i:
            boss[i] = boss[boss[i]]                    # 顺手把路缩短
            i = boss[i]
        return i

    bad = []
    for i, j in sorted(pairs):
        a, b = things[i], things[j]
        if not set(a.sides) & set(b.sides):            # 不在同一面
            continue
        if (a.box[0] > b.wide[2] or b.box[0] > a.wide[2]
                or a.box[1] > b.wide[3] or b.box[1] > a.wide[3]):
            continue
        if a.net == b.net:
            if a.net and a.gap(b) < 1e-6:
                boss[head(i)] = head(j)
            continue
        if a.pad and b.pad and a.pad["ref"] == b.pad["ref"]:                # 同一个封装里的，不归我们管
            continue
        need, got = max(clearance(a.net), clearance(b.net)), a.gap(b)
        if got < need - 1e-4:
            x, y = (a if not a.pad else b).box[:2]
            bad.append(f"间距 {max(got, 0):.3f} mm，应当有 {need:g}：{a.net or '没有网络'} 的{a.name} 和 "
                       f"{b.net or '没有网络'} 的{b.name}，在 ({x:.1f}, {y:.1f}) 附近")
    bad += _open(things, head, planes or {})
    return bad


def _open(things, head, planes) -> list[str]:
    """同一个网络的焊盘是不是都连成了一块。内层有铜皮的网络，过孔和通孔焊盘都算连在铜皮上。"""
    groups: dict = {}
    for i, t in enumerate(things):
        if not t.net:
            continue
        if t.net in planes and t.sides == "FB":        # 穿过内层
            ring, cut = planes[t.net]
            x, y = (t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2
            if (ring is None or to_ring(x, y, ring) < 0) and all(to_ring(x, y, c) > 0 for c in cut):
                groups.setdefault(t.net, {}).setdefault("内层", set()).add(head(i))
        if t.pad:
            groups.setdefault(t.net, {}).setdefault(head(i), []).append(t.name)
    bad = []
    for net, teams in sorted(groups.items()):
        plane = teams.pop("内层", set())
        apart = [names for h, names in teams.items() if h not in plane]
        whole = len(apart) + bool(plane)               # 连着内层的算一块
        if whole > 1 and apart:
            small = min(apart, key=len)
            bad.append(f"没有连上：{net} 分成 {whole} 块，其中一块是 {' '.join(sorted(set(small))[:6])}")
    return bad
