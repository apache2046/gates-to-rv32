#!/usr/bin/env python3
"""裸片在上，基板在下，粘在一起，热胀冷缩不一样：封装会弯多少，朝哪边弯？铁木辛柯（Timoshenko）1925 年给双金属片推的公式。

    python3 warp.py                      三个温度：放在桌上、平的时候、炉子最热的时候
    python3 warp.py flat=165             换一个平的温度；size（裸片）、body（基板）、asub（基板的膨胀系数）也都能换
    python3 warp.py --thick              基板越厚越好吗
    python3 warp.py --json               给页面上的图用，带上论文里量到的点

正数是中间拱起、四角朝下，负数是四角翘起；JEDEC 和 JEITA 都这样规定正负。
算的是沿正中间切下来的一条：裸片盖住的一段是弧，伸出去的两头没有硅拉着，是直的。填充胶当成完全硬的。
"""
from __future__ import annotations

import json
import sys

from common import inputs, rows, table


def curve(t1: float, e1: float, a1: float, t2: float, e2: float, a2: float) -> float:
    """上面一层 1，下面一层 2：每冷 1 °C 弯出多大的曲率，1/mm。厚度用 mm，弹性模量用 GPa，膨胀系数用 ppm/K。下面胀得多，结果就是正的。"""
    m, n, h = t1 / t2, e1 / e2, t1 + t2
    return 6 * (a2 - a1) * 1e-6 * (1 + m) ** 2 / (h * (3 * (1 + m) ** 2 + (1 + m * n) * (m * m + 1 / (m * n))))


def rise(k: float, size: float, body: float) -> float:
    """曲率是 k 的时候，正中间比两头高多少 µm。中间 size 那一段是弧，两头直着伸到 body。"""
    return 1000 * k * size * (2 * body - size) / 8


def layers(p: dict) -> float:
    return curve(p["die"], p["edie"], p["adie"], p["sub"], p["esub"], p["asub"])


def slope(p: dict) -> float:
    """温度每变 1 °C，弯多少 µm。"""
    return rise(layers(p), p["size"], p["body"])


def bend(p: dict, t: float) -> float:
    """t °C 的时候弯多少 µm：比平的温度冷是正的，比它热是负的。"""
    return slope(p) * (p["flat"] - t)


def fits(p: dict, t: float) -> bool:
    """桌上只看平不平；炉子里看焊球够不够得着，往上翘和往下弯的限度不一样。"""
    return abs(bend(p, t)) <= p["desk"] if t == p["room"] else -p["lift"] <= bend(p, t) <= p["arch"]


def main(argv: list[str]) -> int:
    flags = {a for a in argv if a.startswith("--")}
    p = inputs("warp", [a for a in argv if a not in flags], quiet="--json" in flags)
    k, room, peak = slope(p), p["room"], p["peak"]
    if "--json" in flags:
        print(json.dumps({**p, "slope": k, "at": {f"{t:g}": bend(p, t) for t in (room, p["flat"], peak)}, "real": rows("bend")}))
        return 0
    if "--thick" in flags:
        table(["基板厚 mm", f"{room:g} °C 时 µm", f"{peak:g} °C 时 µm"], [[f"{t:g}", *(f"{bend({**p, 'sub': t}, x):+.0f}" for x in (room, peak))] for t in (0.1, 0.2, 0.4, 0.8, 1.1, 2, 3, 6)])
        return 0
    print(f"裸片 {p['size']:g} mm 见方，基板 {p['body']:g} mm 见方、{p['sub']:g} mm 厚；{p['flat']:g} °C 时是平的，温度每变 1 °C 弯 {abs(k):.2f} µm")
    out = []
    for t in sorted({room, p["flat"], peak}):
        b = bend(p, t)
        way = "平的" if abs(b) < .5 else "中间拱起，四角朝下" if b > 0 else "四角翘起"
        limit = p["desk"] if t == room else (p["arch"] if b > 0 else p["lift"]) if t == peak else None
        out.append([f"{t:g}", f"{b:+.0f}" if abs(b) >= .5 else "0", way, f"{limit:g}" if limit else "", ("合格" if fits(p, t) else "太弯") if limit else ""])
    table(["温度 °C", "弯 µm", "朝哪边", "允许 µm", ""], out, "rrlrl")
    swing, room_for = abs(k) * (peak - room), p["desk"] + (p["lift"] if k > 0 else p["arch"])
    good = [t for t in range(int(room), int(peak) + 1) if fits({**p, "flat": t}, room) and fits({**p, "flat": t}, peak)]
    print(f"从 {room:g} 到 {peak:g} °C 一共要变 {swing:.0f} µm，两头加起来只允许 {room_for:g}：" + (f"平的温度在 {good[0]} 到 {good[-1]} °C 之间，两头都合格" if good else "平在哪个温度都不行"))
    own = rise(layers(p), p["size"], p["size"]) * (p["flat"] - room)
    if abs(own) >= 1:
        print(f"{room:g} °C 时只看裸片：正中间比边上{'高' if own > 0 else '低'} {abs(own):.0f} µm，平的散热器贴不严")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
