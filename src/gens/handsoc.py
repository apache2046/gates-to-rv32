"""“整颗处理器和 SoC”的数据图。数都取自 asic/hand/soc/data/（score.py 从做完的版图里收来的）。"""
from __future__ import annotations

import json
import sys
from html import escape
from pathlib import Path

import markup
from chart import hbar_chart, stack_hbar
from genlib import GenError, chart_figure, data_block, gen, lab_module

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "asic" / "hand" / "soc"


def data(name: str):
    f = HERE / "data" / f"{name}.json"
    if not f.exists():
        raise GenError(f"没有 {f.relative_to(ROOT)}")
    return json.loads(f.read_text(encoding="utf-8"))


def xy():
    p = str(ROOT / "asic" / "spice")
    if p not in sys.path:
        sys.path.insert(0, p)
    return lab_module("asic/spice/xyplot.py").xy


@gen("handsoc_data")
def block(pg, pos, kw, cap):
    """给 src/widgets/handsoc_skew.js：每两组触发器之间的路有多长。"""
    return data_block("handsoc-skew", data("skew"))


@gen("handsoc_img")
def img(pg, pos, kw, cap):
    """@gen handsoc_img 名字 :: 图注　　pics/ 里的一张版图。"""
    svg = (HERE / "pics" / f"{pos[0]}.svg").read_text(encoding="utf-8")
    svg = svg[svg.index("<svg"):].replace('id="z"', f'id="hs-{pos[0]}"').replace("url(#z)", f"url(#hs-{pos[0]})")
    return markup.figure(pg, svg, cap, cls="draw", ident=f"handsoc_{pos[0]}", src="从布完线的版图画" if pos[0] in ("cores", "clock", "order") else "从摆好的版图画")


@gen("handsoc_front")
def front(pg, pos, kw, cap):
    """工具这一边试过的设置：核心多大，setup 还剩多少。"""
    d = data("front")
    p = [r for r in d["points"] if r["T"] == 20 and r["setup"] > -9]
    ok = [r for r in p if r["overflow"] == 0]
    full = [r for r in p if r["overflow"] > 0]
    series = [("走线排得下", [r["core"] / 1000 for r in ok], [r["setup"] for r in ok], {"only_dots": True, "color": 1}),
              ("走线排不下", [r["core"] / 1000 for r in full], [r["setup"] for r in full], {"only_dots": True, "color": 5}),
              ("布完线，提取出来的", [r["core"] / 1000 for r in d["routed"]], [r["setup"] for r in d["routed"]], {"only_dots": True, "color": 2})]
    if d.get("hand"):
        series.append(("手工，布完线", [r["core"] / 1000 for r in d["hand"]], [r["setup"] for r in d["hand"]], {"only_dots": True, "color": 3}))
    svg = xy()(series, title="周期 20 ns，每个点是一次布局", xlabel="核心，千 µm²", ylabel="setup 还剩，ns，最慢的 corner", w=780, h=380)
    f = lambda v: f"{v:+.2f}"                                                                                       # noqa: E731
    rows = [[r["net"], f"{r['util']:.2f}", f"{r['core']:,}", f"{r['area']:,}", f(r["setup"]), f"{r['overflow']:,}"] for r in sorted(p, key=lambda r: r["core"])][:24]      # 表里只列最小的 24 个，图里全画
    return chart_figure(pg, [svg], cap, ["网表", "占用率", "核心 µm²", "单元 µm²", "setup ns", "排不下的走线"], rows, ident="handsoc_front", src="全局布线以后的估计；橙色的是布完线、提取以后")


@gen("handsoc_columns")
def columns(pg, pos, kw, cap):
    """每一方布完线、查过规则的最小核心，和跑同一个程序的功耗。"""
    db = data("layouts")
    keys = pos or ["flow", "opt", "rtl", "free", "recipe", "block", "hand"]
    a = hbar_chart([(db[k]["label"], db[k]["core"] / 1000) for k in keys], title="核心面积", unit=" 千 µm²", w=780)
    b = hbar_chart([(db[k]["label"], db[k]["mw"]["total"]) for k in keys], title="功耗，跑一个排序程序，50 MHz", unit=" mW", w=780, series=2)
    w = lambda k, j: min(v[j] for v in db[k]["corners"].values())                                                    # noqa: E731
    ps = {r["name"]: r["passes"] for r in data("passes")}

    def way(k: str) -> str:                                    # 细布线第几遍降到 0；超过 30 遍的，把第 30 遍的样子也写上：上限是后来才从 30 改成 64 的
        v = ps.get(db[k]["from"])
        return "—" if not v else f"{len(v)}" + (f"（{v[29]:,}）" if len(v) > 30 else "")
    t = [[db[k]["label"], f"{db[k]['est_core']:,}" if "est_core" in db[k] else "—", f"{db[k]['core']:,}", way(k), f"{db[k]['area']:,}", f"{db[k]['wire'] / 1000:.0f}", f"{w(k, 0):+.2f}", f"{w(k, 1):+.3f}", f"{db[k]['mw']['total']:.2f}",
          f"{max(v[2] for v in db[k]['slews'].values())}"] for k in keys]
    return chart_figure(pg, [a, b], cap, ["哪一颗", "估计最小", "布完线", "几遍", "单元 µm²", "线 mm", "setup", "hold", "mW", ">1.5 ns"], t, ident="handsoc_columns", src="布完线、提取以后，九个 corner 里最差的")


@gen("handsoc_passes")
def passes(pg, pos, kw, cap):
    """细布线每一遍以后还剩多少处冲突：布完的几颗，和停下来的几颗。"""
    d = data("passes")
    one = lambda r, c: (f"走线用掉 {r['tracks']}%", range(1, len(r["passes"]) + 1), [v or 0.5 for v in r["passes"]], {"color": c, **({"dots": True} if not r["done"] else {})})             # noqa: E731
    pick = [r for r in d if r["name"] in (pos or [r["name"] for r in d])]
    svg = xy()([one(r, 1 + k) for k, r in enumerate(pick)], title="细布线：每一遍以后还剩几处冲突", xlabel="第几遍", ylabel="冲突，处", w=780, h=340, ylog=True)
    f = lambda r: f"第 {len(r['passes'])} 遍降到 0" if r["done"] else f"停在第 {len(r['passes'])} 遍，还剩 {r['passes'][-1]:,}"                                                        # noqa: E731
    t = [[r["side"], f"{r['core']:,}", f"{r['tracks']}%", f(r)] for r in d]
    return chart_figure(pg, [svg], cap, ["哪一颗", "核心 µm²", "走线用掉", "细布线"], t, ident="handsoc_passes", src="OpenROAD 的布线记录；走线用掉几成是全局布线以后报的")


@gen("handsoc_ladder")
def ladder(pg, pos, kw, cap):
    """对手一步一步变强：每一步做得下的最小核心。功耗不画：中间几步没有布完线，默认翻转率估出来的数和跑程序量出来的不能放在一起。"""
    d = data("ladder")
    a = hbar_chart([(r["short"], r["core"] / 1000) for r in d], title="做得下的最小核心", unit=" 千 µm²", w=780)
    f = lambda v: f"{v:+.2f}"                                                                                       # noqa: E731
    t = [[r["what"], f"{r['core']:,}", f"{r['area']:,}", f(r["setup"]), f"{r['hold']:+.3f}", "布完线" if r["routed"] else "估计"] for r in d]
    return chart_figure(pg, [a], cap, ["改了什么", "核心 µm²", "单元 µm²", "setup ns", "hold ns", "哪来的数"], t, ident="handsoc_ladder", src="布完线的取提取以后的数，其余是全局布线以后的估计")


@gen("handsoc_speed")
def speed(pg, pos, kw, cap):
    """换几个周期：每一方做得到的最快。"""
    d = data("front")
    series, rows = [], []
    for k, (name, key) in enumerate((("工具，原来的 RTL", "tool"), ("手工", "hand"))):
        pts = d["speed"].get(key, [])
        series.append((name, [1000 / r["T"] for r in pts], [r["core"] / 1000 for r in pts], {"dots": True, "color": 1 + 2 * k}))
        rows += [[name, f"{r['T']:.0f}", f"{r['core']:,}", f"{r['setup']:+.2f}"] for r in pts]
    svg = xy()(series, title="跑得多快，要多大的核心", xlabel="MHz", ylabel="核心，千 µm²", w=780, h=330)
    return chart_figure(pg, [svg], cap, ["哪一方", "周期 ns", "核心 µm²", "setup ns"], rows, ident="handsoc_speed")


@gen("handsoc_parts")
def parts(pg, pos, kw, cap):
    db, score = data("layouts"), lab_module("asic/hand/soc/score.py")
    keys = pos or ["flow", "hand"]
    show = {"寄存器堆的存储": ["regs"], "寄存器堆的读出": ["read"], "其他寄存器": ["pipe", "csr"], "逻辑": ["alu", "logic", "tap"], "时钟树": ["clk"], "修时序加的": ["extra"]}      # 图里并成六块，表里全列
    rows = [(db[k]["label"], [sum(db[k]["parts"].get(p, [0, 0])[1] for p in ps) / 1000 for ps in show.values()]) for k in keys]
    svg = stack_hbar(rows, list(show), title="面积花在哪里", unit=" 千 µm²", w=780)
    t = [[n] + [f"{db[k]['parts'].get(p, [0, 0])[0]:,} 个，{db[k]['parts'].get(p, [0, 0])[1]:,}" for k in keys] for p, n in score.PART.items()]
    return chart_figure(pg, [svg], cap, ["哪一块"] + [db[k]["label"] + "，µm²" for k in keys], t, ident="handsoc_parts", src="从布完线的版图数出来")


@gen("handsoc_steps")
def steps(pg, pos, kw, cap):
    """瀑布图：从左往右，每一刀削掉多少。"""
    s = data("steps")["steps"]
    w, h, x0, y0, top = 780, 356, 60, 262, s[0]["area"]
    bw = (w - x0 - 16) / len(s)
    Y = lambda v: y0 - v / top * 220                                                                                # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="每一刀省下的面积">']
    for v in (0, 20000, 40000, 60000, 80000):
        o.append(f'<line x1="{x0}" x2="{w - 10}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="c-{"axis" if not v else "grid"}"/><text class="c-tick" x="{x0 - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{v // 1000}</text>')
    o.append(f'<text class="c-tick" x="{x0 - 8}" y="24" text-anchor="end">千 µm²</text>')
    last = None
    for k, r in enumerate(s):
        x, a = x0 + k * bw + 8, r["area"]
        b = bw - 16
        if last is None:
            o.append(f'<rect x="{x:.1f}" y="{Y(a):.1f}" width="{b:.1f}" height="{y0 - Y(a):.1f}" class="c-f2" rx="2"/>')
        else:
            o.append(f'<rect x="{x:.1f}" y="{Y(a):.1f}" width="{b:.1f}" height="{y0 - Y(a):.1f}" class="f-box" rx="2"/>')
            o.append(f'<rect x="{x:.1f}" y="{Y(last):.1f}" width="{b:.1f}" height="{max(1.5, Y(a) - Y(last)):.1f}" class="c-f{1 if r["who"] == "tool" else 3}" rx="1"/>')
            o.append(f'<line x1="{x - 16:.1f}" x2="{x:.1f}" y1="{Y(last):.1f}" y2="{Y(last):.1f}" class="c-axis"/>')
        o.append(f'<text class="c-lab" x="{x + b / 2:.1f}" y="{Y(last or a) - 7:.1f}" text-anchor="middle" style="font-weight:650">{f"{a:,}" if last is None else f"−{last - a:,}"}</text>')
        for j, t in enumerate(r["short"].split("|")):
            o.append(f'<text class="c-tick" x="{x + b / 2:.1f}" y="{y0 + 18 + 15 * j}" text-anchor="middle">{escape(t)}</text>')
        o.append(f'<text class="c-lab" x="{x + b / 2:.1f}" y="{y0 + 54}" text-anchor="middle">{escape(r["kind"])}</text>')
        last = a
    o.append(f'<text class="c-tick" x="{x0 - 8}" y="{y0 + 54}" text-anchor="end">哪一类</text>')
    o.append("</svg>")
    t = [[r["what"], f"{r['area']:,}", "" if not k else f"{r['area'] - s[k - 1]['area']:,}", r["kind"], r["given"], r["proof"]] for k, r in enumerate(s)]
    return chart_figure(pg, ["".join(o)], cap, ["做到哪一步", "单元 µm²", "省", "哪一类", "照 RTL 给工具，它拿得到吗", "怎么知道没有做错"], t, ident="handsoc_steps", src="综合以后，AREA 1 策略")


@gen("handsoc_power")
def power(pg, pos, kw, cap):
    db = data("layouts")
    keys = pos or ["flow", "hand"]
    rows = [(db[k]["label"], [db[k]["mw"][p] for p in ("clock", "sequential", "combinational")]) for k in keys]
    svg = stack_hbar(rows, ["时钟树", "触发器和存储", "组合逻辑"], title="跑一个排序程序，50 MHz", unit=" mW", w=780)
    return chart_figure(pg, [svg], cap, ["版图", "时钟树", "触发器和存储", "组合逻辑", "合计 mW"], [[n, *(f"{x:.2f}" for x in v), f"{sum(v):.2f}"] for n, v in rows], ident="handsoc_power", src="门级仿真的翻转，提取出来的电容，OpenSTA 3.2.0")


@gen("handsoc_tree")
def tree(pg, pos, kw, cap):
    svg = (HERE / "pics" / "clock.svg").read_text(encoding="utf-8")
    svg = svg[svg.index("<svg"):].replace('id="z"', 'id="hs-clock"').replace("url(#z)", "url(#hs-clock)")
    return markup.figure(pg, svg, cap, cls="draw", ident="handsoc_tree", src="从布完线的版图画")


__all__ = ["hbar_chart"]
