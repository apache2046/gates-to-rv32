#!/usr/bin/env python3
"""make check：这个目录里的程序自己对不对。能找到外面的尺子就用外面的尺子：KiCad 画的图、KiCad 写的统计、公式。"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

import compare
import copper
import dfm
import drill
import etest
import factory
import gerber
import jscheck
import judge
import stackup
from bitmap import Bitmap, circle
from files import OUT, Files, spoil

HERE = Path(__file__).resolve().parent
bad = 0


def say(good: bool, text: str) -> None:
    global bad
    bad += not good
    print(("PASS  " if good else "FAIL  ") + text)


def drawing() -> None:
    """自己读出来的图和 KiCad 自己画的一样；笔加粗 0.05 mm 就不一样。"""
    for board in ("count4", "core"):
        art, off, silk = Files(board, 50), 0, 0
        for f, path in art.path.items():
            if (art.dir.parent / "layers" / f"{path.stem[len(art.name) + 1:]}.svg").exists():
                far = compare.differ(art, f)[1].count()
                off, silk = (off, silk + far) if f.startswith("Legend") else (off + far, silk)
        say(off == 0 and silk < 300, f"{board}：铜、阻焊、外形和 KiCad 画的比，不贴边的差别 {off} 个像素；丝印上那几个小三角 {silk} 个")
    say(compare.differ(Files(res=50), "Copper,L1,Top", fat=0.05)[1].count() > 0, "笔加粗 0.05 mm，比得出来")
    # 用不上的命令要停下来说，不能悄悄画错
    try:
        gerber.read("%FSLAX46Y46*%%MOMM*%%SRX3Y2I5.0J4.0*%M02*")
        say(False, "没有实现的命令 SR 应当停下来")
    except SystemExit as e:
        say("SR" in str(e), f"碰到没有实现的命令会停下来：{e}")
    # 圆弧和模板：面积和公式比
    ring = gerber.read("%FSLAX46Y46*%%MOMM*%%ADD10C,0.4*%D10*G75*X7000000Y5000000D02*G03*X7000000Y5000000I-2000000J0D01*M02*")
    b = gerber.paint(ring, Bitmap(10, 10, 50))
    want = math.pi * (2.2 ** 2 - 1.8 ** 2)
    say(abs(b.area() / want - 1) < 0.01, f"用 0.4 mm 的笔画半径 2 mm 的一整圈：{b.area():.3f} mm²，公式 {want:.3f}")
    cell = gerber.read("%FSLAX46Y46*%%MOMM*%%AMT*21,1,$1,$2,0,0,0*20,1,0.5,-2,2,2,2,0*5,1,6,0,-2.5,1,0*1,1,$1x0.5,0,0*%%ADD10T,2.0X1.0*%D10*X5000000Y5000000D03*M02*")
    a = gerber.paint(cell, Bitmap(10, 10, 100)).area()
    want = 2 * 1.0 + 4 * 0.5 + 6 * 0.5 * 0.25 * math.sin(math.radians(60))
    say(abs(a / want - 1) < 0.01, f"模板里的长方形、粗线、六边形：{a:.3f} mm²，公式 {want:.3f}")
    say(drill.read("M48\nINCH\nT1C0.0394\n%\nT1\nX1.0Y0.5\nM30") == [(25.4, 12.7, 0.0394 * 25.4)], "英寸的钻孔文件换成毫米")
    slot = drill.read("M48\nMETRIC\nT1C0.6\n%\nT1\nX2.9Y5G85X2.3Y5\nM30")
    say([round(x, 6) for x, _, _ in slot] == [2.9, 2.6, 2.3], "长圆孔：从一头挨个钻到另一头")
    # 没有小数点的老文件：单位读错，一个孔都打不中；零省在哪一头读反了，看上去却很像是对的
    old, art = judge.load("old", "sol"), Files("count4", 10)
    text = [[judge.spell(v / 25.4, 2, 4, "前") for v in h[:2]] for h in art.holes]

    def hits(whole: int, frac: int, unit: float, keep: str) -> int:
        at = [[old.number(t, whole, frac, keep) * unit for t in h] for h in text]
        return sum(any(math.dist(q, (p.x, p.y)) < 0.05 for p in art.points if p.hole) for q in at)
    n = hits(2, 4, 25.4, "前"), hits(2, 4, 25.4, "后"), hits(3, 3, 1.0, "前"), hits(3, 3, 1.0, "后")
    say(n == (13, 12, 0, 0), f"没有小数点的英寸文件，四种读法各打中 {n} 个孔：读对 13 个，零的方向读反还有 12 个")


def electrical() -> None:
    for board in ("count4", "core"):
        art = Files(board)
        say(etest.good(etest.test_files(art)), f"{board}：文件和网表对得上")
        r = etest.test_files(art, holes=False)
        say(len(r.opens) > 3 and not r.shorts, f"{board}：孔壁没有铜，{len(r.opens)} 个网络断开")


def plant() -> None:
    """照正常的次序做得出好板；十二道工序少哪一道都发现得了；对调相邻的两道，除了几对本来就可以换的，也都发现得了。"""
    art, base = Files(), list(factory.STEPS)
    say(factory.report(factory.make(art, base))[0], "正常的次序：好板")
    lost = [n for n in base if factory.report(factory.make(art, [t for t in base if t != n]))[0]]
    say(not lost, "少做任何一道都发现得了" if not lost else f"少做这几道没有发现：{lost}")
    fine = []
    for k in range(len(base) - 1):
        o = base[:]
        o[k], o[k + 1] = o[k + 1], o[k]
        if factory.report(factory.make(art, o))[0]:
            fine.append(f"{base[k]}和{base[k + 1]}")
    say(fine == ["沉铜和线路", "字符和沉金", "沉金和锣边"], f"相邻两道对调，仍然是好板的只有：{'、'.join(fine)}")
    b = factory.make(art, [t for t in base if t != "图形电镀"])
    say(all(h[3] == "光" for h in b.holes), "少了图形电镀，孔壁上没有锡护着，那层薄铜也被吃光")
    b = factory.make(art, base, (0.25, 0.0))
    say(etest.good(factory.test(b)) and any("铜环" in t for t in factory.look(b)), "钻孔偏 0.25 mm：电气测试通过，看外观发现铜环缺口")
    say(not etest.good(factory.test(factory.make(art, base, (0.4, 0.0)))), "钻孔偏 0.4 mm：短路")
    say(len(factory.test(factory.make(art, base, um=20.0)).shorts) == 1, "蚀刻不够：全部短路")
    say(len(factory.test(factory.make(art, base, um=330.0)).opens) > 8, "蚀刻过头：细线全断")


def planted() -> None:
    for p in sorted((HERE / "bugs").glob("*.txt")):
        folder, said = spoil(p)
        test = etest.verdict(etest.test_files(Files(folder=folder)))
        jlc = dfm.verdict(dfm.judge(dfm.measure(Files(res=20, folder=folder)), dfm.makers(2)[0]))
        say(said["该发现"] in test + jlc, f"bugs/{p.name}：发现“{said['该发现']}”")


def limits() -> None:
    """间距：和 KiCad 的统计比。它的“Min track clearance”只算走线和过孔，焊盘不算。"""
    for board in ("count4", "core"):
        art = Files(board, 20)
        stats = (art.dir / f"{board}-stats.txt").read_text(encoding="utf-8")
        book = float(re.search(r"Min track clearance: ([\d.]+)", stats)[1])
        ours = min(dfm.closest([(s.net, t) for s in art.shapes(f) if s.kind == "draw" or s.func == "ViaPad" for t in dfm.strokes(s)])[0] for f in art.copper())
        say(abs(ours - book) < 0.0001, f"{board}：走线和过孔之间最窄 {ours:.4f} mm，KiCad 的统计是 {book:.4f}")
        size = dfm.measure(art)
        thin, hole = float(re.search(r"Min track width: ([\d.]+)", stats)[1]), float(re.search(r"Min drill diameter: ([\d.]+)", stats)[1])
        say(abs(size["width"][0] - thin) < 1e-6 and abs(size["drill"][0] - hole) < 1e-6, f"{board}：最细的线 {thin:g} mm、最小的孔 {hole:g} mm，和 KiCad 的统计一样")
        if board == "count4":                                          # 手算：焊盘圆角的圆心 (25.65, 19.325)，圆角 0.15；45° 的线过 (25.1, 19.5)，半宽 0.2
            hand = abs((25.65 - 25.1) - (19.325 - 19.5)) / math.sqrt(2) - 0.2 - 0.15
            say(abs(size["gap"][0] - hand) < 0.0005, f"算上焊盘最窄 {size['gap'][0]:.4f} mm，手算 {hand:.4f}")
    rows = dfm.makers(2) + dfm.makers(4)
    say(len(rows) == 8 and all(float(m[k]) > 0 for m in rows for k in dfm.RULES) and all(m["url"].startswith("https://") for m in rows), "makers.csv：四家、两种层数，每一格都有数，每一行都有出处")


def ohms() -> None:
    """数方块的公式，和沿着真的铜箔算的比。"""
    art = Files(res=20)
    g, a, b = copper.network(art, "R4-2", "D1-2")
    grid, rule = copper.between(g, a, b), copper.track(0.2, 2.6)
    say(abs(grid / rule - 1) < 0.03, f"R4 到 D1，2.6 mm 长的一根线：方格算 {grid * 1000:.2f} mΩ，公式 {rule * 1000:.2f}")
    # +3V3 从 J1 到 U2：沿途 9 段走线（宽 0.4 mm），三个过孔；穿过焊盘的地方不在公式里，所以略小
    legs = [2.12, 2.0, 0.57, 0.85, 1.0, 3.4, 1.13, 4.38, 3.9, 0.99, 2.4]
    rule = sum(copper.track(0.4, n) for n in legs) + 3 * copper.via(0.35, length=art.thick)
    g, a, b = copper.network(art, "J1-1", "U2-16")
    grid = copper.between(g, a, b)
    say(0 < grid / rule - 1 < 0.08, f"+3V3 从 J1 到 U2：方格算 {grid * 1000:.1f} mΩ，{len(legs)} 段走线加 3 个过孔是 {rule * 1000:.1f}")
    area = math.pi * (0.159 ** 2 - 0.141 ** 2)
    say(abs(copper.tube(0.282, 0.018) / area - 1) < 1e-9, "过孔的铜：周长乘厚度，等于外圆减内圆")
    foil = next(s["Thickness"] for s in art.stack if s["Name"] == "F.Cu")
    say(copper.THICK == foil and abs(copper.RHO * 58e3 - 1) < 0.005, f"铜厚和 .gbrjob 写的一样，{foil} mm；电阻率和国际退火铜标准（58 米长、1 mm² 的铜线是 1 Ω）差不到 0.5 %")


def stack() -> None:
    for board in ("count4", "core"):
        art = Files(board, 10)
        total = sum(mm for *_, mm in stackup.sheets(art))
        say(abs(total - art.thick) < 1e-6, f"{board}：各张片加起来 {total:.4f} mm，等于 .gbrjob 写的板厚")


def bitmaps() -> None:
    b = Bitmap(10, 10, 50)
    b.fill(circle(5, 5, 4))
    say(abs(b.area() / (math.pi * 4) - 1) < 0.005, f"直径 4 mm 的圆：{b.area():.3f} mm²")
    g, s = b.grow(0.5), b.shrink(0.5)
    say(abs(g.area() / (math.pi * 2.5 ** 2) - 1) < 0.01 and abs(s.area() / (math.pi * 1.5 ** 2) - 1) < 0.01, f"胖 0.5 mm、瘦 0.5 mm：{g.area():.2f}、{s.area():.2f} mm²")
    say(etest.Copper([b]).pieces() == 1 and ((5, 5) in b) and ((0.5, 0.5) not in b), "数块数，查一个点")


if __name__ == "__main__":
    if not (OUT / "count4" / "fab").is_dir():
        sys.exit(f"找不到 {OUT}/count4/fab：这个目录要用 pcb/flow 里两块板的生产文件")
    for part in (bitmaps, drawing, electrical, plant, planted, limits, ohms, stack):
        part()
    jscheck.compare(say)
    sys.exit(1 if bad else 0)
