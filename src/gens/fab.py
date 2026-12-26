"""晶圆厂一章的图：剖面、曲线、晶圆图都来自 asic/fab 里程序的输出，这里只负责画出来、标上名字。"""
from __future__ import annotations

import json
import math
import re

import markup
from figlib import Fig
from genlib import chart_figure, data_block, escape, gen, run

LAB = "asic/fab"
N, P, POLY, LI1, MET1, NWELL, DARK = "#1fa79b", "#e39223", "#d8413c", "#8f7cf0", "#2f86ea", "#7f9fd6", "#4a5260"
ON_PIC = 'style="fill:#17202b"'                                       # 压在剖面图上的字：图的颜色不随深浅主题变，字也不变


def data(cmd: str) -> dict:
    return json.loads(run(f"python3 -B webdata.py {cmd}", LAB).out)


def drawn(pg, name: str, f: Fig, cap: str, src: str = "") -> str:
    for w in f.lint():
        pg.warns.append(f"图 {name}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=name, src=src)


def picture(f: Fig, x, y, w, h, png: str, frame: bool = True) -> None:
    f.raw(f'<image x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" preserveAspectRatio="none" href="data:image/png;base64,{png}"/>')
    if frame:
        f.raw(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" class="b-none s-line" stroke-width="1"/>')


@gen("fab_data")
def fab_data(pg, pos, kw, cap):
    """配方、掩膜、注入表、颜色，嵌进页面给 fab_process.js 用。"""
    return data_block("fab-data", data("widget"))


# ───────────────────────── 从哪里剖开 ─────────────────────────
STOPS = [(1, 0.0, 0.30), (2, 0.40, 0.52), (3, 0.40, 0.675), (4, 0.62, 1.00), (5, 1.19, 1.00), (6, 1.66, 0.675), (7, 2.72, 0.30)]      # 编号，y，x（微米）


@gen("fab_cut")
def fab_cut(pg, pos, kw, cap):
    d = data("widget")
    s, x0, y0 = 236, 112, 30
    f = Fig(860, 410)

    def shape(mask, colour, opacity, stroke=""):
        for p in d["polys"][mask]:
            pts = " ".join(f"{x0 + max(min(y, 2.96), -0.24) * s:.1f},{y0 + max(min(x, 1.48), -0.06) * s:.1f}" for x, y in p)
            f.raw(f'<polygon points="{pts}" style="fill:{colour};fill-opacity:{opacity}{";stroke:" + stroke + ";stroke-width:1.2" if stroke else ""}"/>')
    shape("NWM", NWELL, 0.22, NWELL)
    for p in d["polys"]["FOM"]:
        ys, xs = [q[1] for q in p], [q[0] for q in p]
        f.raw(f'<rect x="{x0 + min(ys) * s:.1f}" y="{y0 + min(xs) * s:.1f}" width="{(max(ys) - min(ys)) * s:.1f}" height="{(max(xs) - min(xs)) * s:.1f}" style="fill:{P if min(ys) > 1 else N};fill-opacity:.8"/>')
    shape("MM1", MET1, 0.35, MET1)
    shape("LI1M", LI1, 0.30, LI1)
    shape("P1M", POLY, 0.85)
    shape("LICM1", DARK, 0.9)
    shape("CTM1", DARK, 0.9)
    path = [(x0 + y * s, y0 + x * s) for x, y in d["path"]]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in path)
    f.raw(f'<polyline points="{line}" class="b-none" style="stroke:var(--fig-bg);stroke-width:7;stroke-linejoin:round"/><polyline points="{line}" class="b-none s-ink" stroke-width="3" stroke-dasharray="9 5" stroke-linejoin="round"/>')
    for n, y, x in STOPS:
        f.badge(x0 + y * s, y0 + x * s, str(n), role="ink", r=11)
    f.text(x0 + 0.0 * s, 398, "地线", 13, weight=650)
    f.text(x0 + 0.56 * s, 398, "N 管", 13, weight=650)
    f.text(x0 + 1.985 * s, 398, "P 管（在 N 阱里）", 13, weight=650)
    f.text(x0 + 2.72 * s, 398, "电源线", 13, weight=650)
    f.text(x0 + 1.19 * s, 398, "隔离区", 13, "f-ink2")
    f.text(x0 + 1.19 * s, y0 + 0.62 * s, "栅极", 12.5, "", weight=700, extra='style="fill:#fff"')
    f.text(x0 + 1.19 * s, y0 + 0.85 * s, "输出", 12.5, weight=700)
    f.raw(f'<path d="M20,{y0 + 60} h10 m-5,0 v{0.5 * s} m-5,0 h10" class="b-none s-ink" stroke-width="1.5"/>')
    f.text(25, y0 + 48, "0.5 µm", 11.5, "f-ink2")
    return drawn(pg, "fab_cut", f, cap, "图形取自工艺库的 GDS")


@gen("fab_section")
def fab_section(pg, pos, kw, cap):
    lo, hi = -700, 1500
    d = data(f'picture "" {lo} {hi} 0 4520')
    f, x0, y0, w = Fig(860, 474), 16, 40, 828
    h = w * d["h"] / d["w"]
    X, Z = (lambda nm: x0 + nm / 4520 * w), (lambda nm: y0 + (hi - nm) / (hi - lo) * h)      # noqa: E731
    picture(f, x0, y0, w, h, d["png"])

    def inside(nm, z, s, size=12.5):
        f.text(X(nm), Z(z), s, size, "", weight=650, extra=ON_PIC)

    def above(nm, z, s):
        f.text(X(nm), 18, s, 12.5, weight=650)
        f.line(X(nm), 28, X(nm), Z(z), width=1.2)
    f.text(X(300), Z(1230), "met1 地线", 12, "", weight=700, extra='style="fill:#fff"')
    f.text(X(4218), Z(1230), "met1 电源", 12, "", weight=700, extra='style="fill:#fff"')
    above(1185, 420, "钨：接触孔")
    above(1930, 660, "局部互连：输出 Y")
    above(3180, 760, "氮化硅")
    inside(1930, 320, "磷硅玻璃")
    inside(2260, 905, "氧化硅")
    inside(975, 290, "栅极")
    inside(2885, 290, "栅极")
    inside(2085, -165, "浅槽")
    inside(1040, -480, "P 阱")
    inside(3200, -520, "N 阱")
    for nm, s in ((730, "源极"), (1480, "漏极"), (2600, "漏极"), (3400, "源极")):
        inside(nm, -210, s)
        f.raw(f'<path d="M{X(nm):.1f},{Z(-160):.1f} V{Z(-70):.1f}" style="stroke:#17202b;stroke-width:1.2"/>')
    for n, nm in ((1, 300), (2, 765), (3, 975), (4, 1300), (5, 2085), (6, 2885), (7, 4218)):
        f.badge(X(nm), y0 + h + 16, str(n), role="ink", r=10)
    return drawn(pg, "fab_section", f, cap, "asic/fab 模拟")


@gen("fab_pair")
def fab_pair(pg, pos, kw, cap):
    """@gen fab_pair 改法 名字=… left= right= lo= hi= note=写在右图下面的话 mark="x,z,字" :: 图注。左边照配方，右边改一处。"""
    lo, hi, left, right = (float(kw.get(k, v)) for k, v in (("lo", -450), ("hi", 700), ("left", 600), ("right", 1900)))
    f = Fig(860, 0)
    w = 414
    h = w * (hi - lo) / (right - left)
    f.h = h + 62
    for k, (edit, title) in enumerate((("", kw.get("good", "照配方做")), (kw["edit"], kw["title"]))):
        d, x = data(f'picture "{edit}" {lo:g} {hi:g} {left:g} {right:g}'), 6 + k * 434
        picture(f, x, 30, w, h, d["png"])
        f.text(x + w / 2, 14, title, 13.5, "f-ink" if k == 0 else "t-hot", weight=700)
        f.text(x + w / 2, h + 48, f"A = 0 时 Y = {d['y'][0]}，A = 1 时 Y = {d['y'][1]}；沟道长 {d['channel']} nm", 12.5, "f-ink2")
        if k and "mark" in kw:
            for one in kw["mark"].split(";"):
                nm, z, dx, dz, s = one.split(",", 4)
                px, py = x + (float(nm) - left) / (right - left) * w, 30 + (hi - float(z)) / (hi - lo) * h
                qx, qy = px + float(dx), py + float(dz)
                f.raw(f'<path d="M{qx:.1f},{qy:.1f} L{px:.1f},{py:.1f}" style="stroke:#17202b;stroke-width:1.6;fill:none" marker-end="url(#ah-hot)"/>')
                f.text(qx, qy + (9 if float(dz) > 0 else -9), s, 12.5, "", weight=700, extra=ON_PIC)
    return drawn(pg, "fab_pair_" + kw["id"], f, cap, "asic/fab 模拟")


@gen("fab_ways")
def fab_ways(pg, pos, kw, cap):
    d = data("ways")
    f = Fig(860, 190)
    w = 132
    h = w * d["dry"]["h"] / d["dry"]["w"]
    for g, (title, items) in enumerate((("刻掉没有盖住的多晶硅", (("dry", "气体，只往下"), ("wet", "药水，四面都刻"))), ("在台阶上铺一层铝", (("all", "四面一起长"), ("top", "只从上方落下"))),
                                        ("填满，再磨平", (("rough", "填得坑坑洼洼"), ("flat", "磨到露出氧化硅"))))):
        x = 6 + g * 290
        f.text(x + 136, 14, title, 13.5, weight=700)
        for k, (key, name) in enumerate(items):
            picture(f, x + k * 140, 32, w, h, d[key]["png"])
            f.text(x + k * 140 + w / 2, 32 + h + 18, name, 12.5, "f-ink2")
    return drawn(pg, "fab_ways", f, cap, "asic/fab 模拟")


# ───────────────────────── 曲线 ─────────────────────────
def axes(w, h, xs, ys, X, Y, title, xlabel, ylabel, fx=str, fy=str, ml=56, mt=62, mb=44, mr=18) -> list[str]:
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}"><text class="c-title" x="10" y="18">{escape(title)}</text>']
    for i, t in enumerate(ys):
        o.append(f'<line class="{"c-axis" if i == 0 else "c-grid"}" x1="{ml}" x2="{w - mr}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/><text class="c-tick" x="{ml - 7}" y="{Y(t) + 4:.1f}" text-anchor="end">{fy(t)}</text>')
    for t in xs:
        o.append(f'<text class="c-tick" x="{X(t):.1f}" y="{h - mb + 17}" text-anchor="middle">{fx(t)}</text>')
    o.append(f'<text class="c-tick" x="{(ml + w - mr) / 2}" y="{h - 7}" text-anchor="middle">{escape(xlabel)}</text><text class="c-tick" x="10" y="{mt - 12}">{escape(ylabel)}</text>')
    return o


def dots(points, X, Y, k, tip) -> str:
    return "".join(f'<circle class="c-dot c-f{k}" cx="{X(a):.1f}" cy="{Y(b):.1f}" r="4.5"/><circle class="c-hit" cx="{X(a):.1f}" cy="{Y(b):.1f}" r="12" tabindex="0" data-tip="{escape(tip(a, b))}"/>' for a, b in points)


def path(points, X, Y, k, extra="") -> str:
    return f'<polyline class="c-line c-s{k}" {extra} points="{" ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in points)}"/>'


@gen("fab_profile")
def fab_profile(pg, pos, kw, cap):
    out = run("python3 -B implant.py fine", LAB).out
    rows = [(int(a), t1, float(v1), t2, float(v2)) for a, t1, v1, t2, v2 in re.findall(r"^ *(\d+) +([NP]) +(\S+) +([NP]) +(\S+)$", out, re.M)]
    w, h, ml, mt, mb, mr = 424, 306, 56, 62, 44, 14
    X, Y = (lambda nm: ml + nm / 1300 * (w - ml - mr)), (lambda v: mt + (21 - math.log10(max(v, 1e14))) / 7 * (h - mt - mb))      # noqa: E731
    svgs, marks = [], (("N 管的漏极，往下走", 1, ((190, 3e20, "源漏，砷"), (600, 1.2e18, "P 阱，硼"), (1080, 3.3e15, "衬底"))), ("P 管的漏极，往下走", 3, ((190, 3e20, "源漏，硼"), (560, 1.9e18, "N 阱，磷"), (1150, 3.3e15, "衬底"))))
    for title, c, names in marks:
        o = axes(w, h, range(0, 1201, 200), [10 ** e for e in range(14, 22)], X, Y, title, "硅面以下多深（nm）", "每立方厘米几个杂质（扣掉互相抵消的）", fy=lambda v: f"10^{round(math.log10(v))}")
        o = [re.sub(r">10\^(\d+)<", r'>10<tspan dy="-5" font-size="9">\1</tspan><', t) for t in o]
        k = 0
        while k < len(rows):                                          # 类型相同的一段画成一条线
            j = k
            while j + 1 < len(rows) and rows[j + 1][c] == rows[k][c]:
                j += 1
            seg, kind = rows[k:j + 1], rows[k][c]
            o.append(f'<polyline class="c-line" style="stroke:{N if kind == "N" else P}" points="{" ".join(f"{X(r[0]):.1f},{Y(r[c + 1]):.1f}" for r in seg)}"/>')
            k = j + 1
        o += [f'<text class="c-lab" x="{X(a):.1f}" y="{Y(b):.1f}" text-anchor="middle">{s}</text>' for a, b, s in names]
        o.append(f'<rect x="{w - 142}" y="28" width="12" height="4" rx="2" style="fill:{N}"/><text class="c-leg" x="{w - 126}" y="34">N 型</text><rect x="{w - 76}" y="28" width="12" height="4" rx="2" style="fill:{P}"/><text class="c-leg" x="{w - 60}" y="34">P 型</text></svg>')
        svgs.append("".join(o))
    return chart_figure(pg, svgs, cap, ["深 nm", "N 管漏极，类型", "浓度", "P 管漏极，类型", "浓度"], [[str(r[0]), r[1], f"{r[2]:.1e}", r[3], f"{r[4]:.1e}"] for r in rows if r[0] % 50 == 0], ident="fab_profile", align=".crcr", src="模拟")


@gen("fab_contrast")
def fab_contrast(pg, pos, kw, cap):
    out = run("python3 -B litho1d.py k1", LAB).out
    rows = [[float(v) for v in t.split()] for t in out.split("\n") if re.match(r"^ 0\.\d\d ", t)]
    names = ["几乎一个点", "圆 0.5", "圆 0.8", "环 0.6 – 0.9", "双极 0.8"]
    w, h, ml, mt, mb, mr = 700, 330, 56, 84, 44, 18
    X, Y = (lambda k: ml + (k - 0.2) / 0.6 * (w - ml - mr)), (lambda c: mt + (1 - c) * (h - mt - mb))      # noqa: E731
    o = axes(w, h, [0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8], [0, 0.25, 0.5, 0.75, 1], X, Y, "等宽的线条，晶圆上还剩多少明暗", "k1 = 线宽 × NA ÷ 波长", "对比度", fx=lambda v: f"{v:g}", fy=lambda v: f"{100 * v:.0f}%", mt=mt)
    o.append(f'<line class="c-ref" x1="{X(.25):.1f}" x2="{X(.25):.1f}" y1="{mt - 6}" y2="{h - mb}"/><text class="c-lab" x="{X(.25) + 6:.1f}" y="{mt + 2}">0.25：再细就没有了</text>')
    lx = 10
    for k in (0, 1, 3, 4):
        c = {0: 1, 1: 2, 3: 3, 4: 4}[k]
        pts = sorted((r[0], r[2 + k]) for r in rows)
        o.append(path(pts, X, Y, c) + dots(pts, X, Y, c, lambda a, b, k=k: f"{names[k]}，k1 = {a:.2f}：对比度 {100 * b:.0f}%"))
        o.append(f'<line class="c-line c-s{c}" x1="{lx}" x2="{lx + 16}" y1="40" y2="40"/><text class="c-leg" x="{lx + 21}" y="44">{names[k]}</text>')
        lx += 130
    return chart_figure(pg, ["".join(o) + "</svg>"], cap, ["k1", "线宽 nm", *names], [[f"{r[0]:.2f}", f"{r[1]:.0f}", *(f"{100 * v:.0f}%" for v in r[2:])] for r in rows], ident="fab_contrast", src="模拟")


@gen("fab_yield")
def fab_yield(pg, pos, kw, cap):
    out = run("python3 -B defects.py yield", LAB).out
    alpha = float(re.search(r"算出来：([\d.]+)", out)[1])
    rows = [[t[0].replace("x", " × "), *(float(v.rstrip("%")) for v in t[1:])] for t in map(str.split, out.split("\n")) if t and re.fullmatch(r"\d+x\d+", t[0])]
    w, h, ml, mt, mb, mr = 660, 330, 56, 84, 44, 18
    X, Y = (lambda a: ml + a / 8 * (w - ml - mr)), (lambda y: mt + (100 - y) / 100 * (h - mt - mb))      # noqa: E731
    o = axes(w, h, range(0, 9), [0, 25, 50, 75, 100], X, Y, "芯片越大，好的比例越低", "一颗芯片的面积（cm²）", "好的比例", fy=lambda v: f"{v}%", mt=mt)
    grid = [a / 20 for a in range(161)]
    o += [path([(a, 100 * math.exp(-0.5 * a)) for a in grid], X, Y, 1), path([(a, 100 * (1 + 0.5 * a / alpha) ** -alpha) for a in grid], X, Y, 2)]
    o += [dots([(r[1], r[3]) for r in rows], X, Y, 1, lambda a, b: f"乱撒，{a:g} cm²：数出来 {b:g}%"), dots([(r[1], r[5]) for r in rows], X, Y, 2, lambda a, b: f"扎堆，{a:g} cm²：数出来 {b:g}%")]
    for k, (x, s) in enumerate(((10, "乱撒：点是数出来的，线是泊松公式"), (260, f"扎堆：点是数出来的，线是负二项公式，α = {alpha:g}"))):
        o.append(f'<circle class="c-f{k + 1}" cx="{x + 6}" cy="40" r="5"/><text class="c-leg" x="{x + 17}" y="44">{s}</text>')
    return chart_figure(pg, ["".join(o) + "</svg>"], cap, ["大小 mm", "面积 cm²", "每片几颗", "乱撒，数出来", "泊松", "扎堆，数出来", "负二项"],
                        [[r[0], f"{r[1]:.2f}", f"{r[2]:.0f}", *(f"{v:.1f}%" for v in (r[3], r[4], r[5], r[7]))] for r in rows], ident="fab_yield", align="rrrrrrr", src="模拟")


# ───────────────────────── 掩膜修正 ─────────────────────────
@gen("fab_opc")
def fab_opc(pg, pos, kw, cap):
    r = run("make opc", LAB, save=["build/opc.json"])
    d = json.loads(r.files["build/opc.json"].read_text(encoding="utf-8"))
    s, f, x_lo, x_hi = 304, Fig(860, 470), 0.24, 0.86                  # 只画多晶硅所在的那一条
    for k, (mask, line, title) in enumerate(((d["design"], d["before"], "掩膜照设计画"), (d["mask"], d["after"], "程序修了八轮的掩膜"))):
        x0, y0 = 16, 30 + k * 222
        X, Y = (lambda p: x0 + p[1] * s), (lambda p: y0 + (p[0] - x_lo) * s)      # noqa: E731
        f.rect(x0, y0, d["h"] * s, (x_hi - x_lo) * s, "f-plain", 0)
        f.raw('<polygon points="' + " ".join(f"{X(p):.1f},{Y(p):.1f}" for p in mask) + '" class="b-io" opacity=".45"/>')
        f.raw('<path d="' + "".join(f"M{X(a):.1f},{Y(a):.1f}L{X(b):.1f},{Y(b):.1f}" for a, b in line) + '" class="b-none s-hot" stroke-width="2.2" stroke-linecap="round"/>')
        if k:
            f.raw('<polygon points="' + " ".join(f"{X(p):.1f},{Y(p):.1f}" for p in d["design"]) + '" class="b-none s-ink" stroke-width="1.2" stroke-dasharray="4 3"/>')
        f.text(x0 + 2, y0 - 14, title, 13.5, weight=700, anchor="start")
        f.text(x0 + 0.56 * s, y0 + 176, "N 管这一头", 12, "f-ink2")
        f.text(x0 + 1.985 * s, y0 + 176, "P 管这一头", 12, "f-ink2")
    f.rect(214, 456, 16, 11, "b-io", 2, 'opacity=".45"')
    f.text(238, 462, "掩膜上的铬", 12.5, "f-ink2", anchor="start")
    f.line(342, 462, 366, 462, role="hot", width=2.2)
    f.text(374, 462, "印出来的边", 12.5, "f-ink2", anchor="start")
    f.line(478, 462, 502, 462, width=1.2, dash=True)
    f.text(510, 462, "想要的形状", 12.5, "f-ink2", anchor="start")
    return drawn(pg, "fab_opc", f, cap, "asic/fab 模拟")


# ───────────────────────── 晶圆图 ─────────────────────────
def wafer(f: Fig, cx, cy, r, side, dies, spots=()) -> int:
    k, good, bad = r / 150, [], []
    for i, j, c in dies:
        (bad if c else good).append(f"M{cx + i * side * k:.1f},{cy - (j + 1) * side * k:.1f}h{side * k - 0.9:.1f}v{side * k - 0.9:.1f}h{-(side * k - 0.9):.1f}z")
    f.raw(f'<circle cx="{cx}" cy="{cy}" r="{r}" class="f-io" stroke-width="1.2"/><path d="{"".join(good)}" class="b-mem" opacity=".75"/><path d="{"".join(bad)}" class="b-hot" opacity=".85"/>')
    f.raw('<g class="b-ink">' + "".join(f'<circle cx="{cx + x * k:.1f}" cy="{cy - y * k:.1f}" r="1.25"/>' for x, y in spots) + "</g>")
    return len(good)


@gen("fab_wafers")
def fab_wafers(pg, pos, kw, cap):
    d = data("wafers 14")
    f = Fig(860, 396)
    for k, (key, title) in enumerate((("even", "乱撒"), ("clumps", "扎堆"))):
        cx, total = 215 + k * 430, len(d[key]["dies"])
        n = wafer(f, cx, 196, 168, d["side"], d[key]["dies"], d[key]["spots"])
        f.text(cx, 14, f"{title}：{d['n']} 个缺陷", 13.5, weight=700)
        f.text(cx, 382, f"{total} 颗里好的 {n} 颗，{100 * n / total:.0f}%", 13)
    return drawn(pg, "fab_wafers", f, cap, "asic/fab 模拟")


@gen("fab_patterns")
def fab_patterns(pg, pos, kw, cap):
    d = data("patterns")
    f = Fig(860, 226)
    for k, (key, title) in enumerate((("ring", "甲"), ("repeat", "乙"), ("scratch", "丙"), ("centre", "丁"))):
        wafer(f, 108 + k * 215, 122, 96, 10, d[key])
        f.text(108 + k * 215, 12, title, 14, weight=700)
    return drawn(pg, "fab_patterns", f, cap, "asic/fab 模拟")
