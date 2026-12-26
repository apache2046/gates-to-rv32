"""沿着铜线量长度：同一个网络里，从一只引脚走到另一只引脚有多远，要过几个过孔。

把一个网络的线画成一张图：点是线段的端点、过孔、焊盘，边是它们之间的那一段铜。
一根线的端点可以落在另一根线的中间（分岔就是这样来的），所以先把每根线段在所有落在它上面的点那里切开。
然后是 Dijkstra：从驱动的那只引脚出发，到每只引脚最短要走多远。
"""
from __future__ import annotations

import heapq
import itertools
import math

from .walls import outline, to_segment


class Net:
    """一个网络的铜：walk(引脚) 量出从这只引脚到各只引脚的 (毫米, 过孔数)。"""

    def __init__(self, board: dict, routes: dict, name: str):
        self.tracks = [t for t in routes["tracks"] if t["net"] == name]
        self.vias = [tuple(v["at"]) for v in routes["vias"] if v["net"] == name]
        self.pads: dict[str, list] = {}
        for p in board["pads"]:
            if p["net"] == name:
                self.pads.setdefault(f"{p['ref']}.{p['pad']}", []).append(p)
        self.near: dict = {}                           # {点: [(另一个点, 毫米, 几个过孔)]}
        self._build()

    def _join(self, a, b, mm=0.0, vias=0) -> None:
        self.near.setdefault(a, []).append((b, mm, vias))
        self.near.setdefault(b, []).append((a, mm, vias))

    def _build(self) -> None:
        spots = {(t["side"], *t[end]) for t in self.tracks for end in "ab"}
        spots |= {(side, *v) for v in self.vias for side in "FB"}
        for t in self.tracks:                          # 每根线段，在落在它上面的点那里切开
            (x0, y0), (x1, y1), reach = t["a"], t["b"], t["width"] / 2 + 1e-6
            on = [s for s in spots if s[0] == t["side"] and to_segment(*s[1:], x0, y0, x1,
                                                                       y1) < reach]
            on.sort(key=lambda s: (s[1] - x0) * (x1 - x0) + (s[2] - y0) * (y1 - y0))
            for a, b in zip(on, on[1:]):
                self._join(a, b, math.dist(a[1:], b[1:]))
        for v in self.vias:
            self._join(("F", *v), ("B", *v), 0.0, 1)
        for pin, shapes in self.pads.items():
            for p in shapes:
                _, dist = outline(p)
                for s in spots:
                    if s[0] == p["side"] and dist(*s[1:]) < 0:
                        self._join(pin, s)

    def walk(self, start) -> dict[str, tuple[float, int]]:
        return {k: v[:2] for k, v in self._walk([start]).items() if k in self.pads}

    def _walk(self, start: list) -> dict:
        turn = itertools.count()                       # 一样远时，先放进去的先出来
        best, heap = {}, [(0.0, 0, next(turn), s, None) for s in start]
        while heap:
            mm, vias, _, spot, before = heapq.heappop(heap)
            if spot in best:
                continue
            best[spot] = mm, vias, before
            for q, d, n in self.near.get(spot, ()):
                if q not in best:
                    heapq.heappush(heap, (mm + d, vias + n, next(turn), q, spot))
        return best

    def branch(self, start: str, trunk: list[str], pin: str) -> float:
        """主干是从 start 到 trunk 里各只引脚的路；pin 挂在主干上的那一截有多长。"""
        way, main = self._walk([start]), set()
        for t in trunk:
            while t is not None:
                main.add(t)
                t = way[t][2]
        return self._walk(sorted(main, key=str))[pin][0]


def table(board: dict, routes: dict, trace: dict) -> dict:
    """trace = {网络: 从哪只引脚量起}。写进 stats.json，信号完整性要用。"""
    out = {}
    for name, start in trace.items():
        full = next(n for n in board["nets"] if n.rsplit("/", 1)[-1] == name)
        got = Net(board, routes, full).walk(start)
        out[name] = {"from": start, "to": {pin: {"mm": round(mm, 2), "vias": v}
                                           for pin, (mm, v) in sorted(got.items()) if pin != start}}
    return out
