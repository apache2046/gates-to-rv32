#!/usr/bin/env python3
"""自己写的小检查程序：一个单元的版图合不合最常用的那些规则，该连的连上没有，不该连的碰到没有。不用装 Magic。

    python3 rules.py [单元名 …]          layouts/ 里的单元；不写就查全部

每一层画成一张位图，一格 5 nm，一行是一个很大的整数：错开几位再相与，就是“把图形往里收”，相或就是“往外胀”。
    最小宽度    收进去再胀出来，丢掉的地方就是太窄
    最小间距    把空白当成图形，做同样的事
    包住孔      孔往外胀一圈，露在金属外面的就不合格
真正的规则有几百条，这里只有画单元时最常犯的十几条。它说有错，就一定有错；它说没错，还要拿 Magic 再查一遍（cells.py check）。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from stick import ROW, Cell, area, groups, touches  # noqa: E402

G, X0, Y0 = 5, 300, 300                                        # 一格几 nm；四周多留一圈
WIDTH = {"poly": 150, "li1": 170, "met1": 140, "npc": 270}
SPACE = {"poly": 210, "li1": 170, "met1": 140, "diff": 270, "npc": 270}
AREA = {"li1": 56100, "met1": 83000}
# 孔：(在哪一层, 四边至少包多少, 相对的一对边至少包多少)
AROUND = {"licon1": [("li1", 0, 80)], "mcon": [("li1", 0, 0), ("met1", 30, 60)]}


def bitmap(rects: list[tuple], w: int, h: int) -> list[int]:
    rows = [0] * h
    for x0, y0, x1, y1 in rects:
        a, b = (x0 + X0) // G, (x1 + X0) // G
        m = ((1 << (b - a)) - 1) << a
        for y in range((y0 + Y0) // G, (y1 + Y0) // G):
            rows[y] |= m
    return rows


def shrink(rows: list[int], n: int, vertical: bool) -> list[int]:
    """只留下“往后连续 n 格都是 1”的起点。"""
    k, r = 1, list(rows)
    while k < n:
        s = min(k, n - k)
        r = [a & (r[i + s] if i + s < len(r) else 0) for i, a in enumerate(r)] if vertical else [a & (a >> s) for a in r]
        k += s
    return r


def grow(rows: list[int], n: int, vertical: bool) -> list[int]:
    k, r = 1, list(rows)
    while k < n:
        s = min(k, n - k)
        r = [a | (r[i - s] if i >= s else 0) for i, a in enumerate(r)] if vertical else [a | (a << s) for a in r]
        k += s
    return r


def spots(rows: list[int]) -> list[tuple[int, int]]:
    """有 1 的地方，连着的算一处，返回每一处左下的一个点（nm）。"""
    blobs: list[list[int]] = []                                 # [第一点 x, y, 现在的左, 右, 最后一行]
    for y, r in enumerate(rows):
        while r:
            x = (r & -r).bit_length() - 1
            run = r >> x
            n = (~run & (run + 1)).bit_length() - 1
            r &= ~(((1 << n) - 1) << x)
            hit = next((q for q in blobs if y - q[4] <= 8 and x <= q[3] + 8 and x + n >= q[2] - 8), None)
            if hit:
                hit[2:] = [min(x, hit[2]) if y == hit[4] else x, max(x + n, hit[3]) if y == hit[4] else x + n, y]
            else:
                blobs.append([x, y, x, x + n, y])
    return [(q[0] * G - X0, q[1] * G - Y0) for q in blobs]


def check(c: Cell) -> list[str]:
    s = c.finish()
    w, h = (c.width + 2 * X0) // G, (ROW + 2 * Y0) // G
    full = (1 << w) - 1
    bad: list[str] = []
    say = lambda what, where: bad.append(f"{what}：({where[0] / 1000:.2f}, {where[1] / 1000:.2f}) µm 附近")
    for layer, n in WIDTH.items():
        b = bitmap([r for r, _ in s[layer]], w, h)
        ok = b
        for v in (False, True):                                 # 横着量一遍，竖着量一遍；两个方向都窄的才算
            ok = shrink(ok, n // G, v)
        for v in (False, True):
            ok = grow(ok, n // G, v)
        for p in spots([a & ~o for a, o in zip(b, ok)]):
            say(f"{layer} 窄于 {n / 1000:g}", p)
    for layer, n in SPACE.items():
        b = [full & ~a for a in bitmap([r for r, _ in s[layer]], w, h)]
        for v in (False, True):
            ok = grow(shrink(b, n // G, v), n // G, v)
            for p in spots([a & ~o & full for a, o in zip(b, ok)]):
                if -100 < p[0] < c.width + 100 and -100 < p[1] < ROW + 100:
                    say(f"{layer} 间距不到 {n / 1000:g}", p)
    for cut, need in AROUND.items():
        for r, _ in s[cut]:
            for layer, all4, pair in need:
                poly = [q for q, _ in s["poly"]]
                inside = lambda dx, dy: covered((r[0] - dx, r[1] - dy, r[2] + dx, r[3] + dy), [q for q, _ in s[layer]])
                if not (inside(all4, pair) or inside(pair, all4)):
                    say(f"{layer} 没有包住 {cut}", (r[0], r[1]))
            if cut == "licon1" and any(touches(r, q, -1) for q in poly) and not (covered((r[0] - 50, r[1] - 80, r[2] + 50, r[3] + 80), poly) or covered((r[0] - 80, r[1] - 50, r[2] + 80, r[3] + 50), poly)):
                say("poly 没有包住 licon1", (r[0], r[1]))
    npc = [q for q, _ in s["npc"]]
    for r, _ in s["licon1"]:                                      # npc：多晶硅上的孔要盖住，有源区上的孔不许碰
        if any(touches(r, d[1:], -1) for d in c.diff):
            if any(touches(r, q, 89) for q in npc):
                say("npc 离有源区上的 licon1 不到 0.09", (r[0], r[1]))
        elif not covered((r[0] - 100, r[1] - 100, r[2] + 100, r[3] + 100), npc):
            say("npc 没有盖住多晶硅上的 licon1", (r[0], r[1]))
    for x0, y0, x1, _ in npc:                                     # 离左右边界要么是 0，要么至少一个间距：邻居的 npc 可能就停在边上
        if 0 < x0 < 270 and not covered((0, y0, x0, y0 + 5), npc) or 0 < c.width - x1 < 270 and not covered((x1, y0, c.width, y0 + 5), npc):
            say("npc 离单元的边不到 0.27，又没有画到边", (x0, y0))
    for side, a, b, x, y in c.diff:                               # 多晶硅线离别人的扩散区 75
        for r, n in s["poly"]:
            own = any(d["g"] == n and r[0] < d["x"] + 75 and r[2] > d["x"] - 75 and d["side"] == side for d in c.devices)
            if not own and touches((a - 74, b - 74, x + 74, y + 74), r):
                say("poly 离扩散区不到 0.075", (r[0], r[1]))
    for layer, least in AREA.items():
        for g in groups([r for r, _ in s[layer]]):
            if area(g) < least:
                say(f"{layer} 的一块小于 {least / 1e6:g} µm²", (g[0][0], g[0][1]))
    return bad + wiring(c, s)


def covered(r: tuple, by: list[tuple]) -> bool:
    """r 是不是整个被 by 里的矩形盖住。"""
    left = [r]
    for q in by:
        new = []
        for a in left:
            if q[0] >= a[2] or q[2] <= a[0] or q[1] >= a[3] or q[3] <= a[1]:
                new.append(a)
                continue
            new += [p for p in ((a[0], a[1], a[2], q[1]), (a[0], q[3], a[2], a[3]), (a[0], max(a[1], q[1]), q[0], min(a[3], q[3])), (q[2], max(a[1], q[1]), a[2], min(a[3], q[3]))) if p[2] > p[0] and p[3] > p[1]]
        left = new
        if not left:
            return True
    return False


def wiring(c: Cell, s: dict) -> list[str]:
    """从图形认出每一片连在一起的导体，和棍棒图要的比：同名的要在一片里，不同名的不能在一片里。"""
    items = [(layer, r, n) for layer in ("poly", "li1", "met1") for r, n in s[layer]]
    for side, net, x, _ in c.contacts:                            # 源漏：每个接触的脚下是一小块扩散区
        d = next(d for d in c.diff if d[0] == side and d[1] <= x <= d[3])
        items.append(("diff", (x - 85, d[2], x + 85, d[4]), net))
    up = list(range(len(items)))

    def root(i: int) -> int:
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for i, (la, a, _) in enumerate(items):
        for j in range(i):
            if items[j][0] == la and touches(a, items[j][1]):
                up[root(i)] = root(j)
    for cut, low, high in (("licon1", ("poly", "diff"), "li1"), ("mcon", ("li1",), "met1")):
        for r, _ in s[cut]:
            hit = [i for i, (la, a, _) in enumerate(items) if (la in low or la == high) and touches(r, a, -1)]
            for i in hit[1:]:
                up[root(i)] = root(hit[0])
    nets: dict[str, set] = {}
    where: dict[int, dict] = {}
    for i, (la, r, n) in enumerate(items):
        if not (la == "poly" and n is None):
            nets.setdefault(n, set()).add(root(i))
            where.setdefault(root(i), {}).setdefault(n, r)
    bad = [f"{n} 断成 {len(g)} 片" for n, g in sorted(nets.items()) if len(g) > 1 and n not in ("VPWR", "VGND")]
    return bad + [f"{' 和 '.join(sorted(ns))} 碰在一起了：({r[0] / 1000:.2f}, {r[1] / 1000:.2f}) µm 附近" for ns in where.values() if len(ns) > 1 for r in [list(ns.values())[1]]]


def main(argv: list[str]) -> int:
    import cells
    n = 0
    for name in argv or [k for k in cells.CELLS if (cells.LAYOUTS / f"{k}.txt").exists()]:
        bad = check(cells.load(name))
        n += bool(bad)
        print(f"{'PASS' if not bad else 'FAIL'}  {name}：" + ("常用的规则都合格，每根线都连通，没有短路" if not bad else f"{len(bad)} 处\n      " + "\n      ".join(bad[:12])))
    return bool(n)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
