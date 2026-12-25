"""第 cdc 章的生成器：触发器的 τ、同步器能撑多久、脉冲宽度、格雷码表、各种过桥办法的快慢、工具对照表。数字全部来自 labs/cdc。"""
import json
import math
import re

import chart
from env import ROOT
from figlib import Fig
from genlib import chart_figure, code, data_block, gen, need, run, table

LAB = "labs/cdc"
YEAR = 365.25 * 86400


def flops() -> dict:
    return json.loads((ROOT / LAB / "tau.json").read_text(encoding="utf-8"))


@gen("cdc_flops")
def cdc_flops(pg, pos, kw, cap):
    """部件要用的触发器参数，嵌进页面。"""
    return data_block("mtbf-data", {c: {k: v[k] for k in ("tau", "tw", "tcq", "tsu")} for c, v in flops().items()})


@gen("cdc_tau")
def cdc_tau(pg, pos, kw, cap):
    """D 离临界点越近，Q 出来得越晚：横轴按 4 倍一格，三个工艺角各是一条直线。"""
    d = flops()
    names = {"ss": "慢 ss", "tt": "典型 tt", "ff": "快 ff"}
    xs = ["1", "1/4", "1/16", "1/64", "1/256"]
    c = chart.line_chart([(names[k], [y for _, y in d[k]["late"]]) for k in ("ss", "tt", "ff")], xs,
                         title="Q 比平时晚出来多少（ps）", xlabel="D 比临界点早多少 ps（每往右一格近 4 倍）", unit=" ps", pw=520, h=300)
    rows = [[x] + [f"{d[k]['late'][i][1]:,.1f}" for k in ("tt", "ss", "ff")] for i, x in enumerate(xs)]
    rows.append(["τ（ps）"] + [f"{d[k]['tau']}" for k in ("tt", "ss", "ff")])
    rows.append(["T<sub>W</sub>（ps）"] + [f"{d[k]['tw']}" for k in ("tt", "ss", "ff")])
    return chart_figure(pg, [c], cap, ["离临界点（ps）", "典型 tt", "慢 ss", "快 ff"], rows, ident="tau", src="ngspice，sky130 的 dfxtp_1")


@gen("cdc_life")
def cdc_life(pg, pos, kw, cap):
    """时钟越快，稳定的时间越短，撑得越短：纵轴是对数，差一格就是差一千万倍。"""
    rows = [[float(v) for v in t.split()] for t in run('make -s mtbf M=--curve', LAB).out.splitlines() if re.match(r"^\d+ ", t)]
    if len(rows) != 56:
        raise RuntimeError(f"曲线应当有 56 个点，得到 {len(rows)}")
    f = Fig(860, 372)
    x0, x1, y0, y1, lo, hi = 92, 700, 26, 316, -5, 30
    X = lambda fc: x0 + (x1 - x0) * (fc - 50) / 550
    Y = lambda lg: y1 - (y1 - y0) * (min(max(lg, lo), hi) - lo) / (hi - lo)
    for lg, name in ((-3, "1 毫秒"), (0, "1 秒"), (math.log10(86400), "1 天"), (math.log10(10 * YEAR), "10 年"), (math.log10(1.4e10 * YEAR), "宇宙的年龄")):
        ten = name == "10 年"
        f.line(x0, Y(lg), x1, Y(lg), role="gold" if ten else "io", width=1.6 if ten else 0.8, dash=True)
        f.text(x0 - 10, Y(lg), name, 12, "t-gold" if ten else "f-ink2", anchor="end", weight=700 if ten else None)
    for fc in range(100, 601, 100):
        f.line(X(fc), y1, X(fc), y1 + 5, role="io", width=1.2)
        f.text(X(fc), y1 + 17, str(fc), 12, "f-ink2")
    f.text((x0 + x1) / 2, y1 + 42, "采样时钟的频率（MHz）", 12.5, "f-ink2")
    f.line(x0, y1, x1, y1, role="io", width=1.4)
    for k, (name, role, dy) in enumerate((("两级，典型角", "mem", 0), ("两级，慢角", "hot", 10), ("三级，慢角", "ctl", 0), ("四级，慢角", "data", -10))):
        pts = [(X(r[0]), Y(r[k + 1]), r[k + 1]) for r in rows]
        vis = [p for i, p in enumerate(pts) if p[2] <= hi or (i + 1 < len(pts) and pts[i + 1][2] <= hi)]
        f.raw(f'<path d="M{" L".join(f"{x:.1f},{y:.1f}" for x, y, _ in vis)}" class="f-wire s-{role}" style="stroke-width:2.6"/>')
        f.text(x1 + 10, vis[-1][1] + dy, name, 13, f"t-{role}", anchor="start", weight=700)
    pick = [r for r in rows if r[0] % 100 == 0]
    unit = lambda lg: f"{10 ** lg:.1e} s"
    return chart_figure(pg, [f.svg()], cap, ["MHz", "两级，典型角", "两级，慢角", "三级，慢角", "四级，慢角"], [[f"{r[0]:.0f}"] + [unit(v) for v in r[1:]] for r in pick], ident="life",
                        align="rrrrr", src="make mtbf；信号每秒变 1000 万次")


@gen("cdc_width")
def cdc_width(pg, pos, kw, cap):
    """脉冲多宽，对面收到的比例。"""
    out = run("make -s width META=1", LAB).out
    got = re.findall(r"^\s+(\d+)\s+([\d.]+) %\s+(\d+) – (\d+)$", out, re.M)
    if len(got) != 19:
        raise RuntimeError(out[-400:])
    c = chart.line_chart([("收到的比例", [float(p) for _, p, _, _ in got])], [w for w, *_ in got], title="脉冲宽度和收到的比例（接收时钟周期 10 ns）", xlabel="脉冲宽度（ns）", unit=" %", pw=560, h=270)
    c = re.sub(r'(class="c-lab" x="[\d.]+" y=")([\d.]+)', lambda m: f"{m.group(1)}{float(m.group(2)) + 24:.1f}", c, count=1)     # 线是往上走的，起点的数写在点的下面才不压线
    return chart_figure(pg, [c], cap, ["脉冲宽 ns", "收到的比例", "在对面占几个周期"], [[w, p + " %", f"{a} – {b}"] for w, p, a, b in got], ident="width", align="rrr", src="make width META=1，每种宽度 1000 次")


@gen("cdc_gray")
def cdc_gray(pg, pos, kw, cap):
    """0 – 15 的二进制和格雷码，标出每一步变了哪几位。"""
    def cell(v, prev):
        return "<code>" + "".join(f'<span class="t-hot"><b>{b}</b></span>' if p != b else b for b, p in zip(f"{v:04b}", f"{prev:04b}")) + "</code>"
    rows = []
    for n in range(8):
        row = []
        for m in (n, n + 8):
            p = (m - 1) % 16
            row += [str(m), cell(m, p), str(bin(m ^ p).count("1")), cell(m ^ m >> 1, p ^ p >> 1), "1"]
        rows.append(row)
    return table(["数", "二进制", "变几位", "格雷码", "变几位"] * 2, rows, "rcrcr" * 2)


def bridge(name: str, plus: str, extra: str = "") -> tuple[float, str]:
    out = run(f'make -s sim-{name} META=1 {extra}PLUS="{plus}"'.replace("  ", " "), LAB).out
    return need(out, r"平均每 ([\d.]+) ns 送过去一个"), need(out, r"另一边看见，([\d.]+ – [\d.]+) ns", None)


@gen("cdc_speed")
def cdc_speed(pg, pos, kw, cap):
    """同样的两个时钟，握手和几种深度的 FIFO 各有多快。"""
    plus, rows = "+push=100 +pop=100 +tw=10 +tr=10.1", []
    for what, name, extra in (("握手过桥", "cdc_hs", ""), ("异步 FIFO，深度 4", "afifo", "DEPTH=4 "), ("异步 FIFO，深度 8", "afifo", "DEPTH=8 "), ("异步 FIFO，深度 16", "afifo", "DEPTH=16 ")):
        t, lat = bridge(name, plus, extra)
        rows.append([what, f"{t:.1f} ns", f"{100 * 10.1 / t:.0f} %", lat + " ns"])
    return table(["办法", "平均每送一个字", "占读时钟的百分之几", "从写进空的一边到对面看见"], rows, ".rrr")


@gen("cdc_matrix")
def cdc_matrix(pg, pos, kw, cap):
    """每个写错的版本，各种工具谁看得见。"""
    d = json.loads(run("make -s matrix M=--json", LAB).out)
    yes, no = '<span class="t-mem"><b>抓住</b></span>', '<span class="dim">看不见</span>'
    rows = [[code(b), what] + [("" if x is None else yes if x else no) for x in got[:5]] + [yes if got[5] else "" if got[5] is None else no] for b, what, got, _ in d["rows"]]
    if len(rows) != 12 or not all(any(got) for _, _, got, _ in d["rows"]):
        raise RuntimeError("应当有 12 个错误版本，每个都至少被抓住一次")
    return table(["错误版本", "错在哪里"] + d["tools"], rows, "..cccccc")
