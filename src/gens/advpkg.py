"""advpkg 一章的数据图。数都来自 asic/advpkg 里各个程序的 --json。"""
from __future__ import annotations

import json
import sys
from html import escape
from pathlib import Path

import chart
import markup
import runner
from figlib import Fig
from genlib import chart_figure, gen, lab_module

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "asic" / "spice"))
from xyplot import xy  # noqa: E402

sys.path.remove(str(ROOT / "asic" / "spice"))


def data(prog: str, *args: str) -> dict:
    r = runner.run(" ".join(["python3 -B", f"{prog}.py", *args, "--map" if prog == "drop" else "--json"]), "asic/advpkg", scope=["asic/advpkg/common.py", f"asic/advpkg/{prog}.py", "asic/advpkg/data/*.csv"])
    if r.rc:
        raise RuntimeError(r.out[-1500:])
    return json.loads(r.out.splitlines()[-1])


@gen("advpkg_lines")
def lines(pg, pos, kw, cap):
    d = data("pitch")
    pick = [("wire", "一圈焊盘", 4), ("ball", "焊球 130 µm", 2), ("micro", "微凸点 40 µm", 1), ("hb9", "混合键合 9 µm", 3)]
    ss = [(n, d["sides"], d["n"][k], {"color": c, "dots": True, "label": n}) for k, n, c in pick]
    svg = xy(ss, title="一颗方裸片最多接得出多少个点", xlabel="裸片的边长 mm", ylabel="个数", w=720, h=360, xlog=True, ylog=True, xlim=(1, 33), ylim=(10, 2e7), xticks=d["sides"],
             xname="边长 {} mm", yname="{} 个", legend=False, vlines=[(d["own"], "我们的裸片"), (26, "光罩的短边")])
    return chart_figure(pg, [svg], cap, ["边长 mm", *(n for _, n, _ in pick)], [[f"{s:g}", *(f"{d['n'][k][i]:,}" for k, _, _ in pick)] for i, s in enumerate(d["sides"])], ident="advpkg_lines", src="计算结果")


@gen("advpkg_drop")
def drop(pg, pos, kw, cap):
    """两张电压图：同一颗核心，同样 0.1 A，电从我们的键合线进、从四条边进。"""
    d, cell, out = data("drop"), 6, []
    for key, name in (("wires", f"{'零一两三四五六'[len(d['feeds'])]}根键合线"), ("edges", "四条边整圈")):
        m, n = d[key], len(d[key])
        top, low = max(map(max, m)), min(map(min, m))
        rows = []
        for j, r in enumerate(m):
            shade, i = [1 + min(6, int(7 * (v - low) / (top - low))) for v in r], 0
            while i < n:                                                  # 一行里颜色相同的一段画成一块
                k = next((x for x in range(i, n) if shade[x] != shade[i]), n)
                rows.append(f'<rect x="{i * cell}" y="{(n - 1 - j) * cell + 30}" width="{(k - i) * cell}" height="{cell}" class="c-q{shade[i]}"/>')
                i = k
        side = n * cell
        marks = "".join(f'<rect x="{x}" y="{30 + side * (1 - y) - 9:.0f}" width="7" height="18" rx="2" class="c-f2"/>' for x, y in ((-9 if u == 0 else side + 2, v) for u, v in d["feeds"])) if key == "wires" else \
            f'<rect x="-5" y="25" width="{side + 10}" height="{side + 10}" fill="none" stroke="var(--s2)" stroke-width="5"/>'
        out.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-14 0 {side + 28} {side + 62}" width="{side + 28}" height="{side + 62}" role="img" aria-label="{name}"><text class="c-title" x="-6" y="14">{name}</text>'
                   + marks + "".join(rows) + "".join(f'<rect x="{side / 2 - 49 + 14 * k}" y="{side + 44}" width="14" height="11" class="c-q{k + 1}"/>' for k in range(7))
                   + f'<text class="c-lab" x="{side / 2 - 56}" y="{side + 54}" text-anchor="end">{low:.1g} mV</text><text class="c-lab" x="{side / 2 + 56}" y="{side + 54}">{top:.2g} mV</text></svg>')
    return markup.figure(pg, f'<div style="display:flex;flex-wrap:wrap;gap:20px 70px;justify-content:center">{"".join(out)}</div>', cap, cls="chart", ident="advpkg_drop", src="计算结果", zoom=False)


@gen("advpkg_bumps")
def bump_map(pg, pos, kw, cap):
    """我们的裸片：现在的一圈焊盘，和照规则能摆下的铜柱。"""
    bumps = lab_module("asic/advpkg/bumps.py")
    d, rule = bumps.die(), bumps.RULE["p40"]
    pts = bumps.place(rule, d["w"], d["h"], d["seal"])
    k, H, (cx, cy, cs) = 0.2, d["h"], d["core"]
    X, Y = (lambda x: 6 + k * x), (lambda y: 6 + k * (H - y))
    n = round(len(pts) ** .5)
    out = [f'<rect x="6" y="6" width="{k * d["w"]:.1f}" height="{k * H:.1f}" class="f-io" stroke-width="1.4"/>',
           f'<rect x="{X(d["seal"]):.1f}" y="{Y(H - d["seal"]):.1f}" width="{k * (d["w"] - 2 * d["seal"]):.1f}" height="{k * (H - 2 * d["seal"]):.1f}" class="b-none s-io" stroke-width="1.4"/>']
    out += [f'<rect x="{X(p["x"] - p["open"] / 2):.1f}" y="{Y(p["y"] + p["open"] / 2):.1f}" width="{k * p["open"]:.1f}" height="{k * p["open"]:.1f}" class="b-io" opacity=".45"/>' for p in d["pads"]]
    out += [f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="{k * rule["d"] / 2:.1f}" class="c-f{1 + (i // n + i % n) % 2}"/>' for i, (x, y) in enumerate(pts)]
    out.append(f'<rect x="{X(cx):.1f}" y="{Y(cy + cs):.1f}" width="{k * cs:.1f}" height="{k * cs:.1f}" class="b-none s-ink" stroke-width="1.6" stroke-dasharray="7 5"/>')
    x = X(d["w"]) + 26
    for i, (mark, text) in enumerate(((f'<rect x="{x}" y="{{y}}" width="14" height="14" class="b-io" opacity=".45"/>', f"现在的键合焊盘，{len(d['pads'])} 个"), (f'<circle cx="{x + 7}" cy="{{c}}" r="6" class="c-f1"/>', f"铜柱，一共 {len(pts)} 个，这一半接地"),
                                      (f'<circle cx="{x + 7}" cy="{{c}}" r="6" class="c-f2"/>', "另一半接电源"), (f'<path d="M{x},{{c}} h14" class="b-none s-ink" stroke-width="1.8" stroke-dasharray="4 3"/>', "核心的边界"))):
        y = 150 + 28 * i
        out.append(mark.format(y=y, c=y + 7) + f'<text class="c-lab" x="{x + 24}" y="{y + 11}">{escape(text)}</text>')
    w, h = x + 230, 12 + k * H
    return markup.figure(pg, f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" width="{w:.0f}" height="{h:.0f}" role="img" aria-label="我们的裸片，焊盘和铜柱">{"".join(out)}</svg>', cap, cls="chart", ident="advpkg_bumps", src="照 IHP 的规则", zoom=False)


@gen("advpkg_panels")
def panels(pg, pos, kw, cap):
    d, k, out, x = data("panel"), 0.26, [], 4.0
    H = max(p["b"] or p["a"] for p in d["panels"]) * k
    for p in d["panels"]:
        w, h = p["a"] * k, (p["b"] or p["a"]) * k
        y = 26 + H - h
        shape = f'<circle cx="{x + w / 2:.1f}" cy="{y + h / 2:.1f}" r="{w / 2:.1f}" class="f-io" stroke-width="1.3"/>' if not p["b"] else f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" class="f-io" stroke-width="1.3"/>'
        s = d["size"] * k
        out.append(shape + "".join(f'<rect x="{x + a * k:.1f}" y="{y + b * k:.1f}" width="{s:.1f}" height="{s:.1f}" class="c-f1"/>' for a, b in p["at"]))
        area = 3.14159265 * 150 ** 2 if not p["b"] else p["a"] * p["b"]
        out.append(f'<text class="c-lab" x="{x + w / 2:.1f}" y="{26 + H + 20:.0f}" text-anchor="middle" style="font-weight:650">{escape(p["name"].split("，")[0].replace("面板 ", ""))}</text>'
                   f'<text class="c-tick" x="{x + w / 2:.1f}" y="{26 + H + 38:.0f}" text-anchor="middle">{len(p["at"])} 个，{100 * len(p["at"]) * d["size"] ** 2 / area:.0f}%</text>')
        x += max(w, 96) + 44
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x - 36:.0f} {H + 72:.0f}" width="{x - 36:.0f}" height="{H + 72:.0f}" role="img" aria-label="晶圆和面板">' + f'<text class="c-title" x="0" y="14">每个蓝方块是一个 {d["size"]:g} × {d["size"]:g} mm 的封装，单位 mm</text>' + "".join(out) + "</svg>"
    return markup.figure(pg, svg, cap, cls="chart", ident="advpkg_panels", src="计算结果", zoom=False)


@gen("advpkg_pulse")
def pulse(pg, pos, kw, cap):
    d = data("reach")
    ss = [(f"{k} mm", [t for t, _ in w], [v for _, v in w], {"color": f"q{7 - i}", "label": f"{k} mm"}) for i, (k, w) in enumerate(d["wave"].items())]
    ss.append(("送出去的 1", [0, 0, d["ui"], d["ui"], 5 * d["ui"]], [0, 1, 1, 0, 0], {"color": 2, "dash": True, "hide": True}))
    svg = xy([(n, x, y, {k: v for k, v in o.items() if k != "label"}) for n, x, y, o in ss], title="单个 1 走过不同长度的细线，到另一头变成什么样", xlabel="时间 ps", ylabel="电压，满幅 = 1", w=720, h=320, xlim=(0, 5 * d["ui"]), ylim=(0, 1.05),
             xname="{} ps", yname="{}", hlines=[(0.5, "一半")], notes=[(d["ui"] / 2, 1.02, "")])
    top = [[k, f"{max(v for _, v in w):.2f}"] for k, w in d["wave"].items()]
    return chart_figure(pg, [svg], cap, ["线长 mm", "峰值"], top, ident="advpkg_pulse", src="计算结果")


@gen("advpkg_links")
def links(pg, pos, kw, cap):
    budget, common = lab_module("asic/advpkg/budget.py"), lab_module("asic/advpkg/common.py")
    rows = [(r, budget.per_mm(r)) for r in common.rows("links")]
    pts = {k: [(e, r["pj"], r) for r, e in rows if e and r["kind"] == k] for k in ("std", "adv", "mem")}
    ss = [(n, [e for e, _, _ in pts[k]], [p for _, p, _ in pts[k]], {"color": c, "dots": True, "only_dots": k == "mem"}) for k, n, c in (("std", "UCIe，有机基板", 1), ("adv", "UCIe，硅", 2), ("mem", "处理器到存储器", 3))]
    notes = [(e, p * (1.17 if k == "std" else .845), f"{r['rate']:g}G", "middle") for k in ("std", "adv") for e, p, r in pts[k] if r["rate"] in (4, 16, 64)]
    notes += [(e * 1.07, p, r["name"].split(" ")[0]) for e, p, r in pts["mem"]]
    svg = xy(ss, title="两样都要：边长省，电也省", xlabel="每毫米边长每秒多少 GB", ylabel="每位多少 pJ", w=720, h=340, xlog=True, ylog=True, xlim=(20, 4000), ylim=(0.18, 4), xticks=[20, 50, 100, 200, 500, 1000, 2000, 4000],
             yticks=[0.2, 0.5, 1, 2, 4], xname="每毫米 {} GB/s", yname="每位 {} pJ", notes=notes)
    return chart_figure(pg, [svg], cap, ["接口", "GB/s 每毫米", "pJ / 位"], [[f"{r['name']} {r['rate']:g}G" if k != "mem" else r["name"], f"{e:,.0f}", f"{p:g}"] for k in pts for e, p, r in pts[k]], ident="advpkg_links", src="UCIe 4.0 白皮书等")


@gen("advpkg_escape")
def escape_map(pg, pos, kw, cap):
    """里面几排的线从焊盘之间穿出去，俯视，每一格里横竖一个比例。格子下边是裸片的边。"""
    d, out, W, H = data("escape"), [], 252, 246
    for i, (q, kind, name) in enumerate(((130, "org", "有机基板"), (40, "org", "有机基板"), (40, "si", "硅"))):
        w, D, n = d["line"][kind], d["pad"] * q, d["through"][kind][str(q)]
        k, x0 = 226 / (2 * q + D + .1 * q), i * (W + 22)
        X, Y = (lambda x: x0 + 13 + k * (x + .05 * q + D / 2)), (lambda y: 34 + H - k * (y + .42 * q))              # y = 0 是最外面一排的圆心
        pad = lambda c, r, bad=False: f'<circle cx="{X(c * q):.1f}" cy="{Y(r * q):.1f}" r="{k * D / 2:.1f}" class="{"b-none s-hot" if bad else "b-gold"}" stroke-width="{1.6 if bad else 0}"/>'           # noqa: E731
        o = [f'<rect x="{x0}" y="34" width="{W}" height="{H}" rx="4" class="f-io" stroke-width="1"/>']
        line = lambda path, cls="c-s1": f'<path d="{path}" class="{cls}" fill="none" stroke-width="{max(.8, k * w):.2f}"/>'                       # noqa: E731
        bottom, top, free = 34 + H, 34.0, (q - D - w - 2 * w * n) / 2
        track = lambda c, m: c * q + D / 2 + free + 1.5 * w + 2 * w * m                                                                            # noqa: E731
        for c in range(3):
            o.append(line(f"M{X(c * q):.1f},{Y(0):.1f} V{bottom}"))
        for c in range(2):
            for m in range(n):
                x = track(c, m)
                start = f"M{X(c * q):.1f},{Y((m + 1) * q):.1f} L{X(x):.1f},{Y((m + 1) * q - (x - c * q)):.1f}" if m < 2 else f"M{X(x):.1f},{top}"
                o.append(line(f"{start} V{bottom}"))
        if not n:
            for c in range(2):
                o.append(line(f"M{X((c + .5) * q):.1f},{Y(1.5 * q):.1f} V{bottom}", "s-hot"))
        o += [pad(c, r, not n and r > 0) for c in range(3) for r in range(3)]
        bar = 40 if q == 130 else 10
        o.append(f'<text class="c-title" x="{x0}" y="14">{name}，间距 {q} µm</text><text class="c-tick" x="{x0}" y="29">' + (f"缝 {q - D:g} µm，穿得过 {n} 根，一层带出 {n + 1} 排" if n else f"缝 {q - D:g} µm，一根线要 {3 * w:g} µm，里面的出不来") + "</text>")
        o.append(f'<path d="M{x0 + W - k * bar:.1f},{bottom + 9} H{x0 + W} M{x0 + W - k * bar:.1f},{bottom + 5} v8 M{x0 + W},{bottom + 5} v8" class="b-none s-ink" stroke-width="1.4"/><text class="c-tick" x="{x0 + W - k * bar - 6:.1f}" y="{bottom + 13}" text-anchor="end">{bar} µm</text>')
        out.append("".join(o))
    w, h = 3 * W + 44, 34 + H + 20
    return markup.figure(pg, f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="线从焊盘之间穿出去">{"".join(out)}</svg>', cap, cls="chart", ident="advpkg_escape", src="计算结果", zoom=False)


@gen("advpkg_curve")
def curve(pg, pos, kw, cap):
    d = data("cost")
    ss = [(("一颗，不拆", "拆成 2 颗", "拆成 4 颗")[i], d["areas"], [v and v / a for v, a in zip(d["curve"][k], d["areas"])], {"color": c, "dots": True}) for i, (k, c) in enumerate((("1", 2), ("2", 1), ("4", 3)))]
    c2, c4 = d["cross"]["5"]
    svg = xy(ss, title="5 nm，每平方毫米逻辑分摊多少美元", xlabel="一共多少逻辑 mm²", ylabel="美元 / mm²", w=720, h=330, xlim=(50, 850), ylim=(0.4, 1.1), xname="{} mm²", yname="{} 美元 / mm²", vlines=[(c4, "4 颗起划算"), (c2, "　　2 颗起划算")])
    return chart_figure(pg, [svg], cap, ["一共 mm²", "一颗", "2 颗", "4 颗"], [[str(a), *(f"{d['curve'][k][i]:.0f}" for k in ("1", "2", "4"))] for i, a in enumerate(d["areas"])], ident="advpkg_curve", src="计算结果")


@gen("advpkg_bend")
def bend(pg, pos, kw, cap):
    """同一个封装在三个温度下的剖面，形状照 warp.py 算的画。横着按比例，弯曲放大 25 倍，厚度放大 3 倍，焊球少画。"""
    d = data("warp")
    f, W, H, k, floor = Fig(860, 216), 278, 216, 4.6, 166                                          # k：每毫米几个像素；floor：桌面和电路板的高度
    a, b, V, ts, td, r = k * d["size"] / 2, k * d["body"] / 2, 25 * k / 1000, 3 * k * d["sub"], 3 * k * d["die"], 3 * k * 0.3
    down = lambda x, u: u * V * ((x / a) ** 2 * a if abs(x) <= a else 2 * abs(x) - a) / (2 * b - a)  # 离正中间 x 的地方低多少像素；u 是弯多少 µm      # noqa: E731

    def plate(cx, y, u, half, thick, cls):
        """一层弯的板：正中间的下边在高度 y。"""
        xs = [half * (i / 12 - 1) for i in range(25)]
        edge = [f"{cx + x:.1f},{y + down(x, u) - thick:.1f}" for x in xs] + [f"{cx + x:.1f},{y + down(x, u):.1f}" for x in reversed(xs)]
        f.raw(f'<path d="M{" L".join(edge)} Z" class="{cls}" stroke-width="1.2" stroke-linejoin="round"/>')

    def mark(x, y0, y1, a0, a1):
        """红色的尺寸线：从高度 y0 到 y1；y1 那一头用虚线从 a0 拉到 a1，好看清和谁比。"""
        f.raw(f'<path d="M{a0:.1f},{y1:.1f} H{a1:.1f}" class="b-none s-hot" stroke-width="1.1" stroke-dasharray="4 3"/>'
              f'<path d="M{x:.1f},{y0:.1f} V{y1:.1f} M{x - 5:.1f},{y0:.1f} h10 M{x - 5:.1f},{y1:.1f} h10" class="b-none s-hot" stroke-width="1.8"/>')
    room, flat, peak = d["room"], d["flat"], d["peak"]
    for i, (t, head, foot) in enumerate(((room, "放在桌上", "基板缩得多：正中间拱起，四个角着地"), (flat, "平的时候", "两层一样长"), (peak, "炉子里最热的时候", "基板胀得多：四个角翘起来"))):
        x0, u = i * (W + 13), d["at"][f"{t:g}"]
        cx, oven = x0 + W / 2, t == peak
        f.rect(x0 + 1, 1, W - 2, H - 2, "f-paper", 10, 'stroke-width="1"')
        f.text(cx, 20, f"{t:g} °C，{head}", 13.5, "f-ink", weight=700)
        f.text(cx, H - 18, foot, 12, "f-ink2")
        balls = [(j - 4) * (2 * b - 4 * r) / 8 for j in range(9)]
        y = floor - 2 * r - max(0, down(balls[-1], u)) - (3 if oven else 0)                       # 拱起时最外面的球着地，翘起时正中间的球着地
        plate(cx, y, u, b, ts, "f-io")
        plate(cx, y - ts, u, a, td, "f-comb")
        f.raw("".join(f'<circle cx="{cx + x:.1f}" cy="{y + down(x, u) + r:.1f}" r="{r:.1f}" class="b-gold"/>' for x in balls))
        if u or oven:
            f.raw(f'<rect x="{x0 + 14}" y="{floor}" width="{W - 28}" height="14" rx="2" class="f-io" stroke-width="1.2"/>')
            f.text(cx, floor + 7.5, "电路板" if oven else "桌面", 11, "f-ink2")
        top = y - ts - td
        if oven:
            f.raw("".join(f'<rect x="{cx + x - 5:.1f}" y="{floor - 3}" width="10" height="3" class="b-gold"/>' for x in balls))
            mark(cx + b + 8, y + down(b, u), y, cx + 30, cx + b + 15)
            f.text(cx + b + 15, y + down(b, u) - ts - 12, f"高 {-u:.0f} µm", 12, "t-hot", weight=700, anchor="end")
            f.text(cx, top - 18, "焊球和锡膏都化开了", 11.5, "f-ink2")
        elif u:
            f.raw(f'<rect x="{cx - 92}" y="{top - 24:.1f}" width="184" height="24" rx="2" class="f-io" stroke-width="1.2"/>')
            f.text(cx, top - 12, "平的散热器，只顶着正中间", 11.5, "f-ink2")
            low = y + down(b, u)
            mark(cx + balls[4] - balls[3] - 11.9, y, low, cx - b, cx + b)
            f.text(cx + 6, low - 9, f"高 {u:.0f} µm", 12, "t-hot", weight=700, anchor="end")
        else:
            f.text(cx, top - 11, "裸片", 12, "t-comb", weight=600)
            f.text(cx, y - ts / 2, "基板", 11.5, "f-ink", weight=600)
    for w in f.lint():
        pg.warns.append(f"图 advpkg_bend：{w}")
    return markup.figure(pg, f.svg(), cap, cls="draw", ident="advpkg_bend", src="形状照计算结果")


@gen("advpkg_warp")
def warp(pg, pos, kw, cap):
    """弯曲随温度的变化：一行公式算的直线，论文在炉子里量到的点，两个温度下允许的范围。"""
    d = data("warp")
    at, names = (lambda t: d["slope"] * (d["flat"] - t)), (("soft95", "量的，填充胶 95 °C 变软", 2), ("soft135", "量的，填充胶 135 °C 变软", 3))
    ts, room, peak = [r["temp"] for r in d["real"]], d["room"], d["peak"]
    ss = [("一行公式算的", [ts[0], ts[-1]], [at(ts[0]), at(ts[-1])], {"color": 1})] + [(n, ts, [r[c] if r[c] != "" else None for r in d["real"]], {"color": k, "only_dots": True}) for c, n, k in names]
    svg = xy(ss, title="从桌上到炉子里，正中间比边上高多少", xlabel="温度 °C", ylabel="µm，正数是中间拱起，负数是四角翘起", w=720, h=350, xlim=(10, 270), ylim=(-240, 380), xticks=[25, 75, 125, 175, 225, 260], xname="{} °C", yname="{} µm",
             hlines=[(0, "平的")], boxes=[(room - 7, -d["desk"], room + 7, d["desk"], ""), (peak - 7, -d["lift"], peak + 7, d["arch"], "")],
             notes=[(room + 11, -d["desk"] + 14, f"放在桌上，最多 {d['desk']:g}"), (peak - 11, d["arch"] - 12, f"炉子里：最多拱起 {d['arch']:g}，翘起 {d['lift']:g}", "end")])
    body = [[f"{t:g}", f"{at(t):+.0f}" if abs(at(t)) >= .5 else "0", *(f"{r[c]:+d}" if r[c] != "" else "看不清" for c, _, _ in names)] for t, r in zip(ts, d["real"])]
    return chart_figure(pg, [svg], cap, ["温度 °C", "算的 µm", "量的，95 °C 变软", "量的，135 °C 变软"], body, ident="advpkg_warp", src="计算；Shen 等人，ECTC 2015")
