"""Generated fragments of chapter 17 (standard cells, corners, synthesis to sky130).  Imported at the end of gens.py.

Every number comes from the sky130 library files or from a Yosys run, through tools/libview.py, tools/lefview.py and
tools/asicsum.py, run in asic/ like the lab commands (and cached the same way)."""
from __future__ import annotations

import json
import re
from html import escape

import chart
import markup
import runner
from reg import gen
from gens import html_table

ASIC = "asic"


def _json(cmd: str, what: str):
    res = runner.run(cmd, ASIC, timeout=3600)
    try:
        return json.loads(res.out[min(i for i in (res.out.find("{"), res.out.find("[")) if i >= 0):]), ""
    except ValueError:
        return None, f"{what}：{cmd} 没有给出 JSON\n{res.out[-500:]}"


def _lef(name: str, pdk: str = "sky130"):
    return _json(f"python3 -B ../tools/lefview.py lef {name} --pdk {pdk} --json", f"LEF {name}")


def _lib(name: str, corner: str = "tt", pdk: str = "sky130"):
    return _json(f"python3 -B ../tools/libview.py cell {name} {corner} --pdk {pdk} --json", f"Liberty {name}")


def _spice(name: str, pdk: str = "sky130"):
    return _json(f"python3 -B ../tools/lefview.py spice {name} --pdk {pdk} --json", f"SPICE {name}")


def _interp(t: dict, x: float, y: float) -> float:
    """Bilinear interpolation in a Liberty lookup table (what the timing tools do between the table points)."""
    xs, ys, v = t["idx1"], t["idx2"], t["rows"]

    def seg(axis, q):
        for k in range(len(axis) - 1):
            if q <= axis[k + 1] or k == len(axis) - 2:
                return k, (q - axis[k]) / (axis[k + 1] - axis[k])
        return 0, 0.0
    i, fx = seg(xs, x)
    j, fy = seg(ys, y)
    a = v[i][j] * (1 - fy) + v[i][j + 1] * fy
    b = v[i + 1][j] * (1 - fy) + v[i + 1][j + 1] * fy
    return a * (1 - fx) + b * fx


# ───────────────────────── one cell's layout abstract (LEF), to scale ─────────────────────────
ROLE = {"input": "comb", "output": "seq", "clock": "ctl"}


def _draw_cell(o: list, d: dict, x0: float, y0: float, s: float, *, labels: bool = True, font: float = 11) -> None:
    W, H = d["size"]

    def rect(r, style):
        x1, y1, x2, y2 = r
        o.append(f'<rect x="{x0 + x1 * s:.1f}" y="{y0 + (H - y2) * s:.1f}" width="{(x2 - x1) * s:.1f}" height="{(y2 - y1) * s:.1f}" {style}/>')

    o.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{W * s:.1f}" height="{H * s:.1f}" class="f-paper" stroke-width="1"/>')
    # 单元内部连线画最低的一层：sky130 是 li1（局部互连），ICsprout55 没有 li1，是 MET1。电源轨在 met1 / MET1
    low = "li1" if any("li1" in p["layers"] for p in d["pins"]) else "MET1"
    for layer, g in d["obs"].items():
        if layer == low:
            for r in g["rects"]:
                rect(r, 'style="fill:var(--line);opacity:.75"')
    best = []
    for p in d["pins"]:
        for layer, g in p["layers"].items():
            if layer.lower() not in ("li1", "met1"):          # 衬底接触（NP / PP 注入层）等不画
                continue
            for r in g["rects"]:
                if p["use"] in ("power", "ground"):
                    rect(r, 'style="fill:var(--ink3);opacity:' + (".5" if layer.lower() == "met1" else ".22") + '"')
                else:
                    role = ROLE["clock"] if p["use"] == "clock" else ROLE.get(p["direction"], "comb")
                    rect(r, f'class="f-{role}" stroke-width="1"')
        if labels and p["use"] not in ("power", "ground"):
            rs = [r for g in p["layers"].values() for r in g["rects"]]
            if rs:
                r = max(rs, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
                best.append((p["name"], x0 + (r[0] + r[2]) / 2 * s, y0 + (H - (r[1] + r[3]) / 2) * s))
    for name, x, y in best:
        o.append(f'<text x="{x:.1f}" y="{y:.1f}" class="f-ink" text-anchor="middle" dominant-baseline="central" '
                 f'style="font:700 {font}px var(--mono);paint-order:stroke;stroke:var(--fig-bg);stroke-width:3px">{escape(name)}</text>')


@gen("cellcard")
def cellcard(pg, pos, kw, cap):
    """One standard cell three ways: its layout abstract (LEF) to scale, and beside it what the Liberty and SPICE files say."""
    name = pos[0] if pos else "nand2_1"
    d, err = _lef(name)
    lib, err2 = _lib(name)
    sp, err3 = _json(f"python3 -B ../tools/lefview.py spice {name} --json", f"SPICE {name}")
    if err or err2 or err3:
        return pg.error(err or err2 or err3)
    W, H = d["size"]
    s = float(kw.get("scale", 92))
    x0, y0 = 120, 40
    w_svg = 800
    h_svg = int(y0 + H * s + 56)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w_svg} {h_svg}" width="{w_svg}" height="{h_svg}" role="img" aria-label="{escape(name)} 的版图外形">']
    _draw_cell(o, d, x0, y0, s, font=14)
    # rails and dimensions
    o.append(f'<text x="{x0 - 10}" y="{y0 + 10}" class="f-ink2" text-anchor="end" style="font:700 11px var(--mono)">VPWR</text>')
    o.append(f'<text x="{x0 - 10}" y="{y0 + H * s - 6}" class="f-ink2" text-anchor="end" style="font:700 11px var(--mono)">VGND</text>')
    o.append(f'<path d="M{x0},{y0 + H * s + 16} H{x0 + W * s}" class="f-wire" marker-start="url(#ah-ink)" marker-end="url(#ah-ink)" style="stroke-width:1.2"/>')
    o.append(f'<text x="{x0 + W * s / 2}" y="{y0 + H * s + 34}" class="f-ink" text-anchor="middle" style="font:600 12px var(--mono)">{W:g} µm</text>')
    o.append(f'<path d="M{x0 - 52},{y0} V{y0 + H * s}" class="f-wire" marker-start="url(#ah-ink)" marker-end="url(#ah-ink)" style="stroke-width:1.2"/>')
    o.append(f'<text x="{x0 - 58}" y="{y0 + H * s / 2}" class="f-ink" text-anchor="end" dominant-baseline="central" style="font:600 12px var(--mono)">{H:g} µm</text>')
    # what the other files say
    c = lib["cell"]
    ins = [p for p in c["pins"] if p["direction"] == "input"]
    outs = [p for p in c["pins"] if p["direction"] == "output"]
    arc = next((a for a in c["arcs"] if "cell_rise" in a["tables"]), None)
    lines = [("Liberty（.lib）", "ctl", [f"面积 {c['area']:g} µm²",
                                        "输入电容 " + "、".join(f"{p['name']} {p['capacitance'] * 1000:.1f} fF" for p in ins if p.get("capacitance")),
                                        "功能 " + "、".join(f"{p['name']} = {p['function']}" for p in outs if p.get("function"))]
              + ([f"{arc['related_pin']} → {arc['pin']} 的延迟：{arc['tables']['cell_rise']['min'] * 1000:.0f} – {arc['tables']['cell_rise']['max'] * 1000:.0f} ps，"
                  "查表得到"] if arc else [])),
             ("LEF（.lef）", "comb", [f"外形 {W:g} × {H:g} µm，引脚都在 li1 层", "上下两条电源轨在 met1 层，", "和左右的单元正好接上"]),
             ("SPICE（.spice）", "seq", [f"{sp['totals']['devices']} 个晶体管：nfet {sp['totals']['nfet']}，pfet {sp['totals']['pfet']}",
                                        "沟道长度 L 都是 " + ", ".join(sorted({f"{t['l_um']:g}" for t in sp['devices']})) + " µm",
                                        "宽度 W：" + ", ".join(sorted({f"{t['w_um']:g}" for t in sp['devices']}, key=float)) + " µm"])]
    tx, ty = x0 + W * s + 70, y0 + 6
    for title, role, rows in lines:
        o.append(f'<text x="{tx}" y="{ty}" class="t-{role}" style="font:700 12.5px var(--font)">{escape(title)}</text>')
        ty += 20
        for r in rows:
            o.append(f'<text x="{tx + 12}" y="{ty}" class="f-ink2" style="font:12px var(--font)">{escape(r)}</text>')
            ty += 18
        ty += 12
    legend = [("comb", "输入引脚"), ("seq", "输出引脚"), ("ctl", "时钟引脚")]
    lx = tx
    for role, lab in legend:
        o.append(f'<rect x="{lx}" y="{h_svg - 22}" width="12" height="12" rx="2" class="f-{role}"/><text x="{lx + 17}" y="{h_svg - 12}" class="f-ink2" style="font:11.5px var(--font)">{lab}</text>')
        lx += 86
    o.append(f'<rect x="{lx}" y="{h_svg - 22}" width="12" height="12" rx="2" style="fill:var(--line)"/><text x="{lx + 17}" y="{h_svg - 12}" class="f-ink2" style="font:11.5px var(--font)">单元内部的连线（不许别人走）</text>')
    o.append("</svg>")
    return markup.figure(pg, "".join(o), cap, cls="chart", ident=kw.get("id"), src=f"实测 · sky130_fd_sc_hd__{name}", zoom=True)


@gen("cellrow")
def cellrow(pg, pos, kw, cap):
    """Several cells side by side at one scale, abutted like a standard-cell row: same height, different widths."""
    names = kw.get("cells", "inv_1,nand2_1,nor2_1,xor2_1,mux2_1,fa_1").split(",")
    cells = []
    for n in names:
        d, err = _lef(n)
        if err:
            return pg.error(err)
        cells.append((n, d))
    total = sum(d["size"][0] for _, d in cells)
    H = cells[0][1]["size"][1]
    s = min(760 / total, 60)
    x0, y0 = 20, 26
    h_svg = int(y0 + H * s + 76)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 {h_svg}" width="800" height="{h_svg}" role="img" aria-label="一排标准单元">']
    x = x0
    for k, (n, d) in enumerate(cells):
        W = d["size"][0]
        _draw_cell(o, d, x, y0, s, labels=False)
        ly = y0 + H * s + (16 if k % 2 == 0 or s * W > 70 else 46)
        o.append(f'<text x="{x + W * s / 2:.1f}" y="{ly}" class="f-ink" text-anchor="middle" style="font:700 11px var(--mono)">{escape(n)}</text>')
        o.append(f'<text x="{x + W * s / 2:.1f}" y="{ly + 13}" class="f-ink2" text-anchor="middle" style="font:10px var(--mono)">{W:g} µm</text>')
        x += W * s
    o.append(f'<text x="{x0}" y="16" class="f-ink2" style="font:11px var(--font)">高度都是 {H:g} µm（一“行”），宽度是 0.46 µm 的整数倍；左右挨着放，上下的电源轨自然连成一条。蓝：输入引脚，橙：输出，紫：时钟</text>')
    o.append("</svg>")
    return markup.figure(pg, "".join(o), cap, cls="chart", ident=kw.get("id"), src="实测 · sky130 的 LEF 文件", zoom=True)


@gen("nldm")
def nldm(pg, pos, kw, cap):
    """The cell_rise lookup table of one timing arc, shaded by value: delay depends on input transition and output load."""
    name = pos[0] if pos else "nand2_1"
    lib, err = _lib(name)
    if err:
        return pg.error(err)
    g = lib["cell"]["grid"]
    xs, ys, v = g["idx1"], g["idx2"], g["values"]
    lo, hi = min(min(r) for r in v), max(max(r) for r in v)
    head = "<tr><th>输入转换时间 ↓　输出负载 →</th>" + "".join(f"<th class='r'>{y * 1000:.1f} fF</th>" for y in ys) + "</tr>"
    body = []
    for i, x in enumerate(xs):
        tds = []
        for j, val in enumerate(v[i]):
            pct = 8 + 62 * (val - lo) / (hi - lo)
            tds.append(f"<td class='r' style='background:color-mix(in srgb, var(--accent) {pct:.0f}%, transparent)'>{val * 1000:.0f}</td>")
        body.append(f"<tr><th class='r'>{x * 1000:.0f} ps</th>{''.join(tds)}</tr>")
    t = f'<div class="tbl nldm"><table><thead>{head}</thead><tbody>{"".join(body)}</tbody></table></div>'
    note = (f'<p class="supsum">{escape(g["related_pin"])} → {escape(g["pin"])} 的 cell_rise（输出上升时的延迟），单位 ps；'
            f'sky130_fd_sc_hd__{escape(name)}，tt 工艺角。表格之间的点，时序工具按相邻四个格子插值。</p>')
    return t + note


@gen("drives")
def drives(pg, pos, kw, cap):
    """The same function in several drive strengths: area, input capacitance, and delay at one light and one heavy load."""
    names = kw.get("cells", "nand2_1,nand2_2,nand2_4").split(",")
    tr = float(kw.get("tr", 0.1))                    # input transition, ns
    loads = [float(x) for x in kw.get("loads", "0.005,0.05").split(",")]    # pF
    rows, delays = [], []
    for n in names:
        lib, err = _lib(n)
        if err:
            return pg.error(err)
        c = lib["cell"]
        arc = next(a for a in c["arcs"] if "cell_rise" in a["tables"])
        ds = [max(_interp(arc["tables"]["cell_rise"], tr, ld), _interp(arc["tables"]["cell_fall"], tr, ld)) * 1000 for ld in loads]
        delays.append(ds)
        cin = next(p["capacitance"] for p in c["pins"] if p["direction"] == "input" and p.get("capacitance"))
        rows.append([f"<code>{escape(n)}</code>", f"{c['area']:.2f} µm²", f"{cin * 1000:.1f} fF"] + [f"{dv:.0f} ps" for dv in ds])
    # the prose says: a bigger drive strength is bigger and loads its input more, and is faster under a heavy load
    if not (delays[-1][-1] < delays[0][-1]):
        return pg.error(f"drives：重负载下的延迟 {delays}，和正文的说法对不上")
    head = ["单元", "面积", "输入电容"] + [f"负载 {ld * 1000:g} fF 时的延迟" for ld in loads]
    return html_table(head, rows, align=".rrrr") + f'<p class="supsum">延迟取输出上升、下降中较慢的一个；输入转换时间 {tr * 1000:g} ps；在 tt 工艺角的表里插值得到。</p>'


def _synth(top: str, corner: str = "tt", pdk: str = "sky130"):
    extra = " PDK=ics55" if pdk == "ics55" else ""
    return _json(f"make -s synth TOP={top} CORNER={corner}{extra} SUMFLAGS=--json", f"synth {top} {corner} {pdk}")


# ───────────────────────── static timing analysis (OpenSTA) ─────────────────────────
def _sta(extra: str = ""):
    return _json(f"make -s sta TOP=rv32_core PERIOD=10{extra} SUMFLAGS=--json", f"sta{extra}")


def _kind(cell: str) -> str:
    base = cell.split("_")[0] if "_" in cell else cell
    if base.startswith("maj3"):
        return "maj"
    if base.startswith(("mux", "MX")):
        return "mux"
    return "gate"


@gen("stapath")
def stapath(pg, pos, kw, cap):
    """The worst path of rv32_core at 100 MHz, default carry logic vs Kogge-Stone, drawn to scale and split by cell kind."""
    runs = [("默认：行波进位", ""), ("ADDER=ks：Kogge-Stone", " ADDER=ks")]
    data = []
    for label, extra in runs:
        d, err = _sta(extra)
        s, err2 = _synth("rv32_core") if not extra else _json("make -s synth TOP=rv32_core ADDER=ks SUMFLAGS=--json", "synth ks")
        if err or err2:
            return pg.error(err or err2)
        data.append((label, d, s))
    (l0, d0, s0), (l1, d1, s1) = data
    w0, w1 = d0["paths"][0], d1["paths"][0]
    maj = [sum(1 for st in w["stages"][1:] if _kind(st["cell"]) == "maj") for w in (w0, w1)]
    gain = w1["slack_ns"] - w0["slack_ns"]
    darea = s1["area"] / s0["area"] - 1
    # the prose: starts at MEM/WB's rd, ends at the PC (or the ALU result); a long chain of maj3;
    # Kogge-Stone gains about 1.5 ns for about 2 % more area
    if not (w0["start"].startswith("mem_wb.rd") and w0["end"].startswith(("pc[", "ex_mem.result")) and maj[0] >= 8
            and maj[1] < maj[0] and w1["levels"] < w0["levels"] and 1.0 < gain < 2.2 and 0 < darea < 0.04 and 0 < w0["slack_ns"] < 0.5):
        return pg.error(f"stapath：{w0['start']} → {w0['end']}，maj3 {maj}，提高 {gain:.2f} ns，面积 {darea:+.1%}，"
                        f"余量 {w0['slack_ns']:.3f}，和正文的说法对不上")
    period = d0["period_ns"]
    x0, x1 = 132, 772
    sc = (x1 - x0) / period
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 282" width="800" height="282" role="img" aria-label="最慢路径的组成">']
    fill = {"ff": "c-f4", "maj": "c-f2", "mux": "c-f3", "gate": "c-f1"}
    labels = [("默认", "行波进位"), ("ADDER=ks", "Kogge-Stone")]
    for k, (label, d, s) in enumerate(data):
        w = d["paths"][0]
        y = 62 + k * 92
        a, b = labels[k]
        o.append(f'<text x="{x0 - 12}" y="{y + 10}" class="c-lab" text-anchor="end" style="font-weight:700">{a}</text>'
                 f'<text x="{x0 - 12}" y="{y + 25}" class="c-tick" text-anchor="end">{b}</text>')
        # merge consecutive stages of the same kind into one segment
        segs = []
        for j, st in enumerate(w["stages"]):
            kind = "ff" if j == 0 else _kind(st["cell"])
            if segs and segs[-1][0] == kind:
                segs[-1][1] += st["delay"]
            else:
                segs.append([kind, st["delay"]])
        x = x0
        for kind, dl in segs:
            wd = dl * sc
            if wd > 0.3:
                o.append(f'<rect x="{x:.1f}" y="{y}" width="{max(wd - 1.5, 0.8):.1f}" height="26" class="{fill[kind]}"/>')
            x += wd
        su = w["setup_ns"] * sc
        o.append(f'<rect x="{x:.1f}" y="{y}" width="{su:.1f}" height="26" style="fill:var(--ink3);opacity:.35"/>')
        o.append(f'<text x="{x1}" y="{y - 6}" class="c-lab" text-anchor="end" style="font-weight:650">余量 {w["slack_ns"]:.2f} ns</text>')
        o.append(f'<text x="{x0}" y="{y + 44}" class="c-tick">{escape(w["start"])} → {escape(w["end"])}　'
                 f'{w["levels"]} 级，其中 maj3 {sum(1 for st in w["stages"][1:] if _kind(st["cell"]) == "maj")} 个　面积 {s["area"]:,.0f} µm²</text>')
    # time axis and the clock period
    ya = 62 + 2 * 92 - 12
    o.append(f'<line x1="{x0}" y1="{ya}" x2="{x1}" y2="{ya}" class="c-axis"/>')
    for t in range(0, int(period) + 1, 2):
        xt = x0 + t * sc
        lab = f"{t} ns" if t < period else f"{t} ns = 时钟周期"
        o.append(f'<line x1="{xt:.1f}" y1="{ya}" x2="{xt:.1f}" y2="{ya + 4}" class="c-axis"/>'
                 f'<text x="{xt:.1f}" y="{ya + 17}" class="c-tick" text-anchor="{"middle" if t < period else "end"}">{lab}</text>')
    o.append(f'<line x1="{x1}" y1="50" x2="{x1}" y2="{ya}" class="c-axis" style="stroke-dasharray:4 3"/>')
    lx = 0
    for cls, lab in (("c-f4", "起点：时钟到输出"), ("c-f3", "选择器 mux"), ("c-f2", "maj3（进位）"), ("c-f1", "其他门")):
        o.append(f'<rect x="{lx}" y="8" width="12" height="12" rx="3" class="{cls}"/><text x="{lx + 17}" y="18" class="c-leg">{lab}</text>')
        lx += 130
    o.append(f'<rect x="{lx}" y="8" width="12" height="12" rx="3" style="fill:var(--ink3);opacity:.35"/><text x="{lx + 17}" y="18" class="c-leg">建立时间</text>')
    o.append("</svg>")
    return markup.figure(pg, "".join(o), cap, cls="chart", ident=kw.get("id"), src="实测 · OpenSTA + sky130 tt", zoom=True)


@gen("stafixes")
def stafixes(pg, pos, kw, cap):
    """The two fixes alone and together: slack at 100 MHz, where the worst path starts and ends, area."""
    variants = [("默认", ""), ("ADDER=ks（换进位链）", " ADDER=ks"), ("FWD=early（提前算转发选择）", " FWD=early"),
                ("两个都用", " ADDER=ks FWD=early")]
    rows, slack, area, worst = [], {}, {}, {}
    for label, extra in variants:
        d, err = _sta(extra)
        s, err2 = _json(f"make -s synth TOP=rv32_core{extra} SUMFLAGS=--json", f"synth{extra}")
        if err or err2:
            return pg.error(err or err2)
        w = d["paths"][0]
        slack[extra], area[extra], worst[extra] = w["slack_ns"], s["area"], w
        rows.append([label, f"{w['slack_ns']:+.2f} ns", f"<code>{escape(w['start'])}</code> → <code>{escape(w['end'])}</code>",
                     f"{w['levels']}", f"{s['area']:,.0f} µm²（{s['area'] / area[''] - 1:+.1%}）" if extra else f"{s['area']:,.0f} µm²"])
    e, k, both = slack[" FWD=early"], slack[" ADDER=ks"], slack[" ADDER=ks FWD=early"]
    # the prose: early forwarding gains about half a nanosecond for under 3 % area; both together beat either alone
    if not (0.3 < e - slack[""] < 0.8 and both > max(e, k) and area[" FWD=early"] / area[""] - 1 < 0.03):
        return pg.error(f"stafixes：余量 {slack}，面积 {area}，和正文的说法对不上")
    # the prose: after FWD=early the worst path starts at mem_wb.wb_data, whose flip-flop drives a heavy load
    st0 = worst[" FWD=early"]["stages"][0]
    tcq_plain = worst[""]["stages"][0]
    if not (worst[" FWD=early"]["start"].startswith("mem_wb.wb_data") and st0["load_ff"] > 40 and st0["delay"] > 0.5
            and tcq_plain["load_ff"] < 20):
        return pg.error(f"stafixes：FWD=early 的起点 {worst[' FWD=early']['start']}，负载 {st0['load_ff']:.1f} fF，"
                        f"时钟到输出 {st0['delay']:.3f} ns，和正文的说法对不上")
    return (html_table(["", "100 MHz 下的余量", "最慢的路径", "级数", "面积"], rows, align=".r.rr")
            + f'<p class="supsum">全部是 sky130 tt 工艺角，时钟 10 ns，OpenSTA 综合后的分析。FWD=early 之后，最慢路径的起点 '
              f'<code>{escape(worst[" FWD=early"]["start"])}</code> 这个触发器的输出接了 {st0["load_ff"]:.0f} fF 的负载，'
              f'时钟到输出要 {st0["delay"]:.2f} ns；默认设计里起点触发器的负载只有 {tcq_plain["load_ff"]:.0f} fF，'
              f'时钟到输出 {tcq_plain["delay"]:.2f} ns。</p>')


@gen("stasweep")
def stasweep(pg, pos, kw, cap):
    """Is each fix still a gain under other synthesis settings? Slack at 100 MHz for three ABC delay targets."""
    targets = [1000, 9000, 12000]
    variants = [("默认", ""), ("ADDER=ks", " ADDER=ks"), ("FWD=early", " FWD=early"), ("两个都用", " ADDER=ks FWD=early")]
    s = {}
    for _, extra in variants:
        for t in targets:
            d, err = _sta(extra + ("" if t == 1000 else f" TARGET={t}"))
            if err:
                return pg.error(err)
            s[extra, t] = d["paths"][0]["slack_ns"]
    rows = [[label] + [f"{s[extra, t]:+.2f} ns" for t in targets] for label, extra in variants]
    early = [s[" FWD=early", t] - s["", t] for t in targets] + [s[" ADDER=ks FWD=early", t] - s[" ADDER=ks", t] for t in targets]
    ks = [s[" ADDER=ks", t] - s["", t] for t in targets] + [s[" ADDER=ks FWD=early", t] - s[" FWD=early", t] for t in targets]
    # the prose: both fixes gain under every setting; early forwarding's gain ranges from a few tenths to about 1 ns
    if not (min(early) > 0.1 and min(ks) > 0.1 and max(early) < 1.6 and len({round(s["", t], 3) for t in targets}) > 1):
        return pg.error(f"stasweep：提前算转发的收益 {early}，换进位链的收益 {ks}，和正文的说法对不上")
    rows.append(["FWD=early 多出的余量"] + [f"{s[' FWD=early', t] - s['', t]:+.2f} / {s[' ADDER=ks FWD=early', t] - s[' ADDER=ks', t]:+.2f}"
                                       for t in targets])
    return (html_table(["", "目标 1000 ps", "目标 9000 ps", "目标 12000 ps"], rows, align=".rrr")
            + '<p class="supsum">sky130 tt 工艺角，时钟 10 ns。最后一行斜线前是在默认进位链上加，斜线后是在 ADDER=ks 上加。</p>')


@gen("borrowfig")
def borrowfig(pg, pos, kw, cap):
    """asic/borrow.sv at a 10 ns clock, drawn to scale over two cycles: when each piece of logic starts and when its data arrives."""
    period = 10.0
    d = {}
    for top in ("pipe_ff", "pipe_rt", "pipe_latch"):
        d[top], err = _json(f"make -s sta TOP={top} PERIOD=10 PATHS=100 SUMFLAGS=--json", f"sta {top}")
        if err:
            return pg.error(err)

    def worst(top: str, base: str) -> float:
        """Latest data arrival (ns, from the launching edge) among the endpoints of one register."""
        xs = [p["arrival_ns"] for p in d[top]["paths"] if re.sub(r"\[\d+\]$", "", p["end"]) == base]
        if not xs:
            raise KeyError(f"{top}: 没有以 {base} 为终点的路径")
        return max(xs)

    try:
        g = d["pipe_latch"]["latch"]["groups"]
        ff1, ff2 = worst("pipe_ff", "t_q"), worst("pipe_ff", "y")
        rt1, rt2 = worst("pipe_rt", "m_q"), worst("pipe_rt", "y")
        la1, la2, la3 = g["m_l"]["arrival_ns"], g["t_h"]["arrival_ns"], worst("pipe_latch", "y")
    except KeyError as e:
        return pg.error(f"borrowfig：{e}")
    borrow = g["t_h"]["borrow_ns"]
    # the picture and its caption: the flop version overruns the edge at 10 ns; the latch data arrives before its gate opens at 5 ns,
    # waits, and the adder then runs past 10 ns into the half cycle in which t_h is open
    if not (ff1 > period and rt1 < period and rt2 < period and la1 < period / 2 and period < la2 < 1.5 * period and 1.5 < borrow < 4):
        return pg.error(f"borrowfig：pipe_ff {ff1:.2f} / {ff2:.2f}，pipe_rt {rt1:.2f} / {rt2:.2f}，pipe_latch {la1:.2f} / {la2:.2f} / {la3:.2f}，和图注对不上")
    x0, x1 = 150, 770
    sc = (x1 - x0) / (2 * period)

    def X(t: float) -> float:
        return x0 + t * sc

    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 338" width="800" height="338" role="img" aria-label="三种安排的时间线">']
    # clock
    yc = 34
    pts = [(0, 1), (5, 0), (10, 1), (15, 0), (20, 1)]
    path = f"M{X(0):.1f},{yc + 16}"
    for t, v in pts:
        path += f" V{yc if v else yc + 16} H{X(min(t + 5, 20)):.1f}"
    o.append(f'<path d="{path}" style="fill:none;stroke:var(--seq);stroke-width:1.8"/>'
             f'<text x="{x0 - 12}" y="{yc + 12}" class="c-lab" text-anchor="end" style="font-weight:700">clk</text>')
    for t in (0, 10, 20):
        o.append(f'<line x1="{X(t):.1f}" y1="{yc - 8}" x2="{X(t):.1f}" y2="300" class="c-axis" style="stroke-dasharray:4 3"/>')

    def seg(y, a, b, cls, label="", over=None):
        s = f'<rect x="{X(a):.1f}" y="{y}" width="{max((b - a) * sc - 1.5, 1):.1f}" height="24" rx="3" class="{cls}"/>'
        if over is not None and b > over:
            s += f'<rect x="{X(over):.1f}" y="{y}" width="{(b - over) * sc - 1.5:.1f}" height="24" rx="3" style="fill:var(--hot);opacity:.85"/>'
        if label:
            s += f'<text x="{(X(a) + X(b)) / 2:.1f}" y="{y + 16}" class="c-tick" text-anchor="middle" style="fill:var(--paper);font-weight:650">{label}</text>'
        return s

    def name(y, a, b):
        return (f'<text x="{x0 - 12}" y="{y + 10}" class="c-lab" text-anchor="end" style="font-weight:700">{a}</text>'
                f'<text x="{x0 - 12}" y="{y + 25}" class="c-tick" text-anchor="end">{b}</text>')

    y = 84
    o.append(name(y, "pipe_ff", "触发器"))
    o.append(seg(y, 0, ff1, "c-f2", "比较、选择、加", over=period))
    o.append(f'<text x="{X(ff1) + 8:.1f}" y="{y + 11}" class="c-tick" style="fill:var(--hot);font-weight:650">{ff1:.1f} ns 才到，过了 10 ns 的沿</text>'
             f'<text x="{X(ff1) + 8:.1f}" y="{y + 25}" class="c-tick">后一段（异或）只要 {ff2:.1f} ns，这一拍几乎空着</text>')
    y = 158
    o.append(name(y, "pipe_rt", "重定时"))
    o.append(seg(y, 0, rt1, "c-f2", "比较、选择"))
    o.append(seg(y, period, period + rt2, "c-f2", "加、异或"))
    y = 244
    o.append(name(y, "pipe_latch", "两排锁存器"))
    for a, b, lab in ((5, 10, "m_l 开着"), (10, 15, "t_h 开着")):
        o.append(f'<rect x="{X(a):.1f}" y="{y - 26}" width="{(b - a) * sc:.1f}" height="64" style="fill:var(--mem);opacity:.13"/>'
                 f'<text x="{(X(a) + X(b)) / 2:.1f}" y="{y - 13}" class="c-tick" text-anchor="middle" style="fill:var(--mem);font-weight:650">{lab}</text>')
    o.append(seg(y, 0, la1, "c-f2", "比较、选择"))
    o.append(seg(y, 5, la2, "c-f2", "加"))
    o.append(seg(y, la2, period + la3, "c-f1"))
    o.append(f'<path d="M{X(period):.1f},{y + 32} v6 H{X(la2):.1f} v-6" style="fill:none;stroke:var(--hot);stroke-width:1.5"/>'
             f'<text x="{(X(period) + X(la2)) / 2:.1f}" y="{y + 52}" class="c-tick" text-anchor="middle" style="fill:var(--hot);font-weight:650">借 {borrow:.2f} ns</text>')
    ya = 300
    o.append(f'<line x1="{x0}" y1="{ya}" x2="{x1}" y2="{ya}" class="c-axis"/>')
    for t in range(0, 21, 5):
        o.append(f'<line x1="{X(t):.1f}" y1="{ya}" x2="{X(t):.1f}" y2="{ya + 4}" class="c-axis"/>'
                 f'<text x="{X(t):.1f}" y="{ya + 17}" class="c-tick" text-anchor="middle">{t} ns</text>')
    o.append("</svg>")
    return markup.figure(pg, "".join(o), cap, cls="chart", ident=kw.get("id"), src="实测 · OpenSTA + sky130 tt，时钟周期 10 ns", zoom=True)


@gen("borrowcmp")
def borrowcmp(pg, pos, kw, cap):
    """One piece of logic, three ways to build the middle stage (asic/borrow.sv): does it meet timing at 10 / 9 / 8 ns?"""
    periods = [10, 9, 8]
    variants = [("pipe_ff", "触发器，放在加法之后"), ("pipe_rt", "触发器，挪到选择和加法之间（重定时）"),
                ("pipe_latch", "拆成两排锁存器（借时间）")]
    rows, sl, bo, lim, area = [], {}, {}, {}, {}
    for top, label in variants:
        s, err = _json(f"make -s synth TOP={top} SUMFLAGS=--json", f"synth {top}")
        if err:
            return pg.error(err)
        area[top] = s["area"]
        cells = []
        for t in periods:
            r, err = _json(f"make -s sta TOP={top} PERIOD={t} PATHS=1 SUMFLAGS=--json", f"sta {top} {t}")
            if err:
                return pg.error(err)
            w = r["paths"][0]
            sl[top, t] = w["slack_ns"]
            if r.get("latch"):
                bo[t], lim[t] = r["latch"]["max_borrow_ns"], r["latch"]["limit_ns"]
                cells.append(f'满足<br><small>借 {bo[t]:.2f} ns，上限 {lim[t]:.2f} ns</small>' if w["slack_ns"] >= 0
                             else f'<b>✗ 不满足</b><br><small>差 {-w["slack_ns"]:.2f} ns</small>')
            else:
                cells.append(f'满足<br><small>余量 {w["slack_ns"]:+.2f} ns</small>' if w["slack_ns"] >= 0
                             else f'<b>✗ 不满足</b><br><small>余量 {w["slack_ns"]:+.2f} ns</small>')
        seq = "，".join(f'{f["cell"]} × {f["count"]}' for f in s["flops"])
        rows.append([f"<code>{top}</code><br><small>{label}</small>"] + cells + [f'<small>{seq}</small>', f'{s["area"]:,.0f}&nbsp;µm²'])
    # the prose: flops as written fail at all three periods; retimed flops pass all three with the most slack; latches pass all three,
    # borrowing more as the period shrinks, and at 8 ns the borrow is within 0.2 ns of its limit
    ok = (all(sl["pipe_ff", t] < 0 for t in periods) and all(sl["pipe_rt", t] > 0.5 for t in periods)
          and all(sl["pipe_latch", t] >= 0 for t in periods) and bo[10] < bo[9] < bo[8] and 0 <= lim[8] - bo[8] < 0.2
          and -1.5 < sl["pipe_ff", 10] < -0.5 and area["pipe_ff"] < area["pipe_rt"] < area["pipe_latch"] < area["pipe_ff"] * 1.25)
    if not ok:
        return pg.error(f"borrowcmp：余量 {sl}，借 {bo}，上限 {lim}，面积 {area}，和正文的说法对不上")
    return (html_table(["", "周期 10 ns", "9 ns", "8 ns", "存储元件", "面积"], rows, align=".....r")
            + '<p class="supsum">sky130 tt 工艺角，OpenSTA 综合后的分析。触发器的两行给的是最差余量；锁存器那一行给的是借得最多的那个锁存器。</p>')


@gen("mtbf")
def mtbf(pg, pos, kw, cap):
    """Mean time between synchroniser failures in a few situations: the textbook formula with stated, assumed device parameters."""
    import math
    tau, t0, fd = 50e-12, 100e-12, 1e6          # assumed: the open sky130 library does not publish tau / T0
    cases = [("100 MHz", "一级触发器，后面的逻辑留给它 0.5 ns", 100e6, 0.5e-9),
             ("100 MHz", "一级触发器，后面的逻辑留给它 1 ns", 100e6, 1.0e-9),
             ("100 MHz", "两级：留了差不多一整个周期，9.5 ns", 100e6, 9.5e-9),
             ("500 MHz", "两级：一个周期只有 2 ns，留下 1.5 ns", 500e6, 1.5e-9),
             ("500 MHz", "三级：3.5 ns", 500e6, 3.5e-9)]

    def human(sec: float) -> str:
        year = 365.25 * 86400
        if sec < 60:
            return f"{sec:.0f} 秒"
        if sec < 2 * 86400:
            return f"{sec / 3600:.0f} 小时"
        if sec < year:
            return f"{sec / 86400:.0f} 天"
        y = sec / year
        return f"{y:.0f} 年" if y < 1e4 else f"10<sup>{math.floor(math.log10(y))}</sup> 年"

    val = [math.exp(tr / tau) / (t0 * fc * fd) for _, _, fc, tr in cases]
    year = 365.25 * 86400
    # the prose: seconds / hours with one stage; far beyond the age of the universe with two at 100 MHz; only years with two at 500 MHz
    if not (val[0] < 60 and 3600 < val[1] < 7 * 86400 and val[2] > 1e50 * year and year < val[3] < 100 * year and val[4] > 1e10 * year):
        return pg.error(f"mtbf：{[f'{v:.3g}' for v in val]} 秒，和正文的说法对不上")
    rows = [[clk, what, f"{tr * 1e9:g} ns", human(v)] for (clk, what, _, tr), v in zip(cases, val)]
    return (html_table(["时钟", "情形", "留给第一级安定的时间", "平均多久出一次错"], rows, align="...r")
            + f'<p class="supsum">按公式算出来的数量级。假设：输入每秒变化 {fd / 1e4:.0f} 万次（1 MHz），τ = {tau * 1e12:.0f} ps，T<sub>0</sub> = {t0 * 1e12:.0f} ps。'
              "τ 和 T<sub>0</sub> 是随手取的，不是 sky130 的数据：开源库里没有给这两个参数。</p>")


# ───────────────────────── 130 nm vs 55 nm ─────────────────────────
PAIRS = [("反相器", "inv_1", "INVX1"), ("两输入与非", "nand2_1", "NAND2X1"), ("两输入或非", "nor2_1", "NOR2X1"),
         ("异或", "xor2_1", "XOR2X1"), ("二选一", "mux2_1", "MX2X1"), ("全加器", "fa_1", "ADDFX1"), ("D 触发器", "dfxtp_1", "DFFQX1")]


@gen("pdkrows")
def pdkrows(pg, pos, kw, cap):
    """The same functions in sky130 and ICsprout55, drawn at one scale: two standard-cell rows."""
    rows = []
    for pdk in ("sky130", "ics55"):
        cells = []
        for what, a, b in PAIRS:
            d, err = _lef(a if pdk == "sky130" else b, pdk)
            if err:
                return pg.error(err)
            cells.append((what, a if pdk == "sky130" else b, d))
        rows.append((pdk, cells))
    widest = max(sum(d["size"][0] for _, _, d in cells) for _, cells in rows)
    x0, y = 172, 30
    s = (780 - x0) / widest
    parts = []
    for pdk, cells in rows:
        H = cells[0][2]["size"][1]
        label = "sky130（130 nm）" if pdk == "sky130" else "ICsprout55（55 nm）"
        parts.append(f'<text x="{x0 - 12}" y="{y + H * s / 2 - 6:.1f}" class="f-ink" text-anchor="end" style="font:700 12.5px var(--font)">{label}</text>')
        parts.append(f'<text x="{x0 - 12}" y="{y + H * s / 2 + 12:.1f}" class="f-ink2" text-anchor="end" style="font:11px var(--mono)">行高 {H:g} µm</text>')
        x = x0
        o: list[str] = []
        centers = []
        for what, n, d in cells:
            W = d["size"][0]
            _draw_cell(o, d, x, y, s, labels=False)
            centers.append(x + W * s / 2)
            x += W * s
        # 名字排成一行；单元太窄时往右错开，用细线连回单元
        pos, gap = [], 60
        for c in centers:
            pos.append(max(c, pos[-1] + gap) if pos else max(c, x0 + 24))
        base = y + H * s
        for (what, n, d), c, px in zip(cells, centers, pos):
            o.append(f'<path d="M{c:.1f},{base + 2:.1f} L{c:.1f},{base + 8:.1f} L{px:.1f},{base + 16:.1f}" class="f-wire" style="stroke-width:.8;fill:none"/>')
            o.append(f'<text x="{px:.1f}" y="{base + 28:.1f}" class="f-ink2" text-anchor="middle" style="font:10px var(--mono)">{escape(n)}</text>')
        parts += o
        y += H * s + 62
    h_svg = int(y)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 {h_svg}" width="800" height="{h_svg}" role="img" aria-label="同样的单元，两个工艺">'
           + "".join(parts) + "</svg>")
    return markup.figure(pg, svg, cap, cls="chart", ident=kw.get("id"), src="实测 · 两个库的 LEF 文件", zoom=True)


@gen("pdkcells")
def pdkcells(pg, pos, kw, cap):
    """Cell by cell: size, area, transistors and channel length in the two processes."""
    rows, ratios = [], []
    for what, a, b in [("两输入与非", "nand2_1", "NAND2X1"), ("D 触发器", "dfxtp_1", "DFFQX1"),
                       ("带使能的 D 触发器", "edfxtp_1", "EDFFQX1"), ("锁存器", "dlxtp_1", "LATQX1")]:
        got = []
        for pdk, n in (("sky130", a), ("ics55", b)):
            d, err = _lef(n, pdk)
            sp, err2 = _spice(n, pdk)
            if err or err2:
                return pg.error(err or err2)
            got.append((n, d, sp))
        (na, da, sa), (nb, db, sb) = got
        aa, ab = da["size"][0] * da["size"][1], db["size"][0] * db["size"][1]
        ratios.append(aa / ab)
        lens = lambda sp: "、".join(sorted({f"{t['l_um'] * 1000:g}" for t in sp["devices"]}))
        rows.append([what, f"<code>{na}</code> {da['size'][0]:g} × {da['size'][1]:g}", f"{aa:.2f}", f"{sa['totals']['devices']}",
                     f"<code>{nb}</code> {db['size'][0]:g} × {db['size'][1]:g}", f"{ab:.2f}", f"{sb['totals']['devices']}",
                     f"{aa / ab:.1f} 倍"])
        if lens(sa) != "150" or lens(sb) != "60":
            return pg.error(f"pdkcells：沟道长度 {lens(sa)} / {lens(sb)} nm，正文写的是 150 / 60 nm")
        if what == "D 触发器" and not (sa["totals"]["devices"] == sb["totals"]["devices"] == 24):
            return pg.error("pdkcells：正文说两个库的 D 触发器都是 24 个晶体管")
    # the prose: each cell is about 2.5–3 times smaller, well short of (130/55)² ≈ 5.6
    if not all(2.2 < r < 3.4 for r in ratios):
        return pg.error(f"pdkcells：面积比 {ratios}，和正文的说法对不上")
    head = ["", "sky130 单元（µm）", "面积 µm²", "晶体管", "ICsprout55 单元（µm）", "面积 µm²", "晶体管", "面积之比"]
    note = '<p class="supsum">外形来自两个库的 LEF，晶体管个数来自 sky130 的 SPICE 网表和 ICsprout55 的 CDL 网表。沟道长度 L：sky130 全是 150 nm，ICsprout55 全是 60 nm。</p>'
    return html_table(head, rows, align="..rr.rrr") + note


@gen("pdkcompare")
def pdkcompare(pg, pos, kw, cap):
    """The same RTL synthesized to both libraries (tt corner), and the 55 nm core in its three corners."""
    names = {"alu": "ALU", "regfile": "寄存器堆（触发器）", "regfile_latch": "寄存器堆（锁存器）", "rv32_core": "五级流水 + 陷入"}
    rows, bars, ratio_a, ratio_f = [], [], {}, {}
    for t in kw.get("tops", "alu,regfile,regfile_latch,rv32_core").split(","):
        a, err = _synth(t, "tt", "sky130")
        b, err2 = _synth(t, "tt", "ics55")
        if err or err2:
            return pg.error(err or err2)
        ratio_a[t] = a["area"] / b["area"]
        ratio_f[t] = b["fmax_mhz"] / a["fmax_mhz"]
        if not 0.85 < a["n_cells"] / b["n_cells"] < 1.2:       # the prose: both sides use a similar number of cells
            return pg.error(f"pdkcompare：{t} 的单元个数 {a['n_cells']} / {b['n_cells']}，正文说两边相近")
        rows.append([names.get(t, t), f"{a['area']:,.0f} → {b['area']:,.0f}", f"{ratio_a[t]:.1f} 倍",
                     f"{a['delay_ps']:,.0f} → {b['delay_ps']:,.0f}", f"{a['fmax_mhz']:.0f} → {b['fmax_mhz']:.0f}"])
        bars.append((names.get(t, t), [a["area"] / 1000]))
        bars.append(("", [b["area"] / 1000]))
    # the prose: area shrinks about 2.5–3×; the ALU and the core get a bit more than 3× faster, the register files only a bit over 2×
    logic = [ratio_f[t] for t in ratio_f if not t.startswith("regfile")]
    rf = [ratio_f[t] for t in ratio_f if t.startswith("regfile")]
    if not (all(2.2 < r < 3.4 for r in ratio_a.values()) and all(3.0 < r < 4.0 for r in logic) and all(2.0 < r < 2.8 for r in rf)):
        return pg.error(f"pdkcompare：面积比 {ratio_a}，频率比 {ratio_f}，和正文的说法对不上")
    head = ["设计", "面积 µm²：sky130 → ICsprout55", "缩小", "最长路径 ps", "频率估计 MHz"]
    t1 = html_table(head, rows, align=".rrrr")
    rows2, f = [], {}
    for c, lab in (("ss", "慢 ss"), ("tt", "典型 tt"), ("ff", "快 ff")):
        s, err = _synth("rv32_core", c, "ics55")
        if err:
            return pg.error(err)
        f[c] = s["fmax_mhz"]
        rows2.append([lab, pg_cond("ics55", c), f"{s['levels']} 级，{s['delay_ps']:,.0f} ps", f"{s['tcq_ps']:.0f} ps", f"{s['tsu_ps']:.0f} ps",
                      f"{s['period_ps'] / 1000:.2f} ns", f"{s['fmax_mhz']:.0f} MHz"])
    # the prose: the slow-corner estimate is more than three times the PRD's 50 MHz (R5)
    if not (f["ss"] < f["tt"] < f["ff"] and f["ss"] > 150):
        return pg.error(f"pdkcompare：ICsprout55 各角 {f}，和正文的说法对不上")
    t2 = html_table(["ICsprout55 工艺角", "电压、温度", "最长的组合路径", "时钟到输出", "建立时间", "周期至少", "频率估计"], rows2, align="..rrrrr")
    return (t1 + '<p class="supsum">两边用的是同一份 RTL、同一条 Yosys 流程（dfflibmap + abc，目标延迟 1000 ps），只换了 Liberty 文件；都是典型工艺角。'
            '频率估计 = 1 /（触发器时钟到输出 + 最长组合路径 + 建立时间），没有算连线和时钟树。</p>'
            + '<p>同一颗带陷入的处理器核，在 ICsprout55 的三个工艺角：</p>' + t2)


def pg_cond(pdk: str, corner: str) -> str:
    return {"sky130": {"tt": "1.80 V，25 °C", "ss": "1.60 V，100 °C", "ff": "1.95 V，−40 °C"},
            "ics55": {"tt": "1.20 V，25 °C", "ss": "1.08 V，125 °C", "ff": "1.32 V，−40 °C"}}[pdk][corner]


@gen("asicarea")
def asicarea(pg, pos, kw, cap):
    """Area of several designs in sky130 standard cells, split into flip-flops and everything else."""
    tops = kw.get("tops", "alu,regfile,rv32_single,rv32_pipe,rv32_core").split(",")
    names = {"alu": "ALU（第 4 章）", "regfile": "寄存器堆（第 7 章）", "rv32_single": "单周期", "rv32_pipe": "五级流水", "rv32_core": "五级流水 + 陷入"}
    rows, bars = [], []
    for t in tops:
        s, err = _synth(t)
        if err:
            return pg.error(err)
        share = s["seq_area"] / s["area"] if s["area"] else 0
        rows.append([escape(names.get(t, t)), f"{s['n_cells']:,}", f"{s['n_flops']:,}", f"{s['area']:,.0f} µm²", f"{100 * share:.0f}%"])
        bars.append((names.get(t, t), [(s["area"] - s["seq_area"]) / 1000, s["seq_area"] / 1000]))
        if t in ("regfile", "rv32_pipe", "rv32_core") and share < 0.5:
            return pg.error(f"asicarea：{t} 的触发器只占 {share:.0%}，和正文的说法对不上")
        if t == "rv32_core" and s["area"] > 250_000:          # the prose: far below PRD item R6 (0.5 mm²)
            return pg.error(f"asicarea：rv32_core 的面积 {s['area']:.0f} µm²，正文说远小于 0.5 mm²")
    svg = chart.stack_hbar(bars, ["其余的单元", "触发器"], title="面积（千 µm²）", unit="", w=640, digits=1)
    fig = markup.figure(pg, svg, cap, cls="chart", ident=kw.get("id"), src="实测 · Yosys + sky130 tt", zoom=False)
    return html_table(["设计", "标准单元", "其中触发器", "面积", "触发器占面积"], rows, align=".rrrr") + fig


@gen("rfchoice")
def rfchoice(pg, pos, kw, cap):
    """Flip-flops, latches or an SRAM macro: the same library, measured areas, per bit."""
    rows, area = [], {}
    designs = [("regfile", "寄存器堆", "32 × 32 位", "2 读 1 写", "触发器（cpu/rtl/regfile.sv）", 32 * 32),
               ("regfile_latch", "寄存器堆", "31 × 32 位", "2 读 1 写", "锁存器 + 时钟门控", 31 * 32),
               ("ram1k", "1 KiB 存储器", "256 × 32 位", "1 读写 + 1 读", "触发器（第 15 章的 ram）", 256 * 32)]
    for top, what, size, ports, how, bits in designs:
        s, err = _synth(top)
        if err:
            return pg.error(err)
        area[top] = s["area"]
        rows.append([what, size, ports, how, f"{s['area']:,.0f} µm²", f"{s['area'] / bits:.1f} µm²"])
    macros, err = _json("make -s sram SUMFLAGS=--json", "SRAM 宏")
    if err:
        return pg.error(err)
    for m in macros:
        area[m["name"]] = m["area"]
        rows.append([f"{m['bytes'] // 1024} KiB 存储器", f"{m['words']} × {m['width']} 位", " + ".join(m["ports"]).replace("读写 + 只读", "1 读写 + 1 读"),
                     "SRAM 硬宏（OpenRAM）", f"{m['area']:,.0f} µm²", f"{m['area_per_bit']:.1f} µm²"])
    a, b = macros[0], macros[-1]
    per_bit = (b["area"] - a["area"]) / (b["bits"] - a["bits"])
    fixed = a["area"] - per_bit * a["bits"]
    # the prose says: latches clearly smaller than flops; at 1 KiB the macro beats flops;
    # and the macro's fixed periphery alone is bigger than the whole flip-flop register file
    ok = 0.5 < area["regfile_latch"] / area["regfile"] < 0.7 and a["area"] < area["ram1k"] and fixed > area["regfile"]
    if not ok:
        return pg.error(f"rfchoice：{area}，外围 {fixed:.0f}，和正文的说法对不上")
    note = (f'<p class="supsum">全部是 sky130 的 tt 工艺角。SRAM 宏的面积是它的外形（LEF 里的 SIZE）；按两个宏粗算，每多一位约 {per_bit:.1f} µm²，'
            f'不管容量多小都要付的外围电路约 {fixed:,.0f} µm²。</p>')
    return html_table(["存的东西", "容量", "端口", "做法", "面积", "每位"], rows, align="....rr") + note


@gen("asiccorners")
def asiccorners(pg, pos, kw, cap):
    """One design synthesized against the tt / ss / ff libraries: path delay, flip-flop timing, period estimate."""
    top = kw.get("top", "rv32_core")
    label = {"tt": "典型 tt", "ss": "慢 ss", "ff": "快 ff"}
    cond = {"tt": "1.80 V，25 °C", "ss": "1.60 V，100 °C", "ff": "1.95 V，−40 °C"}
    rows, f = [], {}
    for c in ("ss", "tt", "ff"):
        s, err = _synth(top, c)
        if err:
            return pg.error(err)
        f[c] = s["fmax_mhz"]
        rows.append([label[c], cond[c], f"{s['levels']} 级，{s['delay_ps']:,.0f} ps", f"{s['tcq_ps']:.0f} ps", f"{s['tsu_ps']:.0f} ps",
                     f"{s['period_ps'] / 1000:.2f} ns", f"{s['fmax_mhz']:.0f} MHz"])
    # the prose says: slow corner clearly slowest, fast corner fastest, and the slow-corner estimate lands near a 50 MHz target
    # … and the typical corner lands around 100 MHz (compared with the FPGA in the prose), slowest to fastest about 3×
    if not (f["ss"] < f["tt"] < f["ff"] and 42 < f["ss"] < 60 and 80 < f["tt"] < 125 and 2.5 < f["ff"] / f["ss"] < 4.5):
        return pg.error(f"asiccorners：{f}，和正文的说法对不上，请改正文")
    return html_table(["工艺角", "电压、温度", "最长的组合路径", "时钟到输出", "建立时间", "周期至少", "频率估计"], rows, align="..rrrrr")
