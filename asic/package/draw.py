#!/usr/bin/env python3
"""把一张打线表画出来：俯视图，和实物一样的比例。不合规则的线画成红的。

    python3 -B draw.py build/bonds.csv            → build/bonds.svg，用浏览器打开；鼠标停在线上看它的长度
    python3 -B draw.py build/bad_mirror.csv
    python3 -B draw.py page mirror 300            弄错的一种（good 是没弄错的），只打印 <svg>，给网页用；300 是边长，像素

网页上的打线图用的是同一段代码（svg），只是颜色由网页的样式给。
"""
from __future__ import annotations

import sys
from html import escape

import bond
from shapes import HERE, B

COLOR = {"信号": "data", "引脚电源": "seq", "内核电源": "ctl", "地": "mem", "不算电源": "io"}
STYLE = """<style>:root{--paper:#fff;--ink:#18212c;--ink2:#56647a;--io:#4a586b;--io-bg:#eef1f5;--data:#0b7a75;--seq:#b25a06;--ctl:#7438d8;--mem:#17803f;--hot:#c9341a;--gold:#957000;--gold-bg:#fcf3cd;--copper-bg:#fbeadf;--copper-line:#ecc3a6}
@media(prefers-color-scheme:dark){:root{--paper:#171d25;--ink:#e3e8ee;--ink2:#a3b0c0;--io:#a9b7ca;--io-bg:#212b37;--data:#4fcac2;--seq:#f3b257;--ctl:#bda1ff;--mem:#66d58f;--hot:#ff8f77;--gold:#e6c34f;--gold-bg:#373010;--copper-bg:#3a2416;--copper-line:#6b442a}}
text{font-family:-apple-system,"PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif}</style>"""


def svg(dia: bond.Diagram, faults=(), px: float = 620, legend: bool = True, label: str = "打线图", extra: str = "") -> str:
    """px：图的边长（像素）。legend：右边的图例。"""
    body, s = dia.pkg.body, px / (dia.pkg.body + 0.92)
    X, Y = (lambda v: px / 2 + v * s), (lambda v: px / 2 - v * s)
    red = {id(w) for f in faults for w in f.wires}
    w = px + (138 if legend else 0)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {px:g}" width="{w:g}" height="{px:g}" role="img" aria-label="{escape(label)}">{extra}']

    def rect(cx, cy, a, b, style, rx=0.0):
        o.append(f'<rect x="{X(cx - a / 2):.1f}" y="{Y(cy + b / 2):.1f}" width="{a * s:.1f}" height="{b * s:.1f}" rx="{rx}" style="{style}"/>')
    rect(0, 0, body, body, "fill:var(--paper);stroke:var(--ink2);stroke-width:1.4", 3)
    copper = "fill:var(--copper-bg);stroke:var(--copper-line);stroke-width:1.2"
    rect(0, 0, dia.pkg.pad, dia.pkg.pad, copper, 4)
    for n in range(1, dia.pkg.leads + 1):
        x, y, side = dia.pkg.lead(n)
        r, lw, ll = body / 2, dia.pkg.lead_w, dia.pkg.lead_l
        if side in "WE":
            k = -1 if side == "W" else 1
            rect(k * (r - ll / 2), y, ll, lw, copper, 1.5)
            o.append(f'<text x="{X(k * (r + 0.09)):.1f}" y="{Y(y):.1f}" dy=".35em" font-size="11.5" text-anchor="{"end" if k < 0 else "start"}" style="fill:var(--ink2)">{n}</text>')
        else:
            k = -1 if side == "S" else 1
            rect(x, k * (r - ll / 2), lw, ll, copper, 1.5)
            o.append(f'<text x="{X(x):.1f}" y="{Y(k * (r + 0.18)):.1f}" dy=".35em" font-size="11.5" text-anchor="middle" style="fill:var(--ink2)">{n}</text>')
    o.append(f'<circle cx="{X(-body / 2 + 0.62):.1f}" cy="{Y(body / 2 - 0.62):.1f}" r="5" style="fill:none;stroke:var(--ink2);stroke-width:1.4"/>')            # 第 1 脚的记号
    rect(*dia.at, *dia.die, "fill:var(--io-bg);stroke:var(--io);stroke-width:1.4", 1.5)
    for p in dia.wires:
        rect(p.x, p.y, p.open, p.open, "fill:var(--gold-bg);stroke:var(--gold);stroke-width:.7")
    for hot in (False, True):                                                                    # 红的后画，盖在上面
        for p in dia.wires:
            if (id(p) in red) != hot:
                continue
            c, dash = ("hot", "") if hot else (COLOR[bond.role(p.net)], ";stroke-dasharray:5 4" if bond.role(p.net) == "不算电源" else "")
            if p.to:
                at = f'x1="{X(p.x):.1f}" y1="{Y(p.y):.1f}" x2="{X(p.tx):.1f}" y2="{Y(p.ty):.1f}"'
                tip = escape(f"{p.label}　{bond.role(p.net)}，{p.length:.2f} mm，斜 {dia.angle(p):.0f} 度")
                o.append(f'<line {at} style="stroke:var(--{c});stroke-width:{2.4 if hot else 1.6}{dash}"/><line {at} style="stroke:transparent;stroke-width:9" data-tip="{tip}"><title>{tip}</title></line>')
                o.append(f'<circle cx="{X(p.tx):.1f}" cy="{Y(p.ty):.1f}" r="1.7" style="fill:var(--{c})"/>')
            o.append(f'<circle cx="{X(p.x):.1f}" cy="{Y(p.y):.1f}" r="{bond.BALL * dia.d / 2 * s:.1f}" style="fill:var(--{c})"/>')
    if legend:
        have = {bond.role(p.net) for p in dia.wires}
        rows = [(k, COLOR[k]) for k in COLOR if k in have] + ([("不合规则", "hot")] if red else [])
        for k, (name, c) in enumerate(rows):
            y, n = 26 + 26 * k, sum(bond.role(p.net) == name and bool(p.to) for p in dia.wires) if name != "不合规则" else len(red)
            dash = ";stroke-dasharray:5 4" if name == "不算电源" else ""
            o.append(f'<line x1="{px + 10:g}" y1="{y}" x2="{px + 32:g}" y2="{y}" style="stroke:var(--{c});stroke-width:2.4{dash}"/><text x="{px + 39:g}" y="{y}" dy=".35em" font-size="12.5" style="fill:var(--ink)">{name}　{n}</text>')
    return "".join(o) + "</svg>"


def main(argv: list[str]) -> int:
    if not argv:
        sys.exit(__doc__)
    if argv[0] == "page":
        dia = bond.ours() if argv[1] == "good" else bond.broken(argv[1])[0]
        print(svg(dia, bond.check(dia).faults, float(argv[2]), legend=argv[1] == "good"))
        return 0
    f = HERE / argv[0]
    dia = bond.load(f)
    r = bond.check(dia)
    B.mkdir(exist_ok=True)
    out = B / (f.stem + ".svg")
    out.write_text(svg(dia, r.faults, extra=STYLE), encoding="utf-8")
    print(f"{out.relative_to(HERE)}　{len(dia.bonded)} 根线，{len(r.faults)} 处不合规则。用浏览器打开")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
