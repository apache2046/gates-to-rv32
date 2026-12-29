"""cells 一章的数据图、表和部件用的数据。数全部来自 asic/cellib 里的脚本，这里只负责运行、挑选、画。"""
from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

import chart
import markup
import runner
from genlib import chart_figure, code, data_block, gen, lab_module, table

HERE = Path(__file__).resolve().parents[2] / "asic" / "cellib"


def ask(script: str, *files: str) -> dict | list:
    """运行 asic/cellib 里的一个脚本，取它的 --json。只有点名的文件变了才重跑。"""
    name = script.split()[0]
    r = runner.run(f"python3 -B {script} --json", "asic/cellib", scope=[f"asic/cellib/{f}" for f in ("lib.py", name, *files)])
    if r.rc:
        raise RuntimeError(f"{script} 返回 {r.rc}\n{r.out[-1500:]}")
    return json.loads(r.out[r.out.index("{" if r.out.lstrip()[0] == "{" else "["):])


def shapes() -> dict:
    return json.loads((HERE / "data/shapes.json").read_text(encoding="utf-8"))


# ───────────────────────── 会动的版图 ─────────────────────────
RAILS = {"VPWR", "VGND", "VPB", "VNB", "KAPWR"}
PLAY = {
    "nand2_1": ("两输入与非门", "点一下上面的输入。蓝绿色的线是 1，灰色的是 0；涂实的栅极是导通的管子，打斜线的是断开的。先把 A、B 都点成 1，看哪两只管子一起把 Y 拉到地。"),
    "inv_1": ("反相器", "只有一列栅极，两边还空着：和 nand2_1 一样占 3 格。"),
    "nor2_1": ("两输入或非门", "这回串联的是上面一行 P 管。"),
    "a21oi_1": ("与或非", "一级就算出 !(A1·A2 + B1)。A1、A2 都是 1，或者 B1 是 1，下面就有一条通路。"),
    "o21ai_1": ("或与非", "和 a21oi_1 上下对调。看 B1 上面那只 P 管：它比旁边两只窄。"),
    "a22oi_1": ("与或非，两组", "上面一行 P 管在中间断开了一处，单元因此宽出一格。"),
    "o22ai_1": ("或与非，两组", "电路是 a22oi_1 的镜像，扩散区却一处也没断，只要 5 格。代价是下面那根线要从最左连到最右。"),
    "xor2_1": ("异或", "左边四只管子是一个或非门，右边六只是一个 a21oi。"),
    "mux2_1": ("二选一", "S = 0 选 A0，S = 1 选 A1。最左边一列之外还有一列只为造出 S 的反相。"),
    "mux4_2": ("四选一", "中间成对的是传输门：一只 N 管和一只 P 管并在一起当开关。"),
    "fa_1": ("全加器", "28 只管子。横着走金属 1 的三根长线是 A、B 和进位的反相；进位的反相既去左边的输出反相器，又参加算和。"),
    "dlxtp_1": ("锁存器", "GATE = 1 时 Q 跟着 D；GATE 变成 0，再改 D，Q 就不动了。"),
    "dfxtp_1": ("D 触发器", "先改 D，Q 不动；再把 CLK 从 0 点成 1，Q 才变。CLK 停在 1 时改 D，也没有用。"),
    "dlclkp_1": ("时钟门控", "GATE 只在 CLK = 0 时进得来；CLK = 1 时，GCLK 是锁住的那个值。"),
    "ebufn_1": ("三态缓冲器", "TE_B = 1 时两只输出管都断开，Z 变成黄色：没有人驱动它。"),
    "dlygate4sd3_1": ("延迟单元", "中间两级的栅极有 0.50 µm 长，是普通的三倍多：它要的就是慢。"),
    "decap_3": ("去耦电容", "没有输入也没有输出。栅极接在一条电源上，扩散区接在另一条上，管子一直导通，只当电容用。"),
}


@gen("cells_data")
def cells_data(pg, pos, kw, cap):
    """@gen cells_data layout|effort"""
    if pos[0] == "layout":
        S, out = shapes(), {}
        for n, (zh, note) in PLAY.items():
            c = S[n]
            used = {f[k] for f in c["fets"] for k in (3, 4)}
            pins = [p for p in pinlist(n) if p not in RAILS and p in c["nets"]]
            ins = [p for p in pins if c["nets"].index(p) not in used]
            out[n] = {"zh": zh, "note": note, "pins": pins, "ins": ins, "outs": [p for p in pins if p not in ins], "start": [0] * len(ins), "lab": {p: spot(c, p) for p in pins},
                      **{k: c[k] for k in ("w", "nets", "nwell", "sd", "poly", "li1", "met1", "licon", "mcon", "fets")}}
        return data_block("cells-layout-data", out)
    d = ask("effort.py path", "mini.py")
    names = [p[0] for p in d["path"]]
    menu = [sorted({r["drives"][k] for r in d["all"]}) for k in range(len(names))]
    marks = [["全部 1 号", d["ones"]["drives"]], ["除第一级外全部最大号", d["max"]["drives"]], ["按逻辑努力", d["mine"]["drives"]], ["ABC 的答案", d["abc"]["drives"]], ["最快的一种", d["best"]["drives"]]]
    return data_block("cells-effort-data", {"names": names, "menu": menu, "marks": marks,
                                            "all": [{"d": r["drives"], "a": r["area"], "t": round(r["ps"], 1), "m": round(r["mean"], 1), "s": [round(x, 1) for x in r["stage"]]} for r in d["all"]]})


def spot(c: dict, pin: str) -> list[int]:
    """引脚的名字写在哪里：它那块局部互连里，最宽敞的一个长方形的中心。"""
    i, best = c["nets"].index(pin), None
    for p in c["li1"]:
        if p[0] == i:
            for x0, y0, x1, y1 in lab_module("asic/cellib/extract.py").rects([list(zip(p[1::2], p[2::2]))]):
                k = (min(x1 - x0, y1 - y0), (x1 - x0) * (y1 - y0))
                if best is None or k > best[0]:
                    best = (k, [round((x0 + x1) / 2), round((y0 + y1) / 2)])
    return best[1]


def pinlist(name: str) -> list[str]:
    for t in (HERE / "data/cells.txt").read_text(encoding="utf-8").splitlines():
        if t.startswith(f".{name} "):
            return t.split()[1:]
    raise RuntimeError(f"data/cells.txt 里没有 {name}")


# ───────────────────────── 同一比例的版图 ─────────────────────────
LEGEND = [("seq", "扩散区"), ("ctl", "多晶硅"), ("comb", "局部互连"), ("mem", "金属 1"), ("gold", "N 阱")]


def art(c: dict, ox: float, oy: float, k: float, metal: bool = True) -> str:
    """一个单元的图形；(ox, oy) 是左下角，k 是每 5 nm 几个像素。"""
    def path(p, role, a, w=0.8, dash=""):
        d = "".join(("L" if i else "M") + f"{ox + x * k:.1f},{oy - y * k:.1f}" for i, (x, y) in enumerate(zip(p[::2], p[1::2])))
        return f'<path d="{d}Z" style="fill:var(--{role});fill-opacity:{a};stroke:var(--{role});stroke-width:{w}{dash}"/>'

    def rect(r, style):
        return f'<rect x="{ox + r[0] * k:.1f}" y="{oy - r[3] * k:.1f}" width="{(r[2] - r[0]) * k:.1f}" height="{(r[3] - r[1]) * k:.1f}" style="{style}"/>'
    o = [path(p, "gold", 0.06, 0.8, ";stroke-dasharray:4 3") for p in c["nwell"]]
    o += [rect(r[2:], "fill:var(--seq);fill-opacity:.42;stroke:var(--seq);stroke-width:.8") for r in c["sd"]]
    o += [rect(r[2:], "fill:var(--seq);fill-opacity:.42") for r in c["tap"]]
    o += [path(p[1:], "ctl", 0.5) for p in c["poly"]]
    o += [path(p[1:], "comb", 0.4) for p in c["li1"]]
    o += [rect(r, "fill:var(--ink);fill-opacity:.7") for r in c["licon"]]
    if metal:
        o += [path(p[1:], "mem", 0.22) for p in c["met1"]]
    return "".join(o)


@gen("cells_row")
def cells_row(pg, pos, kw, cap):
    """@gen cells_row inv_1 nand2_1 … scale=0.2 id=名 :: 图注　　几个单元按同一个比例排成一行，下面写名字和几格"""
    S, k, x, o = shapes(), float(kw.get("scale", 0.22)), 14.0, []
    H, top = 544 * k, 34 + 48 * k
    for n in pos:
        c = S[n]
        o.append(art(c, x, top + H, k, metal=kw.get("metal", "1") == "1"))
        o.append(f'<text x="{x + c["w"] * k / 2:.0f}" y="{top + H + 48 * k + 20:.0f}" text-anchor="middle" style="fill:var(--ink);font:650 13px var(--mono)">{n}</text>')
        o.append(f'<text x="{x + c["w"] * k / 2:.0f}" y="{top + H + 48 * k + 38:.0f}" text-anchor="middle" style="fill:var(--ink2);font:12px var(--font)">{round(c["w"] / 92)} 格，{len(c["fets"])} 只管子</text>')
        x += max(c["w"] * k, 92) + 26
    lx = 14.0
    for role, zh in LEGEND if kw.get("metal", "1") == "1" else [t for t in LEGEND if t[0] != "mem"]:
        o.append(f'<rect x="{lx:.0f}" y="6" width="14" height="14" rx="3" style="fill:var(--{role});fill-opacity:.42;stroke:var(--{role})"/><text x="{lx + 20:.0f}" y="17" style="fill:var(--ink2);font:12px var(--font)">{zh}</text>')
        lx += 20 + 13 * len(zh) + 22
    w, h = max(x - 12, lx), top + H + 48 * k + 48
    svg = f'<svg viewBox="0 0 {w:.0f} {h:.0f}" width="{w:.0f}" height="{h:.0f}" role="img" aria-label="{escape(" ".join(pos))} 的版图">{"".join(o)}</svg>'
    return markup.figure(pg, svg, cap, cls="chart", ident=kw.get("id"), src="实测数据")


# ───────────────────────── 逻辑努力 ─────────────────────────
@gen("cells_gp")
def cells_gp(pg, pos, kw, cap):
    d = ask("effort.py table", "mini.py")
    group = lambda n: 0 if n.startswith(("inv", "nand")) else 1 if n.startswith("nor") else 2
    some = [r for r in d["rows"] if r["cell"].endswith("_1") and r["p"] < 4.5]
    pts = [(r["cell"].rsplit("_", 1)[0], r["p"], r["g"], group(r["cell"])) for r in some]
    svg = chart.scatter(pts, ["反相器、与非门", "或非门", "复合门"], title="每种单元最快的那个输入（只画 p 不到 4.5 的）", xlabel="p，不带负载也要花的时间（τ）", ylabel="g，每多一份负载要多花的时间", w=760, h=470)
    svg, n = re.subn(r'x="([\d.]+)"( y="[\d.]+") text-anchor="start">nand3<', lambda m: f'x="{float(m[1]) - 20:.1f}"{m[2]} text-anchor="end">nand3<', svg)      # 右边紧挨着 o21ai 的点，名字写到左边去
    if n != 1:
        raise RuntimeError("nand3 的名字换了位置，重新看一眼图")
    rows = [[code(r["cell"]), str(r["sites"]), f"{r['cin']:.2f}", r["pin"], f"{r['g']:.2f}", f"{r['p']:.1f}", f"{r['g_rise']:.2f} / {r['g_fall']:.2f}", f"{r['fixed']['g']:.2f}", f"{r['fixed']['p']:.1f}"] for r in some]
    return chart_figure(pg, [svg], cap, ["单元", "格", "输入 fF", "脚", "g", "p", "上升 / 下降的 g", "固定 50 ps 的 g", "固定 50 ps 的 p"], rows, ident="cells_gp", align=".rr.rrrrr")


# ───────────────────────── 边沿变缓的代价 ─────────────────────────
@gen("cells_slew")
def cells_slew(pg, pos, kw, cap):
    d = ask("behave.py slew nand2_1")
    xs = [f"{r['slew']:.0f}" for r in d]
    a = chart.line_chart([("延迟", [r["delay"] for r in d]), ("输出的边沿", [r["out"] for r in d])], xs, title="nand2_1 带 10 fF", xlabel="输入的边沿 ps", unit=" ps")
    b = chart.line_chart([("内部能量", [r["energy"] for r in d])], xs, title="来回翻一次，单元自己花掉的能量", xlabel="输入的边沿 ps", unit=" fJ")
    return chart_figure(pg, [a, b], cap, ["输入的边沿 ps", "延迟 ps", "输出的边沿 ps", "内部能量 fJ"], [[x, f"{r['delay']:.0f}", f"{r['out']:.0f}", f"{r['energy']:.1f}"] for x, r in zip(xs, d)], ident="cells_slew")


# ───────────────────────── 推多重的负载时谁更快 ─────────────────────────
@gen("cells_load")
def cells_load(pg, pos, kw, cap):
    """十种拼得更小的功能：横轴是负载，两种颜色是谁更快，交叉点写在上面；下面两张是其中两个的延迟曲线，颜色的意思相同"""
    d = {r["cell"]: r for r in ask("cross.py", "mini.py")}
    smaller = {r["cell"]: r for r in ask("bargain.py", "mini.py", "cheapest.cpp") if r["other_sites"] is not None and r["other_sites"] < r["sites"]}
    ten = [r for r in d.values() if r["cell"] in smaller]
    if len(ten) != 10 or len(smaller) != 10 or any(r["sites"][1] != smaller[r["cell"]]["other_sites"] or not r["own_first"] for r in ten):
        raise RuntimeError("cross.py 里的十种和 bargain.py 找到的对不上")
    ten.sort(key=lambda r: (r["cross"] or 1000, r["cell"]))
    W, L, R, T, step, most = 760, 190, 64, 74, 27, 120
    X = lambda q: L + (W - L - R) * q / most
    H = T + step * len(ten) + 44
    text = lambda x, y, t, a="start", st="": f'<text x="{x:.0f}" y="{y:.0f}" text-anchor="{a}" style="fill:var(--ink2);font:12px var(--font);{st}">{escape(t)}</text>'
    o = [text(2, 17, "推多重的负载时，谁更快", st="fill:var(--ink);font:650 14px var(--font)")]
    for x, c, t in ((2, "s1", "自己拼的更快"), (118, "s2", "库单元更快")):
        o.append(f'<rect x="{x}" y="31" width="12" height="12" rx="3" style="fill:var(--{c})"/>' + text(x + 18, 41, t))
    o.append(text(L - 12, T - 10, "格：库 → 拼的", "end"))
    for q in range(0, most + 1, 20):
        o.append(f'<path d="M{X(q):.1f},{T - 4}V{T + step * len(ten)}" style="stroke:var(--c-grid)"/>' + text(X(q), T + step * len(ten) + 17, str(q), "middle"))
    o.append(text((L + W - R) / 2, H - 6, "输出推的电容，fF", "middle"))
    for i, r in enumerate(ten):
        y, end = T + step * i + 4, min(r["top"], most)
        x = r["cross"] if r["cross"] and r["cross"] < most else None
        o.append(text(2, y + 13, r["cell"], st="fill:var(--ink);font:600 12.5px var(--mono)") + text(L - 12, y + 13, f"{r['sites'][0]} → {r['sites'][1]}", "end"))
        o.append(f'<rect x="{X(0):.1f}" y="{y}" width="{X(x or end) - X(0) - (1 if x else 0):.1f}" height="17" rx="3" style="fill:var(--s1)"/>')
        if x:
            o.append(f'<rect x="{X(x) + 1:.1f}" y="{y}" width="{X(end) - X(x) - 1:.1f}" height="17" rx="3" style="fill:var(--s2)"/>' + text(X(x) + 7, y + 13, f"{x:.0f} fF", st="fill:#fff;font:650 12px var(--font)"))
        if end < most:
            o.append(text(X(end) + 7, y + 13, f"最多只许推 {end:.0f} fF"))
    a = f'<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="十种功能各从多重的负载起换边">{"".join(o)}</svg>'
    lines = [chart.line_chart([("拼的", [round(v) for v in d[n]["own"][:8]]), ("库里的", [round(v) for v in d[n]["lib"][:8]])], [str(q) for q in d[n]["xs"][:8]], title=t, xlabel="负载 fF", unit=" ps") for n, t in (("and3b_1", "and3b_1：18 fF 处相交"), ("or3b_1", "or3b_1：不相交"))]
    if round(d["and3b_1"]["cross"]) != 18 or d["or3b_1"]["cross"]:
        raise RuntimeError("两张小图的标题过时了")
    at = lambda r, q: f"{r['at'][q][0]:.0f} / {r['at'][q][1]:.0f}" if q in r["at"] else "不许推"
    rows = [[code(r["cell"]), f"{r['sites'][0]} / {r['sites'][1]}", at(r, "5"), at(r, "20"), at(r, "60"), f"{r['cross']:.0f}" if r["cross"] else f"到 {r['top']:.0f} 都没有", f"{r['slope'][0]:.1f} / {r['slope'][1]:.1f}", code(r["last"])] for r in ten]
    return chart_figure(pg, [a, *lines], cap, ["单元", "格：库 / 拼", "5 fF，ps", "20 fF，ps", "60 fF，ps", "交叉点 fF", "每多 1 fF，ps", "拼的最后一级"], rows, ident="cells_load", align=".rrrrrr.")


# ───────────────────────── 划算和打平 ─────────────────────────
@gen("cells_bargain")
def cells_bargain(pg, pos, kw, cap):
    by = {r["cell"]: r for r in ask("bargain.py", "mini.py", "cheapest.cpp") if r["other_sites"] is not None}
    out = []
    for title, names, want in (("拼出来一样大", ["xor2_1", "xnor2_1", "mux2i_1", "a2bb2oi_1", "o2bb2ai_1"], lambda r: r["other_sites"] == r["sites"]),
                               ("拼出来大得多", ["a21oi_1", "a31oi_1", "a211oi_1", "nand4_1", "o221ai_1", "maj3_1"], lambda r: r["other_sites"] > r["sites"])):
        rows = []
        for n in names:
            r = by.get(n)
            if r is None or not want(r):
                raise RuntimeError(f"{n} 不再属于“{title}”：{r}")
            rows.append([code(n), str(r["sites"]), f"{r['ps']:.0f}", str(r["other_sites"]), f"{r['other_ps']:.0f}", code(r["other"].replace("_1", "").replace("y = ", "", 1))])
        out.append(f'<p><b>{title}</b>（延迟是推 5 fF 时的）</p>' + table(["单元", "格", "ps", "最省的拼法：格", "ps", "怎么拼"], rows, ".rrrr."))
    return "".join(out)


# ───────────────────────── 别的库 ─────────────────────────
@gen("cells_libs")
def cells_libs(pg, pos, kw, cap):
    d = ask("sisters.py", "mini.py", "data/sisters.json", "data/leak.json")
    a = chart.hbar_chart([(r["lib"], round(r["chain"][0])) for r in d], title="18 格的全加器，每一位多久", unit=" ps", w=400)
    b = chart.hbar_chart([(r["lib"], round(r["chain"][1], 1)) for r in d], title="每一位多大", unit=" µm²", w=400)
    rows = [[code(r["lib"]), " / ".join(r["fets"][:2]), f"{r['fets'][2]:.2f}", f"{r['height']:.2f}", f"{r['nand2']:.2f}", f"{r['fo4']:.0f}", f"{r['leak']:.1f}" if r["leak"] else "没给", f"{r['leak_sim']:.1f}",
             f"{r['chain'][0]:.0f}", f"{r['chain'][1]:.1f}"] for r in d]
    return chart_figure(pg, [a, b], cap, ["库", "阈值 N / P", "P 沟道 µm", "行高 µm", "nand2 µm²", "FO4 ps", "漏电 pW：文件", "仿真", "每位 ps", "每位 µm²"], rows, ident="cells_libs", align="..rrrrrrrr")


@gen("cells_menu")
def cells_menu(pg, pos, kw, cap):
    d = ask("catalogue.py", "bargain.py", "cheapest.cpp")
    svg = chart.hbar_chart([(f"{r['name']}（{r['functions']} 种）", round(r["mean"], 2)) for r in d["few"]], title="拼一个三输入功能平均要多大，用几个最小的与非门来量", w=760)
    rows = [[f"sky130，{r['name']}", str(r["functions"]), f"{r['mean']:.2f}", f"{r['worst']:.1f}"] for r in d["few"]]
    rows += [[f"{ {'ics55': 'ICsprout55', 'ihp': 'IHP SG13G2'}[r['key']] }，全部", str(r["functions"]), f"{r['mean']:.2f}", f"{r['worst']:.1f}"] for r in d["libs"] if r["key"] != "sky130"]
    rows += [[f"{ {'ics55': 'ICsprout55', 'sky130': 'sky130'}[r['key']] }，只留 IHP 也有的", str(r["functions"]), f"{r['mean']:.2f}", f"{r['worst']:.1f}"] for r in d["fair"]]
    return chart_figure(pg, [svg], cap, ["能用的单元", "几种功能", "平均面积", "最大"], rows, ident="cells_menu")
