"""“手工搭门”的生成器：全部数字来自 asic/hand/gate/data/*.json（compare.py 和 layout.py 写的，make check 会从网表重新量一遍）。

正文从图上引用的数，在 SAID 里再写一遍，画图的时候核对：重新跑过、数变了，构建就报错，提醒人去改正文。
"""
from __future__ import annotations

import json
import math
from html import escape

import markup
import runner
from figlib import Fig, tw
from genlib import chart_figure, data_block, gen, table

DATA = runner.ROOT / "asic" / "hand" / "gate" / "data"
NAME = {"alu_core": "ALU", "adder": "加法器", "shift": "移位器", "mul": "乘法器", "branch": "分支比较器", "lt": "小于", "eq": "相等"}


def load(block: str) -> dict:
    d = json.loads((DATA / f"{block}.json").read_text(encoding="utf-8"))
    sides = list(dict.fromkeys(r["side"] for r in d["rows"]))
    at = sorted({r["target"] for r in d["rows"]})
    got = {(r["side"], r["target"]): r for r in d["rows"]}
    return {**d, "sides": sides, "at": at, "area": [[got[s, t]["area"] if (s, t) in got else None for t in at] for s in sides]}


# 正文引用的数：{电路: {目标 ps: 从第一方到手工的面积；None 表示正文没有提到}}
SAID: dict[str, dict[float, tuple]] = {
    "adder": {1100: (1654, 1366, 1326, 1197), 6000: (943, 714, 712, 714)},
    "mul": {8000: (22854, 21803, 19934, 19775)},
}


def still(block: str, d: dict) -> None:
    for t, want in SAID.get(block, {}).items():
        got = [a[d["at"].index(t)] for a in d["area"]]
        if len(got) != len(want) or any(w is not None and (g is None or round(g) != w) for g, w in zip(got, want)):
            raise RuntimeError(f"正文引用的数变了：{NAME[block]} {t:.0f} ps，正文 {want}，现在 {[g and round(g) for g in got]}")


def against(d: dict, k: int) -> float | None:
    """手工比最好的工具差多少，%；有一方做不到时是 None。"""
    hand, tool = d["area"][-1][k], [a[k] for a in d["area"][:-1] if a[k] is not None]
    return 100 * (hand / min(tool) - 1) if hand and tool else None


def pct(p: float) -> str:
    return "0%" if abs(p) < 0.5 else f"{p:+.0f}%"


def nice(v: float) -> float:
    m = 10 ** math.floor(math.log10(v))
    return next(x * m for x in (1, 1.2, 1.6, 2, 2.4, 3, 4, 5, 6, 8, 10) if x * m >= v)


def front_chart(series: list[tuple[str, list[tuple[float, float]]]], title: str, xlabel: str = "延迟 ps（对数刻度）", ylabel: str = "面积 µm²", pw: int = 360, h: int = 330) -> str:
    """面积对延迟，横轴对数，纵轴从 0 开始。悬停能看到每个点的数。"""
    ml, mt, mb, mr = 60, 48 + 18 * len(series), 46, 24
    w, ph = ml + pw + mr, h - 40 - mb
    h = mt + ph + mb
    xs, top = [x for _, p in series for x, _ in p], nice(max(y for _, p in series for _, y in p))
    lo, hi = math.log(min(xs)), math.log(max(xs))
    X = lambda v: ml + pw * (math.log(v) - lo) / (hi - lo)                  # noqa: E731
    Y = lambda v: mt + ph * (1 - v / top)                                   # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">', f'<text class="c-title" x="10" y="18">{escape(title)}</text>']
    for k, (name, _) in enumerate(series):
        o.append(f'<line class="c-line c-s{k + 1}" x1="10" y1="{34 + 18 * k}" x2="26" y2="{34 + 18 * k}"/><text class="c-leg" x="31" y="{38 + 18 * k}">{escape(name)}</text>')
    for q in range(5):
        o.append(f'<line class="{"c-grid" if q else "c-axis"}" x1="{ml}" y1="{Y(top * q / 4):.1f}" x2="{ml + pw}" y2="{Y(top * q / 4):.1f}"/><text class="c-tick" x="{ml - 8}" y="{Y(top * q / 4) + 4:.1f}" text-anchor="end">{top * q / 4:,.0f}</text>')
    last = -99.0
    for x in sorted(set(xs)):
        if X(x) - last > tw(f"{x:,.0f}", 12) + 10:
            last = X(x)
            o.append(f'<text class="c-tick" x="{last:.1f}" y="{mt + ph + 17}" text-anchor="middle">{x:,.0f}</text>')
    o.append(f'<text class="c-tick" x="{ml + pw / 2}" y="{h - 6}" text-anchor="middle">{escape(xlabel)}</text><text class="c-tick" x="6" y="{mt - 8}">{escape(ylabel)}</text>')
    for k, (name, pts) in enumerate(series):
        o.append(f'<polyline class="c-line c-s{k + 1}" points="{" ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in pts)}"/>')
        for x, y in pts:
            tip = escape(f"{name}：{x:,.0f} ps，{y:,.0f}")
            o.append(f'<circle class="c-dot c-f{k + 1}" cx="{X(x):.1f}" cy="{Y(y):.1f}" r="4"/><circle class="c-hit" cx="{X(x):.1f}" cy="{Y(y):.1f}" r="11" tabindex="0" data-tip="{tip}"/>')
    return "".join(o) + "</svg>"


@gen("handgate_front")
def front(pg, pos, kw, cap):
    """@gen handgate_front adder [alu …]：每一方没有被自己人比下去的成绩。"""
    charts, rows, head = [], [], ["电路", "目标 ps"]
    names: list[str] = []
    for b in pos:
        d = load(b)
        still(b, d)
        names += [s for s in d["sides"] if s not in names]
        charts.append(front_chart([(s, [(t, a) for t, a in zip(d["at"], area) if a is not None]) for s, area in zip(d["sides"], d["area"])], NAME[b]))
    for b in pos:
        d = load(b)
        for k, t in enumerate(d["at"]):
            p = against(d, k)
            got = dict(zip(d["sides"], (a[k] for a in d["area"])))
            rows.append([NAME[b], f"{t:,.0f}"] + [f"{got[s]:,.0f}" if got.get(s) is not None else "—" for s in names] + ["—" if p is None else pct(p)])
    return chart_figure(pg, charts, cap, head + names + ["手工比最好的工具"], rows, ident="handgate_front_" + "_".join(pos))


@gen("handgate_data")
def data(pg, pos, kw, cap):
    """部件 handgate_front 用的数据。"""
    return data_block("handgate_fronts", {b: {"name": NAME[b], "sides": d["sides"], "t": d["at"], "area": d["area"]} for b in NAME for d in [load(b)]})


@gen("handgate_worth")
def worth(pg, pos, kw, cap):
    """@gen handgate_worth alu_core:1600 adder:1100 …：普通的 RTL、告诉工具以后、手工，各多大；前一步值多少，后一步值多少。"""
    rows = []
    for p in pos:
        b, at = p.split(":")
        d = load(b)
        k = d["at"].index(int(at))
        plain, tool, hand = d["area"][0][k], min((a[k] for a in d["area"][:-1] if a[k] is not None), default=None), d["area"][-1][k]
        num = lambda v: f"{v:,.0f}" if v else "—"                             # noqa: E731
        rows.append([f"{NAME[b]}，{int(at) / 1000:g} ns", num(plain), num(tool), pct(100 * (tool / plain - 1)) if plain and tool else "—", num(hand), pct(100 * (hand / tool - 1)) if hand and tool else "—"])
    return table(["电路和目标", "普通的 RTL µm²", "告诉工具以后 µm²", "值多少", "手工点名 µm²", "再值多少"], rows, ".rrrrr")


@gen("handgate_fill")
def fill(pg, pos, kw, cap):
    """@gen handgate_fill alu_core：每一方最紧能塞到几成，再紧一点差多少。"""
    rows = json.loads((DATA / f"layout_{pos[0]}.json").read_text(encoding="utf-8"))
    out = []
    for s in dict.fromkeys(r["side"] for r in rows):
        ok = [r for r in rows if r["side"] == s and "error" not in r and r["drc"] == 0]
        r = max(ok, key=lambda r: (r["util_asked"], -r["delay"]))
        worse = min((x for x in rows if x["side"] == s and x["way"] == r["way"] and x["util_asked"] > r["util_asked"]), key=lambda x: x["util_asked"], default=None)
        then = "没有再试" if worse is None else f"{100 * worse['util_asked']:.0f}%，" + ("布不完或者摆不下" if "error" in worse else f"还剩 {worse['drc']:,} 处")
        out.append([s, f"{100 * r['util_asked']:.0f}%", then, f"{r['core']:,.0f}", f"{r['delay']:,.0f}", f"{r['power']:.0f}", f"{r['wire'] / 1000:.1f}"])
    return table(["谁", "最紧能塞到", "再紧一点", "核心面积 µm²", "延迟 ps", "功耗 µW", "线长 mm"], out, ".r.rrrr")


def after(block: str, at: int) -> tuple[dict, dict]:
    """布线以后，工具和手工各自最小的那份版图。一样大的取快的。"""
    rows = [r for r in json.loads((DATA / f"layout_{block}.json").read_text(encoding="utf-8")) if r["at"] == at and "error" not in r and r["drc"] == 0]
    best = lambda mine: min((r for r in rows if (r["side"] == "手工") == mine), key=lambda r: (r["core"], r["delay"]))      # noqa: E731
    return best(False), best(True)


WIRED = {("alu_core", 1600): (4136, 2404, 3716, 2427), ("adder", 1100): (1445, 1345, 1376, 1370), ("adder", 2000): (1151, 2329, 1114, 2381), ("adder", 6000): (751, 6835, 751, 6515), ("shift", 1200): (1667, 1727, 1862, 1821),
         ("shift", 1500): (1569, 1940, 1592, 2034), ("lt", 700): (596, 803, 495, 789), ("lt", 1000): (480, 1095, 488, 792), ("branch", 1200): (613, 1354, 578, 1343)}      # 正文引用过的：(电路, 目标) -> (工具 µm², 工具 ps, 手工 µm², 手工 ps)


@gen("handgate_wired")
def wired(pg, pos, kw, cap):
    """@gen handgate_wired alu_core:1600 lt:1000 …：各个电路，布线以前和以后，手工比最好的工具。"""
    out = []
    for p in pos:
        b, at = p.split(":")
        at, rows = int(at), load(b)["rows"]
        was = {r["side"]: r["area"] for r in rows if r["target"] == at}
        x, y = after(b, at)
        now = (round(x["core"]), round(x["delay"]), round(y["core"]), round(y["delay"]))
        if WIRED.get((b, at), now) != now:
            raise ValueError(f"正文引用的 {b} {at} 布线以后是 {WIRED[b, at]}，现在是 {now}")
        size = lambda r: f"{r['core']:,.0f}<br><small>{r['delay']:,.0f} ps</small>"                                          # noqa: E731
        out.append([f"{NAME[b]}，{at / 1000:g} ns", pct(100 * (was["手工"] / min(a for s, a in was.items() if s != "手工") - 1)), size(x), size(y),
                    pct(100 * (y["core"] / x["core"] - 1)), pct(100 * (y["delay"] / x["delay"] - 1))])
    return table(["电路和目标", "布线以前，手工比工具", "布线以后，工具最小的 µm²", "手工最小的 µm²", "面积差", "延迟差"], out, ".rrrrr")


@gen("handgate_layout")
def layout(pg, pos, kw, cap):
    """@gen handgate_layout adder：布局布线以后，核心面积对延迟。"""
    b = pos[0]
    rows = json.loads((DATA / f"layout_{b}.json").read_text(encoding="utf-8"))
    good = [r for r in rows if "error" not in r and r["drc"] == 0]
    sides = list(dict.fromkeys(r["side"] for r in rows))
    keep = {s: sorted([r for r in good if r["side"] == s and not any(q["side"] == s and q["core"] <= r["core"] and q["delay"] <= r["delay"] and q is not r for q in good)], key=lambda r: r["delay"]) for s in sides}
    chart = front_chart([(s, [(r["delay"], r["core"]) for r in f]) for s, f in keep.items() if f], f"{NAME[b]}，布局布线以后", ylabel="核心面积 µm²", pw=560)
    out = [[s, f"{r['delay']:,.0f}", f"{r['core']:,.0f}", f"{r['cell_area']:,.0f}", f"{100 * r['util']:.0f}%", f"{r['power']:.0f}", f"{r['wire']:,.0f}"] for s, f in keep.items() for r in f]
    return chart_figure(pg, [chart], cap, ["谁", "延迟 ps", "核心面积 µm²", "单元面积 µm²", "填充", "功耗 µW", "线长 µm"], out, ident=f"handgate_layout_{b}")


@gen("handgate_place")
def place(pg, pos, kw, cap):
    """@gen handgate_place alu_core：各方最小的版图，同一个比例，单元按种类上色。"""
    d = json.loads((DATA / f"place_{pos[0]}.json").read_text(encoding="utf-8"))
    pick = list(d)
    roles, names = ("ctl", "gold", "comb", "mem", "io"), ("o22ai", "异或、同或", "与非、或非", "其他复合门", "反相器、缓冲器")
    k = min(820 / sum(d[s]["width"] + 14 for s in pick), 330 / max(d[s]["height"] for s in pick))
    f = Fig(860, 92 + k * max(d[s]["height"] for s in pick))
    x0, base = 20.0, 48 + k * max(d[s]["height"] for s in pick)
    for s in pick:
        r = d[s]
        w, h = k * r["width"], k * r["height"]
        f.text(x0 + w / 2, base - h - 26, s, 13, "f-ink", weight=700)
        f.text(x0 + w / 2, base - h - 9, f"{r['core']:,.0f} µm²", 12, "f-ink2")
        f.rect(x0, base - h, w, h, "f-paper", 2, 'stroke-width="1"')
        for x, y, n, c in r["cells"]:
            f.raw(f'<rect x="{x0 + k * x * .46:.1f}" y="{base - k * (y + 1) * 2.72 + .4:.1f}" width="{k * n * .46 - .5:.1f}" height="{k * 2.72 - .8:.1f}" class="f-{roles[c]}" stroke-width=".5"/>')
        x0 += w + 14 * k
    x = 24.0
    for role, n in zip(roles, names):
        f.raw(f'<rect x="{x:.0f}" y="{base + 18:.0f}" width="16" height="12" rx="2" class="f-{role}" stroke-width="1"/>')
        f.text(x + 22, base + 24, n, 12, "f-ink2", anchor="start")
        x += 40 + tw(n, 12)
    for w in f.lint():
        pg.warns.append(f"图 handgate_place：{w}")
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=f"handgate_place_{pos[0]}")
