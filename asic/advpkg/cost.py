#!/usr/bin/env python3
"""同样多的逻辑，做成一颗大裸片，还是拆成 n 颗小的再封在一起？算出做成一个好封装平均要花多少钱。

    python3 cost.py                      1 到 8 颗，钱花在哪里
    python3 cost.py area=400 node=7      换面积、换工艺；还能改什么：python3 common.py cost
    python3 cost.py --cross              面积多大以后拆开才划算
    python3 cost.py --moves              哪个输入改一点，这个分界就跑很远
    python3 cost.py --kgd                装之前不把坏裸片挑出来会怎样
    python3 cost.py --json               给页面上的图用

一个好封装的花费 =（n 颗测过的裸片 + 封装）÷ 装好以后是好的比例。
"""
from __future__ import annotations

import functools
import json
import math
import sys

from common import inputs, rows, table

NODE = {r["node"]: r for r in rows("nodes")}
RETICLE = 26 * 33                                                    # 光刻机一次最多曝光这么大，mm²


def yield_of(area: float, d0: float, c: float) -> float:
    """一颗裸片是好的机会。d0：每平方厘米几个致命缺陷；c：缺陷有多扎堆，很大就是均匀撒开。面积用 mm²，所以除以 100。"""
    return (1 + d0 * area / 100 / c) ** -c


@functools.lru_cache(maxsize=None)
def dies_on_wafer(area: float, wafer: float = 300.0, edge: float = 3.0, street: float = 0.1) -> int:
    """一片晶圆上放得下几颗完整的方裸片。street：划片槽的宽度。整张格子试四种摆法，取最多的。"""
    a, r, best = math.sqrt(area) + street, wafer / 2 - edge, 0
    k = int(r / a) + 2
    for ox in (0, .5):
        for oy in (0, .5):
            n = 0
            for i in range(-k, k):
                x = max(abs(i + ox), abs(i + ox + 1)) * a             # 离圆心最远的那个角在圆里，整颗就在圆里
                for j in range(-k, k):
                    y = max(abs(j + oy), abs(j + oy + 1)) * a
                    n += x * x + y * y <= r * r
            best = max(best, n)
    return best


def system(p: dict, n: int) -> dict | None:
    """n 颗一样的裸片装成一个封装。返回一个好封装的花费和它的组成；裸片超过光罩就做不出来，返回 None。"""
    node = NODE[int(p["node"])]
    die = p["area"] / n * (1 + p["d2d"] if n > 1 else 1)              # 拆开以后每颗多一块做接口
    if die > RETICLE:
        return None
    y = yield_of(die, p["d0"] or node["d0"], p["c"])
    raw = node["wafer"] / dies_on_wafer(round(die, 6)) + p["sort0"] + p["sort1"] * die      # 造一颗，测一颗
    passed = y + (1 - y) * (1 - p["cover"])                           # 通过测试的比例：好的，加上没测出来的坏的
    good = y / passed                                                 # 通过的里面真是好的比例
    each = raw / passed
    pack = (p["pk0"] + p["pk1"] * die * n) * (p["multi"] if n > 1 else 1)
    if p["on"] and n > 1:                                             # 再加一块硅中介层，比裸片合起来大一成；自己也有良率
        size = 1.1 * die * n
        pack += NODE[65]["wafer"] / dies_on_wafer(round(size, 6)) / yield_of(size, NODE[65]["d0"], NODE[65]["c"])
    ok = good ** n * (p["y_die"] ** n if n > 1 else 1) * p["y_pkg"]    # 装好以后整个是好的
    total = (n * each + pack) / ok
    return {"n": n, "die": die, "y": y, "raw": n * raw, "defects": n * (each - raw), "pack": pack, "waste": total - n * each - pack, "ok": ok, "total": total}


def crossover(p: dict, n: int) -> float | None:
    """总面积从多大开始，n 颗比 1 颗便宜。先每 4 mm² 一步往上找，再对半细找。到光罩那么大还没有，返回 None。"""
    def wins(area):
        a, b = system({**p, "area": area}, 1), system({**p, "area": area}, n)
        return bool(a and b and b["total"] < a["total"])
    area = 40.0
    while area <= RETICLE:
        if wins(area) and wins(area + 4):                             # 一片能放几颗是整数，花费会一跳一跳；连着两步都赢才算
            lo, hi = area - 4, area
            for _ in range(20):
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if wins(mid) else (mid, hi)
            return hi
        area += 4
    return None


MOVES = [("照输入表", {}), ("缺陷密度 0.2（一代工艺刚开始时）", {"d0": .2}), ("缺陷密度 0.05", {"d0": .05}), ("接口不占面积", {"d2d": 0}), ("接口占两成面积", {"d2d": .2}),
         ("每装一颗有 5% 出错", {"y_die": .95}), ("封装的价钱变成 3 倍", {"pk0": 60, "pk1": .3}), ("放在硅中介层上", {"on": 1})]


def main(argv: list[str]) -> int:
    flags = {a for a in argv if a.startswith("--")}
    p = inputs("cost", [a for a in argv if a not in flags], quiet="--json" in flags)
    where = "硅中介层" if p["on"] else "有机基板"
    if int(p["node"]) not in NODE:
        sys.exit("node 只能是 " + "、".join(str(k) for k in NODE))
    say = lambda v: "到光罩那么大也不划算" if v is None else f"{v:.0f} mm² 起"                         # noqa: E731
    if "--json" in flags:
        areas = list(range(50, 851, 50))
        print(json.dumps({"parts": [system(p, n) for n in (1, 2, 3, 4, 6, 8)],
                          "curve": {str(n): [(lambda s: round(s["total"], 2) if s else None)(system({**p, "area": a}, n)) for a in areas] for n in (1, 2, 4)}, "areas": areas,
                          "cross": {str(k): [crossover({**p, "node": k}, n) for n in (2, 4)] for k in (5, 7, 16, 28)},
                          "moves": [[name, crossover({**p, **kw}, 2)] for name, kw in MOVES],
                          "kgd": [[t, (lambda s: [s["ok"], s["total"], s["waste"]])(system({**p, "cover": t}, 8))] for t in (0, .5, .8, .9, .95, .99, 1)]}))
        return 0
    if "--cross" in flags:
        print(f"拆开以后放在{where}上，一共多少面积起才比一颗便宜")
        table(["工艺", "拆成 2 颗", "拆成 4 颗"], [[f"{k} nm", *(say(crossover({**p, "node": k}, n)) for n in (2, 4))] for k in (5, 7, 16, 28)], "lll")
        return 0
    if "--moves" in flags:
        print(f"{p['node']:g} nm，拆成 2 颗，从多大面积起划算")
        table(["改哪一个输入", "分界"], [[name, say(crossover({**p, **kw}, 2))] for name, kw in MOVES], "ll")
        return 0
    if "--kgd" in flags:
        print(f"{p['node']:g} nm，{p['area']:g} mm² 拆成 8 颗；测试漏掉的坏裸片会被装进去，毁掉整个封装")
        out = []
        for t in (0, .5, .8, .9, .95, .99, 1):
            s = system({**p, "cover": t}, 8)
            out.append([f"{100 * t:g}%", f"{100 * s['ok']:.0f}%", f"{s['total']:.0f}", f"{s['waste']:.0f}"])
        table(["晶圆测试找出几成坏裸片", "装好的封装有几成是好的", "一个好封装，美元", "其中跟着坏封装扔掉的"], out, "rrrr")
        return 0
    print(f"{p['node']:g} nm，一共 {p['area']:g} mm² 逻辑，拆开的放在{where}上；单位美元")
    out, all_n = [], {n: system(p, n) for n in range(1, 9)}
    best = min((s["total"] for s in all_n.values() if s), default=0)
    for n, s in all_n.items():
        if not s:
            out.append([n, "太大", *["-"] * 6, "超过光罩，做不出来"])
            continue
        out.append([n, f"{s['die']:.0f}", f"{100 * s['y']:.0f}%", *(f"{s[k]:.0f}" for k in ("raw", "defects", "pack", "waste", "total")), f"{s['total'] / best:.2f} 倍" if s["total"] > best else "最便宜"])
    table(["颗数", "每颗 mm²", "良率", "造裸片", "赔给坏裸片", "封装", "赔给坏封装", "一个好封装", ""], out, "rrrrrrrrl")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
