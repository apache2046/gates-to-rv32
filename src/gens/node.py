"""node 一章的数据图和部件数据。数都来自 asic/node 里各个程序的 json 输出。"""
from __future__ import annotations

import json
from html import escape

import chart
import runner
from figlib import Fig
from genlib import chart_figure, data_block, gen, lab_module
from markup import figure

xyplot = lab_module("asic/spice/xyplot.py")
si, xy = xyplot.si, xyplot.xy
DIR = "asic/node"
CORE_DEPS = ["asic/designs.txt", "cpu/common", "cpu/trap/*.sv", "cpu/tb/synth_top.sv", "tools/asic.py", "tools/pdks.py"]


def data(cmd: str, files: str, deps: list[str] | None = None) -> dict:
    """运行 python3 -B <cmd>，读它最后一行的 JSON。files：这条命令用到的程序和数据。"""
    r = runner.run(f"python3 -B {cmd}", DIR, save=[], deps=deps, scope=[f"{DIR}/{f}" for f in files.split()])
    if r.rc:
        raise RuntimeError(r.out[-1500:])
    return json.loads(r.out.splitlines()[-1])


def sizes() -> dict:
    return data("width.py json", "width.py nodes.py tab.py data/nodes.csv data/irds.csv")


def field() -> dict:
    return data("field.py json", "field.py tab.py")


# ───────────────────────── 名字和尺寸 ─────────────────────────
@gen("node_names")
def names(pg, pos, kw, cap):
    d = {r["process"]: r for r in sizes()["nodes"]}
    line = ["SKY130", "Intel 22 nm", "Intel 14 nm", "Intel 10 nm", "TSMC N7", "TSMC N5", "TSMC N3E", "TSMC N2", "Intel 18A"]
    pick = lambda k: [(d[p]["name_nm"], d[p][k]) for p in line if d[p][k]]             # noqa: E731
    g, m = pick("gate_pitch"), pick("metal_pitch")
    svg = xy([("栅距", [a for a, _ in g], [b for _, b in g], {"dots": True, "color": 1, "label": "栅距", "dy": -3}), ("最密的金属间距", [a for a, _ in m], [b for _, b in m], {"dots": True, "color": 3, "label": "金属间距", "dy": 3}),
              ("名字自己说的", [130, 1.8], [130, 1.8], {"dash": True, "color": 2, "label": "名字"})],
             title="名字一路往下掉，尺寸早就放慢了", xlabel="工艺名字里的数，nm", ylabel="真正的尺寸，nm", xlog=True, ylog=True, w=700, h=360, xlim=(150, 1.6), ylim=(1.5, 600),
             xticks=[130, 22, 14, 10, 7, 5, 3, 2], yticks=[2, 5, 10, 20, 50, 100, 200, 500], xname="名字 {} nm", yname="{} nm")
    f = lambda v: "–" if v is None else f"{v:g}"                                         # noqa: E731
    rows = [[escape(p), f(r["year"]), f(r["gate_pitch"]), f(r["metal_pitch"]), f(r["cell_high"]), f(r["fin_pitch"]), f(r["gate_len"])] for p, r in d.items()]
    return chart_figure(pg, [svg], cap, ["工艺", "年份", "栅距", "金属间距", "单元高", "鳍距", "栅长"], rows, ident="node_names", src="出处见 data/SOURCE.txt")


# ───────────────────────── 栅极管不管得住 ─────────────────────────
LEVEL = [(0.03, "不到 3%"), (0.10, "3 – 10%"), (0.30, "10 – 30%"), (0.60, "30 – 60%"), (1.01, "60% 以上")]
TONE = ["var(--q1)", "var(--q2)", "var(--q3)", "var(--q5)", "var(--q7)"]


@gen("node_field")
def field_map(pg, pos, kw, cap):
    d = field()
    f = Fig(860, 352)
    s = 9.6                                              # 每纳米几个像素
    length = 20 * s

    def panel(kind, x, y, title, sub):
        cols = d["map"][kind]                            # [列][行]，行从硅的表面往里
        n, size = len(cols[0]) - 1, d["size"][kind]
        deep = (size if kind == "plane" else size / 2) * s
        rows = [[max(cols[i][j], 0) for i in range(len(cols))] for j in range(n + 1)]
        cells = [(j * deep / n, rows[j]) for j in range(n)]
        if kind != "plane":
            cells += [(2 * deep - (j + 1) * deep / n, rows[j]) for j in range(n)]
        tall = deep if kind == "plane" else 2 * deep
        dx, dy = length / (len(cols) - 1), deep / n
        for top, r in cells:                             # 同一行里颜色相同的格子连成一条
            i = 0
            while i < len(r) - 1:
                k = next(q for q, (lim, _) in enumerate(LEVEL) if r[i] < lim)
                e = i
                while e < len(r) - 1 and next(q for q, (lim, _) in enumerate(LEVEL) if r[e] < lim) == k:
                    e += 1
                f.raw(f'<rect x="{x + i * dx:.1f}" y="{y + top:.1f}" width="{(e - i) * dx + 0.4:.1f}" height="{dy + 0.4:.1f}" style="fill:{TONE[k]}"/>')
                i = e
        f.box(x, y - 26, length, 20, "栅极", role="ctl", rx=4, size=12)
        if kind == "plane":
            f.box(x, y + tall + 6, length, 20, "衬底", role="io", rx=4, size=12)
        else:
            f.box(x, y + tall + 6, length, 20, "栅极", role="ctl", rx=4, size=12)
        f.rect(x - 46, y, 44, tall, "f-seq", 4, 'stroke-width="1.4"')
        f.rect(x + length + 2, y, 44, tall, "f-seq", 4, 'stroke-width="1.4"')
        f.text(x - 24, y + tall / 2, "源", 13, "t-seq", weight=700)
        f.text(x + length + 24, y + tall / 2, "漏", 13, "t-seq", weight=700)
        f.text(x + length / 2, y - 52, title, 13.5, "f-ink", weight=700)
        f.text(x + length + 56, y + tall / 2, sub, 11.5, "f-ink2", anchor="start")
        return y + tall

    panel("plane", 70, 62, "平面管", "耗尽层\n深 25 nm")
    b = panel("fin", 472, 58, "鳍", "厚 6.5 nm，两面都有栅极\n（从上往下看）")
    panel("wire", 472, b + 98, "线", "直径 6.5 nm，\n一整圈都是栅极")
    for k, (_, t) in enumerate(LEVEL):
        x = 440 + k * 84
        f.raw(f'<rect x="{x}" y="326" width="14" height="14" rx="3" style="fill:{TONE[k]};stroke:var(--line)"/>')
        f.text(x + 19, 333, t, 11.5, "f-ink2", anchor="start")
    f.text(432, 333, "漏极占的份额", 11.5, "f-ink2", anchor="end")
    return figure(pg, f.svg(), cap, cls="diagram", ident="node_field")


@gen("node_short")
def short(pg, pos, kw, cap):
    d = field()["curve"]
    sky = data("short.py json", "short.py curves.py ng.py tab.py")
    zh = {"plane": "平面", "fin": "鳍", "wire": "线"}
    col = {"plane": 2, "fin": 1, "wire": 3}

    def one(i, title, unit, top, bottom, log):
        ser = [(zh[k], [p[0] for p in v if p[1 + i] is not None and p[1 + i] <= top * 1.2], [p[1 + i] for p in v if p[1 + i] is not None and p[1 + i] <= top * 1.2], {"color": col[k]}) for k, v in d.items()]
        key = ("slope", "dibl")[i]
        ser.append(("SKY130（ngspice）", [float(n) * 1000 for n in sky], [m[key] for m in sky.values()], {"color": 4, "only_dots": True}))
        return xy(ser, title=title, xlabel="沟道长度 nm", ylabel=unit, xlog=True, ylog=log, xlim=(10, 10000), ylim=(bottom, top), w=354, h=300, xticks=[10, 20, 50, 100, 1000, 5000], xname="沟道 {} nm")
    a = one(0, "斜率：越小越好", "mV / 十倍", 200, 40, False)
    b = one(1, "DIBL：越小越好", "mV / V", 1000, 3, True)
    f = lambda v: "关不断" if v is None else f"{v:.0f}"                                   # noqa: E731
    rows = [[f"{d['plane'][i][0]:g}", *(f(d[k][i][j]) for k in d for j in (1, 2))] for i in range(len(d["plane"]))]
    rows += [[f"{float(n) * 1000:g}（SKY130）", f"{m['slope']:.0f}", f"{m['dibl']:.0f}", "", "", "", ""] for n, m in sky.items()]
    return chart_figure(pg, [a, b], cap, ["沟道 nm", "平面：斜率", "DIBL", "鳍：斜率", "DIBL", "线：斜率", "DIBL"], rows, ident="node_short", src="field.py 和 ngspice")


@gen("node_iv")
def iv(pg, pos, kw, cap):
    d = data("fin.py json", "fin.py curves.py short.py ng.py tab.py data/finfet_idvg.csv")
    (xa, ya, sa), (xb, yb, sb) = d["SKY130"], d["ASAP7"]
    svg = xy([("SKY130 的平面 N 管，漏压 1.8 V", xa, ya, {"color": 2}), ("ASAP7 的 N 鳍，漏压 0.7 V（预测工艺）", xb, yb, {"color": 1})], title="每微米栅宽的电流", xlabel="栅压 V", ylabel="电流，对数刻度", ylog=True, ylim=(1e-14, 2e-3), xlim=(0, 1.8),
             w=700, h=350, yfmt=si("A"), xname="栅压 {} V", notes=[(0.50, 3e-10, f"栅压每降 {sa:.0f} mV，电流小十倍"), (0.02, 3e-6, f"每降 {sb:.0f} mV")])
    at = lambda xs, ys, v: ys[min(range(len(xs)), key=lambda i: abs(xs[i] - v))]                                                    # noqa: E731
    fmt = si("A")
    rows = [[f"{v:g}", fmt(at(xa, ya, v)), fmt(at(xb, yb, v)) if v <= 0.7 else "–"] for v in (0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 1.0, 1.4, 1.8)]
    return chart_figure(pg, [svg], cap, ["栅压 V", "SKY130，每 µm", "ASAP7，每 µm"], rows, ident="node_iv", src="ngspice")


# ───────────────────────── 栅宽 ─────────────────────────
@gen("node_width")
def width(pg, pos, kw, cap):
    d = sizes()["width"]
    svg = chart.hbar_chart([(name, round(100 * both / high)) for name, _, _, both, high in d], title="一个反相器里，每 100 nm 单元高摆得下多宽的栅极", unit=" nm", w=720)
    return chart_figure(pg, [svg], cap, ["工艺", "一只管子", "它的栅宽 nm", "单元高 nm", "栅宽 / 单元高"],
                        [[escape(n), escape(look), f"{one:g}", f"{high:g}", f"{both / high:.2f}"] for n, look, one, both, high in d], ident="node_width", align="..rrr", src="公布的数和路线图")


# ───────────────────────── 光 ─────────────────────────
@gen("node_pitch")
def pitch(pg, pos, kw, cap):
    d = data("euv.py json", "euv.py tab.py", ["asic/fab/litho1d.py"])["curve"]
    svg = xy([(k, [p for p, _ in v], [c for _, c in v], {"color": c}) for (k, v), c in zip(d.items(), (2, 1, 3))], title="一次曝光，线条还剩多少明暗", xlabel="周期 nm", ylabel="对比度", w=700, h=330, xlim=(12, 100), ylim=(0, 1.05),
             hlines=[(0.5, "够用")], xname="周期 {} nm")
    get = lambda v, p: next(c for q, c in v if q == p)                                                                               # noqa: E731
    rows = [[f"{p:g}", *(f"{get(v, p):.2f}" for v in d.values())] for p in (100, 90, 80, 76, 72, 64, 48, 36, 32, 28, 24, 22, 20, 16, 14, 12)]
    return chart_figure(pg, [svg], cap, ["周期 nm", *d], rows, ident="node_pitch", src="euv.py，照明按每种周期配到最好")


@gen("node_rough")
def rough(pg, pos, kw, cap):
    d = data("euv.py json", "euv.py tab.py", ["asic/fab/litho1d.py"])["rough"]
    f = Fig(860, 268)
    s = 1.72
    for k, (dose, r) in enumerate(d.items()):
        x, y, w, h = 14 + k * 286, 34, len(r["rows"][0]) * s, len(r["rows"]) * s
        f.rect(x, y, w, h, "f-paper", 4, 'stroke-width="1"')
        path = []
        for j, row in enumerate(r["rows"]):
            i = 0
            while i < len(row):
                if row[i] == "0":
                    i += 1
                    continue
                e = i
                while e < len(row) and row[e] == "1":
                    e += 1
                path.append(f"M{i},{j}h{e - i}v1h{i - e}z")
                i = e
        f.raw(f'<path transform="translate({x},{y}) scale({s})" d="{"".join(path)}" class="b-gold" stroke="none"/>')
        f.text(x + w / 2, 16, f"剂量 {dose} mJ/cm²", 13.5, "f-ink", weight=700)
        f.text(x + w / 2, y + h + 14, f"线宽起伏（3σ）{r['rough']:.1f} nm", 12, "f-ink2")
    return figure(pg, f.svg(), cap, cls="diagram", ident="node_rough")


# ───────────────────────── 核和 SRAM ─────────────────────────
NAME = {"sky130": "SKY130，1.8 V", "ihp": "SG13G2，1.2 V", "ics55": "ICsprout55，1.2 V", "asap7": "ASAP7，0.7 V（预测）"}


@gen("node_core")
def core(pg, pos, kw, cap):
    d = data("core.py json", "core.py asap7.py tab.py", CORE_DEPS)
    a, s = d["area"], d["speed"]
    one = chart.hbar_chart([(NAME[k], round(v["area"])) for k, v in a.items()], title="面积，图省面积的配方", unit=" µm²", w=356, label_w=142)
    two = chart.hbar_chart([(NAME[k], round(v["fmax_mhz"])) for k, v in s.items()], title="最高频率，图快的配方", unit=" MHz", w=346, label_w=142)
    rows = [[NAME[k], f"{a[k]['area']:,.0f}", f"{a[k]['fmax_mhz']:,.0f}", f"{s[k]['area']:,.0f}", f"{s[k]['fmax_mhz']:,.0f}"] for k in a]
    return chart_figure(pg, [one, two], cap, ["工艺", "省面积：µm²", "MHz", "图快：µm²", "MHz"], rows, ident="node_core", src="综合结果，没有连线")


@gen("node_sram")
def sram(pg, pos, kw, cap):
    d = {r["process"]: r for r in sizes()["nodes"] if r["sram_high"]}                          # 台积电的四代，两样都有数
    year, logic, cell = ([r[k] for r in d.values()] for k in ("year", "cell_high", "sram_high"))
    svg = xy([("一行逻辑单元", year, logic, {"dots": True, "color": 1, "label": f"{logic[-1]:g} nm"}), ("一个 SRAM 位元", year, cell, {"dots": True, "color": 2, "label": f"{cell[-1]:g} nm"})],
             title="台积电的四代：各有多高", xlabel="年份", ylabel="高，nm", w=700, h=310, xlim=(2017.4, 2025.4), ylim=(0, 270), xticks=year, xname="{} 年", yname="{} nm",
             notes=[(y, c + 16, escape(p.split()[1]), "middle") for p, y, c in zip(d, year, cell)])
    svg = svg.replace("2,0", "20")                                        # 年份不要千位逗号
    f = lambda v: "–" if v is None else f"{v:g}"                          # noqa: E731
    rows = [[escape(p), f(r["year"]), f(r["cell_high"]), f(r["sram_high"]), f(r["sram_um2"]), f(r["sram_array"])] for p, r in d.items()]
    return chart_figure(pg, [svg], cap, ["工艺", "年份", "逻辑单元高 nm", "SRAM 位元高 nm", "位元 µm²", "整块阵列 Mb/mm²"], rows, ident="node_sram", src="SemiAnalysis，2026 年 12 月")


# ───────────────────────── 部件的数据 ─────────────────────────
@gen("node_data")
def widget_data(pg, pos, kw, cap):
    d = sizes()
    return data_block("node-data", {"nodes": d["nodes"], "irds": d["irds"], "short": field()["short"]})
