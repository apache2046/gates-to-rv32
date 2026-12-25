"""timing 一章的生成器：位宽与频率、一条真实路径的比例图、四份时间、乘加四版、五种办法、切几段、十颗种子。

正文是照着这些数写的。工具换了版本、结论变了，check() 会让构建报错，而不是让正文悄悄说错。
"""
import re
import statistics
from html import escape

import chart
import markup
from figlib import Fig
from genlib import GenError, chart_figure, gen, need, run

LAB = "labs/timing"
CNT = ["labs/clocked/counter.sv"]


def check(ok: bool, what: str, data=None) -> None:
    if not ok:
        raise GenError(f"正文说的“{what}”这次没有成立：{data}")


@gen("timing_width")
def width(pg, pos, kw, cap):
    ws = [4, 8, 16, 32, 64]
    res = [run(f'make -s fmax-counter P="-set W {w}"', LAB, deps=CNT) for w in ws]
    f = [need(r, r"Max frequency.*: ([\d.]+) MHz") for r in res]
    lc = [need(r, r"ICESTORM_LC:\s+(\d+)/", int) for r in res]
    ns = [1000 / v for v in f]
    check(f[1] > 4 * f[4], "从 8 位到 64 位，频率掉到四分之一以下", f)
    step = (ns[4] - ns[1]) / 56
    check(0.13 < step < 0.17, "每多一位，周期大约多 0.15 ns", step)
    xs = [str(w) for w in ws]
    return chart_figure(pg, [chart.line_chart([("最高频率", f)], xs, title="最高频率（MHz）", xlabel="计数器的位数"),
                             chart.line_chart([("最短周期", ns)], xs, title="最短周期（ns）", xlabel="计数器的位数")],
                        cap, ["位数", "逻辑单元", "最高频率 MHz", "最短周期 ns"], [[x, str(c), f"{v:.1f}", f"{t:.2f}"] for x, c, v, t in zip(xs, lc, f, ns)], ident="timing_width")


@gen("timing_path")
def path(pg, pos, kw, cap):
    """把 4 位计数器最慢的那条路按比例画出来，每一格就是报告里的一行。"""
    text = run('make -s report-counter P="-set W 4"', LAB, deps=CNT).out
    steps = [(k, float(d), float(t)) for k, d, t in re.findall(r"^\s*(clk-to-q|logic|routing|setup)\s+([\d.]+)\s+([\d.]+)", text, re.M)]
    steps = [s for s in steps if s[1] > 0]                          # 相邻的进位单元之间是直接相连的，连线那一行写着 0.00
    kinds = [k for k, *_ in steps]
    check(kinds == ["clk-to-q", "routing", "logic", "logic", "logic", "routing", "setup"], "报告里一共有七段不为 0 的时间", kinds)
    role = {"clk-to-q": "seq", "setup": "seq", "routing": "gold", "logic": "comb"}
    names = ["q[0] 的\n触发器", "连线", "进入\n进位链", "第 1 位\n的进位", "第 2 位\n的进位", "连线", "第 3 位的查找表\n和触发器"]
    f = Fig(840, 214)
    x0, w = 24, 792
    total = steps[-1][2]
    f.text(x0, 18, "0 ns", 11.5, "f-dim", anchor="start", mono=True)
    f.text(x0 + w, 18, f"{total:.2f} ns", 11.5, "f-dim", anchor="end", mono=True)
    f.line(x0, 32, x0 + w, 32, role="io", width=1)
    t0 = 0.0
    for i, (k, d, t) in enumerate(steps):
        a, b = x0 + w * t0 / total, x0 + w * min(t, total) / total
        f.rect(a + 1, 42, b - a - 2, 46, f"f-{role[k]}", 4, 'stroke-width="1.4"')
        f.text((a + b) / 2, 65, f"{d:.2f}", 13, f"t-{role[k]}", mono=True, weight=700)
        f.line((a + b) / 2, 92, (a + b) / 2, 104, role="io", width=1)
        f.text((a + b) / 2, 122, names[i], 11.5 if b - a > 60 else 11, "f-ink")
        t0 = t
    lx = x0
    for r, s in (("seq", "触发器自己要的时间：clk-to-q 和 setup"), ("gold", "连线：routing"), ("comb", "逻辑：logic")):
        f.rect(lx, 160, 14, 14, f"f-{r}", 3, 'stroke-width="1.3"')
        f.text(lx + 21, 167, s, 12.5, "f-ink2", anchor="start")
        lx += 40 + sum(12.5 if ord(c) > 0x2e80 else 7 for c in s)
    ff, wire = sum(d for k, d, _ in steps if role[k] == "seq"), sum(d for k, d, _ in steps if k == "routing")
    logic = sum(d for k, d, _ in steps if k == "logic")
    f.text(x0, 198, f"触发器 {ff:.2f} + 连线 {wire:.2f} + 逻辑 {logic:.2f} ≈ {total:.2f} ns　→　1000 ÷ {total:.2f} ≈ {1000 / total:.0f} MHz", 13.5, "f-ink", anchor="start", weight=650)
    bad = f.lint()
    if bad:
        raise GenError("；".join(bad))
    return markup.figure(pg, f.svg(), cap, cls="hand", ident="timing_path", src="按实测报告的比例画")


def _share_rows():
    out = run("make -s share", LAB, deps=CNT).out
    rows = re.findall(r"^(\S.*)\n\s+([\d.]+) MHz  最慢的路 +([\d.]+) ns = t_cq ([\d.]+) \+ 逻辑 ([\d.]+) \+ 连线 ([\d.]+) \+ t_su ([\d.]+)  穿过 (\d+) 级", out, re.M)
    if len(rows) != 5:
        raise GenError(out)
    return [(r[0], *(float(x) for x in r[1:7]), int(r[7])) for r in rows]


@gen("timing_share")
def share(pg, pos, kw, cap):
    rows = _share_rows()
    mul = next(r for r in rows if r[0] == "16 位乘法")
    check(mul[5] > 1.7 * mul[4], "乘法器里连线的时间将近逻辑的两倍", mul)
    c32 = next(r for r in rows if r[0] == "32 位计数器")
    check(c32[4] > 2 * c32[5], "计数器反过来，逻辑比连线多", c32)
    bars = [(r[0], [r[3], r[4], r[5], r[6]]) for r in rows]
    return chart_figure(pg, [chart.stack_hbar(bars, ["t_cq", "逻辑", "连线", "t_su"], title="最慢的那条路，时间花在哪（ns）", unit=" ns", w=720)], cap,
                        ["设计", "t_cq", "逻辑", "连线", "t_su", "合计 ns", "连线占", "穿过几级"],
                        [[r[0], f"{r[3]:.2f}", f"{r[4]:.2f}", f"{r[5]:.2f}", f"{r[6]:.2f}", f"{r[2]:.2f}", f"{100 * r[5] / r[2]:.0f}%", str(r[7])] for r in rows], ident="timing_share")


ROW = (r"([\d.]+) MHz  (?:latency (\d+) 个周期 +([\d.]+) ns  )?每秒 +([\d.]+) 百万组 +(\d+) LC +(\d+) FF")


def _rows(cmd: str) -> list[tuple]:
    """study.py 的输出：每行 (标题或说明, 频率, latency 周期, latency ns, 吞吐, LC, FF)。"""
    out = run(f"make -s {cmd}", LAB).out
    rows, head = [], ""
    for ln in out.splitlines():
        m = re.match(r"\s+" + ROW + r"\s*(.*)$", ln)
        if m:
            g = m.groups()
            rows.append((g[6] or head, float(g[0]), int(g[1] or 0), float(g[2] or 0), float(g[3]), int(g[4]), int(g[5]), head))
        elif ln and not ln.startswith(" "):
            head = ln.strip()
    if not rows:
        raise GenError(out)
    return rows


@gen("timing_mac")
def mac(pg, pos, kw, cap):
    rows = _rows("mac")
    check([r[0] for r in rows] == ["不切", "切两段", "切三段", "两份并排"], "四个版本", rows)
    f = [r[1] for r in rows]
    check(abs(f[1] / f[0] - 1) < 0.05, "在乘和加之间切一刀，几乎没有变快", f)
    check(1.2 < f[2] / f[0] < 1.4, "切三段快了将近三成", f)
    check(abs(f[3] / f[0] - 1) < 0.05, "两份并排，频率不变", f)
    names = [r[0] for r in rows]
    return chart_figure(pg, [chart.hbar_chart([(n, r[4]) for n, r in zip(names, rows)], title="吞吐：每秒做完多少百万组", w=384),
                             chart.hbar_chart([(n, r[3]) for n, r in zip(names, rows)], title="latency 折合多少 ns", w=384, series=2)], cap,
                        ["版本", "最高频率 MHz", "latency 周期", "latency ns", "吞吐 百万组/秒", "逻辑单元", "触发器"],
                        [[r[0], f"{r[1]:.1f}", str(r[2]), f"{r[3]:.1f}", f"{r[4]:.1f}", str(r[5]), str(r[6])] for r in rows], ident="timing_mac")


@gen("timing_ways")
def ways(pg, pos, kw, cap):
    """五种办法的对照表：每种两行，改之前和改之后。"""
    rows = _rows("ways")
    if len(rows) != 10:
        raise GenError(str(rows))
    body, gains = [], {}
    for i in range(0, 10, 2):
        a, b = rows[i], rows[i + 1]
        gains[a[7]] = b[4] / a[4]
        for k, r in enumerate((a, b)):
            lat = f"{r[2]} 个周期" if r[2] else ("高一半晚 1 个" if k else "—")
            body.append("<tr>" + (f'<td rowspan="2"><b>{escape(a[7])}</b></td>' if k == 0 else "") + f"<td>{escape(r[0])}</td>"
                        + f'<td class="r">{r[1]:.1f}</td><td class="r">{r[4]:.1f}</td><td class="r">{f"<b>{gains[a[7]]:.2f} 倍</b>" if k else ""}</td>'
                        + f'<td class="r">{lat}</td><td class="r">{r[5]}</td><td class="r">{r[6]}</td></tr>')
    check(gains["换结构"] > 1.9 and 1.35 < gains["平衡"] < 1.6 and 1.2 < gains["插流水"] < 1.4 and 1.9 < gains["并行"] < 2.1 and 1.6 < gains["放宽功能"] < 1.9, "五种办法各快多少", gains)
    check(rows[2][2] == rows[3][2] and rows[0][2] == rows[1][2], "换结构和平衡都不改 latency", rows[:4])
    pg.stats["run"] += 1
    head = "".join(f'<th class="{c}">{t}</th>' for t, c in (("办法", ""), ("改之前，改之后", ""), ("MHz", "r"), ("百万组/秒", "r"), ("吞吐", "r"), ("latency", "r"), ("逻辑单元", "r"), ("触发器", "r")))
    return f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


@gen("timing_cuts")
def cuts(pg, pos, kw, cap):
    rows = _rows("cuts")
    f = [r[1] for r in rows]
    check(len(f) == 5 and all(b > a for a, b in zip(f, f[1:])), "切得越多越快", f)
    over = 0.54 + 0.34                                              # t_cq + t_su，报告里读到的
    t1 = 1000 / f[0]
    ideal = [1000 / ((t1 - over) / s + over) for s in range(1, 6)]
    check(ideal[4] > 1.7 * f[4], "离切得均匀的理想值还差得远", (ideal, f))
    xs = [str(s) for s in range(1, 6)]
    return chart_figure(pg, [chart.line_chart([("实测", f), ("理想", ideal)], xs, title="最高频率（MHz）", xlabel="切成几段", pw=210),
                             chart.line_chart([("触发器", [r[6] for r in rows])], xs, title="用到的触发器（只）", xlabel="切成几段", pw=180)], cap,
                        ["段数", "实测 MHz", "理想 MHz", "latency 周期", "latency ns", "逻辑单元", "触发器"],
                        [[x, f"{r[1]:.1f}", f"{i:.1f}", str(r[2]), f"{r[3]:.1f}", str(r[5]), str(r[6])] for x, r, i in zip(xs, rows, ideal)], ident="timing_cuts")


@gen("timing_seeds")
def seeds(pg, pos, kw, cap):
    """每个设计一行，十颗种子十个点，竖线是中位数。"""
    names = [("mulreg，不切", "seeds-mulreg"), ("mulpipe，切一刀", "seeds-mulpipe"), ("mac1，不切", "seeds-mac DUT=mac1.sv"), ("mac2，乘和加之间切", "seeds-mac DUT=mac2.sv")]
    data = []
    for n, cmd in names:
        v = [float(x) for x in re.findall(r"^  种子 +\d+ +([\d.]+) MHz", run(f"make -s {cmd}", LAB).out, re.M)]
        if len(v) != 10:
            raise GenError(f"{cmd}：没有取到 10 颗种子")
        data.append((n, v))
    d = dict(data)
    check(max(d["mulreg，不切"]) < min(d["mulpipe，切一刀"]), "两个乘法器的点完全分开", d)
    a, b = d["mac1，不切"], d["mac2，乘和加之间切"]
    check(max(a) > min(b) and statistics.median(b) / statistics.median(a) < 1.04, "mac1 和 mac2 的点混在一起", (a, b))
    lo, hi = 60, 100
    w, lab, top, rh = 760, 170, 44, 42
    X = lambda v: lab + (w - lab - 30) * (v - lo) / (hi - lo)       # noqa: E731
    h = top + rh * len(data) + 40
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="十颗种子的最高频率">',
         '<text class="c-title" x="0" y="18">同一个设计换 10 颗种子，最高频率（MHz）</text>']
    for t in range(lo, hi + 1, 10):
        o.append(f'<line class="c-grid" x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{top - 10}" y2="{h - 34}"/><text class="c-tick" x="{X(t):.1f}" y="{h - 18}" text-anchor="middle">{t}</text>')
    for i, (n, v) in enumerate(data):
        y, s = top + rh * i + rh / 2 - 6, 1 + i % 2
        m = statistics.median(v)
        o.append(f'<text class="c-lab" x="{lab - 14}" y="{y + 4:.1f}" text-anchor="end">{escape(n)}</text>')
        o.append(f'<line class="c-axis" x1="{X(min(v)):.1f}" x2="{X(max(v)):.1f}" y1="{y:.1f}" y2="{y:.1f}"/>')
        o.append(f'<line class="c-line c-s{s}" x1="{X(m):.1f}" x2="{X(m):.1f}" y1="{y - 13:.1f}" y2="{y + 13:.1f}"/>')
        for k, x in enumerate(v):
            o.append(f'<circle class="c-dot c-f{s}" cx="{X(x):.1f}" cy="{y:.1f}" r="5" style="opacity:.85"/>'
                     f'<circle class="c-hit" cx="{X(x):.1f}" cy="{y:.1f}" r="8" tabindex="0" data-tip="{escape(n)} · 种子 {k + 1}：{x:.2f} MHz"/>')
        o.append(f'<text class="c-tick" x="{X(m):.1f}" y="{y - 17:.1f}" text-anchor="middle">中位 {m:.1f}</text>')
    o.append("</svg>")
    return chart_figure(pg, ["".join(o)], cap, ["设计", "最小", "中位", "最大", "最大比最小高"],
                        [[n, f"{min(v):.1f}", f"{statistics.median(v):.1f}", f"{max(v):.1f}", f"{(max(v) / min(v) - 1) * 100:.1f}%"] for n, v in data], ident="timing_seeds")

