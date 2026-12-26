"""对半分：下一表量哪里，才能让嫌疑一下子少掉最多？程序来玩，和另外两种量法比。

    python3 halve.py --board count4                 第一表量哪里最好；三种量法平均各要几表
    python3 halve.py --board count4 --n 3           照最好的量法查 3 号板，一表一行
一次读数把嫌疑分成几堆：读数一样的在一堆。分得越匀，剩下的越少。衡量它的数叫信息量，单位是比特：
嫌疑减掉一半是 1 比特，减到四分之一是 2 比特。剩下不超过三个嫌疑，就不量了，拿放大镜和烙铁去看。
"""
import math

import atlas
import board
import pick
from first import say
from show import answer, given, option, order, table


def piles(rows, who, col, name):
    """照第 col 个读数，把嫌疑 who 分成几堆。排好序，相邻两个在表上分得开，就从那里切开。"""
    who = sorted(who, key=lambda k: rows[k][col])
    out = [[who[0]]]
    for a, b in zip(who, who[1:]):
        if atlas.same(rows[a][col], rows[b][col], name):
            out[-1].append(b)
        else:
            out.append([b])
    return out


FEW = 3


def bits(sizes):
    """分成这几堆，平均得到多少比特。"""
    n = sum(sizes)
    return math.log2(n) - sum(s * math.log2(s) for s in sizes) / n


def best(rows, who, names, skip=()):
    """信息量最大的那一表：(比特, 第几个读数)。一样多的取次序在前的。"""
    top = (0.0, None)
    for c, name in enumerate(names):
        if c not in skip:
            b = bits([len(p) for p in piles(rows, who, c, name)])
            if b > top[0] + 1e-9:
                top = (b, c)
    return top


def tree(rows, who, names, depth, out):
    """照最好的量法一直量下去：out[k] 是第 k 种毛病用了几表。"""
    c = best(rows, who, names)[1] if len(who) > FEW else None
    if c is None:
        for k in who:
            out[k] = depth
        return
    for p in piles(rows, who, c, names[c]):
        tree(rows, p, names, depth + 1, out)


def fixed(rows, who, names, line):
    """照定好的次序量：line(k) 给出查第 k 种毛病时的次序。没有用处的读数（分不开嫌疑的）也算一表：量之前并不知道。"""
    out = {}
    for truth in who:
        left, n = set(who), 0
        for c in line(truth):
            if len(left) <= FEW or twins(rows, left, names):
                break
            n += 1
            left = {k for k in left if atlas.same(rows[k][c], rows[truth][c], names[c])}
        out[truth] = n
    return out


_twins = {}


def twins(rows, left, names):
    """剩下的嫌疑，每一个读数都一样，再量也分不开了。"""
    key = frozenset(left)
    if key not in _twins:
        first = rows[min(left)]
        _twins[key] = all(all(atlas.same(rows[k][c], first[c], n) for c, n in enumerate(names)) for k in left)
    return _twins[key]


def one_by_one(names):
    """从第一个零件查起：通电以后，照位号一只脚一只脚量过去；完了再换别的情形。"""
    def key(c):
        when, what = names[c].rsplit(" ", 1)
        return ("通电" not in when, " V" not in when, when, order(what))
    line = sorted(range(len(names)), key=key)
    return lambda truth: line


def from_symptom(b, rows, good, names):
    """从症状查起：先看灯和电流；哪一盏不对，就从它开始，沿着线一步一步往回量。"""
    where = {n: c for c, n in enumerate(names)}
    look = [c for c, n in enumerate(names) if " 灯 " in n or n.endswith(" I")]

    def line(truth):
        wrong = next((c for c in look if not atlas.same(rows[truth][c], good[c], names[c])), None)
        if wrong is None:
            return look + [c for c in range(len(names)) if c not in look]
        when, last = names[wrong].rsplit(" ", 1)
        when = when.replace(" 灯", "")
        start = last if last in b.parts else sorted(b.parts, key=order)[0]
        far, todo = {start: 0}, [start]
        for ref in todo:                                                     # 一圈一圈往外：和它有线相连的零件
            for net in b.parts[ref].pins.values():
                if net not in ("GND", "+3V3"):
                    for pin in b.nets[net]:
                        r = pin.split(".")[0]
                        if r not in far:
                            far[r] = far[ref] + 1
                            todo.append(r)
        seen = look[:look.index(wrong) + 1]
        pins = sorted((f"{r}.{n}" for r in b.parts for n in b.parts[r].pins), key=lambda p: (far.get(p.split(".")[0], 99), order(p)))
        rest = [where[f"{when} V {p}"] for p in pins if f"{when} V {p}" in where]
        return seen + rest + [c for c in range(len(names)) if c not in seen and c not in rest]
    return line


def mean(d):
    return sum(d.values()) / len(d)


def main():
    name = given("board", "count4")
    a, b = atlas.load(name), board.load(name)
    names, good = a["names"], a["good"]
    # 量不出来的不算（少了一只去耦电容，万用表看不见）：和好的板子每个读数都一样的，先拿掉
    who = [k for k, r in enumerate(a["rows"]) if not all(atlas.same(x, y, n) for x, y, n in zip(r, good, names))]
    if given("n"):
        truth, left, n = pick.which(b, a["faults"], int(option("n", 1))), who, 0
        rows = []
        while len(left) > FEW:
            bit, c = best(a["rows"], left, names)
            if c is None:
                break
            left = next(p for p in piles(a["rows"], left, c, names[c]) if truth in p)
            n += 1
            rows.append((n, names[c], say(names[c], a["rows"][truth][c]), say(names[c], good[c]), len(left)))
        if not answer({"steps": rows, "left": [a["faults"][k]["say"] for k in left]}):
            table(("第几表", "量什么", "读到", "好的板子上是", "还剩几个嫌疑"), rows, left=(1,))
            print("  剩下的：" + "；".join(a["faults"][k]["say"] for k in left))
        return
    first = sorted(((bits([len(p) for p in piles(a["rows"], who, c, n)]), -c) for c, n in enumerate(names)), reverse=True)
    out = {}
    tree(a["rows"], who, names, 0, out)
    ways = [("每一表都挑信息量最大的", out),
            ("从症状查起，沿着线往回量", fixed(a["rows"], who, names, from_symptom(b, a["rows"], good, names))),
            ("从第一个零件查起", fixed(a["rows"], who, names, one_by_one(names)))]
    tops = [(names[-c], x, sorted((len(p) for p in piles(a["rows"], who, -c, names[-c])), reverse=True)) for x, c in first[:5]]
    if answer({"all": len(a["rows"]), "seen": len(who), "first": tops, "ways": [[n, mean(w), max(w.values()), list(w.values())] for n, w in ways]}):
        return
    print(f"  {len(a['rows'])} 种毛病，{len(who)} 种用万用表和眼睛看得出来")
    table(("第一表量什么最好", "比特", "嫌疑分成几堆，每堆几个"), [(n, f"{x:.2f}", " ".join(map(str, s))) for n, x, s in tops], left=(0, 2))
    table(("量法", "平均几表", "最多几表"), [(n, f"{mean(w):.1f}", max(w.values())) for n, w in ways])


if __name__ == "__main__":
    main()
