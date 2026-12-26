#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-NAME 用的就是它。

每一项都先打印看到的，再说对不对；全部对了，最后一行是 PASS。
"""
from __future__ import annotations

import importlib.util
import random
import sys
from pathlib import Path

import cut
import hw
import lee
import mini
import place
import rules
from parts import HERE, Desk

ok = True


def verdict(good: bool, text: str) -> None:
    global ok
    ok &= bool(good)
    print(("  ok    " if good else "  不对  ") + text)


# ───────────────────────── 摆放 ─────────────────────────
def place_(d: Path) -> None:
    desk = Desk("count4")
    at = {**desk.hand, **place.read(d / "place.txt")}
    moved = [r for r in place.FIXED if at[r] != desk.hand[r]]
    verdict(not moved, "七个有固定位置的器件没有动" if not moved else f"这几个不许动：{' '.join(moved)}")
    lay = place.Layout(desk, at, place.NEAR)
    verdict(set(at) == set(desk.parts), "二十个器件都在")
    verdict(lay.fits(at), "没有重叠，没有出界" if lay.fits(at) else "有器件叠在一起，或者出了板边")
    verdict(lay.total() <= 215, f"飞线 {lay.total():.1f} mm，要不超过 215")
    verdict(lay.far() <= 8, f"三个电容离它们的脚一共 {lay.far():.1f} mm，要不超过 8")
    if not ok:
        return
    board = desk.build(at)
    _, done, res = desk.route(board, 0.2)
    bad = desk.judge(board, res)
    mm = sum(rules.math.dist(t["a"], t["b"]) for t in res["tracks"])
    verdict(done and not bad, f"布线：{mm:.0f} mm，{len(res['vias'])} 个过孔" + (f"；{bad[0]}" if bad else "，全部接通"))


# ───────────────────────── 手布一块小板 ─────────────────────────
def route(d: Path) -> None:
    given = mini.read(HERE / "ex" / "route.txt")[0]
    m = mini.read(d / "route.txt")[0]
    mini.show(m, {})
    verdict(m.pads == given.pads and m.walls == given.walls, "焊盘和障碍都在原来的地方")
    bad, cells, _ = mini.judge(m)
    for t in bad[:4]:
        verdict(False, t)
    if not bad:
        verdict(True, "四根线都接通了，没有交叉")
        verdict(cells <= 100, f"一共 {cells} 格，要不超过 100")


# ───────────────────────── 修一块坏板 ─────────────────────────
def repair(d: Path) -> None:
    desk = Desk("count4")
    r = rules.read_routes(d / "repair.txt")
    bad = rules.judge(desk, r)
    for kind, text in bad[:8]:
        verdict(False, f"{kind}　{text}")
    verdict(not bad, f"规则检查报了 {len(bad)} 处")
    mm = sum(rules.math.dist(t["a"], t["b"]) for t in r["tracks"])
    verdict(150 < mm < 260, f"线一共 {mm:.0f} mm")


# ───────────────────────── 挪一挪岛的边界 ─────────────────────────
def island(d: Path) -> None:
    desk = Desk("core")
    ring = cut.read(d / "island.txt")
    edges = list(zip(ring, ring[1:] + ring[:1]))
    knots = sum(rules.apart(*p, *q) == 0 and not set(p) & set(q) for i, p in enumerate(edges) for q in edges[i + 1:])
    verdict(len(ring) > 2 and not knots, f"岛有 {len(ring)} 个顶点，边和边没有打结")
    hits, bad = cut.look(desk, cut.reshape(desk.b.PLANES, ring))
    quick = [n.strip("/") for n in hits if cut.fast(n)]
    verdict(not quick, "快的线都没有跨过边界" if not quick else f"还跨着边界的快线：{' '.join(quick)}")
    verdict(not bad, "1.2 V 和 3.3 V 都还接得到自己的铜" if not bad else bad[0])
    verdict(len(hits) <= 10, f"跨过边界的信号一共 {len(hits)} 个，要不超过 10")


# ───────────────────────── 两头一起走 ─────────────────────────
def both(d: Path) -> None:
    spec = importlib.util.spec_from_file_location("both", d / "both.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    rnd, wrong = random.Random(7), []
    for k in range(300):
        free = hw.scatter(rnd, rnd.randint(6, 30), rnd.randint(6, 24))
        a, b = hw.pick(rnd, free)
        if a:
            want = lee.wave(free, a, b).get(b, -1)
            got = m.both(free, a, b)[0]
            if got != want:
                wrong.append(f"第 {k + 1} 张地图：最短 {want} 步，你说 {got}")
    verdict(not wrong, "三百张随机地图，步数全对" if not wrong else wrong[0])
    free, a, b = hw.blank(80, 80), (0, 40, 25), (0, 40, 55)
    one, two = len(lee.wave(free, a, b)), m.both(free, a, b)[1]
    verdict(two < 0.65 * one, f"空地上隔着 30 格：一头走看 {one} 格，你看了 {two} 格，要少三成五以上")


# ───────────────────────── 只扫有水的那几行 ─────────────────────────
def band(d: Path) -> None:
    dut = str(d / "band.sv")
    for what, cases, w, h in hw.papers():
        rc, text = hw.simulate(dut, cases, w, h)
        last = [t for t in text.splitlines() if "PASS" in t or "题：" in t or "error" in t]
        verdict(rc == 0, f"{what}卷：{(last or [text[-200:]])[0].strip()}")
        if rc:
            return
    for (name, free, a, b), k, most in zip(hw.maps()[:2], (0, 1), (3700, 20000)):
        n = hw.clocks(dut, k, free, a, b)
        verdict(n <= most, f"{name}：{n} 个周期，要不超过 {most}")


def main() -> int:
    name, d = sys.argv[1], (HERE / sys.argv[2]).resolve()
    try:
        {"place": place_, "route": route, "repair": repair, "island": island, "both": both, "band": band}[name](d)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as e:
        verdict(False, f"运行到一半出错：{type(e).__name__}：{e}")
    print(f"PASS  {name}" if ok else f"FAIL  {name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
