"""故障仿真：一条一条地假设“这根线坏了”，看一组输入能不能在输出上看出来。

    python3 py/fsim.py build/mux2.json --table            小电路：故障 × 输入的整张表
    python3 py/fsim.py build/alu4.json --all              全部输入都试一遍（输入不多时）
    python3 py/fsim.py build/exu.json --random 4096       随机输入，报告覆盖率怎样随组数增长
    python3 py/fsim.py build/alu4.json --tests t.txt      用文件里的输入，一行一组，次序和输入引脚一致
选项 --missed 10 列出没测出来的故障；--seed N 换一组随机数；--json F 把结果存成文件。
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from heapq import heappop, heappush
from typing import NamedTuple

from netlist import GENERIC, Netlist


class Fault(NamedTuple):
    """net 这根线固定为 v。gate = -1 时坏的是整根线；否则只坏通到第 gate 个门第 pin 个引脚的那一段。"""
    net: int
    gate: int
    pin: int
    v: int


# ───────────────────────── 故障清单 ─────────────────────────
def all_faults(nl: Netlist) -> list[Fault]:
    """每根线两个故障；一根线分给几个门时，通到每个门的那一段再各算两个。"""
    out = []
    watched = set(nl.observe)
    for n in range(2, len(nl.name)):
        if n in nl.clocks or n in nl.inner or not (nl.loads[n] or n in watched):
            continue
        out += [Fault(n, -1, 0, v) for v in (0, 1)]
        if len(nl.loads[n]) + (n in watched) > 1:
            out += [Fault(n, g, k, v) for g, k in nl.loads[n] for v in (0, 1)]
    return out


def fault_name(nl: Netlist, f: Fault) -> str:
    """n34/0：整根线 n34 固定为 0。g18.A1/0：只有 g18 的引脚 A1 固定为 0（手写的小电路里没有门的名字，写成 sel→u/0）。"""
    if f.gate < 0:
        return f"{nl.name[f.net]}/{f.v}"
    if nl.gtype[f.gate] in GENERIC:
        return f"{nl.name[f.net]}→{nl.name[nl.out[f.gate]]}/{f.v}"
    return f"{nl.gname[f.gate]}.{nl.pins[f.gate][f.pin]}/{f.v}"


def collapse(nl: Netlist, faults: list[Fault]) -> dict[Fault, Fault]:
    """等价合并：对一个门来说后果完全一样的故障，测试也完全一样，只留一个代表。返回 故障 → 代表。"""
    root = {f: f for f in faults}

    def find(f: Fault) -> Fault:
        while root[f] != f:
            f = root[f]
        return f

    for g, pins in enumerate(nl.ins):
        rows = 1 << len(pins)                                   # 真值表的行数，一行占一位
        full = (1 << rows) - 1
        cols = [sum(1 << r for r in range(rows) if r >> k & 1) for k in range(len(pins))]
        seen = {0: Fault(nl.out[g], -1, 0, 0), full: Fault(nl.out[g], -1, 0, 1)}
        for k, n in enumerate(pins):
            for v in (0, 1):
                f = Fault(n, g, k, v) if Fault(n, g, k, v) in root else Fault(n, -1, 0, v)
                if f not in root:
                    continue
                args = list(cols)
                args[k] = full * v
                table = nl.fn[g](*args) & full                  # 坏了之后，这个门的真值表
                if seen.setdefault(table, f) in root:
                    root[find(f)] = find(seen[table])
    return {f: find(f) for f in faults}


# ───────────────────────── 核心：一个故障，很多组输入 ─────────────────────────
def effects(nl: Netlist, good: list[int], f: Fault, mask: int) -> dict[int, int]:
    """故障 f 让哪些线变得和正常不一样，变成了什么。good 是每根线正常的值。"""
    forced = mask if f.v else 0
    bad: dict[int, int] = {}                                    # 只记和正常不一样的线
    if good[f.net] == forced:
        return bad                                              # 这根线本来就是这个值：故障没有被激活
    todo: list[int] = []                                        # 要重算的门，编号小的先算
    if f.gate < 0:
        bad[f.net] = forced
        todo = sorted({g for g, _ in nl.loads[f.net]})
    else:
        todo = [f.gate]
    queued = set(todo)
    while todo:
        g = heappop(todo)
        args = [bad.get(n, good[n]) for n in nl.ins[g]]
        if g == f.gate:
            args[f.pin] = forced
        new, out = nl.fn[g](*args) & mask, nl.out[g]
        if new == good[out]:
            continue                                            # 坏的影响到这里被挡住了
        bad[out] = new
        for h, _ in nl.loads[out]:
            if h not in queued:
                queued.add(h)
                heappush(todo, h)
    return bad


def detect(nl: Netlist, good: list[int], f: Fault, mask: int) -> int:
    """返回一个整数：第 k 位是 1，表示第 k 组输入能在某个输出上看出故障 f。"""
    bad, seen = effects(nl, good, f, mask), 0
    for n in nl.observe:
        if n in bad:
            seen |= bad[n] ^ good[n]
    return seen


def slow(nl: Netlist, good: list[int], f: Fault, mask: int) -> int:
    """过渡故障：这根线变得太慢，来不及离开旧值 f.v。
    比固定型故障多一个条件：上一组输入里它正好是旧值，这一组才有“变化”可言。"""
    was = (good[f.net] if f.v else ~good[f.net] & mask) << 1
    return detect(nl, good, f, mask) & was


# ───────────────────────── 一批故障 × 很多组输入 ─────────────────────────
def pack(vectors: list[int], width: int) -> list[int]:
    """vectors[k] 的第 i 位是第 k 组输入里第 i 根线的值 → 转置成“一根线一个长整数”。"""
    text = [format(v, f"0{width}b") for v in reversed(vectors)]
    return [int("".join(t[width - 1 - i] for t in text), 2) for i in range(width)]


def first_hits(nl: Netlist, faults: list[Fault], vectors: list[int], block: int = 1024, tick=None) -> dict[Fault, int]:
    """每个故障最早被第几组输入看出来（从 0 数）。看出来的就不再仿真它，这叫故障丢弃。"""
    hit: dict[Fault, int] = {}
    left = list(faults)
    width = len(nl.sources)
    for start in range(0, len(vectors), block):
        part = vectors[start:start + block]
        mask = (1 << len(part)) - 1
        good = nl.simulate(pack(part, width), mask)
        still = []
        for f in left:
            seen = detect(nl, good, f, mask)
            if seen:
                hit[f] = start + (seen & -seen).bit_length() - 1        # 最低的那个 1 在第几位
            else:
                still.append(f)
        left = still
        if tick:
            tick(start + len(part), len(left))
        if not left:
            break
    return hit


def random_vectors(nl: Netlist, n: int, seed: int = 1) -> list[int]:
    rng = random.Random(seed)
    return [rng.getrandbits(len(nl.sources)) for _ in range(n)]


# ───────────────────────── 命令行 ─────────────────────────
def bits_text(nl: Netlist, vec: int) -> str:
    return " ".join(f"{nm}={vec >> i & 1}" for i, nm in enumerate(nl.src_name))


def show_table(nl: Netlist, faults: list[Fault], root: dict[Fault, Fault]) -> None:
    n = len(nl.sources)
    order = [int(format(k, f"0{n}b")[::-1], 2) for k in range(1 << n)]              # 第一个输入当最高位，和真值表的写法一致
    mask = (1 << len(order)) - 1
    good = nl.simulate(pack(order, n), mask)
    print(f"{''.join(nl.src_name) if all(len(s) == 1 for s in nl.src_name) else ' '.join(nl.src_name)} =".rjust(24)
          + " " + " ".join(format(k, f"0{n}b") for k in range(1 << n)))
    for rep in dict.fromkeys(root.values()):
        seen = detect(nl, good, rep, mask)
        same = [fault_name(nl, f) for f in faults if root[f] == rep]
        print(f"{'  '.join(same):>24} " + " ".join(("×" if seen >> k & 1 else "·").center(n) for k in range(len(order))))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("netlist")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--random", type=int, default=0)
    ap.add_argument("--tests")
    ap.add_argument("--slow", metavar="F", help="把 F 里的输入一组接一组全速加上去，固定型故障和过渡故障各测出多少")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--missed", type=int, default=0)
    ap.add_argument("--json")
    a = ap.parse_args()
    nl = Netlist(a.netlist)
    faults = all_faults(nl)
    root = collapse(nl, faults)
    reps = list(dict.fromkeys(root.values()))
    print(f"{nl.top}：{len(nl.fn)} 个门，{len(faults) // 2} 处可能坏的地方，{len(faults)} 个故障；等价的并在一起是 {len(reps)} 类")
    if a.table:
        show_table(nl, faults, root)
        return 0
    n = len(nl.sources)
    if a.slow:
        vectors = [int(t.split()[0][::-1], 2) for t in open(a.slow, encoding="utf-8") if t.strip() and not t.startswith("#")]
        mask = (1 << len(vectors)) - 1
        good = nl.simulate(pack(vectors, n), mask)
        for what, look in (("固定型故障", detect), ("过渡故障", slow)):
            got = sum(1 for f in faults if look(nl, good, f, mask))
            print(f"  {what}：{len(vectors)} 组输入测出 {got:,} / {len(faults):,}，{100 * got / len(faults):.2f}%")
        return 0
    if a.all:
        vectors = [int(format(k, f"0{n}b")[::-1], 2) for k in range(1 << n)]
    elif a.tests:
        vectors = [int(t.split()[0][::-1], 2) for t in open(a.tests, encoding="utf-8") if t.strip() and not t.startswith("#")]
    else:
        vectors = random_vectors(nl, a.random or 256, a.seed)
    t0 = time.time()
    hit = first_hits(nl, reps, vectors)
    secs = time.time() - t0
    total = len(faults)
    first = sorted(hit[root[f]] for f in faults if root[f] in hit)
    print(f"{'输入组数':>8}  {'测出的故障':>8}  覆盖率")
    k = 1
    while True:
        got = sum(1 for x in first if x < k)
        print(f"{min(k, len(vectors)):>12,}  {got:>12,}  {100 * got / total:6.2f}%")
        if k >= len(vectors):
            break
        k = min(k * 4, len(vectors))
    print(f"用时 {secs:.2f} s；最后一次有新发现是第 {first[-1] + 1:,} 组；还剩 {total - len(first)} 个故障没有测出来" if first else "一个也没测出来")
    miss = [f for f in faults if root[f] not in hit]
    for f in miss[:a.missed]:
        print("  没测出来：" + fault_name(nl, f))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump({"top": nl.top, "faults": total, "vectors": len(vectors), "first": first, "missed": [fault_name(nl, f) for f in miss]}, fh)
    return 0


if __name__ == "__main__":
    sys.exit(main())
