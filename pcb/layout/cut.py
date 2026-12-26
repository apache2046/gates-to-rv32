#!/usr/bin/env python3
"""谁的影子断了：四层板反面的线，底下隔着一层板材就是电源层。电源层里挖着岛，线跨过岛的边界，回流就要绕路。

    cut.py core                列出跨过边界的信号，和跨在哪里
    cut.py core --island 文件  换一座岛再查：一行一个顶点，写 x y

DRC 不会说这件事：线没有断，间距也够。
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from fnmatch import fnmatch
from pathlib import Path

from parts import Desk
from rules import opens, pieces, turn

# 边沿快的，从名字认。A_ 开头的是 USB 桥烧写闪存的那几根。键盘的 PS2_CLK 不算：十几 kHz，靠电阻慢慢拉上去
FAST = ["/QSPI_*", "/PSRAM_*", "/FLASH_*", "/A_*", "/USB_*", "/VGA_*", "/SD_*", "/CLK*", "/*_SCK"]


def crossings(tracks: list[dict], rings: list[list]) -> list[tuple[str, tuple]]:
    """[(网络, 跨在哪里)]：反面的每一段线，和岛的每一条边，看有没有相交。"""
    out = []
    for t in tracks:
        if t["side"] != "B":
            continue
        p, q = t["a"], t["b"]
        for ring in rings:
            for u, v in zip(ring, ring[1:] + ring[:1]):
                a, b = turn(p, q, u), turn(p, q, v)
                if a * b < 0 and turn(u, v, p) * turn(u, v, q) < 0:
                    k = a / (a - b)
                    out.append((t["net"], (u[0] + k * (v[0] - u[0]), u[1] + k * (v[1] - u[1]))))
    return out


def islands(planes: dict) -> list[list]:
    """电源层里另外划出来的几块。"""
    return [ring for ring, _ in planes.values() if ring]


def reshape(planes: dict, new: list) -> dict:
    """把第一座岛换成 new：岛自己换形状，挖掉它的那一片跟着换。"""
    old = islands(planes)[0]
    return {n: (new if ring == old else ring, [new if q == old else q for q in holes])
            for n, (ring, holes) in planes.items()}


def read(f: Path) -> list[tuple[float, float]]:
    rows = [t.split("#")[0].split() for t in f.read_text(encoding="utf-8").splitlines()]
    return [(float(q[0]), float(q[1])) for q in rows if q]


def fast(net: str) -> bool:
    return any(fnmatch(net, p) for p in FAST)


def look(desk: Desk, planes: dict) -> tuple[dict, list[str]]:
    """({信号: [跨在哪里, …]}, 接不到自己那片铜皮的)。"""
    res = json.loads((desk.b.OUT / "routes.json").read_text(encoding="utf-8"))
    hits: dict[str, list] = {}
    for net, at in crossings(res["tracks"], islands(planes)):
        if net not in planes:
            hits.setdefault(net, []).append(at)
    return hits, [text for _, text in opens(pieces(desk.board, res), planes)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", nargs="?", default="core")
    ap.add_argument("--island")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    desk = Desk(a.board)
    planes = reshape(desk.b.PLANES, read(Path(a.island))) if a.island else desk.b.PLANES
    hits, bad = look(desk, planes)
    rings = islands(planes)
    res = json.loads((desk.b.OUT / "routes.json").read_text(encoding="utf-8"))
    back = {t["net"] for t in res["tracks"] if t["side"] == "B"} - set(planes)
    if a.json:
        print(json.dumps({"back": len(back), "cross": len(hits), "fast": sorted(n.strip("/") for n in hits if fast(n))}))
        return 0
    border = sum(math.dist(p, q) for r in rings for p, q in zip(r, r[1:] + r[:1]))
    print(f"  {a.board}：电源层里有 {len(rings)} 座岛，边界一共 {border:.0f} mm；反面走线的信号有 {len(back)} 个，"
          f"跨过边界的 {len(hits)} 个")
    for net, spots in sorted(hits.items(), key=lambda q: (not fast(q[0]), q[0])):
        where = "，".join(f"({x:.1f}, {y:.1f})" for x, y in spots)
        print(f"  {net.strip('/'):<14}{'快' if fast(net) else '慢'}   {where}")
    for text in bad:
        print(f"  断路　{text}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
