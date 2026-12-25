"""画实测数据用的小图：line_chart 折线 · col_chart 柱 · hbar_chart 横条 · stack_hbar 分段横条 · group_col 分组柱 · scatter 散点 · heat 热力图。

规矩（按 dataviz 的做法）：一张图一根纵轴，绝不画双轴；线 2px，柱不超过 24px，数据端圆角、基线端直角；网格是细实线；
两个以上系列要有图例，折线再在末端直接标名字；文字一律用正文色，不用系列色；每个数据点都有悬停提示；
调用者另外附一张同样数字的表（genlib.chart_figure 会做）。系列色按固定次序取 --s1 … --s6，散点最多三个系列。
"""
from __future__ import annotations

import math
from html import escape


def nice_ticks(vmax: float, n: int = 4) -> list[float]:
    if vmax <= 0:
        return [0, 1]
    raw = vmax / n
    mag = 10 ** (len(str(int(raw))) - 1) if raw >= 1 else 1
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw)
    ticks, t = [], 0.0
    while t < vmax + step * 0.999:
        ticks.append(t)
        t += step
    return ticks


def span_ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    """刻度不从 0 开始：从数据的下端到上端，两头各取到一个整的刻度。"""
    span = (hi - lo) or abs(hi) or 1
    raw = span / n
    mag = 10.0 ** math.floor(math.log10(raw))
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw * 0.999)
    a, b = math.floor(lo / step + 1e-9), math.ceil(hi / step - 1e-9)
    return [k * step for k in range(a, max(b, a + 1) + 1)]


def _fmt(v: float) -> str:
    return f"{v:,.0f}" if abs(v - round(v)) < 1e-9 else f"{v:,.1f}"


def _tw(s: str, px: float = 12) -> float:
    return sum(px if ord(ch) > 0x2e80 else px * 0.56 for ch in s)


def line_chart(series: list[tuple[str, list[float]]], xs: list[str], *, title: str, xlabel: str = "", unit: str = "",
               pw: int = 240, h: int = 270) -> str:
    """Lines over ordered categories `xs`.  series = [(name, [y per x])], at most 4."""
    ml, mt, mb = 46, 58, 40
    # the right margin holds the direct labels, so it is sized from them
    mr = int(max(_tw(f"{_fmt(ys[-1])}{unit}" + (f"  {name}" if len(series) > 1 else "")) for name, ys in series)) + 26
    w, ph = ml + pw + mr, h - mt - mb
    ticks = nice_ticks(max(max(ys) for _, ys in series))
    top = ticks[-1]
    X = lambda i: ml + (pw * i / (len(xs) - 1) if len(xs) > 1 else pw / 2)   # noqa: E731
    Y = lambda v: mt + ph - ph * v / top                                      # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">']
    o.append(f'<text class="c-title" x="{ml - 34}" y="18">{escape(title)}</text>')
    lx = ml - 34
    for k, (name, _) in enumerate(series if len(series) > 1 else []):   # one series: the title names it
        o.append(f'<line class="c-line c-s{k + 1}" x1="{lx}" y1="36" x2="{lx + 16}" y2="36"/>')
        o.append(f'<text class="c-leg" x="{lx + 21}" y="40">{escape(name)}</text>')
        lx += 21 + sum(12 if ord(ch) > 0x2e80 else 6.6 for ch in name) + 14
    for t in ticks:
        o.append(f'<line class="{"c-axis" if t == 0 else "c-grid"}" x1="{ml}" y1="{Y(t):.1f}" x2="{ml + pw}" y2="{Y(t):.1f}"/>')
        o.append(f'<text class="c-tick" x="{ml - 8}" y="{Y(t) + 4:.1f}" text-anchor="end">{_fmt(t)}</text>')
    for i, x in enumerate(xs):
        o.append(f'<text class="c-tick" x="{X(i):.1f}" y="{mt + ph + 18}" text-anchor="middle">{escape(x)}</text>')
    if xlabel:
        o.append(f'<text class="c-tick" x="{ml + pw / 2}" y="{h - 4}" text-anchor="middle">{escape(xlabel)}</text>')
    ends = []
    for k, (name, ys) in enumerate(series):
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(ys))
        o.append(f'<polyline class="c-line c-s{k + 1}" points="{pts}"/>')
        for i, v in enumerate(ys):
            tip = escape(f"{name} · {xs[i]}{'：' if xlabel else ' '}{_fmt(v)}{unit}")
            o.append(f'<circle class="c-dot c-f{k + 1}" cx="{X(i):.1f}" cy="{Y(v):.1f}" r="4"/>')
            o.append(f'<circle class="c-hit" cx="{X(i):.1f}" cy="{Y(v):.1f}" r="12" tabindex="0" data-tip="{tip}"/>')
        ends.append([Y(ys[-1]), f"{_fmt(ys[-1])}{unit}  {name}" if len(series) > 1 else f"{_fmt(ys[-1])}{unit}", Y(ys[-1])])
        if len(series) == 1:      # also label where the single line starts
            o.append(f'<text class="c-lab" x="{X(0) + 8:.1f}" y="{Y(ys[0]) - 9:.1f}">{_fmt(ys[0])}{escape(unit)}</text>')
    # direct labels at the line ends; push apart when closer than 15 px and add a leader
    ends.sort(key=lambda e: e[0])
    for j in range(1, len(ends)):
        if ends[j][0] - ends[j - 1][0] < 15:
            ends[j][0] = ends[j - 1][0] + 15
    for ly, text, y0 in ends:
        x1 = ml + pw + 6
        if abs(ly - y0) > 2:
            o.append(f'<line class="c-axis" x1="{x1}" y1="{y0:.1f}" x2="{x1 + 8}" y2="{ly:.1f}"/>')
        o.append(f'<text class="c-lab" x="{x1 + 11}" y="{ly + 4:.1f}">{escape(text)}</text>')
    o.append("</svg>")
    return "".join(o)


def col_chart(values: list[float], xs: list[str], *, title: str, xlabel: str = "", unit: str = "", pw: int = 300, h: int = 230,
              series: int = 1, vmax: float | None = None, note: str = "", stub: bool = True) -> str:
    """Vertical bars over ordered categories (a histogram), one colour.  Zero bars keep a 1.5 px stub (stub=False: nothing at all)."""
    ml, mt, mb, mr = 50, 44, 40, 14
    w, ph = ml + pw + mr, h - mt - mb
    ticks = nice_ticks(vmax or max(values) or 1)
    top = ticks[-1]
    slot = pw / len(values)
    bw = min(max(slot - 3, 3), 24)
    Y = lambda v: mt + ph - ph * v / top                                      # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">']
    o.append(f'<text class="c-title" x="{ml - 38}" y="18">{escape(title)}</text>')
    if note:
        o.append(f'<text class="c-tick" x="{ml - 38}" y="34">{escape(note)}</text>')
    for t in ticks:
        o.append(f'<line class="{"c-axis" if t == 0 else "c-grid"}" x1="{ml}" y1="{Y(t):.1f}" x2="{ml + pw}" y2="{Y(t):.1f}"/>')
        o.append(f'<text class="c-tick" x="{ml - 8}" y="{Y(t) + 4:.1f}" text-anchor="end">{_fmt(t)}</text>')
    for i, (x, v) in enumerate(zip(xs, values)):
        cx = ml + slot * (i + 0.5)
        bh = max(ph * v / top, 1.5)
        r = min(3, bw / 2, bh / 2)
        x0, y0 = cx - bw / 2, mt + ph
        if v or stub:
            o.append(f'<path class="c-f{series}" d="M{x0:.1f},{y0} v{-(bh - r):.1f} a{r},{r} 0 0 1 {r},{-r} h{bw - 2 * r:.1f} a{r},{r} 0 0 1 {r},{r} v{bh - r:.1f} Z"/>')
        o.append(f'<rect class="c-hit" x="{cx - slot / 2:.1f}" y="{mt}" width="{slot:.1f}" height="{ph}" tabindex="0" '
                 f'data-tip="{escape(xlabel)} {escape(x)}：{_fmt(v)}{escape(unit)}"/>')
        if len(values) <= 12 or i % 2 == 0:
            o.append(f'<text class="c-tick" x="{cx:.1f}" y="{mt + ph + 16}" text-anchor="middle">{escape(x)}</text>')
    if xlabel:
        o.append(f'<text class="c-tick" x="{ml + pw / 2}" y="{h - 4}" text-anchor="middle">{escape(xlabel)}</text>')
    o.append("</svg>")
    return "".join(o)


def hbar_chart(rows: list[tuple[str, float]], *, title: str, unit: str = "", w: int = 520, bar: int = 18, gap: int = 12,
               series: int = 1, label_w: int | None = None, vmax: float | None = None) -> str:
    """Horizontal bars on one baseline, one colour; value printed at the tip."""
    lw = label_w or int(max(sum(12.5 if ord(ch) > 0x2e80 else 7 for ch in lab) for lab, _ in rows)) + 12
    top_v = vmax or max(v for _, v in rows) or 1
    tail = int(max(len(_fmt(v) + unit) for _, v in rows) * 7.4) + 14
    pw = w - lw - tail
    mt = 34
    h = mt + len(rows) * (bar + gap) + 6
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">']
    o.append(f'<text class="c-title" x="0" y="18">{escape(title)}</text>')
    o.append(f'<line class="c-axis" x1="{lw}" y1="{mt - 4}" x2="{lw}" y2="{h - 4}"/>')
    for i, (lab, v) in enumerate(rows):
        y = mt + i * (bar + gap)
        bw = max(pw * v / top_v, 1.5)
        r = min(4, bw / 2)
        o.append(f'<text class="c-lab" x="{lw - 8}" y="{y + bar / 2 + 4}" text-anchor="end">{escape(lab)}</text>')
        o.append(f'<path class="c-f{series}" d="M{lw},{y} h{bw - r:.1f} a{r},{r} 0 0 1 {r},{r} v{bar - 2 * r} a{r},{r} 0 0 1 {-r},{r} h{-(bw - r):.1f} Z" '
                 f'tabindex="0" data-tip="{escape(lab)}：{_fmt(v)}{escape(unit)}"/>')
        o.append(f'<text class="c-lab" x="{lw + bw + 7:.1f}" y="{y + bar / 2 + 4}" style="font-weight:650">{_fmt(v)}{escape(unit)}</text>')
    o.append("</svg>")
    return "".join(o)


def stack_hbar(rows: list[tuple[str, list[float]]], names: list[str], *, title: str, unit: str = "", w: int = 640, bar: int = 16, gap: int = 10,
               digits: int = 2, vmax: float | None = None) -> str:
    """Stacked horizontal bars: each row is one total split into the same ordered parts (at most 4).
    A 2 px surface gap separates the parts; the total is printed at the tip; the legend names the parts."""
    lw = int(max(sum(12.5 if ord(ch) > 0x2e80 else 7 for ch in lab) for lab, _ in rows)) + 12
    totals = [sum(vs) for _, vs in rows]
    top_v = vmax or max(totals) or 1
    tail = int(max(len(f"{t:.{digits}f}{unit}") for t in totals) * 7.4) + 14
    pw = w - lw - tail
    mt = 58
    h = mt + len(rows) * (bar + gap) + 6
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">']
    o.append(f'<text class="c-title" x="0" y="18">{escape(title)}</text>')
    lx = 0.0
    for k, name in enumerate(names):
        o.append(f'<rect class="c-f{k + 1}" x="{lx:.1f}" y="31" width="12" height="12" rx="3"/>')
        o.append(f'<text class="c-leg" x="{lx + 17:.1f}" y="41">{escape(name)}</text>')
        lx += 17 + _tw(name) + 16
    o.append(f'<line class="c-axis" x1="{lw}" y1="{mt - 4}" x2="{lw}" y2="{h - 4}"/>')
    for i, (lab, vs) in enumerate(rows):
        y = mt + i * (bar + gap)
        o.append(f'<text class="c-lab" x="{lw - 8}" y="{y + bar / 2 + 4}" text-anchor="end">{escape(lab)}</text>')
        x = float(lw)
        last = max((k for k, v in enumerate(vs) if v > 0), default=0)
        for k, v in enumerate(vs):
            if v <= 0:
                continue
            bw = pw * v / top_v
            draw = max(bw - (0 if k == last else 2), 1.0)        # the gap comes out of the part, so totals stay aligned
            tip = escape(f"{lab} · {names[k]}：{v:.{digits}f}{unit}")
            if k == last:
                r = min(4, draw / 2)
                o.append(f'<path class="c-f{k + 1}" d="M{x:.1f},{y} h{draw - r:.1f} a{r},{r} 0 0 1 {r},{r} v{bar - 2 * r} a{r},{r} 0 0 1 {-r},{r} h{-(draw - r):.1f} Z" '
                         f'tabindex="0" data-tip="{tip}"/>')
            else:
                o.append(f'<rect class="c-f{k + 1}" x="{x:.1f}" y="{y}" width="{draw:.1f}" height="{bar}" tabindex="0" data-tip="{tip}"/>')
            x += bw
        o.append(f'<text class="c-lab" x="{x + 7:.1f}" y="{y + bar / 2 + 4}" style="font-weight:650">{totals[i]:.{digits}f}{escape(unit)}</text>')
    o.append("</svg>")
    return "".join(o)


def group_col(groups: list[str], series: list[tuple[str, list[float]]], *, title: str, unit: str = "", xlabel: str = "", pw: int = 520, h: int = 270,
              ref: tuple[float, str] | None = None, digits: int | None = None) -> str:
    """分组柱：groups 是横轴的组名，series = [(系列名, [每组一个数])]，最多 6 个系列。ref = (值, 名字) 画一条参考虚线。"""
    fm = (lambda v: f"{v:,.{digits}f}") if digits is not None else _fmt
    ml, mt, mb, mr = 50, 60, 40 if xlabel else 26, 16 + (int(_tw(ref[1])) if ref else 0)
    w, ph = ml + pw + mr, h - mt - mb
    ticks = nice_ticks(max(max(ys) for _, ys in series + ([("", [ref[0]])] if ref else [])))
    top, slot, n = ticks[-1], pw / len(groups), len(series)
    bw = min((slot * 0.78 - 2 * (n - 1)) / n, 24)
    Y = lambda v: mt + ph - ph * v / top                                      # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">',
         f'<text class="c-title" x="12" y="18">{escape(title)}</text>']
    lx = 12.0
    for k, (name, _) in enumerate(series if n > 1 else []):
        o.append(f'<rect class="c-f{k + 1}" x="{lx:.1f}" y="31" width="12" height="12" rx="3"/><text class="c-leg" x="{lx + 17:.1f}" y="41">{escape(name)}</text>')
        lx += 17 + _tw(name) + 16
    for t in ticks:
        o.append(f'<line class="{"c-axis" if t == 0 else "c-grid"}" x1="{ml}" y1="{Y(t):.1f}" x2="{ml + pw}" y2="{Y(t):.1f}"/>')
        o.append(f'<text class="c-tick" x="{ml - 8}" y="{Y(t) + 4:.1f}" text-anchor="end">{_fmt(t)}</text>')
    if ref:
        o.append(f'<line class="c-ref" x1="{ml}" y1="{Y(ref[0]):.1f}" x2="{ml + pw}" y2="{Y(ref[0]):.1f}"/><text class="c-lab" x="{ml + pw + 6}" y="{Y(ref[0]) + 4:.1f}">{escape(ref[1])}</text>')
    for i, g in enumerate(groups):
        cx = ml + slot * (i + 0.5)
        x0 = cx - (n * bw + 2 * (n - 1)) / 2
        for k, (name, ys) in enumerate(series):
            bh = max(ph * ys[i] / top, 1.5)
            r = min(4, bw / 2, bh / 2)
            x = x0 + k * (bw + 2)
            o.append(f'<path class="c-f{k + 1}" d="M{x:.1f},{mt + ph} v{-(bh - r):.1f} a{r},{r} 0 0 1 {r},{-r} h{bw - 2 * r:.1f} a{r},{r} 0 0 1 {r},{r} v{bh - r:.1f} Z" '
                     f'tabindex="0" data-tip="{escape(g)} · {escape(name)}：{fm(ys[i])}{escape(unit)}"/>')
            if n * len(groups) <= 14:
                o.append(f'<text class="c-tick" x="{x + bw / 2:.1f}" y="{mt + ph - bh - 5:.1f}" text-anchor="middle">{fm(ys[i])}</text>')
        o.append(f'<text class="c-tick" x="{cx:.1f}" y="{mt + ph + 17}" text-anchor="middle">{escape(g)}</text>')
    if xlabel:
        o.append(f'<text class="c-tick" x="{ml + pw / 2}" y="{h - 4}" text-anchor="middle">{escape(xlabel)}</text>')
    return "".join(o) + "</svg>"


def scatter(points: list[tuple[str, float, float, int]], names: list[str], *, title: str, xlabel: str, ylabel: str, w: int = 620, h: int = 380,
            zero: bool = True) -> str:
    """散点：points = [(标签, x, y, 系列号 0…2)]，每个点旁边直接写名字。两个坐标轴都从 0 开始（zero=False 时贴着数据）。"""
    if len(names) > 3:
        raise ValueError("散点图最多三个系列（再多颜色就分不清了），请分成几张小图")
    ml, mt, mb, mr = 58, 74 if len(names) > 1 else 40, 44, 20
    pw, ph = w - ml - mr, h - mt - mb
    xs, ys = [p[1] for p in points], [p[2] for p in points]
    if zero:
        xt, yt = nice_ticks(max(xs) * 1.05, 5), nice_ticks(max(ys) * 1.05, 5)
    else:
        dx, dy = (max(xs) - min(xs)) * 0.06, (max(ys) - min(ys)) * 0.06
        xt, yt = span_ticks(min(xs) - dx, max(xs) + dx), span_ticks(min(ys) - dy, max(ys) + dy)
    X = lambda v: ml + pw * (v - xt[0]) / (xt[-1] - xt[0])                     # noqa: E731
    Y = lambda v: mt + ph - ph * (v - yt[0]) / (yt[-1] - yt[0])                # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">',
         f'<text class="c-title" x="12" y="18">{escape(title)}</text>']
    lx = 12.0
    for k, name in enumerate(names if len(names) > 1 else []):
        o.append(f'<circle class="c-f{k + 1}" cx="{lx + 5:.1f}" cy="37" r="5"/><text class="c-leg" x="{lx + 16:.1f}" y="41">{escape(name)}</text>')
        lx += 16 + _tw(name) + 18
    for t in yt:
        o.append(f'<line class="{"c-axis" if t == 0 else "c-grid"}" x1="{ml}" y1="{Y(t):.1f}" x2="{ml + pw}" y2="{Y(t):.1f}"/><text class="c-tick" x="{ml - 8}" y="{Y(t) + 4:.1f}" text-anchor="end">{_fmt(t)}</text>')
    for t in xt:
        o.append(f'<text class="c-tick" x="{X(t):.1f}" y="{mt + ph + 17}" text-anchor="middle">{_fmt(t)}</text>')
    o.append(f'<text class="c-tick" x="{ml + pw / 2}" y="{h - 6}" text-anchor="middle">{escape(xlabel)}</text><text class="c-tick" x="{ml}" y="{mt - 9}" text-anchor="start">{escape(ylabel)}</text>')
    taken: list[tuple[float, float, float, float]] = []
    for lab, x, y, k in sorted(points, key=lambda p: -p[2]):
        px, py, tw = X(x), Y(y), _tw(lab)
        spots = [(px + 10, py + 4, "start"), (px - 10, py + 4, "end"), (px, py - 11, "middle"), (px, py + 20, "middle"), (px + 10, py + 18, "start"), (px + 10, py - 10, "start")]
        for tx, ty, an in spots:
            x0 = tx if an == "start" else tx - tw if an == "end" else tx - tw / 2
            box = (x0, ty - 11, x0 + tw, ty + 3)
            hit = any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in taken)
            if not hit and box[0] > ml and box[2] < w - 4:
                break
        taken += [box, (px - 6, py - 6, px + 6, py + 6)]
        o.append(f'<circle class="c-dot c-f{k + 1}" cx="{px:.1f}" cy="{py:.1f}" r="5.5"/><text class="c-lab" x="{tx:.1f}" y="{ty:.1f}" text-anchor="{an}">{escape(lab)}</text>')
        o.append(f'<circle class="c-hit" cx="{px:.1f}" cy="{py:.1f}" r="13" tabindex="0" data-tip="{escape(lab)}：{escape(xlabel)} {_fmt(x)}，{escape(ylabel)} {_fmt(y)}"/>')
    return "".join(o) + "</svg>"


def heat(rows: list[str], cols: list[str], vals: list[list[float]], *, title: str, unit: str = "", xlabel: str = "", ylabel: str = "", cw: int = 62, rh: int = 30,
         digits: int = 1, vmax: float | None = None) -> str:
    """热力图：一个色相由浅到深，格子里直接写数。vals[行][列]。"""
    ml = int(max([_tw(r) for r in rows] + [_tw(ylabel)])) + 22
    mt = 58 if xlabel else 44
    w, h = ml + cw * len(cols) + 14, mt + rh * len(rows) + 10
    top = vmax or max(max(r) for r in vals) or 1
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">',
         f'<text class="c-title" x="2" y="16">{escape(title)}</text>']
    if xlabel:
        o.append(f'<text class="c-tick" x="{ml + cw * len(cols) / 2}" y="34" text-anchor="middle">{escape(xlabel)}</text>')
    if ylabel:
        o.append(f'<text class="c-tick" x="{ml - 8}" y="{mt - 8}" text-anchor="end">{escape(ylabel)}</text>')
    for j, c in enumerate(cols):
        o.append(f'<text class="c-tick" x="{ml + cw * (j + .5):.1f}" y="{mt - 8}" text-anchor="middle">{escape(c)}</text>')
    for i, r in enumerate(rows):
        o.append(f'<text class="c-lab" x="{ml - 8}" y="{mt + rh * (i + .5) + 4:.1f}" text-anchor="end">{escape(r)}</text>')
        for j, c in enumerate(cols):
            v = vals[i][j]
            q = min(7, 1 + int(6.999 * (v / top) ** 0.8)) if v > 0 else 1
            o.append(f'<rect class="c-q{q}" x="{ml + cw * j + 1:.1f}" y="{mt + rh * i + 1:.1f}" width="{cw - 2}" height="{rh - 2}" rx="4" data-tip="{escape(r)} · {escape(c)}：{v:.{digits}f}{escape(unit)}"/>')
            o.append(f'<text class="c-qt{" inv" if q >= 5 else ""}" x="{ml + cw * (j + .5):.1f}" y="{mt + rh * (i + .5) + 4:.1f}" text-anchor="middle" pointer-events="none">{v:.{digits}f}</text>')
    return "".join(o) + "</svg>"
