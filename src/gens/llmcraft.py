"""“让大语言模型当优化工程师”的数据图。数据来自 asic/hand/llm/data/（arena.py、layout.py 写的）和 nets/（当场从网表重新量）。"""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

import runner
from genlib import chart_figure, gen

ROOT = Path(__file__).resolve().parents[2]
HERE = "asic/hand/llm"
TITLE = {"bcd8": "八位转十进制", "rr8": "八路轮转仲裁", "med3": "三个字节取中间", "clz32": "三十二位前导零"}


def data(name: str) -> dict | list:
    return json.loads((ROOT / HERE / "data" / f"{name}.json").read_text(encoding="utf-8"))


@gen("llmcraft_ideas")
def ideas(pg, pos, kw, cap):
    """每道题一行：照题目写的算 100，别的写法和书上的网表落在哪里。不限时间那一档。"""
    d, given = data("ideas"), data("given")
    r = runner.run("python3 -B arena.py nets", HERE, scope=[f"{HERE}/arena.py", f"{HERE}/nets/*.v"])
    book = {}
    for line in r.out.splitlines():
        if line.startswith("PASS") and "_0.v" in line:
            book[line.split()[1][:-4]] = float(line.split()[2])
    W, x0, x1, H = 820, 150, 790, 64
    top = 195.0
    X = lambda v: x0 + min(v, top) / top * (x1 - x0)                          # noqa: E731
    h = 58 + H * len(TITLE) + 34
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img" aria-label="各种写法的面积，占照题目写的百分之几">']
    for i, (say, c) in enumerate((("照题目写", "io"), ("别的写法，工具综合", "comb"), ("书上的结构，工具综合", "gold"), ("书上的网表", "mem"))):
        lx = x0 + (0, 100, 280, 470)[i]
        o.append(f'<circle cx="{lx + 6}" cy="14" r="6" class="b-{c}"/><text class="c-leg" x="{lx + 18}" y="19">{say}</text>')
    for v in range(0, 181, 20):
        o.append(f'<line class="c-grid" x1="{X(v):.1f}" y1="34" x2="{X(v):.1f}" y2="{h - 34}"/><text class="c-tick" x="{X(v):.1f}" y="{h - 16}" text-anchor="middle">{v}%</text>')
    rows = []
    for i, (t, name) in enumerate(TITLE.items()):
        y, base = 58 + i * H + 14, d[t][t]["0"][0]
        o.append(f'<text class="c-title" x="{x0 - 14}" y="{y + 5}" text-anchor="end">{name}</text><line class="c-axis" x1="{x0}" y1="{y}" x2="{x1}" y2="{y}"/>')
        g = given[t]["0"][0]
        last = [(X(100), 0), (X(100 * g / base), 0)] + ([(X(100 * book[t] / base), 0)] if t in book else [])
        for k, v in sorted(d[t].items(), key=lambda kv: kv[1]["0"][0]):
            a = v["0"][0]
            rows.append([name, k, f"{a:.0f}", f"{100 * a / base:.0f}%"])
            if k == t:
                continue
            x = X(100 * a / base)
            dy = 0
            while any(abs(x - q) < 13 and dy == e for q, e in last):         # 挤在一起的错开一点
                dy = -13 if dy == 0 else 13 if dy == -13 else dy + 13
            last.append((x, dy))
            tail = "（在图外）" if 100 * a / base > top else ""
            o.append(f'<circle cx="{x:.1f}" cy="{y + dy}" r="6" class="b-comb"><title>{escape(k)}：{a:.0f} µm²{tail}</title></circle>')
            if tail:
                o.append(f'<text class="c-tick" x="{x - 12:.1f}" y="{y + dy + 5}" text-anchor="end">{100 * a / base:.0f}% →</text>')
        o.append(f'<circle cx="{X(100):.1f}" cy="{y}" r="7" class="b-io"><title>照题目写：{base:.0f} µm²</title></circle>')
        o.append(f'<circle cx="{X(100 * g / base):.1f}" cy="{y}" r="7" class="b-gold"><title>书上的结构，工具综合：{g:.0f} µm²</title></circle>')
        rows.append([name, "书上的结构，工具综合", f"{g:.0f}", f"{100 * g / base:.0f}%"])
        if t in book:
            o.append(f'<circle cx="{X(100 * book[t] / base):.1f}" cy="{y}" r="7" class="b-mem"><title>书上的网表：{book[t]:.0f} µm²</title></circle>')
            rows.append([name, "书上的网表", f"{book[t]:.0f}", f"{100 * book[t] / base:.0f}%"])
    o.append("</svg>")
    return chart_figure(pg, ["".join(o)], cap, ["题目", "写法", "面积 µm²", "占照题目写的"], rows, ident="llmcraft_ideas")


KIND = [("xor2 xnor2 xor3 xnor3", "comb", "异或、同或"), ("fa ha maj3", "data", "全加器、多数门"), ("inv buf clkbuf clkinv", "io", "反相器和缓冲器"), ("fill tapvpwrvgnd decap", "none", "填充、阱接触"), ("", "ctl", "与非、或非、与或非一类")]


@gen("llmcraft_pic")
def pic(pg, pos, kw, cap):
    """@gen llmcraft_pic rr8：四方布完线的版图，同一个比例，每个单元一个方块。"""
    d = data("pic")[pos[0]]
    name = {"plain": "照题目写", "idea": "换种写法", "given": "给它书的结构", "book": "书上的网表"}
    size = {k: (max(x + w for _, x, _, w in v["rects"]), max(y for _, _, y, _ in v["rects"]) + 2.72) for k, v in d.items()}
    z = min(13.0, (700 - 26 * (len(d) - 1)) / sum(w for w, _ in size.values()))
    H = max(h for _, h in size.values()) * z
    o, x0, used = [], 10.0, {}
    for k, v in d.items():
        w, h = size[k]
        o.append(f'<text class="c-title" x="{x0:.0f}" y="18">{escape(name[k])}</text><text class="c-tick" x="{x0:.0f}" y="36">{v["core"]:.0f} µm²　{v["delay"]:.0f} ps</text>')
        o.append(f'<rect x="{x0 - 2:.1f}" y="46" width="{w * z + 4:.1f}" height="{h * z + 4:.1f}" class="f-box" rx="2"/>')
        for c, x, y, cw in v["rects"]:
            base = c.rsplit("_", 1)[0]
            r, say = next((r, s) for names, r, s in KIND if not names or base in names.split())
            used[r] = say
            if r != "none":
                o.append(f'<rect x="{x0 + x * z + 0.4:.1f}" y="{48 + (h - y - 2.72) * z + 0.4:.1f}" width="{cw * z - 0.8:.1f}" height="{2.72 * z - 0.8:.1f}" class="f-{r}" rx="1"><title>{escape(c)}</title></rect>')
        x0 += max(w * z, 132) + 26
    y, x = 48 + H + 24, 10
    for r, say in used.items():
        o.append(f'<rect x="{x}" y="{y - 11:.0f}" width="13" height="12" class="{"f-box" if r == "none" else "f-" + r}" rx="2"/><text class="c-leg" x="{x + 19}" y="{y:.0f}">{say}</text>')
        x += 34 + 14 * len(say)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 {y + 12:.0f}" width="800" height="{y + 12:.0f}" role="img" aria-label="几块版图，同一个比例">' + "".join(o) + "</svg>"
    return chart_figure(pg, [svg], cap, ["哪一方", "占地 µm²", "延迟 ps", "单元（不算填充）"], [[name[k], f"{v['core']:.0f}", f"{v['delay']:.0f}", str(sum(not c.startswith(("fill", "tap")) for c, *_ in v["rects"]))] for k, v in d.items()], ident="llmcraft_pic_" + pos[0])


@gen("llmcraft_ladder")
def ladder(pg, pos, kw, cap):
    """整颗处理器：每走一步，核心面积还剩多少。数据是 data/ladder.json，抄自[[handsoc]]的成绩单。"""
    d = data("ladder")
    W, x0, x1, step = 820, 292, 640, 52
    top = max(r["core"] for r in d)
    h = 24 + step * len(d) + 6
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img" aria-label="整颗处理器的核心面积，一步一步变小">']
    for i, r in enumerate(d):
        y, w = 14 + i * step, r["core"] / top * (x1 - x0)
        o.append(f'<text class="c-title" x="{x0 - 14}" y="{y + 15}" text-anchor="end">{escape(r["name"])}</text><text class="c-tick" x="{x0 - 14}" y="{y + 31}" text-anchor="end">{escape(r["how"])}</text>')
        o.append(f'<rect x="{x0}" y="{y}" width="{w:.1f}" height="34" class="f-{r["role"]}" rx="3"><title>{escape(r["name"])}：{r["core"]:,} µm²</title></rect>')
        o.append(f'<text class="c-title" x="{x0 + w + 10:.1f}" y="{y + 15}">{r["core"]:,} µm²</text>' + f'<text class="c-tick" x="{x0 + w + 10:.1f}" y="{y + 31}">{r["power"]}</text>')
    o.append("</svg>")
    return chart_figure(pg, ["".join(o)], cap, ["做法", "怎样做的", "核心面积 µm²", "功耗"], [[r["name"], r["how"], f"{r['core']:,}", r["power"]] for r in d], ident="llmcraft_ladder")
