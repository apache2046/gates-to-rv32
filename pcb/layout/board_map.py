"""把真的板变成 lee.py 认得的格子地图：别的网络都已经布好了，只剩一根线，它能走哪里。

线有宽度，格子没有。所以先把别人的铜描胖一圈，胖出来的 = 间距 + 自己的半宽，线的中心不踩进去就行；
这一步由 pcb/flow/lib/walls.py 做。
"""
from __future__ import annotations

import json
import math

from parts import Desk, walls


def around_net(name: str, net: str, grid: float, routed: bool = True):
    """返回 (free, 起点, 终点)：net 离得最远的两块焊盘。routed：别人的线算不算障碍。"""
    desk = Desk(name)
    b = desk.b
    res = json.loads((b.OUT / "routes.json").read_text(encoding="utf-8")) if routed else {"tracks": [], "vias": []}
    wires = [(t["net"], t["side"], t["width"], [t["a"], t["b"]]) for t in res["tracks"] if t["net"] != net]
    vias = [(v["net"], *v["at"], v["size"], v["drill"]) for v in res["vias"] if v["net"] != net]
    w = walls.Walls(desk.board, desk.rules, b.PATTERNS, b.PLANES, vias, wires, grid)
    c = desk.rules[w.cls(net)]
    own, me = w.own[w.kinds.index((c["track"], c["clearance"]))], w.ids[net]
    free = [[[own[s * w.N + y * w.W + x] in (walls.FREE, me) for x in range(w.W)]
             for y in range(w.H)] for s in (0, 1)]
    pads = [p["at"] for p in desk.board["pads"] if p["net"] == net and p["side"] == "F"]
    a, z = max(((p, q) for p in pads for q in pads), key=lambda t: math.dist(*t))
    return free, *((0, round(p[1] / grid), round(p[0] / grid)) for p in (a, z))
