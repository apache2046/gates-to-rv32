"""布局布线几个场景共用：把布好的板读进来，线变成薄薄的带子，过孔变成柱子。

单位 mm。x 向右；y 和板子的文件相反，向上（远离看的人），这样上边在远处，和平面图对得上。"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Board:
    """name：g1 是整台电脑的板（pcb/g1/out），别的在 pcb/flow/out 里。"""

    def __init__(self, name: str):
        d = ROOT / ("pcb/g1/out" if name == "g1" else f"pcb/flow/out/{name}")
        self.b = json.loads((d / "board.json").read_text(encoding="utf-8"))
        self.r = json.loads((d / "routes.json").read_text(encoding="utf-8"))
        self.w, self.h = self.b["size"]

    def up(self, p) -> tuple[float, float]:
        return p[0], self.h - p[1]

    def tracks(self, side: str, net=None):
        return [(self.up(t["a"]), self.up(t["b"]), t["width"]) for t in self.r["tracks"]
                if t["side"] == side and (net is None or t["net"] == net)]

    def vias(self, net=None):
        return [(*self.up(v["at"]), v["size"]) for v in self.r["vias"] if net is None or v["net"] == net]

    def pads(self, side: str):
        """每块焊盘的四个角（或者多边形）。"""
        out = []
        for p in self.b["pads"]:
            if p["side"] != side:
                continue
            if "ring" in p:
                out.append([self.up(q) for q in p["ring"]])
                continue
            (x, y), (w, h), a = p["at"], p["size"], math.radians(p["angle"])
            c, s = math.cos(a), math.sin(a)
            out.append([self.up((x + u * c + v * s, y - u * s + v * c)) for u, v in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))])
        return out


def ccw(p: list) -> list:
    area = sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))
    return p if area > 0 else p[::-1]


def ribbons(s, mat: str, tracks: list, z: float, *, fat: float = 1.0, thick: float = 0.0, **kw) -> None:
    """一段线一条带子，两头各多出半个线宽，拐角就接上了。thick 大于 0 时加两条侧边。"""
    vs, fs = [], []
    for (ax, ay), (bx, by), w in tracks:
        L = math.hypot(bx - ax, by - ay) or 1e-6
        ux, uy, r = (bx - ax) / L, (by - ay) / L, w * fat / 2
        n = len(vs)
        for (px, py), k in (((ax, ay), -1), ((bx, by), 1)):
            for e in (-1, 1):
                vs.append((px + k * ux * r - e * uy * r, py + k * uy * r + e * ux * r, z))
        fs.append((n, n + 2, n + 3, n + 1))
        if thick:
            m = len(vs)
            vs += [(x, y, z - thick) for x, y, _ in vs[n:n + 4]]
            fs += [(n, m, m + 2, n + 2), (n + 1, n + 3, m + 3, m + 1)]
    if vs:
        s.mesh(mat, vs, fs, **kw)


def plates(s, mat: str, rings: list, z: float, **kw) -> None:
    vs, fs = [], []
    for p in rings:
        n = len(vs)
        vs += [(x, y, z) for x, y in ccw(p)]
        fs.append(tuple(range(n, len(vs))))
    if vs:
        s.mesh(mat, vs, fs, **kw)


def pillars(s, mat: str, spots: list, z0: float, z1: float, *, fat: float = 1.0, sides: int = 6, **kw) -> None:
    vs, fs = [], []
    for x, y, d in spots:
        n, r = len(vs), d * fat / 2
        for z in (z0, z1):
            vs += [(x + r * math.cos(2 * math.pi * k / sides), y + r * math.sin(2 * math.pi * k / sides), z) for k in range(sides)]
        fs += [(n + k, n + (k + 1) % sides, n + sides + (k + 1) % sides, n + sides + k) for k in range(sides)]
        fs.append(tuple(n + sides + k for k in range(sides)))
    if vs:
        s.mesh(mat, vs, fs, smooth=False, **kw)
