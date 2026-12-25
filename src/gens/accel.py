"""自定义指令与矩阵加速器：动画部件的数据（来自真的波形）、周期对照表、roofline、Amdahl、FPGA 上的面积和频率。"""
from __future__ import annotations

import json
import math
import re
import sys

import chart
import markup
import wave
from genlib import GenError, chart_figure, data_block, escape, gen, need, run, table
from runner import ROOT

LAB = "soc/accel"
SOC = "soc"


# ───────────────────────── 两种流法的动画：每个单元每个周期的数，从波形里读 ─────────────────────────
def _num(bits: str, signed: bool = True) -> int:
    if "x" in bits or "z" in bits:
        return 0
    v = int(bits, 2)
    return v - (1 << len(bits)) if signed and bits[0] == "1" else v


@gen("accel_flow")
def accel_flow(pg, pos, kw, cap):
    res = run("make -s sim-dataflow", LAB, save=["build/dataflow.vcd"])
    v = wave.Vcd(res.files["build/dataflow.vcd"])
    n = 4

    def at(name: str, t: int) -> str:
        return v.get(name).at(t)

    ns = 10**6 // v.tick_fs                                            # 波形里一个 ns 是几格
    start = next(t for t in range(0, v.end, 5 * ns) if at("tb_dataflow.rst", t) == "0" and at("tb_dataflow.op", t) != "00")
    before, after = (lambda c: start + (10 * c + 4) * ns), (lambda c: start + (10 * c + 6) * ns)      # 时钟沿在每个周期的正中间

    def cells(unit: str, t: int, now: list[str], then: list[str], unsigned: tuple = ()) -> list[list[int]]:
        out = []
        for r in range(n):
            for c in range(n):
                p = f"tb_dataflow.{unit}.g_row[{r}].g_col[{c}].u_pe."
                out.append([_num(at(p + s, before(t)), s not in unsigned) for s in now] + [_num(at(p + s, after(t))) for s in then])
        return out
    os_ = [cells("os", t, ["op_in", "a_in", "b_in"], ["acc", "res"], ("op_in",)) for t in range(4 + n + 2 * n - 1 + n * n + 1)]
    ws = [cells("ws", t, ["load", "held", "x_in", "sum_in"], ["sum_out", "held"], ("load",)) for t in range(n + n + 2 * n)]
    # 从喂进去的数反推出题目，再用普通的乘法核对最后的结果：波形读错了位置，这里就会报出来
    w = [[os_[4 + k + i][n * i][1] for k in range(n)] for i in range(n)]
    x = [[os_[4 + k + j][j][2] for k in range(n)] for j in range(n)]
    bias = [_num("".join(f"{os_[t + i][n * i][1] & 255:08b}" for t in (3, 2, 1, 0))) for i in range(n)]
    want = [[bias[i] + sum(w[i][k] * x[j][k] for k in range(n)) for i in range(n)] for j in range(n)]
    first = 4 + n + 2 * n - 1                                          # 从这个周期起，阵列往外挪结果
    got = [[os_[first - 1][n * i + j][4] for i in range(n)] for j in range(n)]
    out = [os_[first - 1 + p][0][4] for p in range(n * n)]
    down = [[ws[n + j + n - 1 + i][n * (n - 1) + i][4] for i in range(n)] for j in range(n)]
    if not (want == got == down and out == [want[j][i] for j in range(n) for i in range(n)]):
        raise GenError(f"波形里的结果和直接算的不一样：{want} {got} {down} {out}")
    return data_block("accel-flow", {"n": n, "w": w, "x": x, "bias": bias, "sum": want, "first": first, "os": os_, "ws": ws})


# ───────────────────────── 正文里的说法要和这次运行对得上 ─────────────────────────
def _check(ok: bool, what: str) -> None:
    if not ok:
        raise GenError(f"正文里的这句话不再成立：{what}")


def _wait(pg, what: str) -> str:
    """还没有量的数：页面上写明，构建时给一条警告；量完重新构建，记号自己消失"""
    pg.warns.append(f"待测：{what}")
    return '<span style="color:var(--hot);font-weight:650">〔待测〕</span>'


def _job(n: int, shape: str) -> dict[str, float]:
    """加速器单独做一件活：测试台打印的周期账"""
    out = run(f"make -s vsim-accel N={n} ONE={shape} PLUS=+show", LAB).out
    m = re.search(r"(\d+) 个乘加，(\d+) 个周期.*送数 (\d+)，等数据 (\d+)，等结果送走 (\d+)，收尾 (\d+)", out)
    if not m or "PASS" not in out:
        raise GenError(out[-600:])
    macs, cyc, step, starve, block, rest = map(int, m.groups())
    p = {k: int(v) for k, v in (t.split("=") for t in shape.split(","))}
    tiles = -(-p["M"] // n)                                            # 权重分几组
    fit = 512 // (p["K"] // 4 + 1)
    passes = 1 if p.get("slots", fit) >= tiles else -(-p["P"] // n)    # 权重要从头搬几遍
    size = p["P"] * p["K"] + passes * p["M"] * (p["K"] + 4) + p["P"] * tiles * n * (4 if p.get("raw") else 1)
    return {"macs": macs, "cyc": cyc, "step": step, "starve": starve, "block": block, "rest": rest, "bytes": size, "rate": macs / cyc, "reuse": macs / size}


@gen("accel_slots")
def accel_slots(pg, pos, kw, cap):
    """同一件活，缓冲的三种用法"""
    base = "K=64,M=32,P=64,raw=0"
    rows, got = [], {}
    for key, name, s in (("one", "各放一组：装完再算，算完再装", "slots=1,xslots=1"), ("two", "各放两组：算着一组，装着另一组", "slots=2,xslots=2"),
                         ("all", "4 组权重全放下，只搬一遍", "slots=4,xslots=2")):
        j = got[key] = _job(8, f"{base},{s}")
        rows.append([name, f"{j['bytes']:,.0f}", f"{j['cyc']:,.0f}", f"{j['step']:,.0f}", f"{j['starve']:,.0f}", f"{j['rate']:.1f}"])
    _check(got["one"]["step"] == got["two"]["step"] == got["all"]["step"], "三种用法送数的周期一样多")
    _check(.72 < got["two"]["cyc"] / got["one"]["cyc"] < .8, "双缓冲省下两成多")
    _check(1.9 < got["two"]["cyc"] / got["all"]["cyc"] < 2.4, "权重常驻又快了一倍多")
    _check(got["two"]["starve"] > 1.5 * got["two"]["step"], "双缓冲以后，等数据的时间仍然比送数的长")
    return table(["缓冲怎么用", "总线上搬了多少字节", "一共几个周期", "往阵列里送数", "等数据", "每个周期几个乘加"], rows, ".rrrrr")


@gen("accel_timeline")
def accel_timeline(pg, pos, kw, cap):
    """三种用法的时间线，从波形里读：总线在装什么、阵列在不在收数、结果在不在往外挪"""
    from figlib import Fig
    panels = []
    for name, s in (("各放一组", "slots=1,xslots=1"), ("各放两组", "slots=2,xslots=2"), ("权重常驻", "slots=3,xslots=2")):
        res = run(f"make -s sim-accel N=4 ONE=K=32,M=12,P=12,raw=0,{s}", LAB, save=["build/accel.vcd"])
        v = wave.Vcd(res.files["build/accel.vcd"])
        busy = v.get("dut.busy")
        t0 = next(t for t, b in zip(busy.times, busy.vals) if b == "1")
        t1 = next(t for t, b in zip(busy.times, busy.vals) if b == "0" and t > t0)
        tick = 10 * 10**6 // v.tick_fs
        bars = []
        for c in range((t1 - t0) // tick):
            t = t0 + c * tick + tick // 2
            on = lambda s: v.get(s).at(t) == "1"                        # noqa: E731
            bars.append(("W" if on("dut.u_load.is_w") else "X") if on("dut.u_load.busy") else "")
            bars[-1] = (bars[-1], on("dut.u_feed.step"), on("dut.u_out.busy"))
        panels.append((name, bars))
    longest = max(len(b) for _, b in panels)
    _check(len(panels[0][1]) > len(panels[1][1]) > len(panels[2][1]), "三种用法一种比一种快")
    x0, scale = 176, 640 / longest
    f = Fig(840, 34 + 92 * len(panels) + 22)
    f.pill(300, 14, "装权重", role="ctl"), f.pill(380, 14, "装输入", role="data"), f.pill(474, 14, "往阵列送数", role="comb"), f.pill(572, 14, "挪结果", role="seq")
    for p, (name, bars) in enumerate(panels):
        y = 42 + 92 * p
        f.text(16, y + 28, name, 13.5, "f-ink", anchor="start", weight=650)
        f.text(16, y + 48, f"{len(bars)} 个周期", 12, "f-ink2", anchor="start")
        for r, (lab, pick) in enumerate((("总线", lambda b: {"W": "ctl", "X": "data"}.get(b[0])), ("阵列", lambda b: "comb" if b[1] else None),
                                         ("结果", lambda b: "seq" if b[2] else None))):
            yy = y + r * 24
            f.text(x0 - 10, yy + 9, lab, 11.5, "f-ink2", anchor="end")
            f.rect(x0, yy, len(bars) * scale, 18, "f-paper", 2, 'stroke-width=".8"')
            c = 0
            while c < len(bars):
                e = c
                while e < len(bars) and pick(bars[e]) == pick(bars[c]):
                    e += 1
                if pick(bars[c]):
                    f.rect(x0 + c * scale, yy, (e - c) * scale, 18, "b-" + pick(bars[c]), 0)
                c = e
    y = 42 + 92 * len(panels) - 8
    for c in range(0, longest + 1, 100):
        f.text(x0 + c * scale, y, str(c), 11, "f-ink2", mono=True)
    for w in f.lint():
        pg.warns.append(f"accel_timeline：{w}")
    return markup.figure(pg, f.svg(), cap, cls="drawn", ident="accel_timeline", src="从仿真波形画出")


def _cpu() -> dict[int, float]:
    """处理器的几种写法，每个乘加几个周期：matmul 的第 1、4 种，dot4 的第 4 种"""
    a = run('make -s run-matmul PLUS="--max 50M"', SOC).out
    b = run('make -s run-dot4 LOCKSTEP=1 PLUS="--max 50M"', SOC).out
    return {"c": need(a, r"^4 .*?(\d+\.\d\d)"), "insn": need(b, r"^4 dot4a\S*\s+(\d+\.\d\d)")}


@gen("accel_roof")
def accel_roof(pg, pos, kw, cap):
    cpu = _cpu()
    shapes = [("A", "8 × 128 乘 128 × 128，结果 int32", "K=128,M=8,P=128,raw=1"), ("B", "网络的第一层，100 张图", "K=64,M=32,P=100,raw=0"),
              ("C", "48 × 128 乘 128 × 128", "K=128,M=48,P=128,raw=0")]
    pts = [("C 程序", 1.0, 1 / cpu["c"], 3), ("dot4a", 1.0, 1 / cpu["insn"], 3)]
    rows = [["C 程序，展开", "处理器", "1（推算）", "4.0", f"{1 / cpu['c']:.2f}"], ["dot4a，展开", "处理器", "1（推算）", "4.0", f"{1 / cpu['insn']:.2f}"]]
    got = {}
    for n, k in ((8, 1), (4, 2)):
        for tag, text, shape in shapes:
            j = got[tag, n] = _job(n, shape)
            pts.append((tag, j["reuse"], j["rate"], k))
            rows.append([f"{tag}：{text}", f"{n} × {n}", f"{j['reuse']:.1f}", f"{min(4 * j['reuse'], n * n):.1f}", f"{j['rate']:.1f}"])
    for (tag, n), j in got.items():
        _check(j["rate"] <= min(4 * j["reuse"], n * n), f"{tag} {n}×{n} 不可能超过屋顶")
    _check(got["A", 8]["cyc"] * 1.3 < got["A", 4]["cyc"] < got["A", 8]["cyc"] * 1.6, "A 这件活，8 × 8 只比 4 × 4 快四成多")
    _check(3.4 < got["C", 4]["cyc"] / got["C", 8]["cyc"] < 3.75, "C 这件活，8 × 8 的速度是 4 × 4 的三倍半左右")
    b, c = got["B", 8], got["C", 8]
    _check(.18 < b["block"] / b["cyc"] < .24 and c["block"] < .01 * c["cyc"], "B 有两成的时间在等结果挪走，C 几乎不用等")
    _check(c["starve"] > .9 * (c["cyc"] - c["step"]), "C 差的那些，几乎都是在等数据")
    _check(5.9 < got["A", 8]["reuse"] < 6.3 and 26.5 < got["C", 8]["reuse"] < 27.5, "A 每个字节 6 个乘加，C 每个字节 27 个")
    W, H, ml, mr, mt, mb = 700, 430, 62, 96, 60, 48
    X = lambda v: ml + (W - ml - mr) * (math.log2(v) + 1) / 7                  # noqa: E731     0.5 … 64
    Y = lambda v: H - mb - (H - mt - mb) * (math.log2(v) + 3) / 10             # noqa: E731     0.125 … 128
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="roofline">',
         '<text class="c-title" x="12" y="18">每个周期做几个乘加，和每搬一个字节能做几个乘加（两轴每格翻一倍）</text>']
    lx = 12
    for k, name in ((1, "8 × 8 的阵列"), (2, "4 × 4 的阵列"), (3, "处理器")):
        o.append(f'<circle class="c-f{k}" cx="{lx + 5}" cy="38" r="5"/><text class="c-leg" x="{lx + 16}" y="42">{name}</text>')
        lx += 120
    for e in range(-3, 8):
        o.append(f'<line class="c-grid" x1="{ml}" y1="{Y(2.0**e):.1f}" x2="{W - mr}" y2="{Y(2.0**e):.1f}"/><text class="c-tick" x="{ml - 8}" y="{Y(2.0**e) + 4:.1f}" text-anchor="end">{2.0**e:g}</text>')
    for e in range(-1, 7):
        o.append(f'<line class="c-grid" x1="{X(2.0**e):.1f}" y1="{mt}" x2="{X(2.0**e):.1f}" y2="{H - mb}"/><text class="c-tick" x="{X(2.0**e):.1f}" y="{H - mb + 17}" text-anchor="middle">{2.0**e:g}</text>')
    o.append(f'<text class="c-tick" x="{(ml + W - mr) / 2}" y="{H - 8}" text-anchor="middle">每搬 1 个字节做几个乘加</text>')
    o.append(f'<path class="c-line" stroke="var(--ink2)" d="M{X(.5):.1f},{Y(2):.1f} L{X(16):.1f},{Y(64):.1f}"/>')
    o.append(f'<text class="c-lab" transform="translate({X(2.45):.1f},{Y(12.4):.1f}) rotate({math.degrees(math.atan2(Y(64) - Y(2), X(16) - X(.5))):.1f})" text-anchor="middle">总线：每个周期 4 个字节</text>')
    for v, k, name in ((64, 1, "8 × 8：64"), (16, 2, "4 × 4：16"), (4, 3, "dot4：4")):
        o.append(f'<path class="c-line c-s{k}" d="M{X(v / 4):.1f},{Y(v):.1f} H{W - mr}"/><text class="c-lab" x="{W - mr + 8}" y="{Y(v) + 4:.1f}">{name}</text>')
    for lab, x, y, k in pts:
        dx, anchor, dy = 10, "start", -10 if k == 1 else 16
        o.append(f'<circle class="c-dot c-f{k}" cx="{X(x):.1f}" cy="{Y(y):.1f}" r="6"/><text class="c-lab" x="{X(x) + dx:.1f}" y="{Y(y) + dy:.1f}" text-anchor="{anchor}">{lab}</text>')
        o.append(f'<circle class="c-hit" cx="{X(x):.1f}" cy="{Y(y):.1f}" r="13" tabindex="0" data-tip="{lab}：每个字节 {x:.1f} 个乘加，每个周期 {y:.2f} 个"/>')
    return chart_figure(pg, ["".join(o) + "</svg>"], cap, ["哪件活", "谁来做", "每个字节几个乘加", "屋顶：每个周期最多", "实测"], rows, ident="accel_roof", align="..rrr")


def _digits(more: str = "") -> dict[str, list[int]]:
    """四种办法，每张图的周期：[第一层, 舍入, 第二层, 挑最大, 合计]"""
    out = run(f'make -s run-digits {more} PLUS="--max 50M"'.replace("  ", " "), SOC).out
    rows = {m[1]: [int(v) for v in m[2].split()] for m in re.finditer(r"^([1-4]) \S.*?((?:\s+\d+){5})\s+91/100", out, re.M)}
    if len(rows) != 4:
        raise GenError(f"digits 的输出认不出来\n{out[-800:]}")
    return rows


@gen("accel_share")
def accel_share(pg, pos, kw, cap):
    r = _digits()
    c, insn, soft, hard = (r[k] for k in "1234")
    _check(130 < c[0] / hard[0] < 190 and 55 < c[4] / hard[4] < 75, "第一层快了一百多倍，整体快了六十多倍")
    _check(.45 < hard[3] / hard[4] < .55, "最后剩下的时间里，挑最大的占一半")
    _check(c[3] / c[4] < .01, "挑最大的原来不到百分之一")
    _check(.7 < soft[1] / soft[4] < .85, "阵列加 C 舍入：舍入占四分之三以上")
    names = ["第一层", "舍入", "第二层", "挑最大的"]
    lab = ["C 程序", "dot4a", "阵列，C 舍入", "阵列，硬件舍入"]
    art = chart.stack_hbar([(f"{a}（{x[4]:,} 个周期）", [100 * v / sum(x[:4]) for v in x[:4]]) for a, x in zip(lab, (c, insn, soft, hard))], names,
                           title="每张图的时间花在哪一步，占百分之几", unit="%", digits=0, w=760)
    return chart_figure(pg, [art], cap, ["做法", *names, "合计"], [[a, *(f"{v:,}" for v in x)] for a, x in zip(lab, (c, insn, soft, hard))], ident="accel_share")


@gen("accel_batch")
def accel_batch(pg, pos, kw, cap):
    rows, got = [], {}
    for b in (1, 10, 100):
        x = got[b] = _digits("" if b == 100 else f"DEFS=-DBATCH={b}")["4"]
        rows.append([f"{b} 张", *(f"{v:,}" for v in x), f"{x[4] * b:,}"])
    _check(12 < got[1][4] / got[100][4] < 17, "一次一张，每张要多花十几倍的时间")
    _check(2.7 < got[1][0] / 568 < 3.2, "一次一张时，第一层是理论下限 568 个周期的将近三倍")
    return table(["一次做几张", "第一层", "舍入", "第二层", "挑最大的", "平均每张", "这一批做完要多久"], rows, ".rrrrrr")


@gen("accel_digits")
def accel_digits(pg, pos, kw, cap):
    """测试集里的几张图，和整数网络的回答"""
    from figlib import Fig
    d = json.loads(run("python3 -B quantize.py --json 0,1,2,3,5,7,8,13", LAB, deps=["soc/accel/data"]).out)
    f = Fig(840, 156)
    w = 9
    for i, p in enumerate(d):
        x = 22 + i * 102
        for k, v in enumerate(p["x"]):
            if v:
                f.raw(f'<rect x="{x + k % 8 * w}" y="{14 + k // 8 * w}" width="{w}" height="{w}" class="b-ink" opacity="{v / 16:.2f}"/>')
        f.raw(f'<rect x="{x}" y="14" width="{8 * w}" height="{8 * w}" class="b-none s-line" stroke-width="1"/>')
        good = p["says"] == p["label"]
        f.text(x + 4 * w, 106, f"看成 {p['says']}", 13, "f-ink" if good else "t-hot", weight=650)
        f.text(x + 4 * w, 128, "对" if good else f"其实是 {p['label']}", 12, "f-ink2" if good else "t-hot")
    _check(sum(p["says"] != p["label"] for p in d) == 2, "图里有两张认错了")
    return markup.figure(pg, f.svg(), cap, cls="drawn", ident="accel_digits", src="数据：UCI Optical Recognition of Handwritten Digits，CC BY 4.0")


@gen("accel_fpga")
def accel_fpga(pg, pos, kw, cap):
    out = run("python3 -B fpga.py --area", LAB, timeout=3600).out
    stored = ROOT / LAB / "results/fpga.json"
    done = json.loads(stored.read_text()) if stored.exists() else {}
    sys.path.insert(0, str(ROOT / LAB))
    import fpga
    rows, area = [], {}
    for name, (text, _module, _params, _options, chip, _what) in fpga.CASES.items():
        m = re.search(rf"^{name}\s+查找表 (\d+)，触发器 (\d+)，乘法器块 (\d+)，块 RAM (\d+)", out, re.M)
        area[name] = list(map(int, m.groups()))
        d = done.get(name, {})
        if not chip:
            mhz = "–"
        elif d.get("version") == fpga.version(fpga.CASES[name]):
            mhz = f"{sorted(d['mhz'])[len(d['mhz']) // 2]:.0f} MHz"
        else:
            mhz = _wait(pg, f"{text} 的最高频率")
        rows.append([text, *(f"{v:,}" for v in area[name]), mhz])
    _check(area["pe"][2] == 1 and area["pelut"][2] == 0, "一个单元一个乘法器块")
    more = area["pelut"][0] - area["pe"][0]
    _check(area["n4"][2] - 16 == area["n8"][2] - 64 == 5, "另外 5 个乘法器块两边都一样")
    _check(1.8 < area["n8"][0] / area["n4"][0] < 2.3, "8 × 8 的查找表是 4 × 4 的两倍左右")
    _check(64 * more > .5 * area["n8"][0], "64 个乘法器全用查找表搭，要多花整个加速器一半以上的查找表")
    return (table(["", "查找表", "触发器", "乘法器块", "块 RAM", "最高频率"], rows, ".rrrrr")
            + f"<p>头两行一减，一个 8 位的乘法器值 {more} 个查找表。阵列里有 64 个，全用查找表搭要 {64 * more:,} 个，而整个加速器别的部分加起来才 {area['n8'][0]:,} 个。"
              "所以 FPGA 里才预先放好了一排排乘法器块。</p>")
