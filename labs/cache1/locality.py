#!/usr/bin/env python3
"""把地址轨迹画成图：横轴是第几条指令，纵轴是地址，每碰一次存储器点一个点。

    python3 locality.py build/sort.trace --kind d --svg build/sort-d.svg      画成 SVG，用浏览器打开
    python3 locality.py build/coremark.trace --kind i --to 200000 --svg …     只看前 20 万条指令
    python3 locality.py build/sort.trace --kind d                             只打印统计：碰过几段地址，各有多大

--kind i 看取指，d 看读写（读和写颜色不同）。地址中间有很大的空洞（例如栈在内存的末尾），
空洞不画，图上分成上下几段，每段左边标着地址。
"""
import argparse
from pathlib import Path

GAP = 1024                                       # 两段地址隔得比这远，就分成两段画


def points(path, kind, first, last):
    """[(第几条指令, 地址, 'i' / 'r' / 'w'), …]"""
    out, n = [], 0
    with open(path) as f:
        for text in f:
            what = text[0]
            if what == "i":
                n += 1
            if first <= n < last and (what == "i") == (kind == "i"):
                out.append((n, int(text[2:10], 16), what))
    return out


def segments(pts):
    """碰过的地址分成几段：[(起点, 终点), …]，按 16 字节对齐"""
    out = []
    for block in sorted({a >> 4 for _, a, _ in pts}):
        if out and block * 16 - out[-1][1] <= GAP:
            out[-1][1] = block * 16 + 16
        else:
            out.append([block * 16, block * 16 + 16])
    return out


def bins(pts, segs, cols, rows, space=14):
    """把点放进 cols × rows 的格子里，返回 {(列, 行): 'r' / 'w'}（行从下往上数）和每段占的行"""
    total = sum(b - a for a, b in segs)
    free = rows - space * (len(segs) - 1)
    place, top = [], 0
    for a, b in segs:                            # 每段的高度按它的字节数分，但至少 12 行
        h = max(12, round(free * (b - a) / total))
        place.append((top, h))
        top += h + space
    t0, t1 = pts[0][0], pts[-1][0]
    cells = {}
    for n, addr, what in pts:
        k = next(i for i, (a, b) in enumerate(segs) if a <= addr < b)
        x = int((n - t0) * (cols - 1) / max(t1 - t0, 1))
        y = place[k][0] + int((addr - segs[k][0]) * place[k][1] / (segs[k][1] - segs[k][0]))
        if cells.get((x, y)) != "w":             # 同一格里又读又写，画成写
            cells[(x, y)] = "w" if what == "w" else "r"
    return cells, place, top - space


def runs(cells, height):
    """同一列里上下相连、种类相同的格子并成一条：[(列, 从上数第几行, 几行, 种类), …]"""
    out = []
    for x, y in sorted(cells):
        what, top = cells[(x, y)], height - 1 - y
        if out and out[-1][0] == x and out[-1][1] - 1 == top and out[-1][3] == what:
            out[-1][1], out[-1][2] = top, out[-1][2] + 1
        else:
            out.append([x, top, 1, what])
    return out


def draw(path, kind, first, last, cols, rows):
    pts = points(path, kind, first, last)
    segs = segments(pts)
    cells, place, height = bins(pts, segs, cols, rows)
    return pts, segs, place, height, runs(cells, height)


def svg(pts, segs, place, height, strokes, title):
    left, top = 92, 30
    w, h = left + 820, top + height + 34
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
         f'font-family="sans-serif" font-size="12"><rect width="{w}" height="{h}" fill="#fff"/>',
         f'<text x="{left}" y="18" font-size="14" font-weight="700">{title}</text>']
    for (a, b), (y, hh) in zip(segs, place):
        yy = top + height - y - hh
        o.append(f'<rect x="{left}" y="{yy}" width="800" height="{hh}" fill="#f3f5f8"/>')
        o.append(f'<text x="{left - 6}" y="{yy + 10}" text-anchor="end">{b:08x}</text>')
        o.append(f'<text x="{left - 6}" y="{yy + hh}" text-anchor="end">{a:08x}</text>')
    color = {"r": "#257de0", "w": "#f47230"}
    for what in "rw":
        d = "".join(f"M{left + x},{top + y}h1v{n}h-1z" for x, y, n, k in strokes if k == what)
        if d:
            o.append(f'<path d="{d}" fill="{color[what]}"/>')
    o.append(f'<text x="{left}" y="{h - 10}">第 {pts[0][0]} 条指令</text>')
    o.append(f'<text x="{left + 800}" y="{h - 10}" text-anchor="end">第 {pts[-1][0]} 条</text></svg>')
    return "".join(o)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trace")
    ap.add_argument("--kind", default="d", choices=["i", "d"])
    ap.add_argument("--from", dest="first", type=int, default=0)
    ap.add_argument("--to", dest="last", type=int, default=1 << 60)
    ap.add_argument("--svg", help="把图写到这个文件")
    ap.add_argument("--bins", action="store_true", help="打印画图用的格子（构建网页时用）")
    a = ap.parse_args()
    if a.bins:
        pts, segs, place, height, strokes = draw(a.trace, a.kind, a.first, a.last, 720, 300)
        print(f"{pts[0][0]} {pts[-1][0]} {height}")
        for (lo, hi), (y, h) in zip(segs, place):
            print(f"seg {lo:08x} {hi:08x} {height - y - h} {h}")
        for x, y, n, what in strokes:
            print(f"{what} {x} {y} {n}")
        return
    pts = points(a.trace, a.kind, a.first, a.last)
    segs = segments(pts)
    print(f"{a.trace}：{len(pts)} 次{'取指' if a.kind == 'i' else '读写'}")
    for lo, hi in segs:
        mine = [p for p in pts if lo <= p[1] < hi]
        blocks = len({p[1] >> 4 for p in mine})
        print(f"  {lo:08x} – {hi:08x}  {hi - lo:>6} 字节，碰过 {blocks:>4} 个 16 字节的块，共 {len(mine):>7} 次")
    if a.svg:
        with open(a.svg, "w", encoding="utf-8") as f:
            f.write(svg(*draw(a.trace, a.kind, a.first, a.last, 800, 360), f"{Path(a.trace).name}（{'取指' if a.kind == 'i' else '读写'}）"))
        print(f"画好了：{a.svg}")


if __name__ == "__main__":
    main()
