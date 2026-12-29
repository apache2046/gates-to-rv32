#!/usr/bin/env python3
"""把跑完的版图里要用的数收进 data/：网页上的表和图从那里取，没有装版图工具的人也看得到。

    python3 collect.py sizes                      几份网表各多少单元、每格几只脚
    python3 collect.py order                      读口 1 的第一级，每个字的搭档隔着几个字（三份 RTL 综合出来的网表）
    python3 collect.py rounds 名字=版图 …          布线器每一轮以后还剩多少处冲突（从 run.log 里抄）
    python3 collect.py layout 名字=版图=说明 …      寄存器堆的一个版图：面积、线长、三个工艺角的时序、功耗（先跑过 rf_power.py）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "lib"), str(HERE)]
import store  # noqa: E402

DATA = HERE / "data"


def put(kind: str, new: dict) -> None:
    f = DATA / f"{kind}.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    d |= {k: store.short(v) for k, v in new.items()}
    f.write_text("{\n" + ",\n".join(f"{json.dumps(k)}:{json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in d.items()) + "\n}\n", encoding="utf-8")
    print(f"data/{kind}.json：{'、'.join(d)}")


def sizes() -> dict:
    import cellnet as C
    import circuits
    out = {}
    for n in circuits.MAKE:
        m = circuits.get(n)
        out[n] = {"cells": len(m["cells"]), "area": C.area(m), "pins": sum(len(c["connections"]) for c in m["cells"].values()) / (C.area(m) / 1.2512)}
    return out


def order(name: str) -> list[list[int]]:
    """→ far[位][字 − 1]：读口 1 的第一级里，和这个字进同一个门的字，最远的隔几个字。独占一个门是 0。"""
    import rf_tool
    m = rf_tool.netlist(name)
    drv = {c["connections"][p][0]: c for c in m["cells"].values() for p in ("X", "Y", "Q", "HI", "LO") if p in c["connections"]}
    port = {b: n for n, p in m["ports"].items() if p["direction"] == "input" for b in p["bits"]}
    bits = {}                                                          # 存储门输出的线 → （字，位）
    for i, c in m["cells"].items():
        a = re.search(r"g_word\[(\d+)\]\.g_aoi\.g_bit\[(\d+)\]\.u_[qn]$", i)
        if a:
            bits[c["connections"]["Y"][0]] = (int(a[1]), int(a[2]))
    latch = {c["connections"]["Q"][0] for c in m["cells"].values() if "dlxtp" in c["type"]}
    for n, x in m["netnames"].items():                                 # 用库里的锁存器存：线名是 g_word[字].q
        if a := re.match(r"g_word\[(\d+)\]\.q$", n):
            bits |= {b: (int(a[1]), k) for k, b in enumerate(x["bits"]) if b in latch}
    ins = lambda c: [b for p, (b, *_) in c["connections"].items() if p not in ("X", "Y", "Q", "HI", "LO")]      # noqa: E731

    def data(b):
        """顺着缓冲器、反相器往回找，是不是某一位存的值。"""
        while b not in bits and b in drv and len(ins(drv[b])) == 1:
            b = ins(drv[b])[0]
        return bits.get(b)

    def reads(b, seen) -> set:
        """这根线是从哪个读地址来的。"""
        if b in port:
            return {port[b]}
        if b in seen or b not in drv or b in bits:
            return set()
        seen.add(b)
        return set().union(*(reads(x, seen) for x in ins(drv[b])))
    far = [[0] * 31 for _ in range(32)]
    for i, c in m["cells"].items():
        if re.search(r"\.u_[qn]$", i) or "dlxtp" in c["type"]:
            continue
        hit = {data(b) for b in ins(c)} - {None}
        sel = set().union(*(reads(b, set()) for b in ins(c) if not data(b)), set())
        if hit and sel == {"raddr1"} and len({b for _, b in hit}) == 1:
            w = sorted(x for x, _ in hit)
            for x, b in hit:
                far[b][x - 1] = max(x - w[0], w[-1] - x)
    return far


def rounds(name: str) -> list[int]:
    import pnr
    return [int(x) for x in re.findall(r"Completing 100% with (\d+) violations", (pnr.OUT / name / "run.log").read_text(encoding="utf-8"))]


def layout(name: str, zh: str) -> dict:
    import pnr
    import rf_time
    d = pnr.OUT / name
    r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    ask = re.search(r"_u(\d+)_t", name)                                 # 一开始要的填充；工具修完时序会再满几个百分点
    out = {"zh": zh, "name": name, "ask": int(ask[1]) / 100 if ask else r["util"], **{k: r[k] for k in ("cells", "cell_area", "core", "util", "wire", "vias", "drc", "width", "height")}, "t": {c: {k: v for k, v in rf_time.measure(name, c).items() if k not in ("name", "corner")} for c in ("tt", "ss", "ff")}}
    if (d / "power.json").exists():
        out["power"] = json.loads((d / "power.json").read_text(encoding="utf-8"))
    return out


if __name__ == "__main__":
    what, args = sys.argv[1], [a.split("=") for a in sys.argv[2:]]
    if what == "sizes":
        put("sizes", sizes())
    elif what == "order":
        put("order", {n: order(n) for n in ("one", "aoi", "ord")})
    elif what == "rounds":
        put("rounds", {k: rounds(v) for k, v in args})
    else:
        put("rf_best", {k: layout(v, zh) for k, v, zh in args})
