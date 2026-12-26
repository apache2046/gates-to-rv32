#!/usr/bin/env python3
"""把 n 颗存储裸片叠在一颗逻辑裸片上：有多高，超不超过允许的高度，最底下比冷却水热多少。

    python3 stack.py                     8、12、16、20 层，微凸点和混合键合各算一遍
    python3 stack.py die=40 limit=720    换每层的厚度、换高度上限
    python3 stack.py --parts             16 层时，热阻各在哪里
    python3 stack.py --nowire            忘了每层裸片自己的布线层，会得出什么错误的结论
    python3 stack.py --json              4 到 24 层，给页面上的图用

热只往上走，水平方向处处一样，所以是一串热阻相加：每一层上面流过的热，是它和它下面所有层发的热之和。
每颗裸片朝下，发热的晶体管在它的下表面，挨着自己的布线层；下面是连接层，再下面是下一颗裸片。
"""
from __future__ import annotations

import json
import sys

from common import inputs, table

ZH = {"bump": "微凸点", "hybrid": "混合键合"}


def height(p: dict, joint: str, n: int | None = None) -> float:
    """底下的逻辑裸片加上 n 层存储裸片和 n 层连接，µm。"""
    return p["base"] + (p["n"] if n is None else n) * (p["die"] + p[joint])


def ladder(p: dict, joint: str, n: int | None = None) -> list[tuple[str, float, float]]:
    """从冷却水往下数：[(哪一段, 流过多少瓦, 热阻 K/W)]。温差就是两个数相乘，再全加起来。"""
    n = p["n"] if n is None else n
    a, one = p["area"], p["pdram"] / n                                          # mm²，每层存储裸片发多少瓦
    si = lambda um: um / 1000 / (p["ksi"] * 1e-3 * a)                           # noqa: E731    硅：厚度（µm）换成 K/W
    out = [("顶面到冷却水", p["pbase"] + p["pdram"], 1 / (p["h"] * a * 1e-6))]
    rest = p["limit"] - height(p, joint, n)
    if rest > 0:
        out.append(("最上面加厚的硅", p["pbase"] + p["pdram"], si(rest)))
    for k in range(n, 0, -1):                                                   # 第 k 层，从上往下
        below = p["pbase"] + (k - 1) * one                                      # 它下面的全部
        out += [("存储裸片的硅", below + one, si(p["die"] - p["wiring"])),
                ("存储裸片的布线层", below, p["wiring"] / 1000 / (p["kwiring"] * 1e-3 * a)),
                ("连接层", below, p["r" + joint] / a)]
    out.append(("逻辑裸片的硅", p["pbase"], si(p["base"])))
    return out


def rise(p: dict, joint: str, n: int | None = None) -> float:
    """最底下比冷却水热多少 K。"""
    return sum(w * r for _, w, r in ladder(p, joint, n))


def inside(p: dict, joint: str, n: int | None = None) -> float:
    """只算这一摞自己造成的那一部分（去掉顶面到冷却水）。"""
    return sum(w * r for name, w, r in ladder(p, joint, n) if name != "顶面到冷却水")


def main(argv: list[str]) -> int:
    flags = {a for a in argv if a.startswith("--")}
    p = inputs("stack", [a for a in argv if a not in flags])
    if "--json" in flags:
        ns = list(range(4, 25, 2))
        print(json.dumps({"n": ns, "limit": p["limit"], **{j: {"high": [round(height(p, j, n), 1) for n in ns], "hot": [round(rise(p, j, n), 2) for n in ns]} for j in ZH}}))
        return 0
    if "--nowire" in flags:
        q = {**p, "wiring": 0}
        for name, x in (("算上布线层", p), ("忘了布线层", q)):
            b, h = inside(x, "bump"), inside(x, "hybrid")
            print(f"{name}：{x['n']} 层，这一摞自己造成的温差从 {b:.1f} 降到 {h:.1f} K，混合键合少 {100 * (1 - h / b):.0f}%")
        return 0
    if "--parts" in flags:
        rows, names = [], list(dict.fromkeys(name for j in ZH for name, _, _ in ladder(p, j)))
        for name in names:
            rows.append([name, *(f"{sum(w * r for m, w, r in ladder(p, j) if m == name):.1f}" for j in ZH)])
        rows.append(["合计", *(f"{rise(p, j):.1f}" for j in ZH)])
        table([f"{p['n']} 层，温差 K", *ZH.values()], rows, "l")
        return 0
    print(f"底下 {p['base']:g} µm，每层 {p['die']:g} µm，连接层 {p['bump']:g} µm（微凸点）或 {p['hybrid']:g} µm（混合键合），上限 {p['limit']:g} µm；一共 {p['pbase'] + p['pdram']:g} W")
    rows = []
    for n in sorted({8, 12, 16, 20, p["n"]}):
        for j in ZH:
            h = height(p, j, n)
            rows.append([n, ZH[j], f"{h:.0f}", f"还剩 {p['limit'] - h:.0f}" if h <= p["limit"] else f"超出 {h - p['limit']:.0f}", f"{rise(p, j, n):.1f}", f"{inside(p, j, n):.1f}"])
    table(["层数", "连接", "高 µm", "离上限 µm", "底下比冷却水热 K", "其中这一摞自己 K"], rows, "rl")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
