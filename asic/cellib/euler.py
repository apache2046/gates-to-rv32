#!/usr/bin/env python3
"""单元有多宽：管子怎样排成两行，扩散区在哪里断开。

    python3 euler.py a21oi_1 xor2_1          真实版图从左到右的次序，断了几处，按规矩该有几格；再搜一遍有没有更好的次序（make row C=a21oi_1）
    python3 euler.py a21oi_1 --order "A1 B1 A2"      自己排一个次序，看要断几处
    python3 euler.py --width                 拿这条规矩去量整套库：算出来的格数和真的差多少（make width）

规矩是从版图上量出来的（µm，见 data/shapes.json）：
    栅极的左边沿离单元边界 0.40，右边也一样；栅极自己宽 0.15；相邻两根栅极每隔 0.42 一根，中间正好放一列接触孔。
    扩散区要是断开，两根栅极就得隔 0.92 左右，也就是多花 0.50。
    总宽再往上凑成 0.46 的整数倍。
"""
from __future__ import annotations

import collections
import math
import sys

import net

EDGE, GATE, STEP, GAP, SITE_W = 0.40, 0.15, 0.42, 0.50, 0.46


def width(columns: int, breaks: int) -> float:
    return 2 * EDGE + GATE + STEP * (columns - 1) + GAP * breaks


def to_sites(w: float) -> int:
    return max(1, math.ceil(w / SITE_W - 1e-9))


def row(sh: dict, kind: str) -> list[tuple]:
    """真实版图的一行：[(左边的线, 栅极, 右边的线)]，从左到右。"""
    from sim import pieces
    ps, out = pieces(sh), []
    fets = sorted((f, i) for i, f in enumerate(sh["fets"]) if f[0] == kind)
    for f, i in sorted(fets, key=lambda t: t[0][5]):
        near = [p for p in ps if i in p["near"]]
        left = next(p for p in near if p["x"][1] == f[5])
        right = next(p for p in near if p["x"][0] == f[7])
        out.append((sh["nets"][left["net"]], sh["nets"][f[2]], sh["nets"][right["net"]], id(left), id(right)))
    ids = {}
    return [(a, g, b, ids.setdefault(x, len(ids)), ids.setdefault(y, len(ids))) for a, g, b, x, y in out]


def draw(r: list[tuple]) -> tuple[str, int]:
    """写成一行字：VPWR ┃A2┃ n1 …；断开的地方写成 ∥。返回（文字, 断了几处）。"""
    s, cuts, last = "", 0, None
    for a, g, b, *_ in r:
        if last is None:
            s = a
        elif last != a:
            s += f"  ∥  {a}"
            cuts += 1
        s += f" -{g}- {b}"
        last = b
    return s, cuts


def place(pairs: list[tuple], order: list[str] | None = None) -> tuple[int, list, list] | None:
    """pairs：每列一只 P、一只 N，[(栅极, (P 的两头), (N 的两头))]。找断开最少的次序；给了 order 就只排那一个次序。"""
    best: list = [len(pairs) + 1, None, None]

    def walk(left, p, n, cut, ps, ns):
        if cut >= best[0]:
            return
        if not left:
            best[:] = [cut, list(ps), list(ns)]
            return
        tried = set()
        for i in left:
            g, pe, ne = pairs[i]
            if (order and g != order[len(ps)]) or (g, frozenset(pe), frozenset(ne)) in tried:
                continue
            tried.add((g, frozenset(pe), frozenset(ne)))
            for a in dict.fromkeys((pe, pe[::-1])):             # 不用集合：那样每次运行的次序会不一样
                for b in dict.fromkeys((ne, ne[::-1])):
                    gap = bool(ps) and (a[0] != p or b[0] != n)      # 上下两行共用栅极，一行断开，另一行也得让出地方
                    walk([k for k in left if k != i], a[1], b[1], cut + gap, [*ps, (a[0], g, a[1])], [*ns, (b[0], g, b[1])])
    walk(list(range(len(pairs))), None, None, 0, [], [])
    return tuple(best) if best[1] else None


def columns(c: dict) -> list[tuple] | None:
    """把同一个栅极的 P 管和 N 管配成一列。不能一一配对（传输门那一类）就返回 None。"""
    by = collections.defaultdict(lambda: ([], []))
    for f in c["fets"]:
        by[f.g][f.k in "Nn"].append((f.d, f.s))
    if any(len(p) != len(n) for p, n in by.values()):
        return None
    out = []
    for g, (p, n) in by.items():
        out += [(g, a, b) for a, b in zip(p, n)]
    return out


def strips(c: dict, kind: str) -> int:
    """一行至少要断成几条：把线当成点、管子当成边，一笔画。连着奇数只管子的点有 2k 个，就至少要 k 笔。"""
    adj = collections.defaultdict(list)
    for f in c["fets"]:
        if f.k.upper() == kind:
            adj[f.d].append(f.s)
            adj[f.s].append(f.d)
    seen: set = set()
    n = 0
    for v in list(adj):
        if v not in seen:
            todo, part = [v], set()
            while todo:
                x = todo.pop()
                if x not in part:
                    part.add(x)
                    todo += adj[x]
            seen |= part
            n += max(1, sum(len(adj[x]) % 2 for x in part) // 2)
    return n


def show(name: str, order: list[str] | None) -> int:
    from lib import load, sites
    from sim import shapes
    c, sh, real = net.read()[name], shapes().get(name), sites(load()[name])
    print(f"{name}：{real} 格，{real * SITE_W:.2f} µm")
    if sh and not order:
        cut = 0
        for k, zh in (("P", "上面一行 P"), ("N", "下面一行 N")):
            text, n = draw(row(sh, k))
            cut = max(cut, n)
            print(f"  {zh}：{text}")
        cols = max(sum(f[0] == k for f in sh["fets"]) for k in "PN")
        w = width(cols, cut)
        print(f"  {cols} 列栅极，断开 {cut} 处：2 × 0.40 + 0.15 + {cols - 1} × 0.42" + (f" + {cut} × 0.50" if cut else "") + f" = {w:.2f} µm，凑成 {to_sites(w)} 格")
    pairs = columns(c)
    if pairs is None:
        print("  有的栅极只接一种管子，上下配不成对，不搜次序")
        return 0
    if len(pairs) > 8:
        print(f"  {len(pairs)} 列，次序太多，不搜")
        return 0
    r = place(pairs, order)
    if r is None:
        sys.exit(f"次序里要正好写这几个栅极：{' '.join(sorted(g for g, _, _ in pairs))}")
    print(f"  {'你给的次序' if order else '搜到的最好的次序'}：断开 {r[0]} 处，{to_sites(width(len(pairs), r[0]))} 格")
    print(f"    P：{draw(r[1])[0]}\n    N：{draw(r[2])[0]}")
    return 0


def library() -> list[tuple]:
    from lib import load, ordinary, sites
    L, C, out = load(), net.read(), []
    for n, c in C.items():
        if n in L and c["fets"] and (ordinary(L[n]) or L[n]["kind"] in ("ff", "latch")):
            col = max(sum(f.k.upper() == k for f in c["fets"]) for k in "PN")
            cut = max(strips(c, k) for k in "PN") - 1
            out.append((n, sites(L[n]), to_sites(width(col, cut)), col, cut, L[n]["kind"]))
    return out


def drawn() -> list[tuple]:
    """存着版图的单元：[(名字, 真的格数 − 按最少断开次数算的, 真的格数 − 按画出来的断开次数算的)]。"""
    from lib import load, sites
    from sim import shapes
    L, C, out = load(), net.read(), []
    for n, sh in shapes().items():
        if n in L and sh["fets"]:
            col = max(sum(f[0] == k for f in sh["fets"]) for k in "PN")
            real = max(sum(a[4] != b[3] for a, b in zip(r, r[1:])) for r in (row(sh, k) for k in "PN"))      # 左右两只管子不在同一块扩散区上，就是断开
            out.append((n, *(sites(L[n]) - to_sites(width(col, cut)) for cut in (max(strips(C[n], k) for k in "PN") - 1, real))))
    return out


def main(argv: list[str]) -> int:
    if "--width" in argv:
        rows = library()
        for kind, zh in (("comb", "普通的组合单元"), ("seq", "触发器、锁存器")):
            some = [r for r in rows if (r[5] == "comb") == (kind == "comb")]
            t = collections.Counter(r[1] - r[2] for r in some)
            print(f"{zh} {len(some)} 个，真的格数减去算出来的：" + "，".join(f"{d:+d} 格 {n} 个" if d else f"正好 {n} 个" for d, n in sorted(t.items())))
        one = drawn()
        print(f"算的时候，断开取最少的次数。存着版图的 {len(one)} 个单元，按最少的算多出 {sum(r[1] for r in one)} 格，按真的断开次数算多出 {sum(r[2] for r in one)} 格")
        less = [r for r in rows if r[1] < r[2]]
        print("PASS  没有一个单元比算出来的更窄" if not less else "FAIL  比算出来的还窄：" + " ".join(r[0] for r in less))
        return int(bool(less))
    order = argv[argv.index("--order") + 1].split() if "--order" in argv else None
    names = [a for k, a in enumerate(argv) if not a.startswith("-") and (k == 0 or argv[k - 1] != "--order")]
    for n in names:
        if n not in net.read():
            sys.exit(f"没有 {n}")
        show(n, order)
    if not names:
        print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
