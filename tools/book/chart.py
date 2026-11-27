"""Small SVG charts for measured data (depth, cell counts, Fmax, CPI …).

Rules followed here: one y-axis per chart; thin marks (2 px lines, bars ≤ 24 px with a rounded
data end and a square baseline end); solid hairline grid; a legend for two or more series plus
direct labels at the line ends; text always in the ink colours, never in a series colour; every
mark carries a hover tip, and the caller adds a table with the same numbers.
Series colours are the CSS variables --s1 … --s4 (validated for light and dark surfaces).
"""
from __future__ import annotations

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
              series: int = 1, vmax: float | None = None, note: str = "") -> str:
    """Vertical bars over ordered categories (a histogram), one colour.  Zero bars keep a 1.5 px stub."""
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
