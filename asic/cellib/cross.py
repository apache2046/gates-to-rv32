#!/usr/bin/env python3
"""库里的一个单元，和自己拼的同一种功能：推多重的负载时，谁更快。

    python3 cross.py                 十三对放在一起：三种负载下各多少 ps，从几 fF 起换边（make load）
    python3 cross.py and3b_1         只看一个，大号也放进来（make load C=and3b_1）
    python3 cross.py --json          给画图的脚本用

前十对的拼法是 bargain.py 穷举出来的最省的那一种，后三对是正文里比过的。每一对都先核对真值表。
负载只看到两边都允许的地方：.lib 给每个输出写了 max_capacitance，再重就不许推了。
延迟和 mini.py 一样查表：输入边沿 50 ps，取最慢的输入、较慢的边沿，没有算连线。
"""
from __future__ import annotations

import json
import re
import sys

from lib import load, outputs
from mini import Mini

OWN = {
    "xor3_1": "y = xnor2_1(a, o21ai_1(b, c, nand2_1(b, c)))",
    "xnor3_1": "y = xnor2_1(a, a21oi_1(b, c, nor2_1(b, c)))",
    "a21bo_1": "y = nand2_1(c, nand2_1(a, b))",
    "o21ba_1": "y = nor2_1(c, nor2_1(a, b))",
    "nand4bb_1": "y = nand3_1(c, d, nor2_1(a, b))",
    "nor4bb_1": "y = nor3_1(a, b, nand2_1(c, d))",
    "or4b_1": "y = nand2_1(d, nor3_1(a, b, c))",
    "or3b_1": "y = nand2_1(c, nor2_1(a, b))",
    "and3b_1": "y = nor2_1(a, nand2_1(b, c))",
    "and4b_1": "y = nor2_1(a, nand3_1(b, c, d))",
    "or4_1": "y = nand2_1(nor2_1(a, b), nor2_1(c, d))",
    "a21oi_1": "n = nand2_1(a, b); m = inv_1(n); y = nor2_1(m, c)",
    "fa_1": "p = xor2_1(a, b); y1 = xor2_1(p, c); y0 = maj3_1(a, b, c)",
}
SMALLER = list(OWN)[:10]                 # 拼出来比库里小的十种
AT = (5, 20, 60)


def pair(name: str, L: dict) -> tuple[Mini, Mini]:
    n, y = len(L[name]["pins"]) - len(outputs(L[name])), outputs(L[name])
    a = Mini(f"{'y' if len(y) == 1 else 'y0, y1'} = {name}({', '.join('abcdef'[:n])})", L)
    b = Mini(OWN[name], L)
    if a.ins != b.ins or a.truth() != b.truth():
        sys.exit(f"FAIL  {name}：拼出来的功能不一样")
    return a, b


def limit(m: Mini) -> float:
    """输出最多允许推多少 fF。"""
    return min(1000 * c["pins"][p]["max_cap"] for c, ys, _ in m.cells for p, w in zip(outputs(c), ys) if w in m.outs)


def cross(a: Mini, b: Mini) -> tuple[bool, float | None, float]:
    """（轻负载时是不是拼的快, 从几 fF 起换边, 看到几 fF 为止）"""
    top = min(limit(a), limit(b))
    own = b.delay(out_load=2) < a.delay(out_load=2)
    q = 2.0
    while q <= top:
        if (b.delay(out_load=q) < a.delay(out_load=q)) != own:
            return own, q, top
        q += 0.5
    return own, None, top


def last(m: Mini) -> str:
    return " ".join(dict.fromkeys(c["short"] for c, ys, _ in m.cells if set(ys) & set(m.outs)))


def table(names: list[str], L: dict) -> list[dict]:
    out = []
    for n in names:
        a, b = pair(n, L)
        own, x, top = cross(a, b)
        xs = [q for q in range(10, 101, 10) if q <= top]
        hi = min(top, 100.0)
        slope = [(m.delay(out_load=hi) - m.delay(out_load=hi / 2)) / (hi / 2) for m in (a, b)]
        out.append({"cell": n, "sites": [a.area(), b.area()], "own_first": own, "cross": x, "top": top, "at": {str(q): [a.delay(out_load=q), b.delay(out_load=q)] for q in AT if q <= top},
                    "xs": xs, "lib": [a.delay(out_load=q) for q in xs], "own": [b.delay(out_load=q) for q in xs], "last": last(b), "slope": slope})
    return out


def sizes(name: str, L: dict) -> list[tuple[str, Mini]]:
    """同一种功能的各种大小：库里的 1、2、4 号，和把最后一个单元换成 1、2、4 号的拼法。"""
    a, base = pair(name, L)[0], name.rsplit("_", 1)[0]
    out = [(f"{base}_{d}", Mini(f"{', '.join(a.outs)} = {base}_{d}({', '.join(a.ins)})", L)) for d in (1, 2, 4) if f"{base}_{d}" in L]
    end = re.search(r"\by = (\w+)_1\(", OWN[name])
    if end:
        out += [(f"拼的，最后是 {end[1]}_{d}", Mini(re.sub(r"\by = \w+?_1\(", f"y = {end[1]}_{d}(", OWN[name]), L)) for d in (1, 2, 4) if f"{end[1]}_{d}" in L]
    else:
        out.append(("拼的", pair(name, L)[1]))
    return out


def main(argv: list[str]) -> int:
    L = load()
    names = [a for a in argv if not a.startswith("-")]
    for n in names:
        if n not in OWN:
            sys.exit(f"没有存 {n} 的拼法；有的是：{' '.join(OWN)}")
    if "--json" in argv:
        print(json.dumps(table(names or list(OWN), L)))
        return 0
    if names:
        for n in names:
            some, xs = sizes(n, L), (5, 10, 20, 30, 60, 100)
            print(f"{n}　　拼法：{OWN[n]}　　最慢的延迟，ps")
            print("                              格   " + "".join(f"{q:>4} fF" for q in xs))
            for t, m in some:
                pad = 28 - sum(2 if ord(ch) > 0x2E80 else 1 for ch in t)
                top = limit(m)
                print(f"  {t}{' ' * pad}{m.area():>4}   " + "".join(f"{m.delay(out_load=q):>7.0f}" if q <= top else "      -" for q in xs))
            two = {t.rsplit("_", 1)[0]: m for t, m in some if t.endswith("_2")}
            one = {t.rsplit("_", 1)[0]: m for t, m in some if t.endswith("_1")}
            for zh, q in (("1", one), ("2", two)):
                if len(q) == 2:
                    own, x, _ = cross(*q.values())
                    print(f"最后一级都是 {zh} 号：" + (f"{x:g} fF 以下{'拼的' if own else '库单元'}快，再重就反过来" if x else f"{'拼的' if own else '库单元'}一直快"))
        return 0
    print("最慢的延迟（ps）：库单元 / 拼的。负载是输出推的电容")
    print("  单元        格        5 fF        20 fF         60 fF     谁更快                      每多 1 fF 多花 ps   拼的最后一级")
    for r in table(list(OWN), L):
        who = ("拼的", "库单元") if r["own_first"] else ("库单元", "拼的")
        text = f"{r['cross']:g} fF 以下{who[0]}，以上{who[1]}" if r["cross"] else f"到 {r['top']:.0f} fF 一直是{who[0]}"
        pad = 28 - sum(2 if ord(ch) > 0x2E80 else 1 for ch in text)
        print(f"  {r['cell']:<10}{r['sites'][0]:>2} / {r['sites'][1]:<3}" + "".join(f"{r['at'][str(q)][0]:>6.0f} / {r['at'][str(q)][1]:<5.0f}" if str(q) in r["at"] else "    不许推    " for q in AT)
              + f"  {text}{' ' * pad}{r['slope'][0]:>6.1f} / {r['slope'][1]:<8.1f}{r['last']}")
    print(f"PASS  {len(OWN)} 对的功能都相同")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
