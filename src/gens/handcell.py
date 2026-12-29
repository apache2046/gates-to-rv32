"""handcell 一章的版图、数据图和部件用的数据。图形来自 asic/hand/cell/layouts/，数来自录下来的运行（rec/、data/），这里只负责挑和画。"""
from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

import chart
import markup
from genlib import chart_figure, code, data_block, gen, lab_module, table

HERE = Path(__file__).resolve().parents[2] / "asic" / "hand" / "cell"
U = 5                                                                  # 图里的长度单位是 5 nm，和 cells 一章的会动的版图一样


def cells():
    return lab_module("asic/hand/cell/cells.py")


def rec(name: str) -> str:
    return (HERE / "rec" / f"{name}.txt").read_text(encoding="utf-8")


# ───────────────────────── 图形 ─────────────────────────
def outline(rects: list[tuple]) -> list[list[tuple]]:
    """一堆重叠的矩形合起来的轮廓，一圈一圈的顶点。"""
    xs, ys = sorted({v for r in rects for v in (r[0], r[2])}), sorted({v for r in rects for v in (r[1], r[3])})
    ix, iy = {v: k for k, v in enumerate(xs)}, {v: k for k, v in enumerate(ys)}
    full = set()
    for r in rects:
        full |= {(i, j) for i in range(ix[r[0]], ix[r[2]]) for j in range(iy[r[1]], iy[r[3]])}
    edge = {}                                                          # 起点 → 终点们；图形在前进方向的左边
    for i, j in full:
        for a, b, out in (((i, j), (i + 1, j), (i, j - 1)), ((i + 1, j), (i + 1, j + 1), (i + 1, j)), ((i + 1, j + 1), (i, j + 1), (i, j + 1)), ((i, j + 1), (i, j), (i - 1, j))):
            if out not in full:
                edge.setdefault(a, []).append(b)
    loops = []
    while edge:
        start = next(iter(edge))
        at, loop = start, []
        while True:
            loop.append(at)
            nxt = edge[at].pop()
            if not edge[at]:
                del edge[at]
            at = nxt
            if at == start:
                break
        pts = [(xs[i], ys[j]) for i, j in loop]
        n = len(pts)
        loops.append([p for k, p in enumerate(pts) if not (pts[k - 1][0] == p[0] == pts[(k + 1) % n][0] or pts[k - 1][1] == p[1] == pts[(k + 1) % n][1])])
    return loops


def shapes(name: str) -> dict:
    """自己的一个单元，写成 cells_layout 部件认识的样子。"""
    c = cells().load(name)
    s = c.finish()
    nets = list(dict.fromkeys([*c.ports(), *(d[k] for d in c.devices for k in "gds")]))
    num = {n: k for k, n in enumerate(nets)}
    q = lambda v: round(v / U)

    def polys(layer):
        by: dict = {}
        for r, n in s[layer]:
            by.setdefault(n, []).append(r)
        return [[num.get(n, -1), *(q(v) for p in loop for v in p)] for n, rs in by.items() for loop in outline(rs)]
    sd, fets = [], []
    for d, (side, x0, y0, x1, y1) in zip(c.devices, c.diff):
        sd += [[side, num[d["d"]], q(x0), q(y0), q(d["x"] - 75), q(y1)], [side, num[d["s"]], q(d["x"] + 75), q(y0), q(x1), q(y1)]]
        fets.append([side, 0, num[d["g"]], num[d["d"]], num[d["s"]], q(d["x"] - 75), q(y0), q(d["x"] + 75), q(y1)])
    lab = {}
    for p in c.pins:
        big = max((r for r, n in s["li1"] if n == p), key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
        lab[p] = [q((big[0] + big[2]) / 2), q((big[1] + big[3]) / 2)]
    ins = [p for p, way in c.pins.items() if way == "in"]
    return {"w": q(c.width), "nets": nets, "nwell": [[q(v) for v in (0, 1305, c.width, 1305, c.width, 2720, 0, 2720)]], "sd": sd, "tap": [], "poly": polys("poly"), "li1": polys("li1"), "met1": polys("met1"),
            "licon": [[q(v) for v in r] for r, _ in s["licon1"]], "mcon": [[q(v) for v in r] for r, _ in s["mcon"]], "fets": fets, "lab": lab, "ins": ins, "outs": [p for p in c.pins if p not in ins], "sites": c.sites}


def library() -> dict:
    return json.loads((HERE.parents[1] / "cellib" / "data" / "shapes.json").read_text(encoding="utf-8"))


PLAY = {
    "hand__fan_1": ("全加器，两个输出都反相", "先点 A、B、CI，看 CON、SN。三个输入全部翻过来，两个输出正好也全部翻过来：把它们串起来，隔一位反一次相，中间不用反相器。", [0, 0, 0]),
    "hand__a22oi_1": ("与或非两组，5 格", "和库里的 a22oi_1 一样的八只管子。扩散区一处也没断，代价是 n 要从最左连到最右，走了一段金属 1。", [0, 0, 0, 0]),
    "hand__o31ai_1": ("三个或，再与非，5 格", "第一次画的时候，下面那一排根本没有接到 Y。设计规则、版图对网表都通过了，是量延迟的时候才发现的。", [0, 0, 0, 0]),
    "hand__nand2_1": ("练手的与非门", "和库里的 nand2_1 一样宽，一样的管子。", [0, 0]),
}


@gen("handcell_play")
def play(pg, pos, kw, cap):
    out = {}
    for n, (zh, note, start) in PLAY.items():
        s = shapes(n)
        out[n.replace("hand__", "")] = {"zh": zh, "note": note, "start": start, **{k: s[k] for k in ("w", "nets", "nwell", "sd", "poly", "li1", "met1", "licon", "mcon", "fets", "lab", "ins", "outs")}}
    return data_block("cells-layout-data", out)


LEGEND = [("seq", "扩散区"), ("ctl", "多晶硅"), ("comb", "局部互连"), ("mem", "金属 1"), ("gold", "N 阱")]


def art(c: dict, ox: float, oy: float, k: float) -> str:
    """一个单元的图形；(ox, oy) 是左下角，k 是每 5 nm 几个像素。"""
    def path(p, role, a, more=""):
        d = "".join(("L" if i else "M") + f"{ox + x * k:.1f},{oy - y * k:.1f}" for i, (x, y) in enumerate(zip(p[::2], p[1::2])))
        return f'<path d="{d}Z" style="fill:var(--{role});fill-opacity:{a};stroke:var(--{role});stroke-width:.8{more}"/>'

    def rect(r, style):
        return f'<rect x="{ox + r[0] * k:.1f}" y="{oy - r[3] * k:.1f}" width="{(r[2] - r[0]) * k:.1f}" height="{(r[3] - r[1]) * k:.1f}" style="{style}"/>'
    o = [path(p, "gold", 0.06, ";stroke-dasharray:4 3") for p in c["nwell"]]
    o += [rect(r[2:], "fill:var(--seq);fill-opacity:.42;stroke:var(--seq);stroke-width:.8") for r in c["sd"]]
    o += [path(p[1:], "ctl", 0.5) for p in c["poly"]] + [path(p[1:], "comb", 0.4) for p in c["li1"]]
    o += [rect(r, "fill:var(--ink);fill-opacity:.7") for r in c["licon"]] + [path(p[1:], "mem", 0.22) for p in c["met1"]]
    return "".join(o)


@gen("handcell_row")
def row(pg, pos, kw, cap):
    """@gen handcell_row 名字 … scale=0.2 id=名 :: 图注　　自己的（hand__…）和库里的单元按同一个比例排成一行"""
    S, k, x, o = library(), float(kw.get("scale", 0.22)), 14.0, []
    H, top = 544 * k, 34 + 48 * k
    for n in pos:
        c = shapes(n) if n.startswith("hand__") else S[n]
        o.append(art(c, x, top + H, k))
        mid, name = x + c["w"] * k / 2, n.replace("hand__", "")
        o.append(f'<text x="{mid:.0f}" y="{top + H + 48 * k + 20:.0f}" text-anchor="middle" style="fill:var(--ink);font:650 13px var(--mono)">{name}</text>')
        o.append(f'<text x="{mid:.0f}" y="{top + H + 48 * k + 38:.0f}" text-anchor="middle" style="fill:var(--ink2);font:12px var(--font)">{"自己画的，" if n.startswith("hand__") else "库里的，"}{round(c["w"] / 92)} 格</text>')
        x += max(c["w"] * k, 104) + 26
    lx = 14.0
    for role, zh in LEGEND:
        o.append(f'<rect x="{lx:.0f}" y="6" width="14" height="14" rx="3" style="fill:var(--{role});fill-opacity:.42;stroke:var(--{role})"/><text x="{lx + 20:.0f}" y="17" style="fill:var(--ink2);font:12px var(--font)">{zh}</text>')
        lx += 20 + 13 * len(zh) + 22
    w, h = max(x - 12, lx), top + H + 48 * k + 48
    svg = f'<svg viewBox="0 0 {w:.0f} {h:.0f}" width="{w:.0f}" height="{h:.0f}" role="img" aria-label="{escape(" ".join(pos))} 的版图">{"".join(o)}</svg>'
    return markup.figure(pg, svg, cap, cls="chart", ident=kw.get("id"), src="实测数据")


# ───────────────────────── 曲线和对比 ─────────────────────────
@gen("handcell_forget")
def forget(pg, pos, kw, cap):
    d = json.loads((HERE / "data/tempting.json").read_text(encoding="utf-8"))
    xs = [f"{t:g}" for t in d["t"]]
    a = chart.line_chart([("传输门读", d["pass"]), ("三态门读", d["own"])], xs, title="存着的 1，两个口一起去读它", xlabel="选中以后多少 ps", unit=" V", pw=460)
    rows = [[x, f"{p:.2f}", f"{q:.2f}"] for x, p, q in zip(xs, d["pass"], d["own"])]
    return chart_figure(pg, [a], cap, ["ps", "传输门读，V", "三态门读，V"], rows, ident="handcell_forget")


@gen("handcell_adders")
def adders(pg, pos, kw, cap):
    rows = re.findall(r"^tt  (\S+)\s+([\d.]+)\s+([\d.]+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d.]+)", rec("chain"), re.M)
    if len(rows) != 4:
        raise RuntimeError(f"rec/chain.txt 里要有四行 tt，找到 {len(rows)}")
    name = {"fa_1": "库里的 fa_1", "五个门": "五个库单元", "hand__fan_1": "自己画的，光一个", "配齐反相器": "配齐反相器"}
    ch = [chart.hbar_chart([(name[r[0]], float(r[k])) for r in rows], title=t, unit=u, w=270) for t, k, u in (("每一位几格", 1, " 格"), ("进位过一位", 5, " ps"), ("一位一来一回", 7, " fJ"))]
    return chart_figure(pg, ch, cap, ["做法", "格", "µm²", "进位上升 ps", "进位下降 ps", "平均 ps", "进位到和 ps", "fJ"], [[name[r[0]], *r[1:]] for r in rows], ident="handcell_adders")


@gen("handcell_table")
def tab(pg, pos, kw, cap):
    """@gen handcell_table 名字　　从 data/tables.json 里取一张表"""
    d = json.loads((HERE / "data/tables.json").read_text(encoding="utf-8"))[pos[0]]
    return table(d["head"], [[escape(str(x)) if "`" not in str(x) else code(str(x).strip("`")) for x in r] for r in d["rows"]], d.get("align", ""))
