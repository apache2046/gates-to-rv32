"""“翻开工艺库”一章的图：数全部来自 asic/pdk 里程序的输出，这里只负责画。"""
from __future__ import annotations

import csv
import json
import math
import re

import markup
from figlib import Fig
from genlib import chart_figure, data_block, escape, gen, run
from runner import ROOT

LAB = "asic/pdk"
COLOR = {"nwell": "#7f9fd6", "diff": "#1fa79b", "tap": "#1fa79b", "poly": "#d8413c", "li1": "#8f7cf0", "met1": "#2f86ea", "licon": "#4a5260", "mcon": "#4a5260", "npc": "#c9a227"}


def data(cmd: str) -> dict:
    return json.loads(run(f"python3 -B webdata.py {cmd}", LAB).out)


def drawn(pg, name: str, f: Fig, cap: str, src: str = "") -> str:
    for w in f.lint():
        pg.warns.append(f"图 {name}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=name, src=src)


@gen("pdk_data")
def pdk_data(pg, pos, kw, cap):
    """两个部件要的数。"""
    return data_block("pdk-cells", data("cells")) + data_block("pdk-wire", data("wire"))


# ───────────────────────── 对数坐标的小框架 ─────────────────────────
def frame(w, h, X, Y, xs, ys, title, xlabel, ylabel, fx, fy, ml, mt, mb, mr) -> list[str]:
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}"><text class="c-title" x="10" y="18">{escape(title)}</text>']
    for i, t in enumerate(ys):
        o.append(f'<line class="{"c-axis" if i == 0 else "c-grid"}" x1="{ml}" x2="{w - mr}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/><text class="c-tick" x="{ml - 7}" y="{Y(t) + 4:.1f}" text-anchor="end">{fy(t)}</text>')
    for t in xs:
        o.append(f'<text class="c-tick" x="{X(t):.1f}" y="{h - mb + 17}" text-anchor="middle">{fx(t)}</text>')
    o.append(f'<text class="c-tick" x="{(ml + w - mr) / 2}" y="{h - 7}" text-anchor="middle">{escape(xlabel)}</text><text class="c-tick" x="10" y="{mt - 12}">{escape(ylabel)}</text>')
    return o


def curve(pts, X, Y, k, extra="") -> str:
    return f'<polyline class="c-line c-s{k}" {extra} points="{" ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in pts)}"/>'


def dots(pts, X, Y, k, tip) -> str:
    return "".join(f'<circle class="c-dot c-f{k}" cx="{X(a):.1f}" cy="{Y(b):.1f}" r="4"/><circle class="c-hit" cx="{X(a):.1f}" cy="{Y(b):.1f}" r="11" tabindex="0" data-tip="{escape(tip(a, b))}"/>' for a, b in pts)


@gen("pdk_curves")
def pdk_curves(pg, pos, kw, cap):
    """1.8 V 的五种晶体管，栅极电压和电流，电流是对数坐标。"""
    r = run("python3 -B zoo.py csv", LAB, save=["build/fets.json"])
    d = json.loads(r.files["build/fets.json"].read_text(encoding="utf-8"))
    w, h, ml, mt, mb, mr = 424, 330, 58, 66, 44, 14
    X, Y = (lambda v: ml + v / 1.8 * (w - ml - mr)), (lambda i: mt + (-3 - math.log10(max(i, 1e-14))) / 11 * (h - mt - mb))      # noqa: E731
    unit = {-14: "10 fA", -12: "1 pA", -9: "1 nA", -6: "1 µA", -3: "1 mA"}
    svgs, rows = [], []
    for title, names in (("N 管", ("nfet_01v8", "nfet_01v8_lvt")), ("P 管（电压取绝对值）", ("pfet_01v8", "pfet_01v8_hvt", "pfet_01v8_lvt"))):
        o = frame(w, h, X, Y, [0, 0.3, 0.6, 0.9, 1.2, 1.5, 1.8], [1e-14, 1e-12, 1e-9, 1e-6, 1e-3], title, "栅极电压（V），漏极 1.8 V", "每微米宽的电流", lambda v: f"{v:g}", lambda v: unit[round(math.log10(v))], ml, mt, mb, mr)
        for k, n in enumerate(names, 1):
            pts = [(a, b) for a, b in zip(d[n]["vg"], d[n]["sat"]) if 0 <= a <= 1.801]
            some = [p for p in pts if abs(p[0] * 5 - round(p[0] * 5)) < 0.01]
            o += [curve(pts, X, Y, k), dots(some, X, Y, k, lambda a, b, n=n: f"{n}，栅极 {a:.1f} V：{b:.2g} A/µm")]
            o.append(f'<line class="c-line c-s{k}" x1="{10 + (k - 1) * 128}" x2="{24 + (k - 1) * 128}" y1="36" y2="36"/><text class="c-leg" x="{28 + (k - 1) * 128}" y="40">{n}</text>')
            rows.append((n, some))
        svgs.append("".join(o) + "</svg>")
    head = ["栅极 V", *(n for n, _ in rows)]
    body = [[f"{a:.1f}", *(f"{s[k][1]:.2g}" for _, s in rows)] for k, (a, _) in enumerate(rows[0][1])]
    return chart_figure(pg, svgs, cap, head, body, ident="pdk_curves", src="ngspice")


@gen("pdk_layers_time")
def pdk_layers_time(pg, pos, kw, cap):
    """五层金属，延迟随长度的变化，两个轴都是对数。"""
    d = data("wire")
    w, h, ml, mt, mb, mr = 760, 350, 58, 66, 44, 60
    X, Y = (lambda n: ml + math.log10(n / 10) / math.log10(500) * (w - ml - mr)), (lambda t: mt + (math.log10(5000) - math.log10(t)) / math.log10(2500) * (h - mt - mb))      # noqa: E731
    o = frame(w, h, X, Y, d["lengths"], [2, 10, 100, 1000, 5000], "同一段路，走不同的层", "线长（µm）", "延迟（ps）", lambda v: f"{v:g}", lambda v: f"{v:g}", ml, mt, mb, mr)
    for k, (m, q) in enumerate(d["layers"].items(), 1):
        pts = list(zip(d["lengths"], q["ps"]))
        o += [curve(pts, X, Y, k), dots(pts, X, Y, k, lambda a, b, m=m: f"{m}，{a:g} µm：{b:.1f} ps")]
        o.append(f'<line class="c-line c-s{k}" x1="{10 + (k - 1) * 84}" x2="{26 + (k - 1) * 84}" y1="36" y2="36"/><text class="c-leg" x="{30 + (k - 1) * 84}" y="40">{m}</text>')
    return chart_figure(pg, ["".join(o) + "</svg>"], cap, ["长 µm", *d["layers"]], [[f"{n:g}", *(f"{q['ps'][k]:.1f}" for q in d["layers"].values())] for k, n in enumerate(d["lengths"])], ident="pdk_layers_time", src="wire.py 算")


@gen("pdk_witness")
def pdk_witness(pg, pos, kw, cap):
    """met1 最细的线，每微米多少欧姆：几个来源各说多少。横条。"""
    where = (ROOT / LAB / "rec/where.txt").read_text(encoding="utf-8")
    lef = float(re.search(r"met1 每方块多少 Ω\n\s+([\d.]+)", where)[1]) / 0.14
    dw, sq = float(re.search(r"窄多少，µm\n\s+-([\d.]+)", where)[1]), float(re.search(r"([\d.]+)\s+parameters_res_nom.spice:32", where)[1])
    table_ = {k: float(re.search(rf"([\d.]+)\s+rules\.openrcx\.sky130A\.nom\.{k}:320", where)[1]) for k in ("calibre", "magic", "spef_extractor")}
    flow = {r["layer"]: float(r["kohm_per_um"]) * 1000 for r in csv.DictReader(open(ROOT / LAB / "data/flow_rc.csv"))}
    rows = [("技术 LEF，照画的宽度", lef, 1), ("Magic 的提取规则", lef, 1), ("OpenRCX 的表，spef_extractor", table_["spef_extractor"], 1), ("OpenRCX 的表，magic", table_["magic"], 1),
            ("OpenRCX 的表，calibre", table_["calibre"], 2), ("SPICE 模型库，窄 0.039 µm", sq / (0.14 - dw), 2), ("OpenROAD 流程布线前用的数", flow["met1"], 3)]
    w, row, x0 = 760, 32, 250
    h = 44 + row * len(rows) + 30
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="几个来源里的线电阻"><text class="c-title" x="10" y="18">0.14 µm 宽的 met1，每微米多少欧姆</text>']
    scale = (w - x0 - 70) / 1.4
    for k, (name, v, c) in enumerate(rows):
        y = 40 + k * row
        o.append(f'<text class="c-lab" x="{x0 - 10}" y="{y + 16}" text-anchor="end">{escape(name)}</text><rect class="c-f{c}" x="{x0}" y="{y + 2}" width="{v * scale:.1f}" height="20" rx="3" tabindex="0" data-tip="{escape(name)}：{v:.3f} Ω/µm"/><text class="c-lab" x="{x0 + v * scale + 8:.1f}" y="{y + 16}">{v:.3f}</text>')
    o.append("</svg>")
    return chart_figure(pg, ["".join(o)], cap, ["来源", "每 µm 多少 Ω"], [[a, f"{v:.3f}"] for a, v, _ in rows], ident="pdk_witness", src="工艺库里的文件")


@gen("pdk_stack")
def pdk_stack(pg, pos, kw, cap):
    """横竖同一个比例：每层两根最细的线，离得最近。"""
    d = data("stack")
    s, f = 62, Fig(860, 500)
    base, x0 = 458, 290
    Y = lambda z: base - (z - 0.2) * s                                    # noqa: E731
    f.rect(120, base - 7, 620, 30, "f-io", 2)
    f.text(430, base + 9, "硅", 13, weight=650)
    zh = {"poly": "多晶硅", "li1": "局部互连", "met1": "第 1 层", "met2": "第 2 层", "met3": "第 3 层", "met4": "第 4 层", "met5": "第 5 层"}
    role = {"poly": "hot", "li1": "ctl"}
    for n, name in zh.items():
        q = d[n]
        w, gap = q["w"], q["s"]
        y, hh = Y(q["z"] + q["t"]), q["t"] * s
        for k in (0, 1):
            f.rect(x0 + k * (w + gap) * s, y, w * s, max(hh, 3), "b-" + role.get(n, "data"), 0)
        f.text(108, y + hh / 2 - (4 if n == "poly" else 0), name, 12.5, weight=650, anchor="end")
        f.text(626, y + hh / 2 - (4 if n == "poly" else 0), f"宽 {w:g}　隔 {gap:g}　厚 {q['t']:g}", 12, "f-ink2", anchor="start")
        f.line(116, y + hh / 2, x0 - 8, y + hh / 2, width=0.8, cls="s-dim")
    f.raw(f'<path d="M800,{Y(1.2):.1f} v{s} m-5,0 h10 m-5,0 v{-s} m-5,0 h10" class="b-none s-ink" stroke-width="1.5"/>')
    f.text(812, Y(0.7), "1 µm", 12, "f-ink2", anchor="start")
    return drawn(pg, "pdk_stack", f, cap, "Magic 的提取规则、技术 LEF")


@gen("pdk_broken")
def pdk_broken(pg, pos, kw, cap):
    """八份画错的版图，红框是自己的检查器标出来的地方；它没有标的，用虚线框出画错的地方。"""
    d = data("broken")
    cards = [("endcap", "栅极没有伸出去", None), ("short_gate", "栅极太细", None), ("narrow", "有源区太窄", None), ("nwell", "N 阱太近", None), ("two_sides", "局部互连太小", None),
             ("contact", "接触孔贴着栅极", (0.47, 0.22, 0.54, 0.43)), ("npc", "忘了画 npc", (0.18, 0.83, 0.65, 1.2)), ("wide", "宽金属旁边太挤", None)]
    f, cw, ch = Fig(860, 424), 215, 212
    for k, (name, title, miss) in enumerate(cards):
        ox, oy = (k % 4) * cw, (k // 4) * ch
        big = name == "wide"
        s, bx, by = (22, 0.3, 5.3) if big else (104, -0.32, 1.32)
        X, Y = (lambda x: ox + 14 + (x - bx) * s + (12 if big else 0)), (lambda y: oy + 34 + (by - y) * s)      # noqa: E731
        f.text(ox + cw / 2, oy + 14, title, 13.5, weight=700)
        f.raw(f'<clipPath id="pdkc{k}"><rect x="{ox + 8}" y="{oy + 28}" width="{cw - 16}" height="{ch - 44}"/></clipPath><g clip-path="url(#pdkc{k})">')
        for layer in ("nwell", "diff", "npc", "poly", "li1", "met1", "licon"):
            for r in d[name]["rects"]:
                if r[0] == layer:
                    f.raw(f'<rect x="{X(r[1]):.1f}" y="{Y(r[4]):.1f}" width="{(r[3] - r[1]) * s:.1f}" height="{(r[4] - r[2]) * s:.1f}" style="fill:{COLOR[layer]};fill-opacity:{ {"nwell": .25, "npc": .22, "li1": .45, "met1": .55}.get(layer, .85) }"/>')
        for _, _, a, b, c, e in d[name]["bad"]:
            f.raw(f'<rect x="{X(a) - 2:.1f}" y="{Y(e) - 2:.1f}" width="{(c - a) * s + 4:.1f}" height="{(e - b) * s + 4:.1f}" class="b-none s-hot" stroke-width="2.6"/>')
        if miss:
            a, b, c, e = miss
            f.raw(f'<rect x="{X(a) - 2:.1f}" y="{Y(e) - 2:.1f}" width="{(c - a) * s + 4:.1f}" height="{(e - b) * s + 4:.1f}" class="b-none s-hot" stroke-width="2" stroke-dasharray="4 3"/>')
        f.raw("</g>")
        f.text(ox + cw / 2, oy + ch - 8, " ".join(dict.fromkeys(b[0] for b in d[name]["bad"])) or "自己的检查器没有报", 12, "f-ink2")
    return drawn(pg, "pdk_broken", f, cap, "asic/pdk/broken")


@gen("pdk_match")
def pdk_match(pg, pos, kw, cap):
    out = run("make match", LAB).out
    rows = [[float(v) for v in m] for m in re.findall(r"^  [\d.]+ × [\d.]+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", out, re.M)]
    w, h, ml, mt, mb, mr = 660, 320, 58, 66, 44, 20
    X, Y = (lambda a: ml + (math.log10(a) + 1.4) / 2.2 * (w - ml - mr)), (lambda v: mt + (2 - math.log10(v)) / 2 * (h - mt - mb))      # noqa: E731
    o = frame(w, h, X, Y, [0.063, 0.252, 1.008, 4.032], [1, 3, 10, 30, 100], "一样的管子，散开多少", "栅极的面积 W × L（µm²）", "σ（mV）", lambda v: f"{v:.2g}", lambda v: f"{v:g}", ml, mt, mb, mr)
    for k, (c, name) in enumerate(((1, "工厂最早的模型"), (2, "连续的模型")), 1):
        pts = [(r[0], r[c]) for r in rows]
        o += [curve(pts, X, Y, k), dots(pts, X, Y, k, lambda a, b, name=name: f"{name}，{a:.3g} µm²：{b:.1f} mV")]
        o.append(f'<line class="c-line c-s{k}" x1="{10 + (k - 1) * 150}" x2="{26 + (k - 1) * 150}" y1="36" y2="36"/><text class="c-leg" x="{30 + (k - 1) * 150}" y="40">{name}</text>')
    real = [(float(a), int(n), float(s), float(lo), float(hi)) for a, n, s, lo, hi in re.findall(r"^  [\d.]+ × [\d.]+\s+([\d.]+)\s+(\d+)\s+([\d.]+)\s+([\d.]+) – ([\d.]+)", run("make pairs", LAB).out, re.M) if int(n) >= 3]
    for a, n, s, lo, hi in real:                                         # 硅片：点是量到的，竖线是 95% 的范围
        x = X(a)
        o.append(f'<path class="c-line c-s3" d="M{x:.1f},{Y(lo):.1f} V{Y(hi):.1f} m-4,0 h8 M{x - 4:.1f},{Y(lo):.1f} h8"/>' + dots([(a, s)], X, Y, 3, lambda a, b, n=n, lo=lo, hi=hi: f"硅片，{n} 对，{a:.3g} µm²：{b:.1f} mV，95% 在 {lo:g} 和 {hi:g} 之间"))
    o.append('<line class="c-line c-s3" x1="310" x2="326" y1="36" y2="36"/><text class="c-leg" x="330" y="40">硅片（竖线：95% 的范围）</text>')
    body = [[f"{r[0]:.3f}", f"{r[1]:.1f}", f"{r[2]:.1f}", ""] for r in rows] + [[f"{a:.3f}", "", "", f"{s:.1f}（{n} 对，{lo:g} – {hi:g}）"] for a, n, s, lo, hi in real]
    return chart_figure(pg, ["".join(o) + "</svg>"], cap, ["面积 µm²", "最早的模型 mV", "连续的模型 mV", "硅片 mV"], sorted(body, key=lambda r: float(r[0])), ident="pdk_match", src="ngspice；测试芯片的公开数据")
