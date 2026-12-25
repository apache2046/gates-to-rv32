"""第 fpga 章的生成器：小 FPGA 的位流、配置位的图、芯片平面图、资源表、整个系统的布局。"""
import json
import re
import statistics
import sys

from genlib import GenError, chart_figure, data_block, escape, gen, need, run, table
import chart
import markup
from runner import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import fpga_view as fv  # noqa: E402

SOC = ["soc/rtl/mbus_*.sv", "soc/rtl/uart16*.sv", "soc/rtl/sfifo.sv", "soc/rtl/arb_rr.sv", "soc/rtl/clint.sv", "soc/rtl/plic.sv", "soc/rtl/gpio.sv", "soc/rtl/finisher.sv", "soc/rtl/soc_top.sv",
       "cpu/sys/rtl/*.sv", "fpga/board/rtl/por.sv", "fpga/board/rtl/soc_fpga.sv", "soc/sw/lib/*", "soc/sw/apps/hello/*"]


def check(ok, what):
    if not ok:
        raise GenError(f"正文里的这句话不再成立：{what}")


@gen("fpga_minidata")
def minidata(pg, pos, kw, cap):
    out = {}
    for c, name in (("cnt4", "4 位计数器"), ("seq101", "找 101 的状态机"), ("add3", "3 位加法器")):
        r = run(f"make -s mini-{c}", "fpga/mini", save=[f"build/{c}.bits"])
        out[c] = {"name": name, "bits": r.files[f"build/{c}.bits"].read_text().replace("\n", "")}
        check(len(out[c]["bits"]) == 632, "位流 632 位")
    return data_block("fpga-mini", out)


@gen("fpga_tile")
def tile(pg, pos, kw, cap):
    d = json.loads(run("make -s bits", "fpga/cell").out)
    n = d["count"]
    check((n["lut"], n["wire"]) == (128, 637), "一个逻辑块里 128 位真值表、637 位管连线")
    role = {"L": "gold", "F": "seq", "W": "data", "M": "ctl"}
    c, x0, y0 = 14, 20, 60
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {54 * c + 76} {16 * c + 78}" width="{54 * c + 76}" height="{16 * c + 78}" role="img">']
    x = x0
    for k, name, cnt in (("L", "真值表", n["lut"]), ("F", "触发器、进位的设置", n["ff"]), ("W", "连线：接通哪些开关", n["wire"]), ("M", "其他", n["misc"]), ("", "没用上", 864 - sum(n.values()))):
        o.append(f'<rect x="{x}" y="16" width="14" height="14" rx="3" class="{"b-" + role[k] if k else "f-paper"}" stroke-width="1"/><text x="{x + 20}" y="28" class="f-ink">{name} {cnt} 位</text>')
        x += 20 + 14.5 * len(name) + (62 if len(name) < 8 else 78)
    for r in range(16):
        for i in range(54):
            k, one = d["kind"][r][i], d["rows"][r][i] == "1"
            cls = ("b-" if one else "f-") + role[k] if k in role else "f-paper"
            o.append(f'<rect x="{x0 + i * c + 1}" y="{y0 + r * c + 1}" width="{c - 2}" height="{c - 2}" rx="2" class="{cls}" stroke-width=".7"/>')
    o.append("</svg>")
    return markup.figure(pg, "".join(o), cap, cls="chart", ident="fpga_tile", src="实测数据", zoom=True)


@gen("fpga_chips")
def chips(pg, pos, kw, cap):
    art = []
    for chip, name in (("up5k", "iCE40 UP5K"), ("gw1n-9", "Gowin GW1NR-9"), ("ecp5-25", "ECP5 LFE5U-25F")):
        m = fv.load_map(chip)
        art.append(fv.draw(chip, px=6 if chip != "ecp5-25" else 5.6, title=f"{name}　{m['w']} × {m['h']} 格"))
    return markup.figure(pg, "".join(art), cap, cls="chart", ident="fpga_chips", src="实测数据", zoom=True)


@gen("fpga_route")
def route(pg, pos, kw, cap):
    r = run('make -s route NET="step[9]"', "fpga/cell", save=["build/route.json"], deps=["fpga/style/tone.sv"])
    n = int(need(r, r"一共 (\d+) 段线"))
    check(n >= 8, "这根线换了八段以上")
    d = json.loads(r.files["build/route.json"].read_text())["step[9]$SB_IO_IN"]
    mp, px = fv.load_map("up5k"), 13
    base = fv.draw("up5k", px=px)
    H = mp["h"]
    cx, cy = (lambda x: 4 + x * px + px / 2), (lambda y: 4 + (H - 1 - y) * px + px / 2)
    w = d["wires"]

    def back(name):
        p = [w[name]]
        while p[-1]["from"]:
            p.append(w[p[-1]["from"]])
        return p[::-1]
    steps = max((back(k) for k in w), key=len)
    pts = [tuple(int(v) for v in re.match(r"X(\d+)/Y(\d+)", d["driver"]).groups())] + [tuple(s["at"]) for s in steps[1:]]
    o = ['<path d="M' + " L".join(f"{cx(x):.1f},{cy(y):.1f}" for x, y in pts) + '" class="b-none s-hot" stroke-width="2.6" stroke-linejoin="round"/>']
    seen = []
    for p in pts:
        if p not in seen:
            seen.append(p)
    o += [f'<circle cx="{cx(x):.1f}" cy="{cy(y):.1f}" r="4" class="b-hot"/>' for x, y in seen]
    lab = 4 + mp["w"] * px + 14
    o.append(f'<text x="{lab}" y="{cy(seen[0][1]) + 4:.0f}" class="f-ink">输入脚：step[9] 从这里进来</text>')
    o.append(f'<text x="{lab}" y="{cy(seen[len(seen) // 2][1]) + 4:.0f}" class="f-ink">每个红点是一个接通了的开关</text>')
    o.append(f'<text x="{lab}" y="{cy(seen[-1][1]) + 4:.0f}" class="f-ink">终点：加法器第 9 位的查找表</text>')
    W = lab + 220
    svg = re.sub(r'viewBox="0 0 [\d.]+ ([\d.]+)" width="[\d.]+"', rf'viewBox="0 0 {W} \1" width="{W}"', base, count=1).replace("</svg>", "".join(o) + "</svg>")
    return markup.figure(pg, svg, cap, cls="chart", ident="fpga_route", src="实测数据", zoom=True)


@gen("fpga_fn")
def fn(pg, pos, kw, cap):
    d = json.loads(run("make -s fnjson", "fpga/style").out)
    xs = ["4", "5", "6", "7", "8"]
    check(d["Artix-7"][2] == 1 and d["iCE40"][2] >= 8, "6 个输入：6 输入查找表 1 张，4 输入的要八九张")
    names = [("iCE40", "iCE40"), ("ECP5", "ECP5"), ("Gowin", "Gowin"), ("Artix-7", "Artix-7（LUT6）")]
    art = chart.group_col(xs, [(n, d[k]) for k, n in names], title="一个找不出规律的函数，要几张查找表", xlabel="输入的个数", pw=560, h=270)
    return chart_figure(pg, [art], cap, ["输入"] + [n for _, n in names], [[x] + [str(d[k][i]) for k, _ in names] for i, x in enumerate(xs)], ident="fpga_fn")


@gen("fpga_style")
def style(pg, pos, kw, cap):
    rows = json.loads(run("make -s json", "fpga/style").out)
    by = {(r["file"], r["params"]): r["use"] for r in rows}
    check(by["delay_ff", ""]["ECP5"]["FF"] == 512 and by["delay_ring", ""]["ECP5"].get("FF", 0) < 20, "延迟线：512 只触发器 对 十几只")
    check(by["ram_old", ""]["ECP5"]["FF"] == 76 and "FF" not in by["ram_norw", ""]["ECP5"], "保证读旧值要多 76 只触发器")
    check(by["mul_reg", ""]["ECP5"]["FF"] == 64 and "FF" not in by["mul_reg", ""]["iCE40"], "寄存器只在 iCE40 上并进了乘法块")
    hot = {"块RAM", "DSP"}
    unit = {"LUT": "LUT", "进位": "进位", "FF": "FF", "LUTRAM": "小 RAM", "块RAM": "块 RAM", "DSP": "DSP"}

    def cell(use):
        t = [f"<b>{use[k]} {unit[k]}</b>" if k in hot else f"{use[k]} {unit[k]}" for k in unit if use.get(k)]
        return " · ".join(t) or "0"
    out, last = [], ""
    for r in rows:
        if r["group"] != last:
            last = r["group"]
            out.append([f"<b>{escape(last)}</b>", "", "", ""])
        name = ("└ " if r["sub"] else "") + escape(r["text"])
        out.append([f'<span title="{escape(r["file"])}.sv">{name}</span>'] + [cell(r["use"][f]) for f in ("iCE40", "ECP5", "Gowin")])
    return markup.figure(pg, '<div style="text-align:left">' + table(["写法", "iCE40 UP5K", "ECP5", "Gowin GW2A"], out) + "</div>", cap, cls="chart", ident="fpga_style", src="实测数据", zoom=False)


@gen("fpga_parts")
def parts(pg, pos, kw, cap):
    d = json.loads(run("make -s parts", "fpga/soc", deps=SOC).out)
    core = sum(r["use"].get("lut", 0) for r in d[:6])
    total = sum(r["use"].get("lut", 0) for r in d)
    check(core / total > .75, "八成在处理器里")
    art = chart.hbar_chart([(r["name"], r["use"].get("lut", 0)) for r in d], title="整个系统：每一部分占多少个查找表位置", w=760)
    return chart_figure(pg, [art], cap, ["部分", "查找表位置", "触发器", "块 RAM", "乘法器"],
                        [[r["name"]] + [str(r["use"].get(k, 0) or "") for k in ("lut", "ff", "bram", "dsp")] for r in d], ident="fpga_parts")


@gen("fpga_plan")
def plan(pg, pos, kw, cap):
    chip, extra = pos[0], " ".join(f"{k}={v}" for k, v in kw.items())
    tag = chip + ("_multi" if kw.get("CPU") else "")
    r = run(f"make -s plan CHIP={chip} {extra}".strip(), "fpga/soc", deps=SOC, save=[f"build/{tag}.svg"], timeout=7200)
    t = run("make -s place CHIP=up5k CPU=multi RAMK=8", "fpga/soc", deps=SOC, timeout=7200) if chip == "up5k" else ""
    if chip == "up5k":
        check(55 <= need(t, r"逻辑单元  \d+ / 5280（(\d+)%）") <= 62 and need(t, r"块 RAM  (\d+) / 30") == 20, "小系统用掉将近六成的格子，20 块块 RAM")
    svg = re.sub(r"<style>.*?</style>", "", r.files[f"build/{tag}.svg"].read_text(encoding="utf-8"), flags=re.S)
    leg = []
    for i, m in enumerate(re.findall(r"^(.)  (.*?)：查找表 (\d+)，触发器 (\d+)，硬块 (\d+)$", r.out, re.M)):
        if not int(m[2]):
            continue
        color = "b-io" if m[0] == "灰" else f"c-f{i + 1}"
        leg.append(f'<span style="white-space:nowrap;margin-right:1.1em"><svg width="12" height="12" style="display:inline;vertical-align:-1px"><rect width="12" height="12" rx="3" class="{color}"/></svg> {escape(m[1])} {m[2]}</span>')
    return markup.figure(pg, svg + f'<div style="font-size:.86em;line-height:1.9">{"".join(leg)}</div>', cap, cls="chart", ident=f"fpga_plan_{tag.replace('-', '_')}", src="实测数据", zoom=True)


@gen("fpga_fir_wave")
def fir_wave(pg, pos, kw, cap):
    """滤波器仿真出来的输入和输出：每个周期一个点"""
    r = run("make -s wave", "fpga/fir", save=["build/wave.txt"])
    rows = [tuple(int(v) / 32768 for v in x.split()) for x in r.files["build/wave.txt"].read_text().splitlines()][40:240]
    jump = [max(abs(b[i] - a[i]) for a, b in zip(rows, rows[1:])) for i in (0, 1)]
    check(jump[0] > 5 * jump[1], "输出比输入平滑得多")
    x0, y0, dx, H = 52, 46, 3.9, 210
    X, Y = (lambda n: x0 + n * dx), (lambda v: y0 + H / 2 - v * H / 2)
    W = X(199) + 16
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {y0 + H + 40}" width="{W:.0f}" height="{y0 + H + 40}" role="img" aria-label="滤波器的输入和输出">']
    for i, (cls, name) in enumerate((("c-s1", "输入 x"), ("c-s2", "输出 y"))):
        thick = ' style="stroke-width:3"' if i else ""
        o.append(f'<line class="c-line {cls}" x1="{x0 + 90 * i}" y1="18" x2="{x0 + 90 * i + 20}" y2="18"{thick}/><text class="c-leg" x="{x0 + 90 * i + 27}" y="22">{name}</text>')
    for v in (-1, -.5, 0, .5, 1):
        o.append(f'<line class="{"c-axis" if v == 0 else "c-grid"}" x1="{x0}" y1="{Y(v):.1f}" x2="{X(199):.1f}" y2="{Y(v):.1f}"/><text class="c-tick" x="{x0 - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{v:g}</text>')
    for n in range(0, 200, 25):
        o.append(f'<text class="c-tick" x="{X(n):.1f}" y="{y0 + H + 18}" text-anchor="middle">{n}</text>')
    o.append(f'<text class="c-tick" x="{X(100):.1f}" y="{y0 + H + 36}" text-anchor="middle">第几个周期（每个周期一个样本）</text>')
    for i, (cls, w) in enumerate((("c-s1", 1.2), ("c-s2", 3))):
        o.append(f'<polyline class="c-line {cls}" style="stroke-width:{w}" points="{" ".join(f"{X(n):.1f},{Y(v[i]):.1f}" for n, v in enumerate(rows))}"/>')
    o.append("</svg>")
    return markup.figure(pg, "".join(o), cap, cls="chart", ident="fpga_fir_wave", src="实测数据", zoom=True)


@gen("fpga_fir_table")
def fir_table(pg, pos, kw, cap):
    have = [f for f in (f"fpga/pnr/results/{n}.json" for n in ("fir_direct", "fir_tree", "fir_transposed")) if (ROOT / f).exists()]
    d = json.loads(run("make -s json", "fpga/fir", deps=have).out)
    a, b, c = d["fir_direct"], d["fir_tree"], d["fir_transposed"]
    check((a["dsp"], c["dsp"]) == (16, 8) and not (a["inside"] or b["inside"] or c["inside"]), "直接型 16 个乘法块，转置型 8 个，里面的寄存器一组也没有用")
    check(a["lut"] > 1000 and a["carry"] <= 34 and b["lut"] == c["lut"] == 0, "直接型的加法是压缩树加一条进位链，一千多张查找表")
    rows, ready = [], all(len(r["fmax"]) >= 5 for r in d.values())
    for r in d.values():
        f = sorted(r["fmax"])
        speed = f"<b>{statistics.median(f):.0f} MHz</b>（{f[0]:.0f} – {f[-1]:.0f}）" if ready else '<span style="color:var(--hot);font-weight:650">〔待测〕</span>'
        rows.append([r["text"], f"{r['latency']} 个周期", str(r["dsp"]), str(r["lut"]), str(r["carry"]), str(r["ff"]), speed])
    if not ready:
        pg.warns.append("待测：三种滤波器的最高频率（make -C fpga/fir speed）")
    elif not statistics.median(a["fmax"]) < statistics.median(c["fmax"]) < statistics.median(b["fmax"]):
        pg.warns.append("滤波器：红线越短频率越高，这句话和实测不符，要改正文")
    elif not 2.25 < statistics.median(b["fmax"]) / statistics.median(a["fmax"]) < 2.5:
        pg.warns.append("滤波器：最快的是最慢的将近两倍半，这句话和实测不符，要改正文")
    return markup.figure(pg, '<div style="text-align:left">' + table(["写法", "延迟", "乘法块", "查找表", "进位（位）", "触发器", "最高频率"], rows) + "</div>", cap, cls="chart", ident="fpga_fir_table", src="实测数据", zoom=False)
