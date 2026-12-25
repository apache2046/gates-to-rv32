#!/usr/bin/env python3
"""把 three.v 里最慢的那条路照着延迟表一级一级算出来，再和 OpenSTA 对答案。

    python3 hand.py            手算表：建立时间那条路（最慢）
    python3 hand.py hold       手算表：保持时间那条路（最快）
    python3 hand.py --check    两条都算，和 OpenSTA 的报告逐级比较
    python3 hand.py --json     给画图的脚本用

这里没有用到任何时序工具：只有“查表、插值、相加”三件事。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools")]
import libview  # noqa: E402
import pdks  # noqa: E402

P = pdks.get("sky130")
LIB = libview.load(pdks.corner_file(P, "tt"))
PERIOD = 2.0                                   # 时钟周期，ns

# 路上的每一级：实例、单元、从哪个脚进、从哪个脚出、输出往哪边跳、它推着谁（单元、引脚）
SETUP = {"title": "最慢的一条，查建立时间", "check": "setup", "end": ("dfxtp_1", "D"),
         "steps": [("ff_b", "dfxtp_1", "CLK", "Q", "rise", [("nand2_1", "B"), ("xor2_1", "B")]),
                   ("u1", "nand2_1", "B", "Y", "fall", [("nor2_1", "A"), ("dfxtp_1", "D")]),
                   ("u2", "nor2_1", "A", "Y", "rise", [("xor2_1", "A")]),
                   ("u3", "xor2_1", "A", "X", "rise", [("dfxtp_1", "D")])]}
HOLD = {"title": "最快的一条，查保持时间", "check": "hold", "end": ("dfxtp_1", "D"),
        "steps": [("ff_a", "dfxtp_1", "CLK", "Q", "fall", [("nand2_1", "A")]),
                  ("u1", "nand2_1", "A", "Y", "rise", [("nor2_1", "A"), ("dfxtp_1", "D")])]}


def cell(name: str) -> dict:
    return libview.find_cell(LIB, name)[0]


def cap(name: str, pin: str, edge: str) -> float:
    """一个输入脚的电容，pF。上升和下降时略有不同，库里各写了一个。"""
    p = next(p for p in cell(name)["pins"] if p["name"] == pin)
    return p.get(f"{edge}_capacitance") or p["capacitance"]


def arc(name: str, a: str, b: str, before: str, edge: str, pick) -> dict:
    """单元里从 a 到 b 的时序弧。输入往 before 跳，输出往 edge 跳：两边同向的弧叫 positive_unate，反向的叫 negative_unate。"""
    sense = {"positive_unate", "non_unate"} if before == edge else {"negative_unate", "non_unate"}
    arcs = [x for x in cell(name)["arcs"] if x["related_pin"] == a and x["pin"] == b and f"cell_{edge}" in x["tables"]
            and (x["type"] == "rising_edge" or x["sense"] in sense)]
    return pick(arcs, key=lambda x: x["tables"][f"cell_{edge}"]["rows"][2][2])


def constraint(path: dict, edge: str, slew: float) -> float:
    """终点触发器的建立（保持）时间也是一张表：数据的转换时间 × 时钟的转换时间（理想时钟，取 0）。"""
    name, pin = path["end"]
    con = next(x for x in cell(name)["arcs"] if x["pin"] == pin and x["type"].startswith(path["check"]))
    t = con["tables"][f"{edge}_constraint"]
    return libview.lookup(t, 0.0, slew) if "related" in t["var1"] else libview.lookup(t, slew, 0.0)


def walk(path: dict) -> dict:
    pick = max if path["check"] == "setup" else min
    at, slew, rows, before = 0.0, 0.0, [], "rise"      # 理想时钟：0 时刻到，沿是垂直的
    for inst, name, a, b, edge, sinks in path["steps"]:
        load = sum(cap(c, q, edge) for c, q in sinks)
        t = arc(name, a, b, before, edge, pick)["tables"]
        d = libview.lookup(t[f"cell_{edge}"], slew, load)
        out = libview.lookup(t[f"{edge}_transition"], slew, load)
        at += d
        rows.append({"inst": inst, "cell": name, "edge": edge, "slew_in": slew, "load": load, "delay": d, "at": at, "slew_out": out})
        slew, before = out, edge
    margin = constraint(path, rows[-1]["edge"], slew)
    if path["check"] == "setup":
        required, slack = PERIOD - margin, PERIOD - margin - at
    else:
        required, slack = margin, at - margin
    return {**path, "rows": rows, "arrival": at, "margin": margin, "required": required, "slack": slack}


def show(r: dict) -> None:
    ps = lambda v: f"{1000 * v:.1f}"
    print(r["title"])
    print("  单元        输出   输入转换  负载 fF      延迟      累计   输出转换    （时间单位 ps）")
    for q in r["rows"]:
        print(f"  {q['inst']:<5}{q['cell']:<8}{'↑' if q['edge'] == 'rise' else '↓'}{ps(q['slew_in']):>10}{1000 * q['load']:>9.2f}{ps(q['delay']):>10}{ps(q['at']):>10}{ps(q['slew_out']):>10}")
    if r["check"] == "setup":
        print(f"最晚必须到 = 周期 {1000 * PERIOD:.0f} − 建立时间 {ps(r['margin'])} = {ps(r['required'])}")
        print(f"slack = {ps(r['required'])} − {ps(r['arrival'])} = {ps(r['slack'])} ps")
    else:
        print(f"最早可以到 = 0 + 保持时间 {ps(r['margin'])} = {ps(r['required'])}")
        print(f"slack = {ps(r['arrival'])} − （{ps(r['required'])}）= {ps(r['slack'])} ps")


def compare() -> int:
    import sta
    lib = pdks.corner_file(P, "tt")
    out = sta.run("three", [f"read_liberty {lib}", f"read_verilog {HERE / 'three.v'}", "link_design three", f"source {HERE / 'three.sdc'}",
                            "report_checks -path_delay max -format full -fields {slew capacitance} -digits 5", 'puts "────"',
                            "report_checks -path_delay min -format full -fields {slew capacitance} -digits 5"])
    bad = 0
    for path, text in zip((SETUP, HOLD), out.split("────")):
        r = walk(path)
        tool = [(float(s), float(t)) for s, t in re.findall(r"^ +[\d.]+ +([\d.]+) +[\d.]+ +([\d.]+) [v^] \w+/[QYX] ", text, re.M)]
        slack = float(re.search(r"([-\d.]+)\s+slack", text).group(1))
        worst = max(abs(1000 * (q["at"] - t)) for q, (_, t) in zip(r["rows"], tool))
        ok = len(tool) == len(r["rows"]) and worst < 0.1
        print(f"{'PASS' if ok else 'FAIL'}  {r['title']}：{len(tool)} 级的到达时间全都对上，最多差 {worst:.2f} ps。slack 手算 {1000 * r['slack']:.1f}，OpenSTA {1000 * slack:.1f} ps")
        last, own = tool[-1][0], r["rows"][-1]["slew_out"]
        if abs(last - own) > 1e-4:                     # 工具在一根线上只留一个转换时间
            same = constraint(path, r["rows"][-1]["edge"], last)
            ok &= abs(1000 * (PERIOD - same - r["arrival"] - slack)) < 0.1
            print(f"      差在建立时间：{r['rows'][-1]['inst']} 的输出，这条路自己的转换时间是 {1000 * own:.1f} ps，OpenSTA 用的是 {1000 * last:.1f} ps。照 {1000 * last:.1f} 再查一次表，"
                  f"建立时间 {1000 * same:.1f} ps，slack 就{'也是' if ok else '仍然不是'} {1000 * slack:.1f}")
        bad += not ok
    return bad


# ── 把 a、b、c 的每一种变化都真的走一遍 ──
GATES = [("u1", "nand2_1", ("a_q", "b_q"), "n1", lambda a, b: 1 - (a & b)), ("u2", "nor2_1", ("n1", "c_q"), "n2", lambda a, b: 1 - (a | b)),
         ("u3", "xor2_1", ("n2", "b_q"), "d", lambda a, b: a ^ b)]
LOADS = {"a_q": [("nand2_1", "A")], "b_q": [("nand2_1", "B"), ("xor2_1", "B")], "c_q": [("nor2_1", "B")], "n1": [("nor2_1", "A"), ("dfxtp_1", "D")], "n2": [("xor2_1", "A")],
         "d": [("dfxtp_1", "D")]}


def settle(old: tuple, new: tuple) -> list[tuple[float, str, int]]:
    """三只触发器从 old 变成 new，d 上依次发生哪些变化：[(时刻 ns, 是哪个输入脚引起的, 变成几), …]"""
    v = dict(zip(("a_q", "b_q", "c_q"), old))
    for _, _, ins, out, f in GATES:
        v[out] = f(*(v[i] for i in ins))
    todo, moves = [], []
    for n, x in zip(("a_q", "b_q", "c_q"), new):
        if v[n] != x:
            edge = "rise" if x else "fall"
            t = arc("dfxtp_1", "CLK", "Q", "rise", edge, max)["tables"]
            load = sum(cap(c, q, edge) for c, q in LOADS[n])
            todo.append((libview.lookup(t[f"cell_{edge}"], 0.0, load), n, x, libview.lookup(t[f"{edge}_transition"], 0.0, load)))
    while todo:
        todo.sort()
        at, n, x, slew = todo.pop(0)
        if v[n] == x:
            continue
        v[n] = x
        for inst, name, ins, out, f in GATES:
            if n not in ins:
                continue
            y, pin = f(*(v[i] for i in ins)), "AB"[ins.index(n)]
            last = next((q for q in reversed(todo) if q[1] == out), None)
            if last and y != last[2]:                    # 上一次变化还没走出这个门，输入又变回来了：太窄的脉冲出不来
                todo.remove(last)
                moves = moves[:-1] if out == "d" else moves
                continue
            if y == (last[2] if last else v[out]):
                continue
            a, b = ("rise" if x else "fall"), ("rise" if y else "fall")
            t = arc(name, pin, "X" if name == "xor2_1" else "Y", a, b, max)["tables"]
            load = sum(cap(c, q, b) for c, q in LOADS[out])
            todo.append((at + libview.lookup(t[f"cell_{b}"], slew, load), out, y, libview.lookup(t[f"{b}_transition"], slew, load)))
            if out == "d":
                moves.append((todo[-1][0], f"{inst}/{pin}", y))
    return moves


def every() -> int:
    """8 种旧值 × 8 种新值，看 d 最晚在什么时候定下来。"""
    all8 = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
    runs = [(moves[-1][0], old, new, moves) for old in all8 for new in all8 if (moves := settle(old, new))]
    at, old, new, moves = max(runs)
    paper = walk(SETUP)["arrival"]
    print(f"a、b、c 从 8 种旧值变到 8 种新值，全部走一遍：有 {len(runs)} 种会让 d 动")
    print(f"d 最晚在 {1000 * at:.1f} ps 定下来：a b c 从 {''.join(map(str, old))} 变成 {''.join(map(str, new))}，d 先后变了 {len(moves)} 次")
    late = [r for r in runs if any(p == "u3/A" and y == 1 and o[1] == 0 and n[1] == 1 for (_, p, y), o, n in [(m, r[1], r[2]) for m in r[3]])]
    print(f"报告里最慢的那条路要 {1000 * paper:.1f} ps。b 升上去、最后让 d 升上去的，64 种变化里有 {len(late)} 种")
    return 0 if at < paper and not late else 1


def main(argv: list[str]) -> int:
    if "--check" in argv:
        return compare()
    if "every" in argv:
        return every()
    if "--json" in argv:
        print(json.dumps({"period": PERIOD, "setup": walk(SETUP), "hold": walk(HOLD)}, ensure_ascii=False))
        return 0
    show(walk(HOLD if "hold" in argv else SETUP))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
