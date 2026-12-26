#!/usr/bin/env python3
"""自己读出来的图，和 KiCad 自己画的图，一个像素一个像素地比。

    python3 compare.py                 小板 count4 的每一层
    python3 compare.py core            四层板 core 的每一层
    python3 compare.py --stages        正面铜：先只画焊盘，再加上线，再加上铺铜，每次差多少
    python3 compare.py --break         故意把笔加粗 0.05 mm，看比不比得出来
"""
from __future__ import annotations

import argparse
import sys

import gerber
import kicad_svg
from bitmap import Bitmap, circle
from files import Files

ALL = ("flash", "draw", "region")


def ours(art: Files, function: str, kinds=ALL, fat: float = 0.0) -> Bitmap:
    """我们读出来的一层，再照 KiCad 的习惯把孔画上：铜和阻焊上挖掉，丝印和外形上涂黑。"""
    b = gerber.paint([s for s in art.shapes(function) if s.kind in kinds], art.blank())
    b = b.grow(fat / 2) if fat else b
    for x, y, d in art.holes:
        if function.startswith("Copper") or not art.tented(x, y):           # 盖着阻焊的小孔，它只画在铜上
            b.fill(circle(x, y, d), function.startswith(("Legend", "Profile")))
    return b


def differ(art: Files, function: str, **how) -> tuple[int, Bitmap]:
    """有几个像素不一样；其中不是贴在边上的（离边超过一个像素）在哪里。"""
    name = art.path[function].stem[len(art.name) + 1:]
    a, b = ours(art, function, **how), kicad_svg.draw(art.dir.parent / "layers" / f"{name}.svg", art.blank())
    px = 1.01 / art.res
    return ((a - b) | (b - a)).count(), (a - b.grow(px)) | (b - a.grow(px))


def spots(b: Bitmap, reach: float = 0.8) -> list[tuple[float, float]]:
    """黑的像素聚在哪几处：每一处给一个点，最多三十处。"""
    out: list[tuple[float, float]] = []
    for r in range(b.H):
        for x0, x1 in b.runs(r):
            p = ((x0 + x1) / 2 / b.res, b.h - (r + 0.5) / b.res)
            if len(out) < 30 and all(abs(p[0] - q[0]) + abs(p[1] - q[1]) > reach for q in out):
                out.append(p)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", nargs="?", default="count4")
    ap.add_argument("--res", type=int, default=50)
    ap.add_argument("--stages", action="store_true")
    ap.add_argument("--break", dest="spoil", action="store_true")
    a = ap.parse_args()
    art = Files(a.board, a.res)
    whole = art.blank().W * art.blank().H
    if a.stages:
        print(f"{art.name} 正面铜，{whole:,} 个像素。和 KiCad 画的比：")
        for kinds, what in ((ALL[:1], "只盖章"), (ALL[:2], "盖章、画线"), (ALL, "盖章、画线、填满")):
            n, far = differ(art, art.copper()[0], kinds=kinds)
            print(f"  {what}{'　' * (9 - len(what))}差 {n:9,} 个，不贴边的 {far.count():9,} 个")
        return 0
    print(f"{art.name}：每毫米 {a.res} 个像素，每层 {whole:,} 个")
    bad = 0
    for f, path in art.path.items():
        if not (art.dir.parent / "layers" / f"{path.stem[len(art.name) + 1:]}.svg").exists():
            continue                                                         # 锡膏，和空的背面丝印，KiCad 那边没有存图
        n, far = differ(art, f, fat=0.05 if a.spoil else 0.0)
        where = spots(far)
        print(f"  {path.name:<25}不一样 {n:6,} 个，不贴边的 {far.count():6,} 个" + ("：" + " ".join(f"({x:.1f}, {y:.1f})" for x, y in where[:3]) + (" ……" if len(where) > 3 else "") if where else ""))
        filled = [s.at for s in art.shapes(f) if s.kind == "region"] if f.startswith("Legend") else []
        if where and all(any(abs(x - u) + abs(y - v) < 1 for u, v in filled) for x, y in where):
            print(f"  {'':<25}全在 {len(where)} 个填满的小三角上：KiCad 写 Gerber 时给它们描了边，画 SVG 时没有")
        else:
            bad += bool(where)
    print("PASS  两边一样，差别都贴着轮廓，不超过一个像素" if not bad else f"FAIL  {bad} 层对不上")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
