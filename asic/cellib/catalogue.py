#!/usr/bin/env python3
"""一套库的单元种类多一些、少一些，有什么差别。

    python3 catalogue.py              三套库各有多少种功能；用它们拼出全部三输入功能，平均要多大（make catalogue）
    python3 catalogue.py --json       给画图的脚本用

三个输入的功能一共 256 种。去掉根本不看某个输入的，再把“只是输入换了次序”的算成一种。
每种用 cheapest.cpp 找最省的拼法（中间结果只用一次），面积除以这套库自己最小的两输入与非门。
这个单位各家不同（IHP 的与非门占 4 格，sky130 的占 3 格），所以三套库之间不能直接比平均数。
要看“种类少”吃多大的亏，就在同一套库里比：只留下 IHP 也有的那些功能，平均数涨多少。
"""
from __future__ import annotations

import json
import subprocess
import sys

from bargain import build
from lib import canon, column, inputs, load, ordinary, outputs, pdks, truth

SITES = {"sky130": 0.46 * 2.72, "ihp": 0.48 * 3.78, "ics55": 0.2 * 1.8}      # 一格的面积（µm²），取自各家工艺 LEF 里的 SITE；ics55 用 9 轨的那一种，core9
SKIP = {"ihp": ("tie", "dly", "ebufn", "einvn", "sighold"), "ics55": ("CLK", "CKGT", "DEL", "G", "TIE", "TBUF", "TINV")}


def menu(key: str, only=None, keep=None) -> tuple[dict, float]:
    """（(输入个数, 功能) → 最小的单元, 一格多大）"""
    out: dict = {}
    for c in load("tt", key, slim=True).values():
        if not ordinary(c) or c["dont_use"] or c["short"].startswith(SKIP.get(key, ())) or (only and c["base"] not in only):
            continue
        n = len(inputs(c))
        if n > 6 or any(p["three_state"] for p in c["pins"].values()):
            continue
        k = (n, canon(truth(c, outputs(c)[0]), n))
        if (keep is None or k in keep) and (k not in out or c["area"] < out[k]["area"]):
            out[k] = c
    return out, SITES[key]


def full_support(n: int = 3) -> list[int]:
    """n 个输入都真的起作用的功能，输入换次序的只留一个。"""
    out = set()
    for t in range(1 << (1 << n)):
        if all((t >> (1 << i)) & ~column(i, n) & ((1 << (1 << n)) - 1) != t & ~column(i, n) for i in range(n)):
            out.add(canon(t, n))
    return sorted(out)


def average(key: str, only=None, most: int = 60, keep=None) -> dict:
    m, one = menu(key, only, keep)
    unit = [round(c["area"] / one) for c in m.values()]
    off = max(abs(c["area"] / one - u) for c, u in zip(m.values(), unit))
    if off > 0.05:                                       # ihp 的 a22oi_1 在 .lib 里写成 10.8486，和版图差 0.02 格；再多就是格子弄错了
        sys.exit(f"{key}：有的单元不是整数格，差 {off:.3f}")
    text = "".join(f"{c['short']} {u} {k[0]} {truth(c, outputs(c)[0]):x}\n" for (k, c), u in zip(m.items(), unit))
    r = subprocess.run([build(), "3", "all", str(most)], input=text, capture_output=True, text=True, check=True)
    cost = {int(a, 16): int(b) for a, b in (t.split() for t in r.stdout.splitlines())}
    want = full_support()
    if any(t not in cost for t in want):
        sys.exit(f"{key}：{most} 格以内有 {sum(t not in cost for t in want)} 种拼不出来")
    nand = next(u for (k, c), u in zip(m.items(), unit) if k == (2, 0b0111))
    single = {k[1] for k in m if k[0] == 3}
    return {"key": key, "cells": len(load("tt", key, slim=True)), "functions": len(m), "nand2": nand * one, "nand2_sites": nand, "by_n": {n: sum(k[0] == n for k in m) for n in range(1, 7)}, "mean": sum(cost[t] for t in want) / len(want) / nand,
            "worst": max(cost[t] for t in want) / nand, "want": len(want), "one": sum(t in single for t in want), "costs": sorted(cost[t] / nand for t in want)}


GROUPS = [("只有 inv、nand2、nor2", ["inv", "nand2", "nor2"]),
          ("加上 nand3、nand4、nor3、nor4", ["inv", "nand2", "nor2", "nand3", "nor3", "nand4", "nor4"]),
          ("再加 a21oi、o21ai、a22oi、o22ai", ["inv", "nand2", "nor2", "nand3", "nor3", "nand4", "nor4", "a21oi", "o21ai", "a22oi", "o22ai"]),
          ("再加 xor2、xnor2、mux2、mux2i", ["inv", "nand2", "nor2", "nand3", "nor3", "nand4", "nor4", "a21oi", "o21ai", "a22oi", "o22ai", "xor2", "xnor2", "mux2", "mux2i"]),
          ("全部普通单元", None)]


def main(argv: list[str]) -> int:
    libs = [average(k) for k in ("sky130", "ics55", "ihp") if pdks.installed(pdks.get(k))]
    few = [{**average("sky130", only), "name": name} for name, only in GROUPS]
    ihp = set(menu("ihp")[0]) if any(r["key"] == "ihp" for r in libs) else None
    fair = [{**average(r["key"], keep=ihp), "all": r["mean"]} for r in libs if ihp and r["key"] != "ihp"]
    if "--json" in argv:
        print(json.dumps({"libs": libs, "few": few, "fair": fair}, ensure_ascii=False))
        return 0
    print(f"三个输入的功能，去掉不看某个输入的、只差输入次序的，剩 {libs[0]['want']} 种。每种找最省的拼法，面积按“几个最小的与非门”算")
    print("  库          单元   普通功能   其中 1 / 2 / 3 / 4 / 5 / 6 输入     一个单元就能做的   平均面积   最大   与非门占几格")
    for r in libs:
        print(f"  {pdks.get(r['key'])['label']:<12}{r['cells']:>4}{r['functions']:>9}      " + " / ".join(f"{r['by_n'][n]:>2}" for n in range(1, 7)) + f"{r['one']:>17}{r['mean']:>14.2f}{r['worst']:>8.1f}{r['nand2_sites']:>10}")
    print("\n同一套 sky130，只许用其中几种：")
    for r in few:
        pad = 34 - sum(2 if ord(ch) > 0x2E80 else 1 for ch in r["name"])
        print(f"  {r['name']}{' ' * pad}{r['functions']:>4} 种功能，平均 {r['mean']:.2f}")
    if fair:
        print(f"\n只留下 IHP 也有的 {len(ihp)} 种功能，单位不变：")
        for r in fair:
            print(f"  {pdks.get(r['key'])['label']:<12}剩 {r['functions']} 种，平均从 {r['all']:.2f} 涨到 {r['mean']:.2f}，大 {100 * (r['mean'] / r['all'] - 1):.0f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
