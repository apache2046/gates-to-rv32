"""“布局布线”的手绘图。说到尺寸的地方都按比例画。真的板子和数据图在 src/gens/pcblayout.py。"""
import math

from figlib import Fig
from reg import fig

TRACK, PAD, KEEP = "var(--copper)", "var(--copper-line)", "var(--hot)"


@fig("pcblayout_fat")
def fat():
    """1 mm = 170 像素。左右两边是同一个地方：左边是铜，右边是给程序看的地图。"""
    f, s = Fig(860, 330), 170
    gap, width = 0.15, 0.2
    for k, x0 in enumerate((14, 452)):
        f.rect(x0, 34, 394, 236, "f-paper", 8, 'style="stroke:var(--fig-grid);stroke-width:1.2"')
        f.text(x0 + 4, 16, ("真的样子：线有宽度，还要留间距", "地图上：把障碍描胖，线就只剩一根细线")[k], 14, anchor="start", weight=700)
        px = [x0 + 46, x0 + 46 + 1.17 * s]                             # 两块别人的焊盘，0.6 × 0.6 mm
        side, mid = 0.6 * s, (px[0] + 0.6 * s + px[1]) / 2
        if k:
            step = 0.1 * s
            for iy in range(int(236 / step)):
                for ix in range(int(394 / step)):
                    x, y = x0 + 6 + ix * step, 40 + iy * step
                    near = min(math.hypot(max(p - x, 0, x - p - side), max(94 - y, 0, y - 94 - side)) for p in px)
                    f.raw(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{2.1 if near > 0.25 * s else 1.5:g}" style="fill:{"var(--mem)" if near > 0.25 * s else "var(--hot)"};opacity:{0.8 if near > 0.25 * s else 0.5}"/>')
        for p in px:
            if k:
                g = (gap + width / 2) * s
                f.raw(f'<rect x="{p - g:.1f}" y="{94 - g:.1f}" width="{side + 2 * g:.1f}" height="{side + 2 * g:.1f}" rx="{g:.1f}" style="fill:var(--hot-bg);stroke:{KEEP};stroke-width:1.4;stroke-dasharray:5 3;fill-opacity:.55"/>')
            f.raw(f'<rect x="{p}" y="94" width="{side:g}" height="{side:g}" rx="10" style="fill:{PAD};stroke:{TRACK};stroke-width:1.2"/>')
            f.text(p + side / 2, 94 + side / 2, "别人的\n焊盘", 12.5, "f-ink2")
        f.raw(f'<path d="M{mid:.1f},42 V262" style="fill:none;stroke:{TRACK};stroke-width:{1.8 if k else width * s:g};stroke-linecap:{"butt" if k else "round"}"/>')
        if not k:
            e = px[0] + side
            f.wire((e, 214), "h", mid - width * s / 2, both=True, role="hot", width=1.4)
            f.text(mid - width * s / 2 - 8, 234, "间距，至少 0.15", 12.5, "t-hot", anchor="end", weight=650)
            f.text(mid + width * s / 2 + 8, 234, "线宽 0.2", 12.5, "f-ink", anchor="start", weight=650)
        else:
            e = px[0] + side
            f.wire((e, 214), "h", e + 0.25 * s, both=True, role="hot", width=1.4)
            f.text(e - 6, 234, "描胖 0.25", 12.5, "t-hot", anchor="end", weight=650, extra='style="paint-order:stroke;stroke:var(--fig-bg);stroke-width:4px"')
    f.text(14, 298, "描胖多少 = 间距 0.15 + 线宽的一半 0.1 = 0.25 mm。圈外的格点（绿），线的中心随便走；圈里的（红），一步也不许进。", 13, "f-ink2", anchor="start")
    return f


@fig("pcblayout_pitch")
def pitch():
    f = Fig(860, 366)
    s = 270                                                            # 左边：1 mm = 270 像素
    x0, y0 = 72, 40
    f.text(14, 14, "一只脚往下打孔，邻居的线过不过得去", 14, anchor="start", weight=700)
    for k in range(3):
        x = x0 + k * 0.5 * s
        f.raw(f'<rect x="{x - 0.125 * s:.1f}" y="{y0}" width="{0.25 * s:.1f}" height="62" rx="9" style="fill:{PAD};stroke:{TRACK};stroke-width:1.2"/>')
        end = 196 if k == 1 else 318
        f.raw(f'<path d="M{x:.1f},{y0 + 40} V{end}" style="stroke:{TRACK};stroke-width:{0.15 * s:.1f};stroke-linecap:round"/>')
    x, y = x0 + 0.5 * s, 214
    f.raw(f'<circle cx="{x:.1f}" cy="{y}" r="{0.43 * s:.1f}" style="fill:none;stroke:{KEEP};stroke-width:1.5;stroke-dasharray:5 4"/>')
    f.raw(f'<circle cx="{x:.1f}" cy="{y}" r="{0.225 * s:.1f}" style="fill:var(--fig-bg);stroke:var(--gold);stroke-width:{0.15 * s:.1f}"/>')
    f.text(x, y, "过孔 0.6\n孔 0.3", 12, weight=650)
    f.wire((x0 + 0.0 * s, 340), "h", x, both=True, role="io", width=1.4)
    f.text(x0 + 0.25 * s, 355, "脚距 0.5", 12.5, weight=650)
    f.text(x0 + 1.0 * s + 34, 120, "要：半个过孔 0.3", 12.5, "f-ink", anchor="start")
    f.text(x0 + 1.0 * s + 34, 140, "+ 间距 0.13", 12.5, "f-ink", anchor="start")
    f.text(x0 + 1.0 * s + 34, 160, "+ 半根线 0.075", 12.5, "f-ink", anchor="start")
    f.text(x0 + 1.0 * s + 34, 184, "= 0.505 mm", 14, "t-hot", anchor="start", weight=700)
    f.text(x0 + 1.0 * s + 34, 206, "只有 0.5，过不去", 12.5, "t-hot", anchor="start", weight=650)
    t, bx, by, n = 62, 532, 40, 9                                     # 右边：1 mm = 62 像素，过孔排成三行
    f.text(bx - 16, 14, "所以过孔要错开，排成三行", 14, anchor="start", weight=700)
    deep = math.sqrt(0.73 ** 2 - 0.5 ** 2)
    ys = [by + (1.2 + r * deep) * t for r in range(3)]
    for k in range(n):
        x, r = bx + k * 0.5 * t, k % 3
        f.raw(f'<rect x="{x - 0.125 * t:.1f}" y="{by}" width="{0.25 * t:.1f}" height="{0.8 * t:.1f}" rx="3" style="fill:{PAD};stroke:{TRACK};stroke-width:1"/>')
        f.raw(f'<path d="M{x:.1f},{by + 0.6 * t:.1f} V{ys[r]:.1f}" style="stroke:{TRACK};stroke-width:{0.15 * t:.1f};stroke-linecap:round"/>')
    for k in range(n):
        x, r = bx + k * 0.5 * t, k % 3
        f.raw(f'<circle cx="{x:.1f}" cy="{ys[r]:.1f}" r="{0.225 * t:.1f}" style="fill:var(--fig-bg);stroke:var(--gold);stroke-width:{0.15 * t:.1f}"/>')
    f.wire((bx + n * 0.5 * t - 8, ys[0] - 0.3 * t), "v", ys[2] + 0.3 * t, both=True, role="io", width=1.4)
    f.text(bx + n * 0.5 * t + 2, (ys[0] + ys[2]) / 2, "1.7", 13, anchor="start", weight=650)
    f.text(bx - 16, 262, "每只脚的线从前面两行的过孔之间穿过去。", 12.5, "f-ink2", anchor="start")
    f.text(bx - 16, 282, "过孔小一点，0.5 mm，两行就够，", 12.5, "f-ink2", anchor="start")
    f.text(bx - 16, 302, "往外占的地方只剩一半。", 12.5, "f-ink2", anchor="start")
    return f


@fig("pcblayout_paper")
def paper():
    f = Fig(860, 268)
    ONE = {"1": {"A": 4, "B": 2}, "2": {"A": 6, "B": 2, "C": 8}, "3": {"B": 2, "C": 6}}
    TWO = {"1": {"A": 4, "B": 2}, "2": {"B": 4, "C": 2}, "3": {"C": 2}}
    for x0, wants, title, sub in ((14, ONE, "例 1：三个信号都看中 B", "B 最便宜，可是只容得下一个"), (452, TWO, "例 2：3 没有别的路", "要给 3 让出 C，2 得先去挤 1")):
        f.text(x0, 16, title, 14.5, anchor="start", weight=700)
        f.text(x0, 38, sub, 12.5, "f-ink2", anchor="start")
        ys = {k: 88 + 66 * i for i, k in enumerate("123")} | {k: 88 + 66 * i for i, k in enumerate("ABC")}
        for s, ways in wants.items():
            for spot, cost in ways.items():
                xa, xb = x0 + 62, x0 + 310
                best = cost == min(ways.values())
                f.raw(f'<line x1="{xa}" y1="{ys[s]}" x2="{xb}" y2="{ys[spot]}" style="stroke:{"var(--hot)" if best else "var(--fig-wire)"};stroke-width:{2.6 if best else 1.5}"/>')
                k = 0.3 if s != "2" else 0.36
                f.text(xa + (xb - xa) * k, ys[s] + (ys[spot] - ys[s]) * k, str(cost), 13, "t-hot" if best else "f-ink", weight=700, mono=True, over=True, extra='style="paint-order:stroke;stroke:var(--fig-bg);stroke-width:6px"')
        for s in "123":
            f.raw(f'<circle cx="{x0 + 44}" cy="{ys[s]}" r="18" class="f-comb" stroke-width="1.5"/>')
            f.text(x0 + 44, ys[s], s, 15, weight=700, mono=True)
        for c in "ABC":
            f.rect(x0 + 310, ys[c] - 18, 52, 36, "f-io", 7, 'stroke-width="1.5"')
            f.text(x0 + 336, ys[c], c, 15, weight=700, mono=True)
        f.text(x0 + 44, 252, "信号", 12, "f-ink2")
        f.text(x0 + 336, 252, "路口", 12, "f-ink2")
    return f


@fig("pcblayout_row")
def row():
    """一整行同时往外走一步。数是照着 lee_row.sv 的算式当场算的。"""
    f, n, cw = Fig(860, 372), 14, 31
    x0 = 206
    walls = {"上": {0, 13}, "中": {0, 8, 9, 13}, "下": {0, 8, 13}}
    front = {"上": {5}, "中": {4, 6}, "下": {5, 10}}
    seen = {"上": {4, 6}, "中": {5}, "下": {4, 6}}

    def cells(y, name, sub, marks):
        f.text(x0 - 14, y + 9, name, 13.5, anchor="end", weight=700)
        f.text(x0 - 14, y + 26, sub, 11.5, "f-ink2", anchor="end")
        for i in range(n):
            role, t = marks(i)
            f.rect(x0 + i * cw, y, cw - 2, 32, role, 4, 'stroke-width="1.1"')
            if t:
                f.text(x0 + i * cw + cw / 2 - 1, y + 16, t, 13, weight=700, mono=True)

    def line(k):
        def m(i):
            if i in walls[k]:
                return "b-io", ""
            return ("f-comb", "1") if i in front[k] else ("f-seq", "·") if i in seen[k] else ("f-paper", "")
        return m
    for k, (r, name, sub) in enumerate((("上", "上一行", "above"), ("中", "这一行", "here"), ("下", "下一行", "below"))):
        cells(14 + 40 * k, name, sub, line(r))
    h = front["中"]
    grow = {i for i in range(n) if i in front["上"] or i in front["下"] or i - 1 in h or i + 1 in h}
    fresh = grow - walls["中"] - seen["中"] - h
    y = 184
    f.text(x0 + n * cw / 2, 152, "上面的，下面的，左边挪过来的，右边挪过来的，全部“或”起来", 13, "f-ink2")
    f.wire((x0 + n * cw / 2, 164), "v", y - 4, width=2)
    cells(y, "够得着的", "grow", lambda i: ("f-gold", "1") if i in grow else ("f-paper", ""))
    f.text(x0 + n * cw / 2, y + 52, "去掉墙，去掉已经到过的", 13, "f-ink2")
    f.wire((x0 + n * cw / 2, y + 64), "v", y + 82, width=2)
    cells(y + 86, "新的一圈", "fresh", lambda i: ("f-hot", "1") if i in fresh else ("f-paper", ""))
    f.text(x0, y + 146, "十四格，一个时钟。真的字有 2W 位：正面和反面并排，另一面的格子就是隔着 W 位的那一位。", 13, "f-ink2", anchor="start")
    for x, role, t in ((664, "f-comb", "这一圈"), (664, "f-seq", "更早到过"), (664, "b-io", "墙")):
        i = ("这一圈", "更早到过", "墙").index(t)
        f.rect(x, 20 + i * 34, 24, 22, role, 4, 'stroke-width="1.1"')
        f.text(x + 34, 31 + i * 34, t, 12.5, "f-ink2", anchor="start")
    return f
