#!/usr/bin/env python3
"""把四层板 core 中间的两片铜拿掉，地和电源也用线去连：布得通吗？差在哪里？

    planes.py              有铜皮的一份是 pcb/flow 的结果，没有的一份存在 data/noplanes.txt（当初布了六分半钟）
    planes.py --net /QSPI_IO0      换一根信号看它的回路

回路：电流从芯片出去，沿着信号线到存储器，再从地回到芯片，围出一圈。有平面时，回流就在线的正下方，
这一圈只有“线长 x 离平面多远”；没有平面，它只好沿着地线走，地线绕到哪里，圈就有多大。
"""
from __future__ import annotations

import argparse
import heapq
import json
import math
import sys
from pathlib import Path

import rules
from parts import HERE, Desk, wide

DEEP = 0.2104                                          # 外层的线离最近的平面多远，毫米（叠层 JLC04161H-7628）
SUPPLY = ("GND", "+3V3", "+1V2")


def stats(routes: dict) -> dict:
    """线长分成两份：信号的，电源和地的。"""
    mm = {True: 0.0, False: 0.0}
    for t in routes["tracks"]:
        mm[t["net"] in SUPPLY] += math.dist(t["a"], t["b"])
    return {"supply": mm[True], "signal": mm[False], "vias": len(routes["vias"])}


# ---- 顺着铜走 --------------------------------------------------------------------------------
def walk(desk: Desk, routes: dict, net: str, start: str, goal: str) -> list[tuple[float, float]]:
    """从焊盘 start 沿着 net 的线走到焊盘 goal，最短的一条，返回经过的点。"""
    pads = {f"{p['ref']}.{p['pad']}": c for p, c in zip(desk.board["pads"], rules.pieces(desk.board, {"tracks": [], "vias": []}))}
    tracks = [t for t in routes["tracks"] if t["net"] == net]
    vias = {tuple(v["at"]): v["size"] / 2 for v in routes["vias"] if v["net"] == net}
    spots: dict[tuple, dict] = {}                      # (面, x, y) -> {隔壁的点: 多远}

    def link(a, b, d=None):
        d = math.dist(a[1:], b[1:]) if d is None else d
        spots.setdefault(a, {})[b] = spots.setdefault(b, {})[a] = d

    ends = [(t["side"], *p) for t in tracks for p in (t["a"], t["b"])] + [(s, *v) for v in vias for s in "FB"]
    for t in tracks:                                   # 一段线，在每个碰着它的点上断开
        a, b = tuple(t["a"]), tuple(t["b"])
        on = sorted({q for q in ends if q[0] == t["side"] and rules.to_line(q[1:], a, b) < t["width"] / 2},
                    key=lambda q: math.dist(q[1:], a))
        for p, q in zip(on, on[1:]):
            link(p, q)
    for v, r in vias.items():
        link(("F", *v), ("B", *v), 0.0)
        for q in ends:                                 # 线头不一定落在孔的正中间，碰着孔边的铜就算
            if math.dist(q[1:], v) < r:
                link((q[0], *v), q)
    for name, c in pads.items():                       # 同一块焊盘上的点，全都通着
        if c.net == net:
            x, y = rules.centre(c)
            for q in ends:
                if q[0] in c.sides and (rules.inside(q[1:], c.pts)
                                        or min(rules.to_line(q[1:], *e) for e in c.edges) <= c.r):
                    link((name, x, y), q)
    first = (start, *rules.centre(pads[start]))
    far, came, heap = {first: 0.0}, {}, [(0.0, first)]
    while heap:
        d, p = heapq.heappop(heap)
        if p[0] == goal:
            path = [p]
            while path[-1] in came:
                path.append(came[path[-1]])
            return [q[1:] for q in path[::-1]]
        for q, step in spots.get(p, {}).items():
            if d + step < far.get(q, 1e18):
                far[q], came[q] = d + step, p
                heapq.heappush(heap, (d + step, q))
    raise SystemExit(f"{net}：从 {start} 走不到 {goal}")


def length(path) -> float:
    return sum(math.dist(p, q) for p, q in zip(path, path[1:]))


def enclosed(ring: list, step: float = 0.1) -> float:
    """一圈线围出多大的面积。线可能自己交叉，所以数格子：每一格被绕了几圈，就算几份。"""
    x0, y0, x1, y1 = rules.walls.bounds(ring)
    total = 0
    for iy in range(math.floor(y0 / step), math.ceil(y1 / step)):
        y = (iy + 0.5) * step
        cross = sorted((u[0] + (y - u[1]) * (v[0] - u[0]) / (v[1] - u[1]), 1 if v[1] > u[1] else -1)
                       for u, v in zip(ring, ring[1:] + ring[:1]) if (u[1] > y) != (v[1] > y))
        turns = 0
        for (x, d), (nxt, _) in zip(cross, cross[1:]):
            turns += d
            total += abs(turns) * (nxt - x) * step
    return total


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--net", default="/QSPI_SCK")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    desk = Desk("core")
    old = json.loads((desk.b.OUT / "routes.json").read_text(encoding="utf-8"))
    text = (HERE / "data" / "noplanes.txt").read_text(encoding="utf-8")
    new = rules.from_text(text)
    bad = rules.judge(desk, new, {})
    chip = next(f"{p['ref']}.{p['pad']}" for p in desk.board["pads"] if p["net"] == a.net and p["ref"] == "U1")
    mem = next(f"{p['ref']}.{p['pad']}" for p in desk.board["pads"] if p["net"] == a.net and p["ref"] in ("U2", "U3"))
    ground = next(f"{p['ref']}.{p['pad']}" for p in desk.board["pads"] if p["net"] == "GND" and p["ref"] == mem[:2])
    ep = max((p for p in desk.board["pads"] if p["net"] == "GND" and p["ref"] == "U1" and "size" in p),
             key=lambda p: p["size"][0] * p["size"][1])
    go = walk(desk, old, a.net, chip, mem)
    go2 = walk(desk, new, a.net, chip, mem)
    home = walk(desk, new, "GND", ground, f"U1.{ep['pad']}")
    if a.json:
        print(json.dumps({"with": {"go": go, "area": length(go) * DEEP}, "without": {"go": go2, "home": home, "area": enclosed(go2 + home)},
                          "from": chip, "to": mem, "ground": ground}))
        return 0
    pads = {(p["ref"], *p["at"]) for p in desk.board["pads"] if p["net"] in SUPPLY}
    print(f"  接地、接 3.3 V、接 1.2 V 的焊盘一共 {len(pads)} 块")
    o, n = stats(old), stats(new)
    rows = [("地和电源的线", f"{o['supply']:.0f} mm", f"{n['supply']:.0f} mm"),
            ("信号的线", f"{o['signal']:.0f} mm", f"{n['signal']:.0f} mm"),
            ("过孔", f"{o['vias']} 个", f"{n['vias']} 个"),
            ("谈判", f"{len(old['log'])} 轮", text.split("谈了 ")[1].split(" 轮")[0] + " 轮"),
            ("规则检查", f"{len(rules.judge(desk, old))} 处", f"{len(bad)} 处"),
            (f"{a.net.strip('/')} 去的路", f"{length(go):.0f} mm", f"{length(go2):.0f} mm"),
            ("　　　　 回来的路", f"{length(go):.0f} mm", f"{length(home):.0f} mm"),
            ("　　　　 围出一圈", f"{length(go) * DEEP:.1f} mm²", f"{enclosed(go2 + home):.0f} mm²")]
    print("  四层板 core               中间两片铜     没有，全用线连")
    for name, x, y in rows:
        print(f"  {wide(name, 24)}{wide(x, 15)}{y}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
