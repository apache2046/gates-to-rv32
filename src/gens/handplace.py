"""“手工布局布线”的数据图和表。数都取自 asic/hand/place/data/（长时间的实验攒下来的结果，study.py、rf_tool.py 写的）和 rec/ 里录下来的输出。"""
from __future__ import annotations

import json
import re
from pathlib import Path

import markup
from chart import scatter
from genlib import GenError, chart_figure, data_block, gen, lab_module, table

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "asic" / "hand" / "place"


def results(kind: str) -> dict:
    return json.loads((HERE / "data" / f"{kind}.json").read_text(encoding="utf-8"))


def xy():
    import sys
    p = str(ROOT / "asic" / "spice")
    if p not in sys.path:
        sys.path.insert(0, p)
    return lab_module("asic/spice/xyplot.py").xy


@gen("handplace_pair")
def pair(pg, pos, kw, cap):
    """给 src/widgets/handplace_swap.js：寄存器堆里的两行、两位。"""
    d = json.loads((HERE / "data" / "pair.json").read_text(encoding="utf-8"))
    return data_block("handplace-pair", {k: d[k] for k in ("rows", "sites", "cells", "names", "book")})


def fills(net: str) -> list[dict]:
    """每一档填充：工具全部设置里最好的，和我三个种子的中位数。"""
    rows: dict[int, dict] = {}
    for n, r in results("study").items():
        m = re.fullmatch(rf"{net}_p(\d+)_(\w+)", n)
        if m:
            rows.setdefault(int(m[1]), {})[m[2]] = r
    out = []
    for ask, d in sorted(rows.items()):
        good = [r for r in d.values() if "error" not in r]
        tool = [r for r in good if r["who"] == "tool"]
        mine = sorted((r for r in good if r["who"] == "mine"), key=lambda r: r["hpwl"])
        if not mine:
            continue
        out.append({"fill": 100 * mine[0]["fill"], "mine": mine[len(mine) // 2]["hpwl"], "mine_t": sorted(r["est"] for r in mine)[len(mine) // 2], "timed": d.get("timed", {}).get("est"), "timed_w": d.get("timed", {}).get("hpwl"),
                    "tool": min((r["hpwl"] for r in tool), default=None), "tool_t": min((r["est"] for r in tool), default=None), "n": len(tool), "of": sum(k not in ("polish", "timed", "few", "after") and not k.startswith("mine") for k in d),
                    "polish": d.get("polish", {}).get("hpwl"), "few": d.get("few", {}).get("hpwl"), "after": d.get("after", {}).get("hpwl")})
    if not out:
        raise GenError(f"data/study.json 里没有 {net} 的结果")
    return out


@gen("handplace_fill")
def fill(pg, pos, kw, cap):
    """@gen handplace_fill add_tool :: 图注　　填得越来越满，两边的线各多长。"""
    d = fills(pos[0])
    t = [r for r in d if r["tool"]]
    svg = xy()([("工具，每一档取全部设置里最短的", [r["fill"] for r in t], [r["tool"] / 1000 for r in t], {"color": 2, "dots": True}),
                ("局部搜索，三个种子的中间一个", [r["fill"] for r in d], [r["mine"] / 1000 for r in d], {"color": 1, "dots": True}),
                ("局部搜索，只走十分之一的步数", [r["fill"] for r in d if r["few"]], [r["few"] / 1000 for r in d if r["few"]], {"color": 3, "dots": True, "dash": True})],
               title="同一份网表，全部线的半周长合计", xlabel="填了百分之几", ylabel="mm", w=780, h=320, ylim=(0.8 * min(r["mine"] for r in d) / 1000, 1.08 * max([r["tool"] for r in t] + [r["few"] or 0 for r in d]) / 1000))
    f = lambda v, k=0: "摆不下" if v is None else f"{v:,.{k}f}"                                             # noqa: E731
    rows = [[f"{r['fill']:.0f}%", f(r["tool"]), f"{r['n']} / {r['of']}", f(r["mine"]), f(r["few"]), f(r["after"]) if r["after"] else "—", f(r["tool_t"]), f(r["mine_t"]), f(r["timed"])] for r in d]
    return chart_figure(pg, [svg], cap, ["填充", "工具最短 µm", "摆成", "我的 µm", "步数少 µm", "工具摆我接着搜 µm", "工具最快 ps", "我的 ps", "慢路径加权 ps"], rows, ident=f"handplace_fill_{pos[0]}", src="布局以后按半周长估算")


@gen("handplace_cross")
def cross(pg, pos, kw, cap):
    """@gen handplace_cross add_tool　　谁调的大小，谁摆的坐标：几种组合的延迟、线长。"""
    r = {n: x for n, x in results("study").items() if n.startswith(f"{pos[0]}_x_") and "error" not in x}
    zh = {"orig": "综合完的", "tool": "工具改过的", "mine": "我改过的"}
    rows = []
    for size in ("orig", "tool", "mine"):
        tool = [x for n, x in r.items() if n.startswith(f"{pos[0]}_x_{size}_tool")]
        me = [x for n, x in r.items() if n.startswith(f"{pos[0]}_x_{size}_mine")]
        if not tool or not me:
            raise GenError(f"data/study.json 里缺 {pos[0]}_x_{size}")
        line = [zh[size], f"{me[0]['cell_area']:,.0f}"]
        for v in (tool, me):
            d = sorted(x["delay"] for x in v)
            line += [f"{d[0]:,.0f}", f"{d[-1]:,.0f}", f"{min(x['wire'] for x in v):,.0f}"]
        rows.append(line)
    return table(["网表", "单元 µm²", f"工具摆 {len(tool)} 次，最快 ps", "最慢", "线 µm", f"我摆 {len(me)} 次，最快 ps", "最慢", "线 µm"], rows, ".rrrrrrr")


@gen("handplace_free")
def free(pg, pos, kw, cap):
    """@gen handplace_free add_tool　　两边都放开手：我的每一块地，配上面积最接近的那一块工具的地，各取最快的一次。"""
    r = {n: x for n, x in results("study").items() if "error" not in x}
    mine, tool = {}, {}
    for n, x in r.items():
        for d, pat in ((mine, rf"{pos[0]}_f\d+_\d"), (tool, rf"{pos[0]}_b\d+_.*")):
            if re.fullmatch(pat, n):
                d.setdefault(round(x["core"]), []).append(x)
    if not mine or not tool:
        raise GenError(f"data/study.json 里缺 {pos[0]}_f 或 {pos[0]}_b")
    rows, best = [], lambda v: min(v, key=lambda x: x["delay"])                                      # noqa: E731
    for core in sorted(mine):
        near = min(tool, key=lambda c: abs(c - core))
        a, b = best(tool[near]), best(mine[core])
        c = best([x for x in tool[near] if x["pins"] == "bits"])                                     # 引脚也和我的一样，按位排好
        rows.append([f"{near:,}", f"{a['delay']:,.0f}" + ("" if a["pins"] == "bits" else "，引脚自己挑"), f"{c['delay']:,.0f}", f"{core:,}", f"{b['delay']:,.0f}", f"{a['power']:.0f} / {c['power']:.0f} / {b['power']:.0f}"])
    return table(["工具：占地 µm²", "最快 ps", "引脚按位排，最快 ps", "我：占地 µm²", "最快 ps", "三者的功耗 µW"], rows, "rrrrrr")


@gen("handplace_rounds")
def rounds(pg, pos, kw, cap):
    """@gen handplace_rounds 名字=说明 … :: 图注　　布线器每一轮以后还剩多少处冲突。数在 data/rounds.json（tiles.py 从运行记录里抄出来）。"""
    d = results("rounds")
    series, rows = [], []
    for k, (name, zh) in enumerate(kw.items()):
        v = d[name]
        series.append((zh, list(range(len(v))), [max(x, 0.7) for x in v], {"color": k + 1, "dots": True}))
    n = max(len(d[a]) for a in kw)
    for i in range(n):
        rows.append([f"第 {i} 轮", *(f"{d[a][i]:,}" if i < len(d[a]) else "" for a in kw)])
    svg = xy()(series, title="布线器每一轮以后还剩多少处冲突", xlabel="第几轮", ylabel="处", w=780, h=300, ylog=True)
    return chart_figure(pg, [svg], cap, ["", *kw.values()], rows, ident="handplace_rounds", src="OpenROAD 的运行记录")


ORDER = ["ff", "icg", "idx", "one", "aoi", "ord", "same", "mine", "fast"]


def finished() -> list[tuple[str, dict]]:
    """data/rf_best.json：每一种做法里占地最小、又布得通、检查都过的那一份，三个工艺角的时序和功耗都量过。"""
    d = results("rf_best")
    miss = [k for k in ORDER if k not in d and not failed(k)]
    if miss:
        raise GenError(f"data/rf_best.json 里缺 {miss}")
    return [(k, d[k]) for k in ORDER if k in d]


def failed(net: str) -> dict | None:
    """一份也没有布通的做法：占地最大的一次，布线器停在哪里。"""
    n = [r for r in results("rf_tool").values() if r["net"].split("_")[0] == net]
    return max(n, key=lambda r: r["core"]) if n and all("error" in r or r["drc"] for r in n) else None


def tries(net: str, ok: float) -> list[str]:
    """→ [表里这一份要的填充, 更满的里面最接近布通的一次怎样了]。填充是一开始要的，工具修完时序会再满几个百分点。"""
    n = [r for r in results("rf_tool").values() if r["net"].split("_")[0] == net]
    if net in ("mine", "fast"):
        return [f"{100 * ok:.0f}%", "没有再试"]
    more = sorted((r for r in n if r["ask"][0] > ok and r.get("rounds") and r["rounds"][-1]), key=lambda r: r["rounds"][-1])
    if not more:
        return [f"{100 * ok:.0f}%", "没有再试"]
    r = more[0]
    left = f"{len(r['rounds'])} 轮，还剩 {r['rounds'][-1]:,} 处"
    how = "停掉" if "error" in r else "跑完"
    return [f"{100 * ok:.0f}%", f"{100 * r['ask'][0]:.0f}%：{how}，{left}"]


@gen("handplace_front")
def front(pg, pos, kw, cap):
    """@gen handplace_front :: 图注　　寄存器堆：占地和最短周期。"""
    group, short = {"ff": 0, "icg": 0, "mine": 2, "fast": 2}, {"ff": "选择器", "icg": "时钟门控", "idx": "words[raddr]", "one": "相与相或", "aoi": "a21oi，只写功能", "ord": "写明次序", "same": "我的网表", "mine": "第一版", "fast": "写脉冲推快"}
    pts, rows = [], []
    for k, r in finished():
        t = r["t"]
        hold = lambda c: t[c]["race"] if "race" in t[c] else t[c]["edge"]                        # noqa: E731
        pts.append((short.get(k, r["zh"]), r["core"] / 1000, t["tt"]["period"], group.get(k, 1)))
        rows.append([r["zh"], f"{r['cells']:,}", f"{r['cell_area']:,.0f}", f"{100 * r['util']:.0f}%", f"{r['wire'] / 1000:.0f}", f"{t['tt']['read']:.2f}", f"{t['ss']['period']:.2f}", f"{hold('ff'):.2f}", *tries(k, r["ask"])])
    svg = scatter(pts, ["工具，触发器", "工具摆，锁存器", "坐标用公式算"], title="32 × 32 的寄存器堆，两个读口，布线以后", xlabel="占地，千 µm²", ylabel="最短周期 ns", w=780, h=380, zero=False)
    return chart_figure(pg, [svg], cap, ["", "单元", "单元 µm²", "填充", "线 mm", "读 ns", "周期 ss ns", "保持 ff ns", "要填", "更满的一次"], rows, ident="handplace_front", align="." + "r" * 8 + ".", src="布线、提取以后，典型工艺角")


@gen("handplace_steps")
def steps(pg, pos, kw, cap):
    """@gen handplace_steps　　占地从大到小，每一步省了多少，靠的是什么。"""
    why = {"ff": "工具，照原来的 RTL", "icg": "工具的一个选项", "idx": "换 RTL", "one": "换 RTL", "aoi": "换 RTL，存储写成单元", "ord": "换 RTL，读口也写成单元", "same": "手工搭网表，工具只许摆", "mine": "坐标用公式算", "fast": "写脉冲多推一级"}
    rows, last, first, done = [], None, finished()[0][1]["core"], dict(finished())
    for k in ORDER:
        if k not in done:
            r = failed(k)
            rows.append(["两个 a21oi 一位，只写功能", f"大于 {r['core']:,.0f}", "", "", "", "", f"{why[k]}；第 {len(r['rounds'])} 轮还剩 {r['rounds'][-1]} 处，停掉"])
            continue
        r = done[k]
        rows.append([r["zh"], f"{r['core']:,.0f}", "" if last is None else f"{100 * (r['core'] / last - 1):+.0f}%", f"{100 * r['core'] / first:.0f}%", f"{r['t']['tt']['period']:.2f}", f"{r['power']['sort']['total']:,.0f}", why[k]])
        last = r["core"]
    return table(["", "占地 µm²", "比上一行", "是最初的", "最短周期 ns", "跑排序 µW", "怎样来的"], rows, ".rrrrr.")


@gen("handplace_order")
def order(pg, pos, kw, cap):
    """@gen handplace_order :: 图注　　读口的第一级：每个字、每一位，同一个门里的搭档隔着几个字。数在 data/order.json。"""
    d, S, H = results("order"), 7.9, 12.2
    steps = ((1, 1, 0.16), (2, 5, 0.34), (6, 11, 0.52), (12, 19, 0.72), (20, 30, 0.95))
    out, rows = [], []
    for k, (n, zh) in enumerate((("one", "库里的锁存器，只写功能"), ("aoi", "两个 a21oi，只写功能"), ("ord", "两个 a21oi，写明次序"))):
        x0, y0 = 34 + 284 * k, 44
        out.append(f'<text x="{x0}" y="22" class="f-ink" font-size="14" font-weight="700">{zh}</text>')
        for a, b, op in steps:
            p = "".join(f"M{x0 + S * (31 - j):.1f} {y0 + H * w:.1f}h{S - 1:.1f}v{H - 1:.1f}h-{S - 1:.1f}z" for j in range(32) for w in range(31) if a <= d[n][j][w] <= b)
            if p:
                out.append(f'<path d="{p}" fill="var(--hot)" opacity="{op}"/>')
        out.append(f'<text x="{x0 - 6}" y="{y0 + 10}" text-anchor="end" class="f-ink2" font-size="12">x1</text><text x="{x0 - 6}" y="{y0 + 31 * H - 2:.0f}" text-anchor="end" class="f-ink2" font-size="12">x31</text>')
        out.append(f'<text x="{x0}" y="{y0 + 31 * H + 16:.0f}" class="f-ink2" font-size="12">第 31 位</text><text x="{x0 + 32 * S:.0f}" y="{y0 + 31 * H + 16:.0f}" text-anchor="end" class="f-ink2" font-size="12">第 0 位</text>')
        v = [x for b in d[n] for x in b if x]
        rows.append([zh, *(f"{sum(a <= x <= b for x in v)}" for a, b, _ in steps), f"{sum(v) / len(v):.1f}"])
    y = 44 + 31 * H + 38
    for k, (a, b, op) in enumerate(steps):
        x = 190 + 116 * k
        out.append(f'<rect x="{x}" y="{y - 10:.0f}" width="13" height="13" fill="var(--hot)" opacity="{op}"/><text x="{x + 19}" y="{y + 1:.0f}" class="f-ink" font-size="12.5">{a if a == b else f"{a} – {b}"} 个字</text>')
    out.append(f'<text x="34" y="{y + 1:.0f}" class="f-ink" font-size="12.5">搭档最远隔着</text>')
    svg = f'<svg viewBox="0 0 860 {y + 14:.0f}" role="img" aria-label="读口第一级的分组">{"".join(out)}</svg>'
    return chart_figure(pg, [svg], cap, ["", *(f"隔 {a if a == b else f'{a} – {b}'} 个字" for a, b, _ in steps), "平均"], rows, ident="handplace_order", src="三份综合出来的网表，读口 1")


@gen("handplace_size")
def size(pg, pos, kw, cap):
    """@gen handplace_size add_tree add_tool …　　电路大小不同，局部搜索比工具省多少线、快多少。工具取每一档填充里最好的一次。"""
    zh = {"add_tree": "32 位加法器，前缀树", "add_tool": "32 位加法器，工具综合的", "decoder": "译码器", "mul_fa": "16 × 16 乘法器，全加器", "mul_area": "16 × 16 乘法器，省面积", "mul_fast": "16 × 16 乘法器，图快"}
    span = lambda v: f"{min(v):+.0f}% … {max(v):+.0f}%" if v else "—"                               # noqa: E731
    rows, sizes = [], results("sizes")
    for n in pos:
        d = [r for r in fills(n) if r["tool"]]
        less = lambda k: [100 * (r[k] / r["tool"] - 1) for r in d if r[k]]                          # noqa: B023,E731
        fast = [100 * (min(r["mine_t"], r["timed"] or 9e9) / r["tool_t"] - 1) for r in d]
        rows.append([zh[n], f"{sizes[n]['cells']:,}", span(less("mine")), span(less("after")), span(fast), f"{max(r['fill'] for r in d):.0f}%"])
    return table(["电路", "单元", "我从头摆：线", "工具摆完，我接着搜：线", "我从头摆：延迟", "工具最多填到"], rows, ".rrrrr")


@gen("handplace_img")
def img(pg, pos, kw, cap):
    """@gen handplace_img 名字 :: 图注　　pics/ 里的一张版图。"""
    svg = (HERE / "pics" / f"{pos[0]}.svg").read_text(encoding="utf-8")
    svg = svg[svg.index("<svg"):].replace('id="z"', f'id="hp-{pos[0]}"').replace("url(#z)", f"url(#hp-{pos[0]})")
    return markup.figure(pg, svg, cap, cls="draw", ident=f"handplace_{pos[0]}", src="从布完线的版图画")
