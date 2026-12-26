#!/usr/bin/env python3
"""电气测试：不看设计，只看铜。把连在一起的铜找出来，再和 KiCad 写的网表对。

    python3 etest.py                   直接测文件：小板 count4 的 Gerber 和钻孔文件，照原样做出来通不通
    python3 etest.py core              四层板也一样
    python3 etest.py --no-holes        假装孔壁上没有铜
    python3 etest.py --folder build/x  换一套文件

该通的不通，叫断路；不该通的通了，叫短路。工厂用探针量，这里在黑白图上数。
"""
from __future__ import annotations

import math
from bisect import bisect_right
from collections import namedtuple

from bitmap import Bitmap

# 网表里的一行：一个可以下探针的点。side：T 正面，B 背面，TB 两面都行；hole 是孔的直径，没有孔就是 0；
# w、h 是焊盘的大小；masked：设计上就盖着阻焊，探针碰不到（过孔多半这样）
Point = namedtuple("Point", "net part x y side hole w h masked")
Report = namedtuple("Report", "nets points opens shorts blind")


def read_d356(text: str) -> list[Point]:
    """IPC-D-356 网表：每行 80 个字符，第几个字符是什么都规定死了，长度的单位是万分之一英寸。"""
    alias, out = {}, []
    for t in text.split("\n"):
        if t.startswith("P  NNAME"):                              # 名字太长，用一个短的代替
            alias[t[8:13]] = t[14:].strip()
        elif t[:3] in ("317", "327"):                             # 317 有孔，327 没有孔
            net, part = t[3:17].strip(), t[20:26].strip() + t[26:31].strip()
            x, y, w, h = (int(t[a:b]) * 0.00254 for a, b in ((42, 49), (50, 57), (58, 62), (63, 67)))
            hole = int(t[33:37]) * 0.00254 if t[32] == "D" else 0.0
            side = {"00": "TB", "01": "T"}.get(t[39:41], "B")
            out.append(Point(alias.get(net, net), part, x, y, side, hole, w, h or w, t[73:74] == "3"))
    return out


class Copper:
    """几层铜，加上穿过它们的孔：哪些地方连成一块。每一行里连着的一段铜是一个成员，挨着的成员并成一家。"""

    def __init__(self, layers: list[Bitmap]):
        self.layers, self.boss, self.rows = layers, [], []
        for b in layers:
            above, above0 = [], 0
            for r in range(b.H):
                now, now0 = b.runs(r), len(self.boss)
                self.boss += range(now0, now0 + len(now))         # 每一段先自成一家，自己当家
                i = 0
                for k, (a, z) in enumerate(now):                  # 和上一行的哪几段上下挨着，就并成一家
                    while i < len(above) and above[i][1] <= a:
                        i += 1
                    j = i
                    while j < len(above) and above[j][0] < z:
                        self.join(now0 + k, above0 + j)
                        j += 1
                self.rows.append((now0, now))
                above, above0 = now, now0

    def root(self, i: int) -> int:
        """一路往上找当家的，顺手把路抄近。"""
        while self.boss[i] != i:
            self.boss[i] = self.boss[self.boss[i]]
            i = self.boss[i]
        return i

    def join(self, i: int, j: int) -> None:
        self.boss[self.root(i)] = self.root(j)

    def pieces(self) -> int:
        """一共连成几块。"""
        return sum(self.root(i) == i for i in range(len(self.boss)))

    def at(self, layer: int, spots: list[tuple[float, float]]) -> list[int]:
        """这几个点上的铜，各是哪一段；没有铜的点不算。"""
        out, b = [], self.layers[layer]
        for x, y in spots:
            c, r = b.pixel(x, y)
            start, runs = self.rows[r + sum(q.H for q in self.layers[:layer])]
            k = bisect_right(runs, (c, 1 << 60)) - 1
            if k >= 0 and c < runs[k][1]:
                out.append(start + k)
        return out

    def barrel(self, x: float, y: float, d: float) -> None:
        """镀了铜的孔壁，把它碰到的每一层都连起来。"""
        spots = around(x, y, d, self.layers[0].res)
        touch = [i for k in range(len(self.layers)) for i in self.at(k, spots)]
        for i in touch[1:]:
            self.join(i, touch[0])


def around(x: float, y: float, d: float, res: int) -> list[tuple[float, float]]:
    """紧贴着孔边的一圈点，离孔边一个半像素。"""
    r = d / 2 + 1.5 / res
    return [(x + r * math.cos(t * math.pi / 16), y + r * math.sin(t * math.pi / 16)) for t in range(32)]


def check(layers: list[Bitmap], barrels: list[tuple[float, float, float]], points: list[Point], cover: dict | None = None) -> Report:
    """layers 从正面到背面；barrels 是孔壁有铜的孔；cover 是 {"T": 正面盖住焊盘的东西, "B": …}，给了就检查探针碰不碰得到铜。"""
    cu = Copper(layers)
    for h in barrels:
        cu.barrel(*h)
    found: dict[str, dict] = {}                                   # 网络 → {哪一块铜: [探针点, …]}
    blind = []
    for p in points:
        if p.masked:                                              # 设计上就盖着的点，不测
            continue
        for side in p.side:
            spots = around(p.x, p.y, p.hole, layers[0].res) if p.hole else [(p.x + u * p.w / 4, p.y + v * p.h / 4) for u, v in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))]
            if cover and all(q in cover[side] for q in spots):
                blind.append(p.part)
                continue
            here = cu.at(0 if side == "T" else len(layers) - 1, spots)
            piece = cu.root(here[0]) if here else f"{p.part} 那里没有铜"
            found.setdefault(p.net, {}).setdefault(piece, []).append(p.part)
    opens = {net: list(v.values()) for net, v in found.items()
             if len(v) > 1 or isinstance(next(iter(v)), str)}      # 分成了几块，或者那里根本没有铜
    owner: dict = {}
    for net, v in found.items():
        for piece in v:
            owner.setdefault(piece, set()).add(net)
    shorts = sorted(sorted(v) for v in owner.values() if len(v) > 1)
    return Report(len({p.net for p in points}), sum(len(p.side) for p in points if not p.masked), opens, shorts, blind)


def good(r: Report) -> bool:
    return not (r.opens or r.shorts or r.blind)


def verdict(r: Report) -> str:
    """测试结果写成几行话。"""
    out = []
    if r.blind:
        out.append(f"碰不到  {' '.join(sorted(set(r.blind))[:6])}{' 等' if len(set(r.blind)) > 6 else ''}：探针下面是盖着的东西，不是铜")
    for net, parts in list(r.opens.items())[:4]:
        lumps = [" ".join(sorted(set(p))[:3]) + (" 等" if len(set(p)) > 3 else "") for p in parts[:3]]
        out.append(f"断路  {net}：" + "｜".join(lumps) + (f" ……共 {len(parts)} 块" if len(parts) > 3 else ""))
    if len(r.opens) > 4:
        out.append(f"断路  还有 {len(r.opens) - 4} 个网络")
    for nets in r.shorts[:4]:
        out.append(f"短路  {' '.join(nets[:4])}" + (f" 等 {len(nets)} 个网络连成一片" if len(nets) > 4 else ""))
    out.append(f"电气测试 {'PASS' if good(r) else 'FAIL'}  {r.nets} 个网络，{r.points} 个探针点：断路 {len(r.opens)}，短路 {len(r.shorts)}")
    return "\n".join(out)


def test_files(art, holes: bool = True) -> Report:
    """文件里画的铜、孔、开窗，照原样做出来，通不通。"""
    layers = [art.drilled(art.layer(f)) for f in art.copper()]
    cover = {s: ~art.layer(f"SolderMask,{side}") for s, side in (("T", "Top"), ("B", "Bot"))}
    return check(layers, art.holes if holes else [], art.points, cover)


def main() -> int:
    import argparse
    from pathlib import Path
    from files import Files
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", nargs="?", default="count4")
    ap.add_argument("--folder", default="")
    ap.add_argument("--no-holes", action="store_true")
    a = ap.parse_args()
    art = Files(a.board, 100, Path(a.folder) if a.folder else None)
    r = test_files(art, not a.no_holes)
    print(f"{art.name}：{len(art.copper())} 层铜，{len(art.holes)} 个孔")
    print(verdict(r))
    return 0 if good(r) else 1


if __name__ == "__main__":
    raise SystemExit(main())
