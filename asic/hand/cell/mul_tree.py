#!/usr/bin/env python3
"""两种乘法器比得公平吗？两件事各查一遍。

    python3 mul_tree.py waste           三棵加法树里，有没有白放的加法器：某个输入（或者输出）永远是常数，两个输入永远相同，或者永远相反
    python3 mul_tree.py waste --bug     故意放两个白费的进去，应当查得出来
    python3 mul_tree.py waste --one     不找最好的那几棵，两种全加器各搭一棵来查，几秒钟
    python3 mul_tree.py tool            同一个 16 × 16 乘法器交给综合工具，配方、加法器的写法各试一遍，和自己搭的树比

waste 用的是仿真：两万多组输入里，只要见过一次 0、一次 1，它就不是常数；见过一次不同、一次相同，就既不相等也不相反。所以“没有”是证明过的，“有”只是可疑。
tool 只用工具和库里的单元，不认识自己画的那几个；配方是 ../gate/rival.py 里的，全加器的输入是常数时会换回小门。都还没有布线，时序是同一个程序算的。
"""
from __future__ import annotations

import copy
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
RTL = "asic/hand/place/rtl/mul16.sv"
FRONTS = ("", "sklansky", "ks", "booth", "fa", "fa+sklansky", "booth+fa", "booth+sklansky", "fa+rca", "booth+fa+rca")
RECIPES = ("area", "speed", "keep", "A0", "A1", "A2", "A3", "A4", "D0", "D4", "OS", "DS", "MA", "MB")
TARGETS = (1500, 3000, 100000)                                          # ps；最后一个等于不催


# ───────────────────────── 白放的加法器 ─────────────────────────
def adders(m: dict) -> dict[str, tuple[list, list]]:
    """→ {名字: ([输入的线], [输出的线])}。半加器是两个门：hc… 出进位，hs… 出和。"""
    out, c = {}, m["cells"]
    for n, x in c.items():
        k = {p: b[0] for p, b in x["connections"].items() if b}
        if x["type"].endswith(("fa_1", "fan_1")):
            ins = [p for p in k if p in ("A", "B", "CIN", "CI")]
            out[n] = [k[p] for p in ins], [k[p] for p in k if p not in ins]
        elif n.startswith("hc"):
            s = {p: b[0] for p, b in c["hs" + n[2:]]["connections"].items() if b} if "hs" + n[2:] in c else {}
            out[n] = [k["A"], k["B"]], [k["Y"], *([s["Y"]] if s else [])]
    return out


def waste(m: dict, n: int = 20000) -> tuple[int, list[str]]:
    import judge as J
    r, seen, w = random.Random(1), copy.deepcopy(m), adders(m)
    wires = sorted({b for i, o in w.values() for b in (*i, *o)}, key=str)
    seen["ports"]["look"] = {"direction": "output", "bits": wires}
    vec = [(a, b) for a in (0, 1, 0xffff, 0x8000, 0x5555) for b in (0, 1, 0xffff, 0x8000, 0xaaaa)] + [(r.getrandbits(16), r.getrandbits(16)) for _ in range(n)]
    ins = {k: [sum((v[j] >> i & 1) << at for at, v in enumerate(vec)) for i in range(16)] for j, k in enumerate("ab")}
    full = (1 << len(vec)) - 1
    val = dict(zip(wires, J.value(seen, ins, full)["look"]))
    bad = []
    for name, (i, o) in w.items():
        bad += [f"{name} 的{what}永远是 {int(val[b] == full)}" for what, bits in (("一个输入", i), ("一个输出", o)) for b in bits if val[b] in (0, full)]
        bad += [f"{name} 有两个输入永远{'相同' if val[x] == val[y] else '相反'}" for k, x in enumerate(i) for y in i[k + 1:] if val[x] ^ val[y] in (0, full)]
    return len(w), bad


def trees(bug: bool, quick: bool) -> bool:
    import mul
    import mul_layout
    ok = True
    for kind, name in (("fa_1", "库里的 fa_1"), ("fast", "自己画的，快"), ("own", "自己画的，小")):
        if quick and kind == "fast":
            continue
        m = mul.multiplier(kind) if quick else mul_layout.netlist(kind)
        if bug:
            m = copy.deepcopy(m)
            fa = [k for k in m["cells"] if m["cells"][k]["type"].endswith(("fa_1", "fan_1"))]
            m["cells"][fa[20]]["connections"]["A"] = ["0"]
            m["cells"][fa[60]]["connections"]["A"] = list(m["cells"][fa[60]]["connections"]["B"])
        n, bad = waste(m)
        ok &= not bad
        print(f"{'FAIL' if bad else 'PASS'}  {name}：{n} 个加法器，" + (f"{len(bad)} 处白费：" + "；".join(bad[:4]) if bad else "没有一个输入或输出是常数，没有两个输入永远相同或者相反"), flush=True)
    return ok


# ───────────────────────── 工具自己来 ─────────────────────────
def one(job: tuple) -> dict:
    front, recipe, target = job
    sys.path.append(str(HERE.parent / "gate"))
    import rival                                                        # 只借它的配方；文件写在自己的 build/ 里
    rival.OUT = HERE / "build" / "rival"
    m = rival.synth("mul16", [RTL], "mul16", front, recipe, target)
    say = rival.J.check(m, lambda v: {"p": v["a"] * v["b"]}, n=2000)
    return {"how": f"{front or '默认'} {recipe} {target}", "area": rival.C.area(m), "delay": rival.J.timing(m), "cells": len(m["cells"]), "wrong": say}


def tool(jobs: int = 4) -> bool:
    todo = [(f, r, t) for f in FRONTS for r in RECIPES for t in (TARGETS if r not in ("area", "A3", "D4", "MA", "MB") else TARGETS[:1])]
    with ProcessPoolExecutor(jobs) as pool:
        rows = list(pool.map(one, todo))
    (HERE / "build" / "rival" / "rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    wrong = [r for r in rows if r["wrong"]]
    best = sorted((r for r in rows if not any(q["area"] <= r["area"] and q["delay"] <= r["delay"] and (q["area"], q["delay"]) != (r["area"], r["delay"]) for q in rows)), key=lambda r: r["area"])
    print(f"{'PASS' if not wrong else 'FAIL'}  工具综合了 {len(rows)} 次，{len(wrong)} 次算错。没有哪一份比下面这些又小又快：")
    print(f"{'µm²':>7}{'ps':>7}{'单元':>6}  写法、配方、目标")
    for how in dict.fromkeys((round(r["area"]), round(r["delay"])) for r in best):
        r = next(x for x in best if (round(x["area"]), round(x["delay"])) == how)
        print(f"{r['area']:>7.0f}{r['delay']:>7.0f}{r['cells']:>6}  {r['how']}")
    r = min(rows, key=lambda x: x["area"] * x["delay"])
    print(f"面积乘延迟最小：{r['area']:.0f} µm²，{r['delay']:.0f} ps（{r['how']}）")
    return not wrong


if __name__ == "__main__":
    if sys.argv[1:2] == ["waste"]:
        sys.exit(not trees("--bug" in sys.argv, "--one" in sys.argv))
    if sys.argv[1:2] == ["tool"]:
        sys.exit(not tool())
    sys.exit(__doc__)
