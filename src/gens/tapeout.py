"""“芯片的一生与工艺库”的生成器：数字来自工艺库文件（经 tools/libview.py、lefview.py 读出）和两份公开的资料。"""
from __future__ import annotations

import json
from datetime import date
from html import escape

import chart
import markup
import runner
from figlib import Fig
from genlib import chart_figure, data_block, gen, table

SCOPE = ["asic/Makefile"]


def tool(cmd: str) -> dict:
    """运行 tools/ 里的读库工具，取回 JSON。"""
    res = runner.run(f"python3 -B ../tools/{cmd} --json", "asic", scope=SCOPE)
    if res.rc:
        raise RuntimeError(f"{cmd} 返回 {res.rc}\n{res.out[-800:]}")
    return json.loads(res.out)


def lookup(t: dict, slew: float, load: float) -> float:
    """在一张延迟表上双线性插值（和 libview.py 里的一样，另写一遍，正好互相核对）。"""
    xs, ys, v = t["idx1"], t["idx2"], t["rows"]
    seg = lambda q, x: max(0, min(sum(1 for k in q if k <= x) - 1, len(q) - 2))
    i, j = seg(xs, slew), seg(ys, load)
    a, b = (load - ys[j]) / (ys[j + 1] - ys[j]), (slew - xs[i]) / (xs[i + 1] - xs[i])
    row = [v[k][j] * (1 - a) + v[k][j + 1] * a for k in (i, i + 1)]
    return row[0] * (1 - b) + row[1] * b


def cell(name: str, corner: str = "tt") -> dict:
    return tool(f"libview.py cell {name} {corner}")["cell"]


def arc(c: dict, table_name: str = "cell_rise") -> dict:
    return next(a for a in c["arcs"] if table_name in a["tables"])["tables"]


def draw(pg, f: Fig, cap: str, ident: str, src: str = "") -> str:
    for w in f.lint():
        pg.warns.append(f"图 {ident}：{w}")
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=ident, src=src)


# ───────────────────────── 一次真实流片的日期 ─────────────────────────
# https://factory.openecos.com/public-site-data/shuttles/ecos55-2512.json，2026-12-25 打开；状态“Completed”，最后更新 2026-07-26
D = lambda s: date.fromisoformat(s)
PHASES = [("设计、签核", "2025-10-31", "2026-01-23", "comb"), ("提交", "2026-01-23", "2026-02-03", "ctl"), ("核对数据", "2026-02-03", "2026-03-01", "ctl"),
          ("晶圆制造", "2026-03-01", "2026-05-06", "seq"), ("切割", "2026-05-06", "2026-05-18", "data"), ("封装", "2026-05-18", "2026-06-30", "data"), ("点亮、发货", "2026-06-30", "2026-07-07", "mem")]
LAYERS = [("隔离和阱", "mem", "ACT 03-05,DNW 03-06,Core PW 03-08,IO PW 03-09,Core NW 03-11,IO NW 03-12"),
          ("调阈值", "data", "HVTN 03-14,RVTN 03-15,HVTP 03-17,RVTP 03-18"), ("栅极", "hot", "G2 03-20,NPO 03-21,POLY 03-23"),
          ("源极和漏极", "seq", "IO NLDD 03-24,Core NLDD 03-26,IO PLDD 03-27,Core PLDD 03-29,NP 03-30,PP 04-01,ESD 04-02,SAB 04-04"),
          ("接触孔、金属、通孔", "ctl", "CT 04-05,M1 04-07,Via1 04-08,M2 04-10,Via2 04-11,M3 04-13,Via3 04-14,M4 04-16,Via4 04-17,M5 04-19,T4V2 04-20,T4M2 04-22"),
          ("引脚", "io", "RV 04-23,APL 04-25,COVER 04-26")]


@gen("tapeout_shuttle")
def shuttle(pg, pos, kw, cap):
    f = Fig(860, 432)
    t0, t1 = D("2025-10-31"), D("2026-07-07")
    x0, wide = 14, 832
    X = lambda d: x0 + wide * (d - t0).days / (t1 - t0).days
    f.text(x0, 16, "全程：2025 年 10 月 31 日截止报名，2026 年 7 月 7 日发货", 14, "f-ink", anchor="start", weight=700)
    for m in ("2025-11", "2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06", "2026-07"):
        x = X(D(m + "-01"))
        f.raw(f'<path d="M{x:.1f},50 V104" class="b-none s-line" stroke-width="1"/>')
        f.text(x + 3, 40, str(int(m[5:])) + " 月", 11, "f-dim", anchor="start")
    for name, a, b, role in PHASES:
        xa, xb = X(D(a)), X(D(b))
        f.raw(f'<rect x="{xa + .8:.1f}" y="56" width="{xb - xa - 1.6:.1f}" height="40" rx="5" class="f-{role}" stroke-width="1.3"/>')
        days = (D(b) - D(a)).days
        if xb - xa > 120:
            f.text((xa + xb) / 2, 69, name, 12.5, "f-ink", weight=650)
            f.text((xa + xb) / 2, 86, f"{days} 天", 11.5, "f-ink2")
        elif xb - xa > 60:
            f.text((xa + xb) / 2, 69, name[:5], 11.5, "f-ink", weight=650)
            f.text((xa + xb) / 2, 86, f"{days} 天", 11, "f-ink2")
        else:
            f.text((xa + xb) / 2, 76, name[:2], 11.5, "f-ink", weight=650)
    tp = X(D("2026-02-03"))
    f.wire((tp, 128), "v", 100, role="hot", width=2)
    f.text(tp, 139, "2 月 3 日 tape-out", 12, "t-hot", weight=700)
    # 晶圆制造的两个月放大
    a, b = D("2026-03-01"), D("2026-05-06")
    Z = lambda d: x0 + 10 + (wide - 30) * (d - a).days / (b - a).days
    f.raw(f'<path d="M{X(a):.1f},98 L{x0},166 H{x0 + wide} L{X(b):.1f},98" class="b-none s-seq" stroke-width="1" stroke-dasharray="4 4"/>')
    f.text(x0 + 330, 184, "放大：晶圆制造的 66 天里，36 块掩膜一块一块往上印", 14, "f-ink", weight=700)
    y = 306
    f.raw(f'<path d="M{Z(a):.1f},{y} H{Z(b):.1f}" class="b-none s-ink" stroke-width="1.4"/>')
    n = 0
    for group, role, text in LAYERS:
        xs = []
        for item in text.split(","):
            name, _, md = item.rpartition(" ")
            x = Z(D(f"2026-{md}"))
            xs.append(x)
            up = y - 28 - 19 * (3 - n % 4)                          # 四级台阶，从高到低，引线不会穿过别人的字
            f.raw(f'<path d="M{x:.1f},{y} V{up:.1f}" class="b-none s-{role}" stroke-width="1" opacity=".55"/>')
            f.raw(f'<circle cx="{x:.1f}" cy="{y}" r="4.6" class="b-{role}"/>')
            f.text(x + 2, up, name, 11.5, "f-ink", anchor="start", weight=600)
            n += 1
        f.raw(f'<path d="M{xs[0] - 7:.1f},{y + 14} v6 H{xs[-1] + 7:.1f} v-6" class="b-none s-{role}" stroke-width="1.6"/>')
        cx = min(max((xs[0] + xs[-1]) / 2, 60), 800)
        f.text(cx, y + 36, group, 12, f"t-{role}", weight=700)
        f.text(cx, y + 54, f"{len(xs)} 块", 11.5, "f-ink2")
    if n != 36:
        raise RuntimeError(f"掩膜层数是 {n}，正文写的是 36")
    for d, lab in ((a, "3 月 1 日投片"), (b, "5 月 6 日出片")):
        x = Z(d)
        f.raw(f'<path d="M{x:.1f},{y - 8} V{y + 74}" class="b-none s-hot" stroke-width="1.6"/>')
        f.text(x, y + 86, lab, 12, "t-hot", weight=700, anchor="start" if d == a else "end")
    f.text(x0 + 330, y + 108, "前 22 块做晶体管，后 14 块做连线和引脚", 12.5, "f-ink2")
    return draw(pg, f, cap, "tapeout_shuttle", "公布的日期")


# ───────────────────────── 拼车价格 ─────────────────────────
# https://europractice-ic.com/schedules-prices-2027/，2026-12-25 打开：GlobalFoundries 标准 MPW，每 mm² 的欧元价，和最小计费面积（mm²）
PRICES = [("130 nm（BCDlite）", 1760, 12), ("55 nm（BCDlite / LPe）", 5420, 9), ("45 nm（RFSOI）", 9350, 12), ("28 nm（SLPe）", 12430, 4), ("22 nm（FDX）", 17820, 4), ("12 nm（LP+）", 27500, 4)]


@gen("tapeout_price")
def price(pg, pos, kw, cap):
    svg = chart.hbar_chart([(n, p) for n, p, _ in PRICES], title="多项目晶圆，每平方毫米多少欧元", w=640, bar=20)
    rows = [[escape(n), f"{p:,}", str(m), f"{p * m:,}"] for n, p, m in PRICES]
    return chart_figure(pg, [svg], cap, ["工艺", "欧元 / mm²", "至少买几 mm²", "最少要付（欧元）"], rows, ident="tapeout_price", src="Europractice 2027")


# ───────────────────────── 一个单元：晶体管、外形、数字 ─────────────────────────
PIN_ROLE = {"VPWR": "gold", "VGND": "io", "Y": "comb", "Q": "comb", "X": "comb", "COUT": "comb", "SUM": "comb"}


def _shapes(f: Fig, lef: dict, x: float, y: float, s: float, labels: bool) -> None:
    """按比例画 LEF 里的图形。(x, y) 是单元左上角，s 是每微米几个像素。"""
    w, h = lef["size"]
    px, py = lambda v: x + v * s, lambda v: y + (h - v) * s
    f.raw(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w * s:.1f}" height="{h * s:.1f}" class="f-paper" stroke-width="1.3"/>')

    def rect(r, role, op=1.0):
        a, b, c, d = r
        b, d = max(b, 0), min(d, h)
        f.raw(f'<rect x="{px(a):.1f}" y="{py(d):.1f}" width="{(c - a) * s:.1f}" height="{(d - b) * s:.1f}" class="b-{role}" opacity="{op}"/>')
    for layer, g in lef["obs"].items():
        if layer == "li1":
            for r in g["rects"]:
                rect(r, "io", .35)
    for p in lef["pins"]:
        role = PIN_ROLE.get(p["name"], "ctl")
        for layer, g in p["layers"].items():
            for r in g["rects"]:
                if layer == "met1" or layer == "li1":
                    rect(r, role, .3 if layer == "met1" else .85)
        if labels and p["layers"].get("li1"):
            r = max(p["layers"]["li1"]["rects"], key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
            if p["name"] not in ("VPWR", "VGND"):
                f.text(px((r[0] + r[2]) / 2), py((r[1] + r[3]) / 2), p["name"], 12.5, "b-paper", weight=700, mono=True)


@gen("tapeout_cell")
def cellcard(pg, pos, kw, cap):
    name = "nand2_1"
    lef, sp, c = tool(f"lefview.py lef {name}"), tool(f"lefview.py spice {name}"), cell(name)
    f = Fig(860, 350)
    w = {d["name"]: d["w_um"] for d in sp["devices"]}
    # 左：晶体管
    f.text(150, 18, "晶体管（.spice）", 14, "f-ink", weight=700)
    p0, p1 = f.fet("p", 92, 92, s=1.0), f.fet("p", 214, 92, s=1.0)
    n1, n2 = f.fet("n", 153, 186, s=1.0), f.fet("n", 153, 258, s=1.0)
    f.line(66, 52, 240, 52, role="gold", width=2.6)
    f.line(110, 306, 196, 306, role="io", width=2.6)
    f.text(256, 52, "VPWR", 11.5, "t-gold", anchor="start", weight=700, mono=True)
    f.text(212, 306, "VGND", 11.5, "t-io", anchor="start", weight=700, mono=True)
    for p in (p0, p1):
        f.wire(p["t"], "v", 52, arrow=False)
    f.wire(p0["b"], "v", 138, "h", 214, arrow=False, radius=0)
    f.wire(p1["b"], "v", 138, arrow=False)
    f.wire((153, 138), "v", n1["t"][1], arrow=False)
    f.wire(n1["b"], "v", n2["t"][1], arrow=False)
    f.wire(n2["b"], "v", 306, arrow=False)
    f.wire((214, 138), "h", 262, role="comb")
    f.text(274, 138, "Y", 13, "t-comb", weight=700, mono=True)
    for t, lab, g in ((p0, "A", "X0"), (p1, "B", "X1"), (n1, "A", "X3"), (n2, "B", "X2")):
        f.text(t["g"][0] - 9, t["g"][1], lab, 13, "t-ctl", weight=700, mono=True)
        f.text(t["t"][0] + 10, t["g"][1], f"{g}  宽 {w[g]:g} µm", 11, "f-ink2", anchor="start")
    # 中：外形
    s, x, y = 94, 404, 48
    f.text(x + lef["size"][0] * s / 2, 18, "外形（.lef），按比例", 14, "f-ink", weight=700)
    _shapes(f, lef, x, y, s, True)
    W, H = lef["size"][0] * s, lef["size"][1] * s
    f.wire((x, y + H + 14), "h", x + W, both=True, width=1.2)
    f.text(x + W / 2, y + H + 29, f"{lef['size'][0]:g} µm", 12, "f-ink", weight=650)
    f.wire((x - 14, y), "v", y + H, both=True, width=1.2)
    f.text(x - 22, y + H / 2, f"{lef['size'][1]:g}\nµm", 12, "f-ink", weight=650, anchor="end")
    f.text(x + W + 8, y + 12, "电源轨", 11.5, "t-gold", anchor="start", weight=650)
    f.text(x + W + 8, y + H - 10, "地轨", 11.5, "t-io", anchor="start", weight=650)
    # 右：数字
    pins = {p["name"]: p for p in c["pins"]}
    t = arc(c)["cell_rise"]
    f.text(726, 18, "数字（.lib，典型工艺角）", 14, "f-ink", weight=700)
    rows = [("面积", f"{c['area']:.4f} µm²"), ("功能", pins["Y"]["function"]), ("A 脚的电容", f"{pins['A']['capacitance'] * 1000:.2f} fF"), ("B 脚的电容", f"{pins['B']['capacitance'] * 1000:.2f} fF"),
            ("最多带", f"{t['idx2'][-1] * 1000:.0f} fF"), ("A → Y 的延迟", f"{min(map(min, t['rows'])) * 1000:.0f} … {max(map(max, t['rows'])) * 1000:.0f} ps")]
    for i, (k, v) in enumerate(rows):
        yy = 60 + i * 43
        f.raw(f'<rect x="596" y="{yy - 16}" width="258" height="34" rx="7" class="f-{"gold" if i == 5 else "io"}" stroke-width="1"/>')
        f.text(608, yy + 1, k, 12.5, "f-ink2", anchor="start")
        f.text(844, yy + 1, v, 13, "f-ink", anchor="end", mono=v.isascii(), weight=650)
    if abs(lef["size"][0] * lef["size"][1] - c["area"]) > 1e-6:
        raise RuntimeError("LEF 的宽乘高和 Liberty 的面积对不上")
    return draw(pg, f, cap, "tapeout_cell", "sky130 库文件")


@gen("tapeout_table")
def nldm_table(pg, pos, kw, cap):
    t = arc(cell("nand2_1"))["cell_rise"]
    rows = [f"{x * 1000:.0f} ps" for x in t["idx1"]]
    cols = [f"{x * 1000:.3g} fF" for x in t["idx2"]]
    vals = [[v * 1000 for v in r] for r in t["rows"]]
    svg = chart.heat(rows, cols, vals, title="nand2_1，A → Y，输出上升：延迟（ps）", unit=" ps", xlabel="横着：输出带的负载　　竖着：输入的转换时间", cw=88, rh=32, digits=0)
    return markup.figure(pg, svg, cap, cls="chart", ident="tapeout_table", src="sky130 库文件", zoom=False)


@gen("tapeout_tables")
def tables(pg, pos, kw, cap):
    """给部件 nldm 用的真实延迟表。"""
    out = {}
    for name in ("inv_1", "inv_4", "nand2_1", "nand2_4", "nor2_1", "xor2_1"):
        c = cell(name)
        a = next(a for a in c["arcs"] if "cell_rise" in a["tables"])
        t = a["tables"]
        out[name] = {"arc": f"{a['related_pin']} → {a['pin']}", "slew": t["cell_rise"]["idx1"], "load": t["cell_rise"]["idx2"],
                     "delay": t["cell_rise"]["rows"], "tran": t["rise_transition"]["rows"], "area": c["area"]}
    return data_block("nldm-data", out)


# ───────────────────────── 驱动强度 ─────────────────────────
@gen("tapeout_drive")
def drive(pg, pos, kw, cap):
    names, loads, slew = ("inv_1", "inv_2", "inv_4", "inv_8"), [2, 20, 40, 60, 80, 100, 120, 140], 0.05
    cells = {n: cell(n) for n in names}
    curve = {n: [lookup(arc(c)["cell_rise"], slew, q / 1000) * 1000 for q in loads] for n, c in cells.items()}
    if (round(curve["inv_1"][-1]), round(curve["inv_8"][-1])) != (826, 181):
        raise RuntimeError(f"驱动强度的曲线和正文说的不一样：{curve}")
    svg = chart.line_chart([(n, curve[n]) for n in names], [str(q) for q in loads], title="反相器的延迟（ps），输入转换时间 50 ps", xlabel="输出负载（fF）", unit=" ps", pw=430, h=300)
    cin = lambda c: next(p["capacitance"] for p in c["pins"] if p["direction"] == "input") * 1000
    rows = [[escape(n), f"{cells[n]['area']:.2f}", f"{cin(cells[n]):.1f}", *[f"{v:.0f}" for v in curve[n]]] for n in names]
    return chart_figure(pg, [svg], cap, ["单元", "面积 µm²", "输入电容 fF", *[f"{q} fF" for q in loads]], rows, ident="tapeout_drive", src="sky130 库文件")


# ───────────────────────── 一行单元 ─────────────────────────
@gen("tapeout_row")
def row(pg, pos, kw, cap):
    names = ["inv_1", "nand2_1", "nor2_1", "mux2_1", "tapvpwrvgnd_1", "dfxtp_1", "fill_1", "xor2_1", "decap_3"]
    lefs = [tool(f"lefview.py lef {n}") for n in names]
    total = sum(q["size"][0] for q in lefs)
    s = 846 / total
    h = lefs[0]["size"][1] * s
    if any(abs(q["size"][1] - 2.72) > 1e-9 for q in lefs):
        raise RuntimeError("有单元不是 2.72 µm 高")
    f = Fig(860, h + 78)
    x = 7.0
    for n, q in zip(names, lefs):
        w = q["size"][0] * s
        _shapes(f, q, x, 26, s, False)
        idle = n.split("_")[0] in ("tapvpwrvgnd", "fill", "decap")
        short = {"tapvpwrvgnd_1": "tap", "fill_1": "fill"}.get(n, n)
        f.text(x + w / 2, 26 + h + 16, short, 11.5 if w > 38 else 11, "t-hot" if idle else "f-ink", mono=True, weight=650, over=w < 30)
        x += w
    f.text(8, 11, "电源轨 VPWR：左右相接，自动连成一条", 12, "t-gold", anchor="start", weight=650)
    f.text(852, 11, "所有单元都高 2.72 µm，宽度是 0.46 µm 的整数倍", 12, "f-ink2", anchor="end")
    f.text(8, 26 + h + 38, "地轨 VGND", 12, "t-io", anchor="start", weight=650)
    f.text(852, 26 + h + 38, "紫色：输入脚   蓝色：输出脚   灰色：单元内部的连线   红字：没有逻辑功能的单元", 12, "f-ink2", anchor="end")
    for q in lefs:
        k = q["size"][0] / 0.46
        if abs(k - round(k)) > 1e-6:
            raise RuntimeError(f"{q['name']} 的宽度不是 0.46 的整数倍")
    return draw(pg, f, cap, "tapeout_row", "sky130 LEF，按比例")


# ───────────────────────── 时序单元的面积；工艺角 ─────────────────────────
@gen("tapeout_flops")
def flops(pg, pos, kw, cap):
    seq = {r["cell"]: r for r in tool("libview.py seq")["rows"]}
    items = [("nand2_1  与非门，当尺子", cell("nand2_1")["area"]), ("dlxtp_1  锁存器", seq["dlxtp_1"]["area"]), ("dlclkp_1  时钟门控", seq["dlclkp_1"]["area"]), ("dfxtp_1  D 触发器", seq["dfxtp_1"]["area"]),
             ("dfrtp_1  加异步复位", seq["dfrtp_1"]["area"]), ("sdfxtp_1  加扫描", seq["sdfxtp_1"]["area"]), ("edfxtp_1  加使能", seq["edfxtp_1"]["area"]), ("sedfxtp_1  加扫描和使能", seq["sedfxtp_1"]["area"])]
    svg = chart.hbar_chart([(a, round(b, 1)) for a, b in items], title="面积（µm²）", w=640)
    ge = items[0][1]
    return chart_figure(pg, [svg], cap, ["单元", "面积 µm²", "合几个与非门"], [[escape(a), f"{b:.4f}", f"{b / ge:.1f}"] for a, b in items], ident="tapeout_flops", src="sky130 库文件")


@gen("tapeout_corners")
def corners(pg, pos, kw, cap):
    names = [("inv_1", "反相器"), ("nand2_1", "与非门"), ("xor2_1", "异或门"), ("dfxtp_1", "触发器，时钟到输出")]
    data = {n: tool(f"libview.py corners {n}") for n, _ in names}
    val = {n: [next(m for m in d["metrics"] if m["key"].endswith("_rise"))["values"][k] * 1000 for k in (2, 0, 1)] for n, d in data.items()}
    for n, v in val.items():
        if not v[0] < v[1] < v[2]:
            raise RuntimeError(f"{n} 在三个工艺角的快慢次序不对：{v}")
    svg = chart.group_col([t for _, t in names], [("快 ff", [val[n][0] for n, _ in names]), ("典型 tt", [val[n][1] for n, _ in names]), ("慢 ss", [val[n][2] for n, _ in names])],
                          title="同一个单元，同一个工作点，三个工艺角下的延迟（ps）", unit=" ps", pw=560, digits=0)
    rows = [[escape(t), *[f"{x:.0f}" for x in val[n]], f"{val[n][2] / val[n][0]:.1f} 倍"] for n, t in names]
    return chart_figure(pg, [svg], cap, ["", "快 ff", "典型 tt", "慢 ss", "最慢 ÷ 最快"], rows, ident="tapeout_corners", src="sky130 库文件")


@gen("tapeout_libs")
def libs(pg, pos, kw, cap):
    """三个工艺库并排：全部数字现读。"""
    rows, keys = [], ("sky130", "ihp", "ics55")
    cen = {k: tool(f"libview.py census --pdk {k}") for k in keys}
    lef = {k: tool(f"lefview.py lef {n} --pdk {k}") for k, n in (("sky130", "nand2_1"), ("ihp", "nand2_1"), ("ics55", "NAND2X1"))}
    kind = lambda k, name: next(q for q in cen[k]["kinds"] if q["kind"] == name)["cells"]
    rows = [["工厂", "SkyWater（美国）", "IHP（德国）", "浙江创芯 ICsprout"], ["节点", "130 nm", "130 nm", "55 nm"], ["许可证", "Apache-2.0", "Apache-2.0", "Apache-2.0"],
            ["标准单元", *[f"{cen[k]['cells']} 个" for k in keys]], ["其中触发器、锁存器", *[f"{kind(k, 'ff') + kind(k, 'latch')} 个" for k in keys]],
            ["核心电压", *[f"{next(o for o in cen[k]['operating_conditions'] if o['voltage'])['voltage']:g} V" for k in keys]],
            ["单元高度", *[f"{lef[k]['size'][1]:g} µm" for k in keys]], ["最小与非门的面积", *[f"{cen[k]['ge_area']:g} µm²" for k in keys]]]
    return table(["", "<code>sky130</code>", "<code>ihp</code>", "<code>ics55</code>"], [[escape(c) for c in r] for r in rows], ".rrr")


@gen("tapeout_yield")
def yields(pg, pos, kw, cap):
    """边长加倍的后果：用练习 dpw 的参考答案算（300 mm 晶圆，边缘 3 mm，切割道 0.08 mm，每平方厘米 0.5 个缺陷）。"""
    res = runner.run("""python3 -B -c "import sys; sys.path.insert(0, 'sol'); import dpw; print([(s, dpw.dies(s, s), dpw.good(s, s, 0.5), dpw.cost(s, s, 1.0, 0.5)) for s in (5, 10, 20)])" """.strip(), "asic", scope=["asic/sol/dpw.py"])
    data = eval(res.out, {"__builtins__": {}})                                          # noqa: S307 - 自己刚打印出来的一串数
    base = data[0][3]
    if not (abs(data[1][3] / base - 5.9) < 0.05 and round(100 * data[0][2]) == 88 and round(100 * data[1][2]) == 61):
        raise RuntimeError(f"正文写的是 5.9 倍、88%、61%，现在算出来是 {data}")
    rows = [[f"{s} × {s} mm", f"{s * s} mm²", f"{n:,}", f"{100 * y:.0f}%", f"{n * y:,.0f}", f"{c / base:.1f} 倍"] for s, n, y, c in data]
    return table(["芯片", "面积", "一片切出几颗", "好的比例", "好的几颗", "每颗好芯片分摊的晶圆钱"], rows, ".rrrrr")
