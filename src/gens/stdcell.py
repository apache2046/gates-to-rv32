"""“综合到标准单元”的生成器：每个数都来自 tools/asic.py、libview.py、lefview.py 的一次真实运行。

正文里对图说的话，在这里顺手核对一遍：数据变了、话不再成立，就报错，不会悄悄留下一句假话。
"""
from __future__ import annotations

import json
import math
from html import escape

import chart
import markup
import runner
from figlib import Fig, tw
from genlib import chart_figure, data_block, gen, table

BASE = ["asic/Makefile", "asic/designs.txt", "asic/rtl/*.sv", "asic/cells/*.sv", "cpu/common/*.sv"]
CORES = ["cpu/tb/synth_top.sv", "cpu/single/*.sv", "cpu/multi/*.sv", "cpu/pipe/*.sv", "cpu/trap/*.sv"]
BIG = ["cpu/sys/rtl/*.sv", "cpu/dual/*.sv", "cpu/ooo/*.sv"]
NAMES = {"sky130": "sky130", "ihp": "IHP SG13G2", "ics55": "ICS55"}


def tool(cmd: str, scope: list[str] | None = None):
    res = runner.run(f"python3 -B ../tools/{cmd} --json", "asic", scope=scope or BASE)
    if res.rc:
        raise RuntimeError(f"{cmd} 返回 {res.rc}\n{res.out[-800:]}")
    return json.loads(res.out[res.out.index("[" if res.out.lstrip()[:1] == "[" else "{"):])


def synth(name: str, opts: str = "", scope: list[str] | None = None) -> dict:
    return tool(f"asic.py synth {name} {opts}".rstrip(), scope or (BASE + CORES if name.startswith("core_") else BASE))


def lib_cell(name: str, pdk: str = "sky130") -> dict:
    return tool(f"libview.py cell {name} tt --pdk {pdk}", ["asic/Makefile"])["cell"]


def expect(ok: bool, text: str) -> None:
    if not ok:
        raise RuntimeError(f"正文的话不再成立：{text}")


def draw(pg, f: Fig, cap: str, ident: str, src: str = "") -> str:
    for w in f.lint():
        pg.warns.append(f"图 {ident}：{w}")
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=ident, src=src)


# ───────────────────────── 自己的 x–y 图：坐标轴可以是对数的，不必从 0 开始 ─────────────────────────
def xy_chart(series: list[tuple[str, list[tuple[float, float, str]]]], *, title: str, xlabel: str, ylabel: str, xr: tuple[float, float], yr: tuple[float, float],
             xt: list[tuple[float, str]], yt: list[tuple[float, str]], xlog=False, ylog=False, lines=True, pw=330, h=330, unit="", names=True, ref: tuple[float, str] | None = None) -> str:
    """series = [(名字, [(x, y, 点旁边的字)])]。悬停能看到每个点的数。"""
    ml, mt, mb = 62, 76, 46
    mr = 20
    w, ph = ml + pw + mr, h - mt - mb
    fx = (lambda v: math.log10(v)) if xlog else (lambda v: v)
    fy = (lambda v: math.log10(v)) if ylog else (lambda v: v)
    X = lambda v: ml + pw * (fx(v) - fx(xr[0])) / (fx(xr[1]) - fx(xr[0]))
    Y = lambda v: mt + ph - ph * (fy(v) - fy(yr[0])) / (fy(yr[1]) - fy(yr[0]))
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">', f'<text class="c-title" x="10" y="18">{escape(title)}</text>']
    lx = 10.0
    for k, (name, _) in enumerate(series if names else []):
        o.append((f'<line class="c-line c-s{k + 1}" x1="{lx:.1f}" y1="38" x2="{lx + 16:.1f}" y2="38"/>' if lines else f'<circle class="c-f{k + 1}" cx="{lx + 8:.1f}" cy="38" r="5"/>')
                 + f'<text class="c-leg" x="{lx + 21:.1f}" y="42">{escape(name)}</text>')
        lx += 21 + tw(name, 12) + 14
    for v, lab in yt:
        o.append(f'<line class="{"c-axis" if v == yr[0] else "c-grid"}" x1="{ml}" y1="{Y(v):.1f}" x2="{ml + pw}" y2="{Y(v):.1f}"/><text class="c-tick" x="{ml - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{escape(lab)}</text>')
    for v, lab in xt:
        o.append(f'<line class="c-grid" x1="{X(v):.1f}" y1="{mt}" x2="{X(v):.1f}" y2="{mt + ph}"/><text class="c-tick" x="{X(v):.1f}" y="{mt + ph + 17}" text-anchor="middle">{escape(lab)}</text>')
    if ref:
        o.append(f'<line class="c-ref" x1="{ml}" y1="{Y(ref[0]):.1f}" x2="{ml + pw}" y2="{Y(ref[0]):.1f}"/><text class="c-lab" x="{ml + 6}" y="{Y(ref[0]) - 6:.1f}">{escape(ref[1])}</text>')
    o.append(f'<text class="c-tick" x="{ml + pw / 2}" y="{h - 6}" text-anchor="middle">{escape(xlabel)}</text><text class="c-tick" x="{ml - 50}" y="{mt - 9}">{escape(ylabel)}</text>')
    taken = [(X(x) - 6, Y(y) - 6, X(x) + 6, Y(y) + 6) for _, pts in series for x, y, _ in pts]
    for k, (name, pts) in enumerate(series):
        if lines:
            o.append(f'<polyline class="c-line c-s{k + 1}" points="{" ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y, _ in pts)}"/>')
    for k, (name, pts) in enumerate(series):
        for x, y, lab in pts:
            px, py = X(x), Y(y)
            o.append(f'<circle class="c-dot c-f{k + 1}" cx="{px:.1f}" cy="{py:.1f}" r="{4 if lines else 5.5}"/>')
            if lab:
                n = tw(lab, 12)
                for tx, ty, an in ((px + 10, py + 4, "start"), (px - 10, py + 4, "end"), (px + 8, py - 10, "start"), (px - 8, py - 10, "end"), (px + 8, py + 19, "start"), (px - 8, py + 19, "end"),
                                   (px, py - 13, "middle"), (px, py + 23, "middle")):
                    a = tx if an == "start" else tx - n if an == "end" else tx - n / 2
                    b = (a, ty - 11, a + n, ty + 3)
                    if b[0] > ml and b[2] < w - 2 and b[1] > mt - 4 and b[3] < mt + ph and not any(b[0] < t[2] and t[0] < b[2] and b[1] < t[3] and t[1] < b[3] for t in taken):
                        break
                taken.append(b)
                o.append(f'<text class="c-lab" x="{tx:.1f}" y="{ty:.1f}" text-anchor="{an}">{escape(lab)}</text>')
            tip = f"{name}{' · ' + lab if lab else ''}：{xlabel} {x:,.0f}，{ylabel} {y:,.0f}" if unit == "" else f"{name}：{unit.format(x=x, y=y)}"
            o.append(f'<circle class="c-hit" cx="{px:.1f}" cy="{py:.1f}" r="12" tabindex="0" data-tip="{escape(tip)}"/>')
    return "".join(o) + "</svg>"


# ───────────────────────── 覆盖：同一张与非图，三份菜单 ─────────────────────────
@gen("stdcell_cover")
def cover(pg, pos, kw, cap):
    rows = tool("asic.py menu cover")
    pick = [next(r for r in rows if r["only"] == o) for o in ("nand2", "nand2 nor2", "")]
    count = lambda r: {c["base"]: c["count"] for c in r["cells"]}
    expect([count(r) for r in pick] == [{"nand2": 3, "inv": 3}, {"nor2": 2, "nand2": 1, "inv": 1}, {"a21oi": 1, "nor2": 1}], f"三种盖法用的单元变了：{[count(r) for r in pick]}")
    f = Fig(860, 406)
    f.text(430, 16, "y = ((a & b) | c) & ~d", 15, "f-ink", mono=True, weight=700)
    heads = ["只有 nand2 和反相器", "再加一种 nor2", "库里的全部单元"]
    w = 272
    for k, r in enumerate(pick):
        x0 = 14 + k * 284
        f.raw(f'<rect x="{x0}" y="38" width="{w}" height="360" rx="10" class="f-paper" stroke-width="1"/>')
        f.text(x0 + w / 2, 56, heads[k], 13.5, "f-ink", weight=700)
        cx = x0 + 32
        n1, n2, n3 = (cx + 34, 246), (cx + 84, 180), (cx + 134, 114)                    # 三个与门：a·b，再和 c，最后和 d
        ends = {"a": (cx + 8, 304), "b": (cx + 60, 304), "c": (cx + 134, 246), "d": (cx + 184, 180), "y": (n3[0], 80)}
        edges = {"a": (ends["a"], n1, False), "b": (ends["b"], n1, False), "12": (n1, n2, True), "c": (ends["c"], n2, True), "23": (n2, n3, True), "d": (ends["d"], n3, True)}
        line, mid = {}, {"y": (n3[0], 91)}
        for name, (a, b, inv) in edges.items():
            dx, dy = b[0] - a[0], b[1] - a[1]
            d = math.hypot(dx, dy)
            ra = 14 if a in (n1, n2) else 9
            p, q = (a[0] + dx * ra / d, a[1] + dy * ra / d), (b[0] - dx * 15 / d, b[1] - dy * 15 / d)
            line[name], mid[name] = (p, q, inv), ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)

        def blob(x, y, ww, hh, role, rot=0.0):                                        # 盖法：先画色块，再画图；(x, y) 是中心
            f.raw(f'<rect x="{x - ww / 2:.1f}" y="{y - hh / 2:.1f}" width="{ww:.1f}" height="{hh:.1f}" rx="{min(ww, hh) / 2:.1f}" class="f-{role}" stroke-width="1.6"'
                  + (f' transform="rotate({rot:.1f} {x:.1f} {y:.1f})"' if rot else "") + "/>")
        for n, role in {0: ((n1, "comb"), (n2, "comb"), (n3, "comb")), 1: ((n1, "comb"), (n2, "ctl"), (n3, "ctl")), 2: ((n3, "ctl"),)}[k]:
            blob(*n, 42, 42, role)
        for name in {0: ("c", "d", "y"), 1: ("12",), 2: ()}[k]:
            blob(*mid[name], 22, 22, "io")
        if k == 2:
            dx, dy = n2[0] - n1[0], n2[1] - n1[1]
            blob((n1[0] + n2[0]) / 2, (n1[1] + n2[1]) / 2, math.hypot(dx, dy) + 46, 50, "mem", math.degrees(math.atan2(dy, dx)))
        f.raw(f'<path d="M{n3[0]},{n3[1] - 15} V80" class="b-none s-ink" stroke-width="1.5"/>')
        for name, (p, q, inv) in line.items():
            f.raw(f'<path d="M{p[0]:.1f},{p[1]:.1f} L{q[0]:.1f},{q[1]:.1f}" class="b-none s-ink" stroke-width="1.5"/>')
            if inv:
                f.raw(f'<circle cx="{mid[name][0]:.1f}" cy="{mid[name][1]:.1f}" r="4.4" class="f-paper" stroke-width="1.6" style="stroke:var(--hot)"/>')
        for n in (n1, n2, n3):
            f.raw(f'<circle cx="{n[0]}" cy="{n[1]}" r="14" class="f-paper" stroke-width="1.7"/>')
            f.text(n[0], n[1], "与", 12.5, "f-ink", weight=700, over=True)
        for name, (x, y) in ends.items():
            f.text(x + (17 if name == "y" else 0), y + (1 if name == "y" else 4), name, 13, "f-ink", mono=True, weight=700, over=True)
        what = "，".join(f"{c['base']} × {c['count']}" for c in sorted(r["cells"], key=lambda c: (c["base"] == "inv", c["base"])))
        f.text(x0 + w / 2, 340, what, 12.5, "f-ink", weight=650)
        f.text(x0 + w / 2, 361, f"面积 {r['area']:.2f} µm²", 13.5, "f-ink", weight=700)
        f.text(x0 + w / 2, 382, f"最慢 {r['delay_ps']:.0f} ps", 12, "f-ink2")
    return draw(pg, f, cap, "stdcell_cover", "make menu TOP=cover")


# ───────────────────────── 缓冲器什么时候划算 ─────────────────────────
def lookup(t: dict, slew: float, load: float) -> float:
    xs, ys, v = t["idx1"], t["idx2"], t["rows"]
    seg = lambda q, x: max(0, min(sum(1 for k in q if k <= x) - 1, len(q) - 2))
    i, j = seg(xs, slew), seg(ys, load)
    a, b = (load - ys[j]) / (ys[j + 1] - ys[j]), (slew - xs[i]) / (xs[i + 1] - xs[i])
    row = [v[k][j] * (1 - a) + v[k][j + 1] * a for k in (i, i + 1)]
    return row[0] * (1 - b) + row[1] * b


@gen("stdcell_buffer")
def buffer(pg, pos, kw, cap):
    """一个 nand2_1 带 N 个 nand2_1 的 A 脚：直接带；中间插一个 buf_4；自己换成 nand2_4。延迟取上升，全部查表。"""
    cells = {n: lib_cell(n) for n in ("nand2_1", "nand2_4", "buf_4")}
    arc = lambda n: next(a for a in cells[n]["arcs"] if "cell_rise" in a["tables"])["tables"]
    cin = {n: next(p["capacitance"] for p in cells[n]["pins"] if p["direction"] == "input") for n in cells}
    slew, ns = 0.05, [1, 5, 10, 20, 30, 40, 50, 60]

    def gate(n, s, load):
        return lookup(arc(n)["cell_rise"], s, load) * 1000, lookup(arc(n)["rise_transition"], s, load)
    direct = [gate("nand2_1", slew, k * cin["nand2_1"])[0] for k in ns]
    big = [gate("nand2_4", slew, k * cin["nand2_1"])[0] for k in ns]
    first, s1 = gate("nand2_1", slew, cin["buf_4"])
    buffered = [first + gate("buf_4", s1, k * cin["nand2_1"])[0] for k in ns]
    expect(abs(direct[2] / buffered[2] - 1) < 0.03 and direct[1] < buffered[1] and direct[3] > 1.3 * buffered[3] and 2.1 < direct[-1] / buffered[-1] < 2.4,
           f"10 个打平，再多插缓冲划算，60 个时慢一倍多：{direct} {buffered}")
    svg = chart.line_chart([("直接带", direct), ("中间插一个 buf_4", buffered), ("自己换成 nand2_4", big)], [str(k) for k in ns], title="从输入变化到最后一级看到它，要多少皮秒", xlabel="带几个 nand2_1 的输入脚", unit=" ps", pw=430, h=300)
    rows = [[str(k), f"{1000 * k * cin['nand2_1']:.0f}", f"{a:.0f}", f"{b:.0f}", f"{c:.0f}"] for k, a, b, c in zip(ns, direct, buffered, big)]
    return chart_figure(pg, [svg], cap, ["几个", "负载 fF", "直接带", "插 buf_4", "换 nand2_4"], rows, ident="stdcell_buffer", align="rrrrr", src="sky130 库文件，没有算连线")


# ───────────────────────── 面积花在哪：树图 ─────────────────────────
def squarify(items: list[tuple[object, float]], x: float, y: float, w: float, h: float) -> list[tuple[object, float, float, float, float]]:
    """把矩形按面积切给各项，尽量切得方正。"""
    out, items = [], [i for i in items if i[1] > 0]
    total = sum(v for _, v in items)
    while items:
        side, scale = min(w, h), w * h / total
        row, best = [], None
        for n in range(1, len(items) + 1):
            s = sum(v for _, v in items[:n]) * scale
            worst = max(max(side * side * v * scale / (s * s), s * s / (side * side * v * scale)) for _, v in items[:n])
            if best is not None and worst > best:
                break
            row, best = items[:n], worst
        s = sum(v for _, v in row)
        t = s * scale / side
        p = 0.0
        for key, v in row:
            q = side * v / s
            out.append((key, x, y + p, t, q) if w >= h else (key, x + p, y, q, t))
            p += q
        if w >= h:
            x, w = x + t, w - t
        else:
            y, h = y + t, h - t
        total -= s
        items = items[len(row):]
    return out


@gen("stdcell_tree")
def tree(pg, pos, kw, cap):
    s = tool("asic.py tree core_trap", BASE + CORES)
    dut = s["tree"]["kids"][0]
    label = {"regfile": ("寄存器堆", "u_regs"), "csr": ("CSR 和中断", "u_csr"), "alu": ("ALU", "u_alu"), "decoder": ("译码器", "u_dec"), "lsu": ("访存对齐", "u_lsu")}
    items = [((*label.get(k["module"], (k["module"], k["inst"])), k["seq"]), k["area"]) for k in dut["kids"]] + [(("流水线寄存器、\nforwarding、PC", "core_trap 自己的", dut["own_seq"]), dut["own"])]
    items.sort(key=lambda i: -i[1])
    total = sum(v for _, v in items)
    share = {k[1]: v / total for k, v in items}
    expect(0.43 < share["u_regs"] < 0.5, f"寄存器堆占将近一半：{share}")
    f = Fig(860, 424)
    tiny = {"u_lsu": "访存\n对齐", "u_dec": "译码"}
    for (name, inst, seq), x, y, w, h in squarify(items, 8, 30, 844, 356):
        a = next(v for k, v in items if k[1] == inst)
        x, y, w, h = x + 1.5, y + 1.5, w - 3, h - 3
        cut, wide = seq / a, w >= h
        first = (x, y, w * cut, h) if wide else (x, y, w, h * cut)
        rest = (x + w * cut, y, w * (1 - cut), h) if wide else (x, y + h * cut, w, h * (1 - cut))
        for (px, py, pw, ph), role in ((first, "seq"), (rest, "comb")):
            if pw > 0.5 and ph > 0.5:
                f.raw(f'<rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" class="f-{role}" stroke-width="1"/>')
        f.raw(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" class="b-none s-ink" stroke-width="1.6"><title>{escape(inst)}：{a:,.0f} µm²，{100 * a / total:.1f}%，其中触发器 {100 * cut:.0f}%</title></rect>')
        px, py, pw, ph = max((first, rest), key=lambda q: q[2] * q[3])                 # 字写在大的那一半里，不压着分界线
        if pw > 74 and ph > 52:
            big, lines = w > 200, name.count("\n") + 1
            f.text(px + pw / 2, py + ph / 2 - 20 - 8 * (lines - 1), name, 16 if big else 13, "f-ink", weight=700)
            f.text(px + pw / 2, py + ph / 2 + 4 + 5 * (lines - 1), f"{a:,.0f} µm²", 13.5 if big else 11.5, "f-ink")
            f.text(px + pw / 2, py + ph / 2 + 24 + 5 * (lines - 1), f"{100 * a / total:.0f}%", 13.5 if big else 11.5, "f-ink", weight=650)
            if big:
                f.text(first[0] + first[2] / 2, first[1] + first[3] - 15, f"触发器 {100 * cut:.0f}%", 12, "t-seq", weight=650)
                f.text(rest[0] + rest[2] / 2, rest[1] + rest[3] - 15, f"组合逻辑 {100 * (1 - cut):.0f}%", 12, "t-comb", weight=650)
        elif inst in tiny:
            f.text(x + w / 2, y + h / 2, tiny[inst], 11, "f-ink", weight=650)
    f.text(8, 14, f"core_trap，sky130：一共 {total:,.0f} µm²（保留层次综合）", 13, "f-ink", anchor="start", weight=700)
    for x, role, t in ((290, "seq", "触发器"), (380, "comb", "组合逻辑")):
        f.raw(f'<rect x="{x}" y="399" width="15" height="15" rx="3" class="f-{role}" stroke-width="1"/>')
        f.text(x + 22, 407, t, 12.5, "f-ink2", anchor="start")
    f.text(486, 407, "每一块的大小，就是它占的面积", 12.5, "f-ink2", anchor="start")
    return draw(pg, f, cap, "stdcell_tree", "make tree TOP=core_trap")


# ───────────────────────── 各处理器 ─────────────────────────
ALL = ["core_single", "core_multi", "core_pipe", "core_trap", "core_sys", "core_dual", "core_ooo"]


@gen("stdcell_cores")
def cores(pg, pos, kw, cap):
    rows = tool("asic.py compare " + " ".join(ALL), BASE + CORES + BIG)
    have = [r for r in rows if "area" in r]
    by = {r["name"]: r for r in have}
    expect(by["core_multi"]["area"] < by["core_single"]["area"] < by["core_pipe"]["area"] < by["core_trap"]["area"], "多周期最小，往后越来越大")
    svg = chart.stack_hbar([(r["note"], [r["seq_area"] / 1000, (r["area"] - r["seq_area"]) / 1000]) for r in have], ["触发器", "组合逻辑"], title="标准单元的面积（千 µm²），不含 cache 之类的大存储器", w=760, digits=1)
    out = []
    for r in rows:
        name = f"<code>{escape(r['name'])}</code>"
        if "area" not in r:
            out.append([name, escape(r["note"]), "还没有" if r.get("missing") else "综合不过", "", "", "", "", ""])
            continue
        out.append([name, escape(r["note"]), f"{r['n_cells']:,}", f"{r['n_seq']:,}", f"{r['area']:,.0f}", f"{r['kge']:.1f}", f"{r['mem_bits'] / 1024:.0f} Kbit" if r["mem_bits"] else "–", f"{r['fmax_mhz']:.0f}"])
    return chart_figure(pg, [svg], cap, ["设计", "是什么", "标准单元", "触发器", "面积 µm²", "千门当量", "另有存储器", "估计 MHz"], out, ident="stdcell_cores", align="..rrrrrr", src="make table")


# ───────────────────────── 一个寄存器带几样东西 ─────────────────────────
@gen("stdcell_regs")
def regs(pg, pos, kw, cap):
    names = [("reg_plain", "什么都不带"), ("reg_arst", "异步复位"), ("reg_srst", "同步复位"), ("reg_en", "使能"), ("reg_en_srst", "使能 + 同步复位"), ("reg_en_arst", "使能 + 异步复位")]
    rows = {r["name"]: r for r in tool("asic.py compare " + " ".join(n for n, _ in names))}
    icg = synth("reg_en", "--icg")
    per = [(t, rows[n]["area"] / 32) for n, t in names] + [("使能，32 位共用一个时钟门控", icg["area"] / 32)]
    base = per[0][1]
    expect(round(base, 2) == 20.02 and per[3][1] / base > 1.5 and per[6][1] / base < 1.2, f"使能贵一半多，共用时钟门控以后不到两成：{per}")
    svg = chart.hbar_chart([(t, round(v, 1)) for t, v in per], title="32 位寄存器，平均每一位的面积（µm²）", w=680)
    return chart_figure(pg, [svg], cap, ["写法", "每一位 µm²", "比什么都不带多"], [[escape(t), f"{v:.2f}", f"{100 * (v / base - 1):+.0f}%" if v != base else "–"] for t, v in per], ident="stdcell_regs", src="sky130 综合")


# ───────────────────────── ALU 的面积和延迟 ─────────────────────────
@gen("stdcell_ppa")
def ppa(pg, pos, kw, cap):
    pt = lambda opts, lab: (lambda s: (s["area"], s["delay_ps"], lab))(synth("alu", opts))
    menu = [(r["area"], r["delay_ps"], {"nand2": "只有与非门", "nand2 nor2": "加或非门"}.get(r["only"], "")) for r in tool("asic.py menu alu") if r["only"]]
    small = [pt("", "原样"), pt("--adder ks", "Kogge-Stone"), pt("--adder sklansky", ""), pt("--adder han-carlson", "")]
    fast = [pt("--recipe speed", "原样"), pt("--recipe speed --adder ks", "Kogge-Stone"), pt("--recipe speed --adder sklansky", "Sklansky"), pt("--recipe speed --adder han-carlson", ""),
            pt("--recipe speed --target 3000", "目标 3 ns"), pt("--recipe speed --target 6000", "目标 6 ns")]
    a, b = small[0], fast[0]
    ks, slow, st = fast[1], fast[5], synth("alu", "--recipe speed")["steps"]
    expect((round(a[0]), round(a[1] / 1000, 1), round(b[0]), round(b[1] / 1000, 2)) == (5295, 8.0, 6705, 1.83) and round(100 * (b[0] / a[0] - 1)) == 27 and a[1] / b[1] > 4,
           f"5,295 µm²、8.0 ns 对 6,705 µm²、1.83 ns，多 27% 的面积，快四倍多：{a} {b}")
    expect(0.10 < 1 - ks[1] / b[1] < 0.19 and 0.18 < ks[0] / b[0] - 1 < 0.24 and round(b[0] - slow[0]) == 475 and (st[0]["lev"], st[1]["lev"]) == (36, 21),
           f"Kogge-Stone 再快一成多、面积再加两成；目标 6 ns 还回 475 µm²；36 级压到 21 级：{ks} {slow} {st[:2]}")
    svg = xy_chart([("图省面积的配方", small), ("图快的配方", fast), ("只许用少数几种单元", menu)], title="同一份 ALU，十四种综合结果", xlabel="面积（µm²）", ylabel="最慢的路径（ps）", lines=False, pw=620, h=412,
                   xr=(5000, 8500), yr=(0, 9000), xt=[(v, f"{v:,}") for v in range(5000, 8501, 500)], yt=[(v, f"{v:,}") for v in range(0, 9001, 1500)])
    names = ["图省面积"] * 4 + ["图快"] * 6 + ["少数几种单元"] * 4
    what = ["原样", "Kogge-Stone 加法器", "Sklansky 加法器", "Han-Carlson 加法器", "原样", "Kogge-Stone 加法器", "Sklansky 加法器", "Han-Carlson 加法器", "原样，目标 3 ns", "原样，目标 6 ns",
            "nand2", "nand2 nor2", "再加 xor2 xnor2", "再加 a21oi o21ai a22oi mux2"]
    rows = [[n, escape(t), f"{x:,.0f}", f"{y:,.0f}"] for n, t, (x, y, _) in zip(names, what, small + fast + menu)]
    return chart_figure(pg, [svg], cap, ["配方", "设置", "面积 µm²", "延迟 ps"], rows, ident="stdcell_ppa", align="..rr", src="sky130 综合")


# ───────────────────────── 存储器 ─────────────────────────
KB = [(512, "64 B"), (1024, "128 B"), (2048, "256 B"), (4096, "512 B"), (8192, "1 KiB"), (16384, "2 KiB")]


def mem_series(pdk: str):
    rows = tool(f"asic.py memcost --pdk {pdk}")
    ways: dict[str, list] = {}
    for r in rows:
        ways.setdefault(r["way"], []).append((r["bits"], r["area"]))
    macros = [(m["bits"], m["area"], m) for m in tool(f"asic.py sram --pdk {pdk}", ["asic/Makefile"]) if m["rw"] == 1]
    return ways, macros


def frontier(ms: list, lo: float, hi: float) -> list:
    """同样的容量，或者更小，只留面积最小的宏。"""
    out: list = []
    for b, a, m in sorted(ms, key=lambda t: (t[0], t[1])):
        if lo <= b <= hi and (not out or b > out[-1][0]):
            out.append((b, a, m))
    return out


@gen("stdcell_mem")
def mem(pg, pos, kw, cap):
    charts, rows = [], []
    for pdk in ("sky130", "ihp"):
        ways, macros = mem_series(pdk)
        fr = frontier(macros, 512, 16384 if pdk == "sky130" else 16384)
        ser = [(n.replace("触发器 + 时钟门控", "加时钟门控"), [(b, a, "") for b, a in ways[n]]) for n in ("触发器", "触发器 + 时钟门控", "锁存器")] + [("SRAM 硬宏", [(b, a, "") for b, a, _ in fr])]
        charts.append(xy_chart(ser, title=NAMES[pdk], xlabel="容量", ylabel="面积（µm²）", xlog=True, ylog=True, pw=296, h=362, xr=(480, 17500), yr=(8000, 1000000), xt=KB,
                               yt=[(10000, "1 万"), (30000, "3 万"), (100000, "10 万"), (300000, "30 万"), (1000000, "100 万")], unit="{x:,.0f} 位，{y:,.0f} µm²"))
        for b in (512, 1024, 2048, 4096, 8192):
            at = lambda n: dict(ways[n])[b]
            best = next(((a, m) for bb, a, m in fr if bb == b), None)
            rows.append([NAMES[pdk], dict(KB)[b], *[f"{at(n):,.0f}（{at(n) / b:.1f}）" for n in ways], f"{best[0]:,.0f}（{best[0] / b:.1f}）" if best else "–"])
        if pdk == "sky130":
            k = dict(ways["触发器"])[8192]
            lat = dict(ways["锁存器"])[8192]
            mac = next(a for b, a, _ in fr if b == 8192)
            expect(0.9 < lat / mac < 1.1 and k / mac > 1.4, f"1 KiB 时锁存器和 OpenRAM 的宏差不多大，触发器是它的一倍半以上：{k} {lat} {mac}")
            gated = dict(ways["触发器 + 时钟门控"])[8192]
            expect([round(v / 8192) for v in (k, gated, lat)] == [40, 28, 23], f"每位 40、28、23 µm²：{k} {gated} {lat}")
            (b1, a1, _), (b2, a2, _) = sorted(macros)[0], sorted(macros)[-1]
            fixed = a1 - (a2 - a1) / (b2 - b1) * b1
            expect(96500 < fixed < 97500 and fixed > synth("core_trap")["area"], f"两个宏推出来的外围约 97,000 µm²，比整颗 core_trap 大：{fixed}")
        else:
            lat, mac = dict(ways["锁存器"])[8192], next(a for b, a, _ in fr if b == 8192)
            top = min(a / b for b, a, _ in macros)
            expect(lat / mac > 7 and round(top, 1) == 3.6 and len(tool("asic.py sram --pdk ihp", ["asic/Makefile"])) == 30, f"IHP 有三十种宏，1 KiB 的不到锁存器的七分之一，最省的每位 3.6 µm²：{lat} {mac} {top}")
    return chart_figure(pg, charts, cap, ["工艺", "容量", "触发器 µm²（每位）", "加时钟门控", "锁存器", "SRAM 硬宏"], rows, ident="stdcell_mem", align="..rrrr", src="综合结果；宏的数字来自 LEF 和数据手册")


@gen("stdcell_memdata")
def memdata(pg, pos, kw, cap):
    """给部件 memcost 用：三种做法的实测点，加上全部单口宏。"""
    out = {}
    ref = synth("core_trap")["area"]
    for pdk in ("sky130", "ihp"):
        ways, macros = mem_series(pdk)
        out[pdk] = {"name": NAMES[pdk], "ways": [{"name": n, "pts": [[b // 32, round(a)] for b, a in p]} for n, p in ways.items()],
                    "macros": [{"name": m["name"], "words": m["words"], "width": m["width"], "area": round(a)} for _, a, m in macros if m["width"] <= 32 and 32 % m["width"] == 0]}
    out["sky130"]["core"] = round(ref)
    out["ihp"]["core"] = round(synth("core_trap", "--pdk ihp")["area"])
    return data_block("memcost-data", out)


# ───────────────────────── 寄存器堆 ─────────────────────────
@gen("stdcell_rf")
def rf(pg, pos, kw, cap):
    kinds = [("触发器", "regfile", ""), ("触发器 + 时钟门控", "regfile", "--icg"), ("锁存器", "regfile_latch", "")]
    val = {(p, n): synth(d, f"{o} --pdk {p}".strip()) for p in ("sky130", "ihp") for n, d, o in kinds}
    a, b, c = (val["sky130", n] for n, _, _ in kinds)
    # 一个周期两读一写：两种宏都要两份，每份供一个读口（sky130 是一个读写口加一个只读口，IHP 是两个读写口）
    macro = {p: min((m for m in tool(f"asic.py sram --pdk {p}", ["asic/Makefile"]) if m["words"] >= 32 and m["width"] == 32 and m["rw"] + m["r"] == 2), key=lambda m: m["area"]) for p in ("sky130", "ihp")}
    two = {p: 2 * m["area"] for p, m in macro.items()}
    expect(round(100 * (1 - b["area"] / a["area"])) == 23 and 0.65 < c["area"] / a["area"] < 0.67, f"省 23%，一共省三分之一：{a['area']} {b['area']} {c['area']}")
    expect(two["sky130"] > 7 * a["area"] and 1.0 < two["ihp"] / val["ihp", "触发器"]["area"] < 1.1 and [round(x) for x in (two["ihp"], val["ihp", "触发器"]["area"], val["ihp", "锁存器"]["area"])] == [105242, 99594, 61503],
           f"两块宏在两个工艺上都比触发器版大：{two} {val['ihp', '触发器']['area']} {val['ihp', '锁存器']['area']}")
    parts = lambda s: [s["seq_area"] / 1000, (s["area"] - s["seq_area"]) / 1000]
    svg = chart.stack_hbar([(n, parts(val["sky130", n])) for n, _, _ in kinds], ["存储和时钟门控", "其余：写入的二选一、译码、读出的选择树"], title="sky130，32 × 32 位，2 读 1 写（千 µm²）", w=700, digits=1)
    pct = lambda p, x: f"{x:,.0f}（{100 * (x / val[p, '触发器']['area'] - 1):+.0f}%）"
    what = lambda s: "，".join(f"{f['cell']} × {f['count']:,}" for f in s["flops"])
    out = [[escape(n), f"{a['area']:,.0f}" if k == 0 else pct("sky130", val["sky130", n]["area"]), f"{val['ihp', n]['area']:,.0f}" if k == 0 else pct("ihp", val["ihp", n]["area"]), escape(what(val["sky130", n]))] for k, (n, _, _) in enumerate(kinds)]
    out.append(["SRAM 宏，两块拼出 2 读 1 写", pct("sky130", two["sky130"]), pct("ihp", two["ihp"]), escape(f"sky130 的 {macro['sky130']['words']} × 32 位，IHP 的 {macro['ihp']['words']} × 32 位")])
    return chart_figure(pg, [svg], cap, ["用什么存", "sky130 µm²", "IHP µm²", "时序单元（sky130）"], out, ident="stdcell_rf", align=".rr.", src="综合结果；宏的数字来自 LEF 和数据手册")


@gen("stdcell_ports")
def ports(pg, pos, kw, cap):
    rows = tool("asic.py ports")
    base = next(r for r in rows if (r["r"], r["w"]) == (2, 1))
    last = rows[-1]
    expect((last["r"], last["w"]) == (8, 4) and last["area"] / base["area"] > 2.5 and len({r["store"] for r in rows}) == 1, f"8 读 4 写要两倍半以上，存储本身不变：{rows}")
    svg = chart.stack_hbar([(f"{r['r']} 读 {r['w']} 写", [r["store"] / 1000, (r["area"] - r["store"]) / 1000]) for r in rows], ["1024 个触发器", "端口：译码、写入的选择、读出的选择树"], title="32 × 32 位寄存器堆的面积（千 µm²）", w=700, digits=1)
    out = [[f"{r['r']} 读 {r['w']} 写", f"{r['store']:,.0f}", f"{r['area'] - r['store']:,.0f}", f"{r['area']:,.0f}", f"{r['area'] / base['area']:.2f}"] for r in rows]
    return chart_figure(pg, [svg], cap, ["端口", "触发器 µm²", "其余 µm²", "合计 µm²", "是 2 读 1 写的几倍"], out, ident="stdcell_ports", src="sky130 综合")


# ───────────────────────── 工艺角 ─────────────────────────
@gen("stdcell_corners")
def corners(pg, pos, kw, cap):
    scope = BASE + CORES
    a, b = tool("asic.py corners core_trap", scope), tool("asic.py corners core_trap --recipe speed", scope)
    expect(2.8 < a["ff"]["mhz"] / a["ss"]["mhz"] < 3.8 and a["ss"]["mhz"] > 50, f"最快是最慢的三倍多，慢角刚过 50 MHz：{a}")
    svg = chart.group_col(["慢 ss", "典型 tt", "快 ff"], [("图省面积的网表", [a[c]["mhz"] for c in ("ss", "tt", "ff")]), ("图快的网表", [b[c]["mhz"] for c in ("ss", "tt", "ff")])],
                          title="core_trap 估计能跑多少 MHz", unit=" MHz", pw=470, digits=0, ref=(50, "R5：50 MHz"))
    rows = [[t, f"{a[c]['need_ps'] / 1000:.2f}", f"{a[c]['mhz']:.0f}", f"{b[c]['need_ps'] / 1000:.2f}", f"{b[c]['mhz']:.0f}"] for c, t in (("ss", "慢 ss：1.60 V，100 °C"), ("tt", "典型 tt：1.80 V，25 °C"), ("ff", "快 ff：1.95 V，−40 °C"))]
    return chart_figure(pg, [svg], cap, ["工艺角", "省面积：最慢 ns", "MHz", "图快：最慢 ns", "MHz"], rows, ident="stdcell_corners", src="make allcorners TOP=core_trap")


# ───────────────────────── 三个工艺 ─────────────────────────
KINDS = [("反相器", "inv_1", "inv_1", "INVX1"), ("与非", "nand2_1", "nand2_1", "NAND2X1"), ("或非", "nor2_1", "nor2_1", "NOR2X1"), ("异或", "xor2_1", "xor2_1", "XOR2X1"), ("二选一", "mux2_1", "mux2_1", "MX2X1"),
         ("D 触发器", "dfxtp_1", "dfrbpq_1", "DFFQX1")]


@gen("stdcell_cells")
def cells(pg, pos, kw, cap):
    pdks = ("sky130", "ihp", "ics55")
    lef = {(p, t): tool(f"lefview.py lef {names[i]} --pdk {p}", ["asic/Makefile"])["size"] for t, *names in KINDS for i, p in enumerate(pdks)}
    area = {(p, t): lib_cell(names[i], p)["area"] for t, *names in KINDS for i, p in enumerate(pdks)}
    s = 17.0
    f = Fig(860, 268)
    y, ratios = 22, []
    for p, title in (("sky130", "sky130\n130 nm"), ("ihp", "IHP\n130 nm"), ("ics55", "ICS55\n55 nm")):
        h = max(lef[p, t][1] for t, *_ in KINDS) * s
        f.text(44, y + h / 2, title, 12.5, "f-ink", weight=700)
        x = 100.0
        for t, *names in KINDS:
            w, hh = lef[p, t]
            wid = max(lef[q, t][0] for q in pdks) * s
            cx = x + wid / 2
            f.raw(f'<rect x="{cx - w * s / 2:.1f}" y="{y + (h - hh * s) / 2:.1f}" width="{w * s:.1f}" height="{hh * s:.1f}" rx="2" class="f-{"seq" if t == "D 触发器" else "comb"}" stroke-width="1.3"><title>{escape(names[pdks.index(p)])}：{w:g} × {hh:g} µm</title></rect>')
            if p == "ics55":
                f.text(cx, 256, t, 12, "f-ink2")
            x += wid + 34
        f.text(836, y + h / 2, f"高\n{lef[p, '与非'][1]:g} µm", 11.5, "f-ink2")
        y += h + 24
    rows = []
    for t, *names in KINDS:
        a = [area[p, t] for p in pdks]
        ratios.append(a[0] / a[2])
        rows.append([escape(t), *[f"{v:.2f}" for v in a], f"{a[0] / a[2]:.1f} 倍"])
    expect(2.1 < min(ratios) < 2.4 and 3.3 < max(ratios) < 3.6, f"sky130 的单元是 ICS55 的两倍多到三倍半：{ratios}")
    # 量一把尺子
    f.raw(f'<path d="M100,14 h{5 * s} m0,-4 v8 m{-5 * s},-8 v8" class="b-none s-ink" stroke-width="1.4"/>')
    f.text(100 + 5 * s + 10, 14, "5 µm", 11.5, "f-ink", anchor="start", weight=650)
    return draw(pg, f, cap, "stdcell_cells", "三个库的 LEF，按比例") + '<details class="datatable"><summary>这张图的数据表（面积，µm²）</summary>' + table(["", "sky130", "IHP", "ICS55", "sky130 ÷ ICS55"], rows, ".rrrr") + "</details>"


@gen("stdcell_names")
def names(pg, pos, kw, cap):
    """名字里的数字，和真的量得到的几个尺寸。"""
    pdks, nand = ("sky130", "ihp", "ics55"), {"sky130": "nand2_1", "ihp": "nand2_1", "ics55": "NAND2X1"}
    mk = ["asic/Makefile"]
    lef = {p: tool(f"lefview.py lef {nand[p]} --pdk {p}", mk) for p in pdks}
    flop = {"sky130": "dfxtp_1", "ihp": "dfrbpq_1", "ics55": "DFFQX1"}
    count = {p: tool(f"lefview.py spice {flop[p]} --pdk {p}", mk)["totals"]["devices"] for p in pdks}
    tcq = {p: 1000 * next(m for m in tool(f"libview.py corners {flop[p]} --pdk {p}", mk)["metrics"] if m["key"] == "clk_to_q_rise")["values"][0] for p in pdks}
    expect(count == {"sky130": 24, "ihp": 32, "ics55": 24} and [round(tcq[p]) for p in pdks] == [335, 210, 112], f"触发器 24、32、24 个管子，335、210、112 ps：{count} {tcq}")
    length = {p: {d["l_um"] for d in tool(f"lefview.py spice {nand[p]} --pdk {p}", mk)["devices"]} for p in pdks}
    tech = {p: tool(f"lefview.py tech --pdk {p}", mk) for p in ("ihp", "ics55")}
    site = {"sky130": (0.46, lef["sky130"]["size"][1]), **{p: (tech[p]["sites"][0]["width"], tech[p]["sites"][0]["height"]) for p in tech}}
    pitch = {p: tech[p]["routing_layers"][0]["pitch"] for p in tech}
    area = {p: lef[p]["size"][0] * lef[p]["size"][1] for p in pdks}
    wide = {p: lef[p]["size"][0] / site[p][0] for p in pdks}
    tall = {p: site[p][1] / pitch[p] for p in tech}
    near = lambda a, b: abs(a - b) < 1e-6
    expect(near(wide["ihp"], 4) and near(wide["ics55"], 4) and near(tall["ihp"], 9) and near(tall["ics55"], 9) and abs(area["ihp"] / area["ics55"] - 5.04) < 0.005,
           f"IHP 和 ICS55 的与非门都是 4 格宽、9 条走线高，面积差 5.04 倍：{wide} {tall} {area}")
    expect(length == {"sky130": {0.15}, "ihp": {0.13}, "ics55": {0.06}} and near(wide["sky130"], 3), f"沟道长度 0.15、0.13、0.06，sky130 的与非门 3 格宽：{length} {wide}")
    rows = [["名字里的数字", "130 nm", "130 nm", "55 nm"], ["晶体管的沟道长度", "150 nm", "130 nm", "60 nm（图纸），54 nm（硅片）"],
            ["第一层金属的走线间距", "–", *[f"{pitch[p] * 1000:.0f} nm" for p in ("ihp", "ics55")]],
            ["单元格：宽 × 高", *[f"{site[p][0]:g} × {site[p][1]:g} µm" for p in pdks]], ["一行有多高，按走线数", "–", *[f"{tall[p]:.0f} 条" for p in ("ihp", "ics55")]],
            ["最小的与非门占几格", *[f"{wide[p]:.0f} 格" for p in pdks]], ["最小的与非门的面积", *[f"{area[p]:.2f} µm²" for p in pdks]],
            ["最小的 D 触发器里的晶体管", "24 个", "32 个（带复位）", "24 个"], ["它的时钟到输出（典型，带两个小门）", *[f"{tcq[p]:.0f} ps" for p in pdks]]]
    return table(["", "<code>sky130</code>", "<code>ihp</code>", "<code>ics55</code>"], [[escape(c) for c in r] for r in rows], ".rrr")


@gen("stdcell_pdks")
def pdks(pg, pos, kw, cap):
    order = [("sky130", "sky130（130 nm）"), ("ihp", "IHP（130 nm）"), ("ics55", "ICS55（55 nm）")]
    get = {(d, p, r): synth(d, f"--pdk {p}" + (" --recipe speed" if r == "speed" else "")) for d in ("alu", "core_trap") for p, _ in order for r in ("area", "speed")}
    core = {p: get["core_trap", p, "area"] for p, _ in order}
    fast = {p: get["core_trap", p, "speed"] for p, _ in order}
    r = core["sky130"]["area"] / core["ics55"]["area"]
    expect(2.5 < r < 3.2 and core["ihp"]["area"] > 1.8 * core["sky130"]["area"] and max(c["kge"] for c in core.values()) / min(c["kge"] for c in core.values()) < 1.2,
           f"µm² 差几倍，门当量差不到两成：{[(p, round(c['area']), round(c['kge'], 1)) for p, c in core.items()]}")
    expect(2.3 < fast["ics55"]["fmax_mhz"] / fast["sky130"]["fmax_mhz"] < 2.7 and fast["ihp"]["fmax_mhz"] > fast["sky130"]["fmax_mhz"], f"ICS55 的频率是 sky130 的两倍半，IHP 也更快：{[(p, round(c['fmax_mhz'])) for p, c in fast.items()]}")
    charts = [chart.hbar_chart([(t, round(core[p]["area"] / 1000, 1)) for p, t in order], title="core_trap 的面积（千 µm²）", w=380, label_w=122),
              chart.hbar_chart([(t, round(core[p]["kge"], 1)) for p, t in order], title="折成千门当量", w=380, label_w=122, series=3),
              chart.hbar_chart([(t, round(fast[p]["fmax_mhz"])) for p, t in order], title="图快的网表，典型工艺角（MHz）", w=380, label_w=122, series=2)]
    rows = []
    for d, name in (("alu", "ALU"), ("core_trap", "core_trap")):
        for p, t in order:
            a, b = get[d, p, "area"], get[d, p, "speed"]
            rows.append([name, escape(t), f"{a['area']:,.0f}", f"{a['kge']:.1f}", f"{a['delay_ps'] / 1000 if d == 'alu' else a['period_ps'] / 1000:.2f}", f"{b['area']:,.0f}", f"{b['delay_ps'] / 1000 if d == 'alu' else b['period_ps'] / 1000:.2f}"])
    return chart_figure(pg, charts, cap, ["设计", "工艺", "省面积：µm²", "千门当量", "最慢 ns", "图快：µm²", "最慢 ns"], rows, ident="stdcell_pdks", align="..rrrrr", src="三个库各综合两遍")
