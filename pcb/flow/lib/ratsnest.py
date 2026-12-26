"""飞线（ratsnest）：还没有布线的时候，同一个网络的焊盘之间用直线相连，看摆放得好不好。

每个网络用最少的总长把焊盘连成一片，就是最小生成树。这里用 Prim 的办法：从一个焊盘长出去，
每次连上最近的一个。飞线短、交叉少，布线就容易；它是摆放时唯一要看的数。
"""
from __future__ import annotations

import math


def tree(spots: list) -> list[tuple]:
    """最小生成树：[(一头, 另一头), …]。"""
    out, left = [], list(dict.fromkeys(map(tuple, spots)))
    near = {q: (math.dist(q, left[0]), left[0]) for q in left[1:]}           # 离长好的那一片有多近
    while near:
        q = min(near, key=lambda k: near[k][0])
        out.append((near.pop(q)[1], q))
        for r in near:
            near[r] = min(near[r], (math.dist(q, r), q))
    return out


def lines(board: dict, planes=()) -> list[tuple[str, tuple, tuple]]:
    """[(网络, 一头, 另一头), …]。内层有整片铜皮的网络不用互相连，不算。"""
    nets: dict[str, list] = {}
    for p in board["pads"]:
        if p["net"] in board["nets"] and p["net"] not in planes:
            nets.setdefault(p["net"], []).append(p["at"])
    return [(n, a, b) for n, spots in sorted(nets.items()) for a, b in tree(spots)]


def crossings(rats: list) -> int:
    """不同网络的飞线一共交叉多少次。"""
    def side(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    n = 0
    for i, (m, p, q) in enumerate(rats):
        for k, u, v in rats[i + 1:]:
            if k != m and side(p, q, u) * side(p, q, v) < 0 and side(u, v, p) * side(u, v, q) < 0:
                n += 1
    return n
