"""画曲线的小工具：横轴、纵轴都是数（可以取对数），输出一段 SVG。网页里的曲线图和 make plot-… 用的是同一份。

    from xyplot import xy, page
    svg = xy([("输入 a", xs, ys), ("输出 y", xs, ys2)], title="反相器", xlabel="时间 ps", ylabel="电压 V")
    page("build/plot.html", [svg])                存成能直接用浏览器打开的网页

每条曲线是 (名字, 横坐标, 纵坐标[, 选项])。选项：color=1…6 或 "q2"…"q7"（由浅到深的一个色相，用在有次序的一组曲线上）、
dash=True 虚线、dots=True 在每个点上画圆点、only_dots=True 只画点、label="…" 直接标在线的右端、hide=True 不进图例。
"""
from __future__ import annotations

import math
from html import escape

STYLE = """:root{--bg:#fff;--ink:#18212c;--ink2:#455365;--c-grid:#e6ebf0;--c-axis:#bcc6d2;--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--s6:#008a17;
--q1:#e6f0fd;--q2:#b6d5f8;--q3:#84b9f3;--q4:#519ced;--q5:#257de0;--q6:#1757ac;--q7:#0e3d7e}
@media(prefers-color-scheme:dark){:root{--bg:#171d25;--ink:#e3e8ee;--ink2:#aab6c5;--c-grid:#26303b;--c-axis:#445163;--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;
--q1:#16222f;--q2:#0e3d7e;--q3:#1757ac;--q4:#2370cd;--q5:#338ced;--q6:#6aabf1;--q7:#b6d5f8}}
body{background:var(--bg);margin:24px;display:flex;flex-wrap:wrap;gap:24px}text{font-family:-apple-system,"PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif}
.c-grid{stroke:var(--c-grid)}.c-axis{stroke:var(--c-axis)}.c-ref{stroke:var(--ink2);stroke-width:1.5;stroke-dasharray:6 4}.c-tick{fill:var(--ink2);font-size:11px}.c-title{fill:var(--ink);font-size:13.5px;font-weight:650}
.c-lab{fill:var(--ink);font-size:12px}.c-leg{fill:var(--ink2);font-size:12px}.c-line{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}.c-dot{stroke:var(--bg);stroke-width:2}.c-hit{fill:transparent}"""
STYLE += "".join(f".c-s{k}{{stroke:var(--s{k})}}.c-f{k}{{fill:var(--s{k})}}" for k in range(1, 7))


def width(s: str, px: float = 12) -> float:
    return sum(px if ord(c) > 0x2e80 else px * 0.56 for c in s)


def ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw * 0.999)
    k = math.ceil(lo / step - 1e-9)
    out = []
    while k * step <= hi + step * 1e-6:
        out.append(round(k * step, 12))
        k += 1
    return out


def num(v: float) -> str:
    if v == 0:
        return "0"
    a = abs(v)
    if a >= 1e5 or a < 1e-3:
        e = math.floor(math.log10(a) + 1e-9)
        m = v / 10 ** e
        return (f"{m:.3g}×" if abs(m - 1) > 1e-6 else "") + "10" + str(e).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
    return f"{v:,.0f}" if a >= 1000 else f"{v:.4g}"


def si(unit: str):
    """返回一个格式函数：1.8e-12 → 1.8 pA。纵轴跨很多个数量级时用。"""
    def f(v: float) -> str:
        if v == 0:
            return f"0 {unit}"
        k = math.floor(math.log10(abs(v)) / 3 + 1e-9)
        return f"{v / 1000.0 ** k:.3g} {'afpnµm kMGT'[k + 6].strip()}{unit}"
    return f


def thin(pts: list[tuple[float, float]], tol: float = 0.12) -> list[tuple[float, float]]:
    """去掉几乎在直线上的点（Douglas–Peucker），几百个点的曲线能小十倍。"""
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    todo = [(0, len(pts) - 1)]
    while todo:
        a, b = todo.pop()
        (x0, y0), (x1, y1) = pts[a], pts[b]
        n = math.hypot(x1 - x0, y1 - y0) or 1
        far, at = 0.0, 0
        for k in range(a + 1, b):
            d = abs((x1 - x0) * (y0 - pts[k][1]) - (x0 - pts[k][0]) * (y1 - y0)) / n
            if d > far:
                far, at = d, k
        if far > tol:
            keep[at] = True
            todo += [(a, at), (at, b)]
    return [p for p, k in zip(pts, keep) if k]


def xy(series, *, title: str, xlabel: str, ylabel: str = "", w: int = 420, h: int = 300, xlim=None, ylim=None, xlog=False, ylog=False, xticks=None, yticks=None,
       hlines=(), vlines=(), spans=(), notes=(), boxes=(), hits: int = 20, xname: str = "", yname: str = "", legend: bool = True, yfmt=None) -> str:
    """hlines / vlines：[(值, 文字)] 参考虚线。spans：[(x0, x1, y, 文字[, "l" 或 "r"])] 横向的双箭头，标一段距离，字写在上面或者左边、右边。
    yfmt：纵轴刻度和悬停提示的格式函数，例如 si("A")。notes：[(x, y, 文字[, 对齐])] 直接写在图上的字。
    boxes：[(x0, y0, x1, y1, 文字)] 画一个框。xname、yname：悬停提示里两个数的名字和单位，例如 xname="时间 {} ps"。"""
    ss = [(s[0], list(s[1]), list(s[2]), s[3] if len(s) > 3 else {}) for s in series]
    fx, fy = (math.log10 if xlog else float), (math.log10 if ylog else float)
    ok = [[(x, y) for x, y in zip(xs, ys) if y is not None and (not ylog or y > 0) and (not xlog or x > 0)] for _, xs, ys, _ in ss]
    allx, ally = [x for p in ok for x, _ in p], [y for p in ok for _, y in p]
    x0, x1 = xlim or (min(allx), max(allx))
    y0, y1 = ylim or ((min(ally), max(ally)) if ylog else (min(0, min(ally)), max(ally) * 1.04))
    show = [s for s in ss if not s[3].get("hide")]
    leg = legend and len(show) > 1
    right = max([width(o["label"]) + 14 for _, _, _, o in ss if o.get("label")] + [width(t) + 10 for _, t in hlines if t] + [16])
    yfmt, yname = yfmt or num, "{}" if yfmt else yname
    ml, mt, mb, mr = 52, 38 + (20 if leg else 0) + (10 if ylabel else 0), 40, right
    pw, ph = w - ml - mr, h - mt - mb
    X = lambda v: ml + pw * (fx(v) - fx(x0)) / (fx(x1) - fx(x0))                     # noqa: E731
    Y = lambda v: mt + ph - ph * (fy(v) - fy(y0)) / (fy(y1) - fy(y0))                # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">',
         f'<text class="c-title" x="6" y="17">{escape(title)}</text>']
    if leg:
        lx = 6.0
        for k, (name, _, _, op) in enumerate(show):
            sty = _color(op, ss.index(show[k]) + 1)
            o.append(f'<line {sty[0]} x1="{lx:.0f}" y1="33" x2="{lx + 16:.0f}" y2="33"{sty[1]}/>' if not op.get("only_dots") else f'<circle {sty[2]} cx="{lx + 8:.0f}" cy="33" r="4"/>')
            o.append(f'<text class="c-leg" x="{lx + 21:.0f}" y="37">{escape(name)}</text>')
            lx += 21 + width(name) + 15
    if ylabel:
        o.append(f'<text class="c-tick" x="6" y="{mt - 9}">{escape(ylabel)}</text>')
    decades = lambda a, b: [10.0 ** k for k in range(math.ceil(math.log10(a) - 1e-9), math.floor(math.log10(b) + 1e-9) + 1)]      # noqa: E731
    yt = yticks or (decades(y0, y1) if ylog else ticks(y0, y1, max(3, ph // 45)))
    xt = xticks or (decades(x0, x1) if xlog else ticks(x0, x1, max(3, pw // 62)))
    if ylog and not yticks and len(yt) > 8:
        yt = yt[::2] if len(yt) < 15 else yt[::3]
    for t in yt:
        o.append(f'<line class="{"c-axis" if t == yt[0] and (ylog or t == 0) else "c-grid"}" x1="{ml}" y1="{Y(t):.1f}" x2="{ml + pw:.0f}" y2="{Y(t):.1f}"/>'
                 f'<text class="c-tick" x="{ml - 7}" y="{Y(t) + 4:.1f}" text-anchor="end">{yfmt(t)}</text>')
    o.append(f'<line class="c-axis" x1="{ml}" y1="{mt + ph}" x2="{ml + pw:.0f}" y2="{mt + ph}"/>')
    for t in xt:
        o.append(f'<line class="c-axis" x1="{X(t):.1f}" y1="{mt + ph}" x2="{X(t):.1f}" y2="{mt + ph + 4}"/><text class="c-tick" x="{X(t):.1f}" y="{mt + ph + 17}" text-anchor="middle">{num(t)}</text>')
    o.append(f'<text class="c-tick" x="{ml + pw / 2:.0f}" y="{h - 5}" text-anchor="middle">{escape(xlabel)}</text>')
    for v, t in hlines:
        o.append(f'<line class="c-ref" x1="{ml}" y1="{Y(v):.1f}" x2="{ml + pw:.0f}" y2="{Y(v):.1f}"/>' + (f'<text class="c-tick" x="{ml + pw + 6:.0f}" y="{Y(v) + 4:.1f}">{escape(t)}</text>' if t else ""))
    for v, t in vlines:
        o.append(f'<line class="c-ref" x1="{X(v):.1f}" y1="{mt}" x2="{X(v):.1f}" y2="{mt + ph}"/>' + (f'<text class="c-tick" x="{X(v):.1f}" y="{mt - 4}" text-anchor="middle">{escape(t)}</text>' if t else ""))
    for a, b, c, d, t in boxes:
        o.append(f'<rect x="{X(a):.1f}" y="{Y(d):.1f}" width="{X(c) - X(a):.1f}" height="{Y(b) - Y(d):.1f}" style="fill:var(--ink);fill-opacity:.07;stroke:var(--ink2);stroke-width:1.3"/>'
                 f'<text class="c-lab" x="{(X(a) + X(c)) / 2:.1f}" y="{(Y(b) + Y(d)) / 2 + 4:.1f}" text-anchor="middle">{escape(t)}</text>')
    clip = lambda v, a, b: min(max(v, a), b)                                         # noqa: E731
    hot = []
    for k, ((name, _, _, op), pts) in enumerate(zip(ss, ok)):
        inside = [(x, y) for x, y in pts if min(x0, x1) - 1e-12 * abs(x1) <= x <= max(x0, x1) + 1e-12 * abs(x1)]
        if not inside:
            continue
        px = [(X(x), clip(Y(y), mt - 1, mt + ph)) for x, y in inside]
        line, dash, fill = _color(op, k + 1)
        if not op.get("only_dots"):
            o.append(f'<path {line} d="M' + " L".join(f"{a:.1f},{b:.1f}" for a, b in thin(px)) + f'"{dash}/>')
        if op.get("dots") or op.get("only_dots"):
            o += [f'<circle {fill} cx="{a:.1f}" cy="{b:.1f}" r="4"/>' for a, b in px]
            pick = range(len(px))
        else:
            pick, last = [], -1e9
            for i, (a, _) in enumerate(px):
                if a - last >= pw / hits:
                    pick.append(i)
                    last = a
        for i in pick:
            tip = f"{name}　{(xname or xlabel + ' {}').format(num(inside[i][0]))}，{(yname or (ylabel or '') + ' {}').format(yfmt(inside[i][1]))}"
            hot.append(f'<circle class="c-hit" cx="{px[i][0]:.1f}" cy="{px[i][1]:.1f}" r="9" tabindex="0" data-tip="{escape(tip)}"/>')
        if op.get("label"):
            o.append(f'<text class="c-lab" x="{px[-1][0] + 7:.1f}" y="{px[-1][1] + 4 + op.get("dy", 0):.1f}">{escape(op["label"])}</text>')
    for a, b, y, t, *side in spans:
        xa, xb, yy = X(a), X(b), Y(y)
        tx, ty, ta = {"l": (xa - 6, yy + 4, "end"), "r": (xb + 6, yy + 4, "start")}.get(side[0] if side else "", ((xa + xb) / 2, yy - 7, "middle"))
        o.append(f'<path d="M{xa:.1f},{yy:.1f} H{xb:.1f} M{xa + 5:.1f},{yy - 3.5:.1f} L{xa:.1f},{yy:.1f} L{xa + 5:.1f},{yy + 3.5:.1f} M{xb - 5:.1f},{yy - 3.5:.1f} L{xb:.1f},{yy:.1f} L{xb - 5:.1f},{yy + 3.5:.1f}" '
                 f'style="fill:none;stroke:var(--ink);stroke-width:1.3"/><text class="c-lab" x="{tx:.1f}" y="{ty:.1f}" text-anchor="{ta}">{escape(t)}</text>')
    for n in notes:
        o.append(f'<text class="c-lab" x="{X(n[0]):.1f}" y="{Y(n[1]) + 4:.1f}" text-anchor="{n[3] if len(n) > 3 else "start"}">{escape(n[2])}</text>')
    return "".join(o + hot) + "</svg>"


def _color(op: dict, k: int) -> tuple[str, str, str]:
    """(线的属性, 虚线属性, 圆点的属性)。"""
    c = op.get("color", k)
    dash = ' stroke-dasharray="7 5"' if op.get("dash") else ""
    if isinstance(c, str):
        return f'class="c-line" style="stroke:var(--{c})"', dash, f'class="c-dot" style="fill:var(--{c})"'
    return f'class="c-line c-s{c}"', dash, f'class="c-dot c-f{c}"'


def page(path: str, svgs: list[str]) -> None:
    from pathlib import Path
    Path(path).write_text(f'<!doctype html><meta charset="utf-8"><style>{STYLE}</style>' + "\n".join(svgs), encoding="utf-8")
