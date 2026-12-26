"""padring 一章的数据图。曲线由 asic/chip/plots.py 画（读者用 make plot-… 画的是同一份）；版图上的图形取自 asic/chip/rec/shapes_*.json，由 survey.py 从做好的 GDS 里量出来。"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import markup
import runner
from figlib import Fig
from genlib import chart_figure, data_block, gen, table

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "asic" / "chip"
REC = HERE / "rec"
PAD = ["asic/chip/pad.py", "asic/chip/chip.py"]
LATCH = ["asic/chip/latch.py", "asic/chip/latch.sp"]
USES = {"edges": PAD, "ripple": PAD, "power": PAD, "clamp": PAD, "esd": PAD, "latch": LATCH, "latchmap": LATCH, "size": ["asic/chip/size.py", "asic/chip/ring.py"]}


@gen("padring_plot")
def padring_plot(pg, pos, kw, cap):
    """@gen padring_plot 名字 :: 图注　　名字见 plots.PLOTS"""
    r = runner.run(f"python3 -B plots.py {pos[0]} --json", "asic/chip", scope=["asic/chip/plots.py", "asic/spice/xyplot.py", *USES[pos[0]]])
    if r.rc:
        raise RuntimeError(f"plots.py {pos[0]} 返回 {r.rc}\n{r.out[-1500:]}")
    d = json.loads(r.out.strip().splitlines()[-1])
    return chart_figure(pg, d["svgs"], cap, d["head"], d["rows"], ident=f"padring_{pos[0]}", src="计算结果" if pos[0] in ("size", "latchmap") else "ngspice 仿真")


def out(pg, f: Fig, cap: str, name: str, src: str) -> str:
    pg.warns += [f"图 {name}：{w}" for w in f.lint()]
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=name, src=src)


def ring() -> list[dict]:
    with open(HERE / "gen" / "ring.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def kind(r: dict) -> str:
    """s 信号，g 地，p 3.3 V，c 1.2 V。"""
    return "s" if r["kind"] != "power" else {"IOVDD": "p", "VDD": "c"}.get(r["net"], "g")


def shapes(name: str) -> dict:
    return json.loads((REC / f"shapes_{name}.json").read_text(encoding="utf-8"))


@gen("padring_data")
def padring_data(pg, pos, kw, cap):
    """给 src/widgets/padring_size.js：一圈焊盘，逆时针，从 1 号引脚开始。"""
    return data_block("padring-ring", [[kind(r), r["net"]] for r in ring()])


ROLE = {"s": "data", "g": "mem", "p": "gold", "c": "ctl"}


@gen("padring_ring")
def padring_ring(pg, pos, kw, cap):
    """一圈焊盘，照芯片正面看过去的样子。"""
    f, x0, y0, side = Fig(860, 640), 230, 105, 400
    S = side / 1760
    f.rect(x0, y0, side, side, "f-io", rx=2)
    f.rect(x0 + 365 * S, y0 + 365 * S, side - 730 * S, side - 730 * S, "f-comb", rx=2)
    f.text(x0 + side / 2, y0 + side / 2 - 9, "电路放在这里", 13.5, "t-comb", weight=650)
    f.text(x0 + side / 2, y0 + side / 2 + 13, "1.03 mm 见方", 12, "f-ink2")
    by: dict[str, list[dict]] = {}
    for r in ring():
        by.setdefault(r["side"], []).append(r)
    for s, rs in by.items():
        for k, r in enumerate(rs):
            role, a = ROLE[kind(r)], (320 + 80 * k) * S
            name = f"{r['pin']}  {r['net']}" if r["pin"] != "49" else r["net"]
            cls, wt = ("f-ink", None) if r["pin"] != "49" else ("t-mem", 650)
            w, long, bond = 80 * S - 1.4, 180 * S, 70 * S
            if s in ("west", "east"):
                y = y0 + a + 0.7 if s == "west" else y0 + side - a - 80 * S + 0.7
                f.rect(x0 + 140 * S if s == "west" else x0 + side - 320 * S, y, long, w, f"f-{role}", rx=1)
                f.rect(x0 + 70 * S if s == "west" else x0 + side - 140 * S, y + 1, bond, w - 2, f"b-{role}", rx=1)
                f.text(x0 - 10 if s == "west" else x0 + side + 10, y + w / 2, name, 11.5, cls, anchor="end" if s == "west" else "start", weight=wt)
            else:
                x = x0 + a + 0.7 if s == "south" else x0 + side - a - 80 * S + 0.7
                f.rect(x, y0 + side - 320 * S if s == "south" else y0 + 140 * S, w, long, f"f-{role}", rx=1)
                f.rect(x + 1, y0 + side - 140 * S if s == "south" else y0 + 70 * S, w - 2, bond, f"b-{role}", rx=1)
                cx, cy = x + w / 2, y0 + side + 10 if s == "south" else y0 - 10
                f.text(cx, cy, name, 11.5, cls, anchor="end" if s == "south" else "start", weight=wt, extra=f'transform="rotate(-90 {cx:g} {cy:g})"', over=True)
    for k, (role, t) in enumerate((("data", "信号，41 个"), ("gold", "3.3 V，3 个"), ("ctl", "1.2 V，3 个"), ("mem", "地，9 个：封装上没有它们的脚"))):
        x = 60 + (0, 170, 330, 490)[k]
        f.rect(x, 620, 16, 12, f"b-{role}", rx=2)
        f.text(x + 23, 626, t, 12.5, "f-ink2", anchor="start")
    return out(pg, f, cap, "padring_ring", "照 gen/ring.csv 画")


Z = {"Activ": (-0.4, 0), "Cont": (0, .64), "Metal1": (.64, 1.06), "Via1": (1.06, 1.6), "Metal2": (1.6, 2.09), "Via2": (2.09, 2.63), "Metal3": (2.63, 3.12), "Via3": (3.12, 3.66), "Metal4": (3.66, 4.15),
     "Via4": (4.15, 4.69), "Metal5": (4.69, 5.18), "TopVia1": (5.18, 6.03), "TopMetal1": (6.03, 8.03), "TopVia2": (8.03, 10.83), "TopMetal2": (10.83, 13.83)}


@gen("padring_cut")
def padring_cut(pg, pos, kw, cap):
    """从芯片的边缘往里切一刀：横向是真的比例，竖着放大了七倍半。"""
    d = shapes("cut")["pad"]
    f, x0, base, S, V = Fig(860, 372), 62, 286, 1.9, 15.0
    X, Y = lambda u: x0 + u * S, lambda z: base - z * V  # noqa: E731
    f.rect(4, Y(13.83), x0 - 4, 13.83 * V + 40, "f-plain", rx=0, extra='stroke-dasharray="4 4"')                # 划片槽：刀从这里过，硅和玻璃都磨掉
    f.rect(X(0), Y(0), 416 * S, 40, "f-io", rx=0)
    f.rect(X(0), Y(13.83), 416 * S, 13.83 * V, "f-paper", rx=0)
    # 钝化层：到处都盖着，只在两个地方开口：封口环外面的那道沟，和焊盘
    last = 0.0
    for a, b in [*d["Passiv"], [416, 416]]:
        f.rect(X(last), Y(15.73), (a - last) * S, 1.9 * V, "f-gold", rx=0)
        last = b
    for a, b in d["NWell"]:
        f.rect(X(a), Y(0), (b - a) * S, 16, "f-comb", rx=0, extra='stroke-width="0.6"')
    for lay, (lo, hi) in Z.items():
        for a, b in d[lay]:
            if a >= 416:
                continue
            w = (min(b, 416) - a) * S
            cls = "b-seq" if lay == "Activ" else "b-io" if "Via" in lay or lay == "Cont" else "b-ctl"
            f.raw(f'<rect x="{X(a):.2f}" y="{Y(hi):.2f}" width="{max(w, 0.35):.2f}" height="{(hi - lo) * V:.2f}" class="{cls}" style="opacity:{1 if cls != "b-io" else .8}"/>')
    top = Y(15.73)
    f.text(33, top - 31, "划片槽", 12, "t-hot", weight=650)
    f.text(33, Y(5), "刀从\n这里\n过", 12, "t-hot")
    f.wire((33, top - 20), "v", Y(9.2), role="hot", width=2)
    f.raw(f'<path d="M{X(0):.1f},{Y(9.2):.1f} l9,6 l7,-9 l9,10 l8,-8 l8,9 l7,-7 L{X(31.8):.1f},{Y(9.4):.1f}" class="s-hot" fill="none" stroke-width="1.8"/>')
    f.text(X(38), Y(9.4), "裂纹到墙为止", 12, "t-hot", anchor="start")
    for a, b, t in ((25, 29.2, ""), (32.2, 36.4, ""), (70, 143, "打线焊盘"), (143, 320, "IO 单元，180 µm"), (325.8, 360.8, "内核的电源环"), (365, 416, "电路")):
        if t:
            f.brace(X(a), X(b), top - 8, t, up=True, size=12)
    f.text(X(24.5), base + 58, "玻璃断开", 12, "f-ink2", anchor="end")
    f.text(X(277), Y(14.8), "钝化层：盖在最上面的一层玻璃，在焊盘上开了窗", 12, "t-gold", weight=600)
    for z, t in ((12.33, "TopMetal2"), (4.93, "Metal5"), (3.9, "Metal4"), (2.87, "Metal3"), (1.85, "Metal2"), (0.85, "Metal1")):
        f.text(X(343), Y(z), t, 11, "f-ink2", mono=True)
    f.text(X(385), Y(9.3), "TopMetal1", 11, "f-ink2", mono=True)
    f.wire((X(27.1), base + 50), "v", Y(13.9), role="gold", dash=True, arrow=False, width=1.2)
    f.text(X(38), base + 77, "封口环：从硅一直连到顶的金属墙，4.2 µm 厚", 12, "t-ctl", weight=650, anchor="start")
    f.wire((X(34.3), base + 77), "v", base + 3, role="ctl", arrow=False, width=1.2)
    f.wire((X(34.3), base + 77), "h", X(37), role="ctl", arrow=False, width=1.2)
    for a, b, t in ((147, 200, "地"), (206, 259, "3.3 V"), (264, 276, "地"), (280, 298, "1.2 V"), (300, 318, "地")):
        f.text(X((a + b) / 2), base + 58, t, 11.5, "f-ink2")
        f.line(X(a), base + 47, X(b), base + 47, role="ctl", width=2)
    for u in (0, 100, 200, 300, 400):
        f.line(X(u), base + 40, X(u), base + 44, role="ink")
    f.text(X(416), base + 77, "从芯片边缘量起 416 µm", 11.5, "f-ink2", anchor="end")
    return out(pg, f, cap, "padring_cut", "从 GDS 里量")


@gen("padring_cells")
def padring_cells(pg, pos, kw, cap):
    """两个 IO 单元在硅面上的样子。"""
    d = shapes("cells")
    f, S, y0 = Fig(860, 640), 3.15, 596
    CLS = (("well", "f-comb", .55), ("ptap", "b-mem", .8), ("ntap", "b-comb", .75), ("ndio", "b-data", 1), ("pdio", "b-seq", 1), ("nmos", "b-data", 1), ("pmos", "b-seq", 1), ("res", "b-gold", 1), ("gate", "b-hot", 1))

    def cell(name: str, x0: float) -> None:
        f.rect(x0, y0 - 180 * S, 80 * S, 180 * S, "f-paper", rx=0)
        for key, cls, op in CLS:
            for poly in d[name][key]:
                path = "".join("M" + " L".join(f"{x0 + min(80, max(0, r[k])) * S:.1f},{y0 - r[k + 1] * S:.1f}" for k in range(0, len(r), 2)) + "Z" for r in poly)
                f.raw(f'<path d="{path}" class="{cls}" fill-rule="evenodd" style="opacity:{op};stroke-width:.5"/>')

    left, right = 175, 435
    cell("IOPadOut16mA", left)
    cell("IOPadIOVdd", right)
    f.text(left + 40 * S, 16, "输出单元，16 mA", 13.5, "f-ink", weight=650)
    f.text(right + 40 * S, 16, "3.3 V 电源单元", 13.5, "f-ink", weight=650)

    def tag(x: float, y_um: float, t: str, to: float, anchor: str, role: str = "ink") -> None:
        y = y0 - y_um * S
        f.text(x, y, t, 12, f"t-{role}" if role != "ink" else "f-ink", anchor=anchor, weight=600)
        f.line(x + (6 if anchor == "end" else -6), y, to, y, role="io", width=1)

    L = left - 14
    tag(L, 151, "电平转换", left + 33 * S, "end")
    tag(L, 121, "衬底的抽头，一大片", left + 6 * S, "end", "mem")
    tag(L, 76, "P 管，16 根手指", left + 33 * S, "end", "seq")
    tag(L, 59, "通往 3.3 V 的二极管", left + 23 * S, "end", "seq")
    tag(L, 25, "通往地的二极管", left + 24 * S, "end", "data")
    tag(L, 11, "N 管，8 根手指", left + 33 * S, "end", "data")
    R = right + 80 * S + 14
    tag(R, 93.5, "反相器", right + 62 * S, "start")
    tag(R, 77, "电容：14 块大栅极", right + 76 * S, "start", "hot")
    tag(R, 50, "电阻：26 条多晶硅", right + 60 * S, "start", "gold")
    tag(R, 22, "钳位管：172 根手指", right + 74 * S, "start", "data")
    f.text(left + 40 * S, y0 + 16, "这一头朝外，挨着打线焊盘", 12, "f-ink2")
    f.text(right + 40 * S, y0 + 16, "宽 80 µm，长 180 µm", 12, "f-ink2")
    for k, (cls, t) in enumerate((("f-comb", "N 阱"), ("b-comb", "N 阱的抽头"), ("b-mem", "衬底的抽头"), ("b-data", "N+"), ("b-seq", "P+"), ("b-hot", "栅极"))):
        x = 128 + (0, 74, 192, 306, 372, 438)[k]
        f.rect(x, y0 + 30, 16, 11, cls, rx=2)
        f.text(x + 22, y0 + 35.5, t, 12, "f-ink2", anchor="start")
    return out(pg, f, cap, "padring_cells", "从 IHP 的 GDS 里量")


# 小电脑的十二块宏各是什么：左边一列从下往上，再是右边的两块（asic/chip/designs/computer/config.yaml 里的次序）
MACROS = [("I-cache", "512 × 32"), ("I-cache", "512 × 32"), ("tag", "64 × 22"), ("tag", "64 × 22"), ("分支预测 BTB", "64 × 32"), ("分支预测 BTB", "64 × 32"), ("tag", "64 × 32"), ("tag", "64 × 32"),
          ("D-cache", "512 × 32"), ("D-cache", "512 × 32"), ("片上 RAM\n", "1024 × 32"), ("终端的字符内存\n", "1024 × 32")]


def macro_names(design: str, d: dict) -> list[str]:
    """每块宏上写什么字。"""
    size = [re.sub(r"RM_IHPSG13_\dP_(\d+)x(\d+)_.*", r"\1 × \2", n) for n, *_ in d["ram"]]
    if design != "computer":
        return size
    order = sorted(range(len(size)), key=lambda k: (d["ram"][k][1] > d["die"][0] / 2, d["ram"][k][2]))
    if [size[k] for k in order] != [s for _, s in MACROS]:
        raise RuntimeError("小电脑的宏换过位置了：把 gens/padring.py 里的 MACROS 重新对一遍")
    return [f"{MACROS[order.index(k)][0]}  {size[k]}".replace("\n ", "\n") for k in range(len(size))]


def floor(f: Fig, x0: float, y0: float, size: float, d: dict, title: str, names: list[str]) -> None:
    W, H = d["die"]
    S = size / max(W, H)
    X, Y = lambda u: x0 + u * S, lambda v: y0 + H * S - v * S  # noqa: E731
    f.rect(x0, y0, W * S, H * S, "f-io", rx=1)
    s = d["seal"]
    f.rect(X(s[0] + 32), Y(s[3] - 32), (s[2] - s[0] - 64) * S, (s[3] - s[1] - 64) * S, "f-plain", rx=2, extra='style="stroke:var(--ctl);stroke-width:1.2"')
    f.rect(X(365), Y(H - 365), (W - 730) * S, (H - 730) * S, "f-paper", rx=0)
    kinds = {"IOVdd": "gold", "Vdd": "ctl", "IOVss": "mem", "Vss": "mem"}
    for n, a, b, c, e in d["io"]:
        f.raw(f'<rect x="{X(a):.1f}" y="{Y(e):.1f}" width="{(c - a) * S:.1f}" height="{(e - b) * S:.1f}" class="f-{kinds.get(n, "data")}" style="stroke-width:.6"/>')
    for a, b, c, e in d["pad"]:
        f.raw(f'<rect x="{X(a):.1f}" y="{Y(e):.1f}" width="{(c - a) * S:.1f}" height="{(e - b) * S:.1f}" class="b-gold" style="opacity:.75"/>')
    g, runs = d["grid"], {}                                          # 一样浓的格子横着连成一条，一种浓度只画一笔
    for i, j, a in sorted(d["cells"], key=lambda q: (q[1], q[0])):
        r = runs.setdefault(min(6, int(a * 6) + 1), [])
        if r and r[-1][1] == j and r[-1][0] + r[-1][2] == i:
            r[-1][2] += 1
        else:
            r.append([i, j, 1])
    for level, r in sorted(runs.items()):
        f.raw(f'<path d="{"".join(f"M{X(i * g):.1f},{Y((j + 1) * g):.1f}h{n * g * S:.1f}v{g * S:.1f}h-{n * g * S:.1f}z" for i, j, n in r)}" class="b-comb" style="opacity:{.1 + .15 * level:.2f};stroke:none"/>')
    for (_, a, b, c, e), t in zip(d["ram"], names):
        f.rect(X(a), Y(e), (c - a) * S, (e - b) * S, "f-seq", rx=1)
        if (c - a) * S > 60:
            f.text(X((a + c) / 2), Y((b + e) / 2), t, 11.5, "t-seq", weight=600)
    f.text(x0 + W * S / 2, y0 - 13, title, 13, "f-ink", weight=650)


@gen("padring_floor")
def padring_floor(pg, pos, kw, cap):
    """@gen padring_floor hello sram :: 图注　　两颗芯片的平面图，同一个比例。"""
    ds = [shapes(f"floor_{p}") for p in pos]
    biggest = max(d["die"][0] for d in ds)
    room = (840 - 24 * (len(ds) - 1)) / len(ds) if len(ds) > 1 else 560
    f, x = Fig(860, room + 66), 10 if len(ds) > 1 else 150
    title = {"hello": "第一颗：只会打招呼", "sram": "第二颗：多了两块 SRAM 宏", "computer": "小电脑"}
    for p, d in zip(pos, ds):
        size = room * d["die"][0] / biggest
        floor(f, x, 28 + room - size, size, d, f"{title[p]}，{d['die'][0] / 1000:g} mm 见方", macro_names(p, d))
        x += room + 24
    y = 28 + room + 22
    for k, (cls, t) in enumerate((("b-comb", "标准单元，越浓越挤"), ("f-seq", "SRAM 宏"), ("f-data", "信号的 IO 单元"), ("f-gold", "3.3 V"), ("f-ctl", "1.2 V"), ("f-mem", "地"))):
        x = 60 + (0, 175, 285, 425, 505, 585)[k]
        f.rect(x, y - 6, 16, 12, cls, rx=2)
        f.text(x + 22, y, t, 12, "f-ink2", anchor="start")
    return out(pg, f, cap, "padring_floor_" + "_".join(pos), "从 GDS 里量")


@gen("padring_fill")
def padring_fill(pg, pos, kw, cap):
    """@gen padring_fill sram Metal2 :: 图注　　每一小格里金属占几成，填充以前和以后。"""
    d = shapes(f"fill_{pos[0]}")[pos[1]]
    n = len(d["before"]["rows"])
    shots = [("before", "填充以前"), ("blocks", "撒完填充块"), ("after", "再补上短线")] if "blocks" in d else [("before", "填充以前"), ("after", "填充以后")]
    size, pitch = (330.0, 390) if len(shots) == 2 else (262.0, 285)
    f, x1 = Fig(860, size + 78), (860 - pitch * (len(shots) - 1) - size) / 2
    c = size / n
    step = (5, 15, 25, 35, 50, 65)
    for k, (when, zh) in enumerate(shots):
        x0, g, runs = x1 + k * pitch, d[when], {}
        f.text(x0 + size / 2, 14, f"{zh}：整片 {g['total']:g} %", 13, "f-ink", weight=650)
        for j, row in enumerate(g["rows"]):                       # 一种颜色一笔，格子之间留一条细缝
            for i, v in enumerate(row):
                runs.setdefault(1 + sum(v >= s for s in step), []).append(f"M{x0 + i * c:.1f},{28 + (n - 1 - j) * c:.1f}h{c - .8:.1f}v{c - .8:.1f}h-{c - .8:.1f}z")
        for q, r in sorted(runs.items()):
            f.raw(f'<path d="{"".join(r)}" class="c-q{q}"/>')
        bad = g["low"] < 25
        f.text(x0 + size / 2, 28 + size + 14, f"800 µm 的窗口：最空 {g['low']:g} %，最满 {g['high']:g} %", 12, "t-hot" if bad else "f-ink2", weight=650 if bad else None)
    for k, t in enumerate(("0 – 5 %", "5 – 15", "15 – 25", "25 – 35", "35 – 50", "50 – 65", "65 以上")):
        f.rect(110 + 96 * k, size + 59, 16, 12, f"c-q{k + 1}", rx=2)
        f.text(131 + 96 * k, size + 65, t, 12, "f-ink2", anchor="start")
    return out(pg, f, cap, f"padring_fill_{pos[0]}", "从 GDS 里量")


@gen("padring_sram")
def padring_sram(pg, pos, kw, cap):
    """IHP 的 SRAM 宏：越大的宏，每一位越便宜；双口的贵一倍多。"""
    import sys
    sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "asic" / "spice")]
    import asic
    import pdks
    from xyplot import xy
    ms = asic.srams(pdks.get("ihp"))
    one, two = [m for m in ms if m["rw"] == 1], [m for m in ms if m["rw"] == 2]
    fixed, k = asic.sram_fit(one)                                    # 面积 = 固定的一份 + 每位一份，和 make 打印的是同一个拟合
    xs = [900 * 1.06 ** i for i in range(100)]
    svg = xy([("单口", [m["bits"] for m in one], [m["per_bit"] for m in one], {"only_dots": True, "color": 1}), ("双口", [m["bits"] for m in two], [m["per_bit"] for m in two], {"only_dots": True, "color": 2}),
              (f"单口的拟合：{fixed:,.0f} µm² 外围，再加每位 {k:.2f} µm²", xs, [fixed / x + k for x in xs], {"color": 1, "dash": True})],
             title="IHP 的 30 种 SRAM 宏，每一位占多大的面积", xlabel="一块宏里有多少位", ylabel="µm² / 位", w=780, h=310, xlog=True, ylim=(0, 30), xlim=(900, 300000), yticks=[0, 5, 10, 15, 20, 25, 30])
    rows = [[m["ports"], f"{m['words']} × {m['width']}", f"{m['bits']:,}", f"{m['size'][0]:.0f} × {m['size'][1]:.0f}", f"{m['per_bit']:.1f}"] for m in ms]
    return chart_figure(pg, [svg], cap, ["口", "字 × 位", "一共多少位", "宽 × 高 µm", "µm² / 位"], rows, ident="padring_sram", align="..rrr", src="IHP 的数据手册")


def card(design: str) -> dict[str, str]:
    """从录下来的成绩单和用时表里取数，写成表里要的样子。"""
    t = (REC / f"{design}.txt").read_text(encoding="utf-8")
    first = (REC / f"{design}_steps.txt").read_text(encoding="utf-8").splitlines()[0]
    g = lambda pat, text=t: [float(x.replace(",", "")) for x in re.search(pat, text).groups()]  # noqa: E731
    side, area = g(r"([\d,]+) × [\d,]+ µm = ([\d.]+) mm²")
    cells, used, wire, core = (g(pat)[0] for pat in (r"([\d,]+) 个标准单元", r"占了 ([\d.]+) %", r"连线\s+([\d,]+) mm", r"内核占 ([\d.]+) mW"))
    m = re.search(r"合计 (\d+) 分 (\d+) 秒", first)
    minutes = round(int(m[1]) + int(m[2]) / 60)
    ram = re.search(r"(\d+) 个 SRAM 宏", t)
    setup, hold = g(r"最少还剩 (-?[\d.]+) ns，保持时间最少还剩 (-?[\d.]+) ns")
    dv, dg = g(r"电源低 ([\d.]+) mV，地高 ([\d.]+) mV")
    return {"边长": f"{side / 1000:.2f} mm，{area:.2f} mm²", "标准单元": f"{cells:,.0f}", "SRAM 宏": ram[1] if ram else "0", "放电路的地方，用掉": f"{used:.0f} %",
            "连线": f"{wire:,.0f} mm" if wire < 1000 else f"{wire / 1000:.1f} m", "25 MHz 下，建立时间还剩": f"{setup:.1f} ns", "保持时间还剩": f"{hold:.2f} ns", "内核的功耗": f"{core:.1f} mW",
            "最远的单元，电源低、地高": f"{dv:.1f} mV、{dg:.1f} mV", "从头做一遍": f"{minutes} 分钟" if minutes < 100 else f"{minutes / 60:.1f} 小时"}


@gen("padring_three")
def padring_three(pg, pos, kw, cap):
    """@gen padring_three hello sram computer　　几颗芯片排在一起，数都取自录下来的成绩单。"""
    zh = {"hello": "第一颗", "sram": "第二颗", "computer": "小电脑"}
    cs = [card(d) for d in pos]
    return table(["", *[zh[d] for d in pos]], [[k, *[markup.inline(c[k], pg) for c in cs]] for k in cs[0]], "." + "r" * len(pos))


@gen("padring_slow")
def padring_slow(pg, pos, kw, cap):
    """@gen padring_slow computer :: 图注　　两条最慢的路，时间各花在哪里。数取自录下来的 rec/computer_slow.txt。"""
    t = (REC / f"{pos[0]}_slow.txt").read_text(encoding="utf-8")
    two = lambda name: [float(x) for x in re.search(rf"^\s*{name}\s+(-?[\d.]+)(?:（\d+ 个门）)?\s+(-?[\d.]+)", t, re.M).groups()]  # noqa: E731
    gates, ends = re.findall(r"（(\d+) 个门）", t), re.search(r"^\s*到\s+(\S+)\s+(\S+)", t, re.M).groups()
    seg = {r: two(r) for r in ("等时钟沿", "时钟树", "触发器或宏", "门和连线", "IO 单元", "还剩", "对面要提前", "时钟不准")}
    f, x0, S = Fig(860, 268), 20, 19.5
    for k, zh in enumerate(("出门最紧的一条", "门里最慢的一条")):
        y, x = 40 + 112 * k, x0
        f.text(x0, y - 14, f"{zh}，到 {ends[k]}", 13, "f-ink", anchor="start", weight=650)
        logic = seg["触发器或宏"][k] + seg["门和连线"][k]
        parts = [("plain", seg["等时钟沿"][k], "等时钟的下降沿"), ("ctl", seg["时钟树"][k], "时钟树"), ("comb", logic, f"触发器和 {gates[k]} 个门"), ("gold", seg["IO 单元"][k], "IO 单元"),
                 ("data", seg["还剩"][k], "还剩"), ("plain", seg["对面要提前"][k] + seg["时钟不准"][k], "留给板子对面" if k == 0 else "建立时间和时钟不准")]
        for role, v, name in parts:
            if not v:
                continue
            w, say = v * S, f"{name} {f'{v:.2f}'.rstrip('0').rstrip('.')}"
            f.rect(x, y, w, 38, f"f-{role}", rx=1, extra='stroke-dasharray="4 3"' if name == "还剩" else "")
            if w > len(say) * 9:
                f.text(x + w / 2, y + 19, say, 12.5, "f-ink", weight=650 if name in ("还剩", "IO 单元") else None)
            else:                                                 # 太窄，字写在底下：时钟树靠右对齐，别的靠左
                left = role == "ctl" and k == 0 or x + w > 700
                f.text(x + w - 5 * (role == "ctl") if left else x + 5 * (role != "ctl"), y + 51, say, 11.5, "f-ink2", anchor="end" if left else "start")
            x += w
    f.line(x0, 230, x0 + 42 * S, 230, "io", 1)
    for n in range(0, 41, 5):
        f.line(x0 + n * S, 226, x0 + n * S, 234, "io", 1)
        f.text(x0 + n * S, 246, f"{n}" if n else "0 ns", 11.5, "f-ink2", anchor="middle" if n else "start")
    f.line(x0 + 40 * S, 22, x0 + 40 * S, 190, "io", 1, dash=True)
    return out(pg, f, cap, "padring_slow", "时序报告，最慢的工艺角")


@gen("padring_breaks")
def padring_breaks(pg, pos, kw, cap):
    """十一处故意弄坏的地方，由谁抓住：取自录下来的 rec/breaks.txt。"""
    who = {"Metal2 的两根线只隔 0.15 µm": "IHP 的设计规则", "同一处毛病，换 Magic 来查": "Magic 的设计规则", "封口环上切开一道 2 µm 的缝": "IHP 的设计规则", "一个角上的 Metal3 没有填充": "密度", "填充里留下 5 nm 宽的一条": "IHP 的额外规则", "一个 3.3 V 焊盘没有接上": "焊盘之间的通断",
           "两个焊盘摆反了": "从 GDS 量焊盘的次序", "两盏灯的控制线接反了": "LVS", "规则文件里抄错一个数": "IHP 的考题", "检查做到一半就断了": "成绩单", "SRAM 宏的包装写错": "和普通数组对着比"}
    rows = []
    for t in (REC / "breaks.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"(抓住了|没抓住)\s+(.+?)\s{2,}(\d+) s\s+(.*)$", t)
        if m:
            say = re.sub(r"^(FAIL\s+|错 .*?(?=报了 ))", "", m[4])                # 去掉检查程序自己的开场白，只留它说的那句话
            rows.append([m[2], who[m[2]], markup.inline(say[:110].rstrip("；"), pg)])
    if len(rows) != len(who):
        raise RuntimeError(f"rec/breaks.txt 里认出 {len(rows)} 行，应当是 {len(who)}")
    return table(["弄坏了什么", "谁抓住的", "它说了什么"], rows)
