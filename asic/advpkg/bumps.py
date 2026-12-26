#!/usr/bin/env python3
"""照 IHP 公开的规则，在一颗裸片上摆焊点；再用另一段程序把摆好的焊点逐个查一遍。

    python3 bumps.py                     四种焊点各能摆多少个，摆完都要过检查
    python3 bumps.py rule=p40            只摆一种，画成 build/bumps_p40.svg
    python3 bumps.py file=bugs/bumps_close.csv      检查一份别人摆好的表（列：x,y,open,shape，单位 µm）

摆和查故意分开写：摆的时候算格子，查的时候量每一对的距离，两边不会错得一样。
"""
from __future__ import annotations

import math
import sys

from common import BUILD, rows, table

RULE = {r["id"]: r for r in rows("rules")}


def die() -> dict:
    """我们的裸片：宽、高、封口环内边的位置、核心和一圈焊盘。"""
    d = rows("die")
    size, core, seal = (next(r for r in d if r["kind"] == k) for k in ("die", "core", "seal"))
    return {"w": size["x"], "h": size["y"], "seal": seal["x"], "core": (core["x"], core["y"], core["open"]), "pads": [r for r in d if r["kind"] not in ("die", "core", "seal")]}


def place(rule: dict, w: float, h: float, seal: float) -> list[tuple[float, float]]:
    """整个面排成方格，行列都居中。最外面一排的开孔离封口环刚好够远。"""
    margin = seal + rule["seal"] + rule["open"] / 2
    n = [int((side - 2 * margin) / rule["pitch"] + 1e-9) + 1 if side >= 2 * margin else 0 for side in (w, h)]
    x0, y0 = (side / 2 - (k - 1) * rule["pitch"] / 2 for side, k in zip((w, h), n))
    return [(x0 + i * rule["pitch"], y0 + j * rule["pitch"]) for j in range(n[1]) for i in range(n[0])]


def check(bumps: list[dict], w: float, h: float, seal: float) -> list[str]:
    """逐条量：开孔的大小和形状、两两之间的空隙和中心距、离封口环多远。返回违反了哪些。"""
    bad = []
    sizes = {r["open"]: r for r in RULE.values()}
    for k, b in enumerate(bumps, 1):
        if b["open"] not in sizes:
            bad.append(f"第 {k} 个：开孔 {b['open']:g} µm，规则里没有这一档")
        elif b["shape"] != "圆" and sizes[b["open"]]["id"] != "ball":
            bad.append(f"第 {k} 个：铜柱的开孔只许是圆的，这里是{b['shape']}")
        r = sizes.get(b["open"], RULE["p35"])
        gap = min(b["x"], b["y"], w - b["x"], h - b["y"]) - b["open"] / 2 - seal
        if gap < r["seal"] - 0.01:
            bad.append(f"第 {k} 个：离封口环 {gap:.1f} µm，至少要 {r['seal']:g}")
    for i, a in enumerate(bumps):
        r = sizes.get(a["open"], RULE["p35"])
        for j in range(i):
            b = bumps[j]
            if abs(a["x"] - b["x"]) > r["pitch"] or abs(a["y"] - b["y"]) > r["pitch"]:
                continue
            far = math.hypot(a["x"] - b["x"], a["y"] - b["y"])
            space = far - (a["open"] + b["open"]) / 2
            if far < r["pitch"] - 0.01 or space < r["space"] - 0.01:
                bad.append(f"第 {j + 1} 和第 {i + 1} 个：中心距 {far:.1f} µm，空隙 {space:.1f} µm，至少要 {r['pitch']:g} 和 {r['space']:g}")
    return bad


def as_list(points, rule: dict) -> list[dict]:
    return [{"x": x, "y": y, "open": rule["open"], "shape": "圆"} for x, y in points]


def svg(points, rule: dict, d: dict) -> str:
    """俯视图：封口环、原来的一圈焊盘（灰）、核心（虚线）和摆好的焊点（电源和地相间）。"""
    w, h, (cx, cy, cs) = d["w"], d["h"], d["core"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 -20 {w + 40:g} {h + 40:g}" width="640">',
           f'<rect width="{w}" height="{h}" fill="#f4f2ec" stroke="#444" stroke-width="4"/>',
           f'<rect x="{d["seal"]}" y="{d["seal"]}" width="{w - 2 * d["seal"]}" height="{h - 2 * d["seal"]}" fill="none" stroke="#999" stroke-width="5"/>',
           f'<rect x="{cx}" y="{h - cy - cs}" width="{cs}" height="{cs}" fill="none" stroke="#777" stroke-width="3" stroke-dasharray="14 10"/>']
    out += [f'<rect x="{p["x"] - p["open"] / 2:g}" y="{h - p["y"] - p["open"] / 2:g}" width="{p["open"]}" height="{p["open"]}" fill="#c9c9c4"/>' for p in d["pads"]]
    side = round(math.sqrt(len(points)))
    for k, (x, y) in enumerate(points):
        out.append(f'<circle cx="{x:g}" cy="{h - y:g}" r="{rule["d"] / 2:g}" fill="{"#c2571a" if (k // side + k % side) % 2 else "#2f6db3"}" fill-opacity=".85"/>')
    return "\n".join([*out, "</svg>", ""])


def main(argv: list[str]) -> int:
    opt = dict(a.split("=", 1) for a in argv if "=" in a)
    d = die()
    box = (d["w"], d["h"], d["seal"])
    if "file" in opt:
        bumps = rows(opt["file"])
        bad = check(bumps, *box)
        print(f"{opt['file']}：{len(bumps)} 个焊点，违反规则 {len(bad)} 处")
        for t in bad[:6]:
            print("  " + t)
        if len(bad) > 6:
            print(f"  ……还有 {len(bad) - 6} 处")
        return 1 if bad else 0
    want = [opt["rule"]] if "rule" in opt else list(RULE)
    if set(want) - set(RULE):
        sys.exit(f"没有这种焊点。有的是：{' '.join(RULE)}")
    print(f"裸片 {d['w']} × {d['h']} µm，封口环内边离边缘 {d['seal']} µm；原来的一圈焊盘有 {len(d['pads'])} 个")
    out, total = [], 0
    for k in want:
        r = RULE[k]
        pts = place(r, *box)
        bad = check(as_list(pts, r), *box)
        total += len(bad)
        out.append([r["name"], r["pitch"], r["open"], f"{r['cu']} + {r['tin']}" if r["cu"] else f"{r['tin']}，整颗焊料", len({x for x, _ in pts}), len(pts), len(bad)])
        if "rule" in opt:
            BUILD.mkdir(exist_ok=True)
            (BUILD / f"bumps_{k}.svg").write_text(svg(pts, r, d), encoding="utf-8")
    table(["焊点", "间距 µm", "开孔 µm", "高 µm（铜 + 焊料）", "每边几个", "一共", "违反规则"], out, "l")
    if "rule" in opt:
        print(f"画在 build/bumps_{want[0]}.svg")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
