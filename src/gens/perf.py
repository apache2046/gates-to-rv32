"""《性能分析》（perf）按实测数据画的图和表。数据全部来自 cpu/perf 的 make 目标（perf.py --json）：仿真，和 hw.py 量的频率、面积。

硬件的数字还没有量齐时，perf_table、perf_scatter、perf_steps、perf_data 会报错，并说清楚用哪条命令去量。
"""
from __future__ import annotations

import json
import math
import re
from html import escape

import chart
import markup
import runner
from figlib import Fig
from genlib import GenError, chart_figure, data_block, gen, table

LAB = "cpu/perf"
# 量具和被量的东西。结果另外按内容存在 cpu/perf/build/perf.json 里，所以这里宁可多写几样：重跑一遍也只是读回来
SCOPE = [f"{LAB}/{x}" for x in ("perf.py", "gauge.py", "hw.py", "designs.txt", "prog/*.c", "rtl/*.sv", "tb/*", "runtime/*")] + [f"cpu/{d}/*.sv" for d in ("single", "multi", "pipe", "trap", "dual", "ooo", "sys/rtl")] \
    + ["cpu/sys/flow.py", "cpu/sys/tb/*.cpp"] + [f"cpu/bench/{x}" for x in ("build.py", "kernels", "coremark", "dhrystone", "runtime")]
HARD = SCOPE + [f"{LAB}/results/hardware.json", "cpu/sys/results/hardware.json"]


def measured(cmd: str, scope: list[str] = SCOPE, timeout: int = 14400) -> dict:
    """运行一条打印 JSON 的命令，返回最后一行的数据；失败就把它说的话原样报出来。"""
    res = runner.run(cmd, LAB, scope=scope, timeout=timeout)
    last = res.out.strip().split("\n")[-1]
    if res.rc or not last.startswith("{"):
        res.forget()
        raise GenError(f"`{cmd}`（{LAB}）返回 {res.rc}\n{res.out[-1500:]}")
    return json.loads(last)


def claim(kw: dict, got: dict[str, object]) -> None:
    """正文写了什么数，就在 must= 里再写一遍；和实测对不上，构建就报错。must="a=1.23;b=4" """
    for item in filter(None, kw.get("must", "").split(";")):
        k, _, want = item.partition("=")
        if k not in got:
            raise GenError(f"must= 里的 {k} 没有这一项，有的是 {sorted(got)}")
        if str(got[k]) != want:
            raise GenError(f"正文说 {k} 是 {want}，实测是 {got[k]}")


def drawn(pg, f: Fig, name: str, cap: str, src: str) -> str:
    for w in f.lint():
        pg.warns.append(f"图 {name}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=name, src=src)


def under(html: str, cap: str, pg) -> str:
    return html + (f'<p class="runcap">{markup.inline(cap, pg)}</p>' if cap else "")


def code(s: str) -> str:
    return f"<code>{escape(s)}</code>"


# ─────────────────────────── 周期去了哪里 ───────────────────────────
@gen("perf_top")
def perf_top(pg, pos, kw, cap):
    """十二个程序，每条指令平均多少个周期，分成五类。must="list.4=3.07"（第 4 类：存储器；0 是执行）"""
    lat = kw.get("lat", "10")
    d = measured(f"make -s top LAT={lat} FLAGS=--json")
    parts = {p: [r["insns"]] + r["lost"] for p, r in d["rows"].items()}
    per = {p: [x / d["rows"][p]["insns"] for x in v] for p, v in parts.items()}
    claim(kw, {f"{p}.{k}": f"{x:.2f}" for p, v in per.items() for k, x in enumerate(v)} | {f"{p}.cpi": f"{r['cpi']:.2f}" for p, r in d["rows"].items()} | {f"{p}.miss": str(r["miss"]) for p, r in d["rows"].items()})
    order = sorted(per, key=lambda p: sum(per[p]))
    rows = [[code(p), f"{d['rows'][p]['insns']:,}", f"{d['rows'][p]['cycles']:,}", f"<b>{d['rows'][p]['cpi']:.2f}</b>"] + [f"{x:.2f}" for x in per[p]] for p in order]
    return chart_figure(pg, [chart.stack_hbar([(p, per[p]) for p in order], d["groups"], title=f"每条指令平均用几个周期（core_sys，latency {lat}）", w=850, digits=2)], cap,
                        ["程序", "指令数", "周期数", "CPI"] + d["groups"], rows, ident="perf_top", src=f"make top LAT={lat}")


@gen("perf_lat")
def perf_lat(pg, pos, kw, cap):
    """同一颗核，存储器慢下来以后的 CPI。show= 画哪几个程序。"""
    lats = [1, 10, 30]
    d = {t: measured(f"make -s top LAT={t} FLAGS=--json")["rows"] for t in lats}
    names = list(d[1])
    mean = {t: math.exp(sum(math.log(d[t][p]["cpi"]) for p in names) / len(names)) for t in lats}
    claim(kw, {f"{p}.{t}": f"{d[t][p]['cpi']:.2f}" for p in names for t in lats} | {f"mean.{t}": f"{mean[t]:.2f}" for t in lats})
    show = kw["show"].split(",")
    rows = [[code(p)] + [f"{d[t][p]['cpi']:.2f}" for t in lats] + [f"{d[30][p]['cpi'] / d[1][p]['cpi']:.2f} 倍"] for p in names] + [["<b>几何平均</b>"] + [f"<b>{mean[t]:.2f}</b>" for t in lats] + [f"<b>{mean[30] / mean[1]:.2f} 倍</b>"]]
    return chart_figure(pg, [chart.line_chart([(p, [d[t][p]["cpi"] for t in lats]) for p in show], [str(t) for t in lats], title="CPI", xlabel="存储器的 latency（周期）", pw=430, h=290)], cap,
                        ["程序"] + [f"latency {t}" for t in lats] + ["30 是 1 的"], rows, ident="perf_lat", src="make top LAT=1、10、30")


# ─────────────────────────── 大表和散点图 ───────────────────────────
HOW = ("指令数和周期数用十个程序分别量，再取几何平均。每 MHz 的速度：同样的时钟频率下，单周期算 1。存储器一律用最快的：小核和宽核当个周期就拿到数，core_sys 的 latency 是 1，前面有自己的 cache。"
       "频率：ECP5-25 上取几个种子的中位数；乱序核放不进去，用的是大一号的 ECP5-85，布线也换了一种算法（nextpnr 的 router2），双发射换到那块芯片上是 {big:.1f} MHz。sky130 是典型角，没有算连线。面积不算存储器，core_sys 另有一块 RAM。")


def big(kw) -> dict:
    d = measured("make -s table FLAGS=--json", HARD)
    got = {}
    for c, r in d["rows"].items():
        got |= {f"{c}.{k}": f"{r[k]:.2f}" for k in ("insns", "cpi", "speed_per_mhz", "fpga_speed", "asic_speed", "per_kge")} | {f"{c}.ecp5": f"{r['ecp5']:.1f}", f"{c}.sky130": f"{r['sky130']:.0f}", f"{c}.kge": f"{r['kge']:.1f}", f"{c}.mips": f"{r['mips']:.0f}"}
        got |= {f"{c}.at{t}": f"{v:.2f}" for t, v in r["speed_at"].items()} | {f"{c}.ns{t}": f"{v:.2f}" for t, v in r["period"].items()}
    rank = lambda f: ",".join(sorted(d["rows"], key=lambda c: -f(d["rows"][c])))                                  # noqa: E731 - 从快到慢
    got |= {f"rank.{t}": rank(lambda r, t=t: r["speed_at"][t]) for t in ("1", "2", "4")} | {"rank.ecp5": rank(lambda r: r["fpga_speed"]), "rank.kge": rank(lambda r: r["per_kge"])}
    got |= {"ram": str(d["rows"]["sys"]["ram_bits"]), "dual.ecp5_85": f"{d['rows']['dual']['ecp5_85']:.1f}"}
    claim(kw, got)
    return d


@gen("perf_table")
def perf_table(pg, pos, kw, cap):
    d = big(kw)["rows"]
    col = {k: max(r[k] for r in d.values()) for k in ("speed_per_mhz", "ecp5", "fpga_speed", "sky130", "asic_speed", "per_kge")} | {k: min(r[k] for r in d.values()) for k in ("insns", "cpi", "kge")}

    def cell(r, k, f):
        return f"<b>{r[k]:{f}}</b>" if abs(r[k] - col[k]) < 1e-9 else f"{r[k]:{f}}"
    rows = [[escape(r["name"]), cell(r, "insns", ".2f"), cell(r, "cpi", ".2f"), cell(r, "speed_per_mhz", ".2f"), cell(r, "ecp5", ".1f"), cell(r, "fpga_speed", ".2f"), cell(r, "sky130", ".0f"), cell(r, "asic_speed", ".2f"),
             cell(r, "kge", ".1f") + (f"<br><small>另有 {r['ram_bits'] / 8192:.1f} KiB 的 RAM</small>" if r["ram_bits"] else ""), cell(r, "per_kge", ".2f")] for r in d.values()]
    css = "<style>.perfbig td{padding:6px 8px;font-size:13.6px}.perfbig th{padding:6px 8px;font-size:12.6px;line-height:1.4}.perfbig small{color:var(--ink3);font-size:11.6px}</style>"
    head = ["", "指令数", "CPI", "每 MHz<br>的速度", "ECP5<br>MHz", "ECP5<br>上的速度", "sky130<br>MHz", "sky130<br>上的速度", "千门", "速度 ÷ 面积"]
    return css + under(table(head, rows, align="." + "r" * 9, cls="perfbig"), cap, pg) + f'<p class="runcap">{escape(HOW.format(big=d["dual"]["ecp5_85"]))}</p>'


SHORT = {"single": "单周期", "multi": "多周期", "pipe": "五级流水", "trap": "加上 trap", "sys": "顺序核", "dual": "双发射", "ooo": "乱序"}


@gen("perf_speed")
def perf_speed(pg, pos, kw, cap):
    """每颗核三根柱子：同样的频率下多快；各自跑到自己在 ECP5、sky130 上的最高频率，又是多快。"""
    d = big({k: v for k, v in kw.items() if k == "must"})["rows"]
    series = [("每 MHz", "speed_per_mhz"), ("在 ECP5 上", "fpga_speed"), ("在 sky130 上", "asic_speed")]
    rows = [[escape(r["name"])] + [f"{r[k]:.2f}" for _, k in series] for r in d.values()]
    return chart_figure(pg, [chart.group_col([SHORT[c] for c in d], [(n, [r[k] for r in d.values()]) for n, k in series], title="十个程序平均，单周期是 1", pw=770, h=290, digits=2, ref=(1.0, ""))], cap,
                        ["速度"] + [n for n, _ in series], rows, ident="perf_speed", src="make table")


def pareto(points: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    """x 越小越好，y 越大越好。留下没有被别的点同时盖过两样的。"""
    best, out = -1.0, []
    for p in sorted(points, key=lambda p: (p[1], -p[2])):
        if p[2] > best:
            out.append(p)
            best = p[2]
    return out


def place(names: list[tuple[str, float, float, bool]], lines: list[tuple], grid: list[float], ticks: list[tuple], left: float, right: float) -> dict[str, tuple[float, float, str]]:
    """给散点图的每个名字找一个空地方。names = [(名字, x, y, 在不在线上)]；lines：虚线的每一段；grid：横格线的 y；ticks：刻度文字的框。
    四个角挨个试，压到别的名字、点、刻度最不好，压到虚线其次，压到格线算最轻的。"""
    taken, out = ticks + [(x - 7, y - 7, x + 7, y + 7) for _, x, y, _ in names], {}
    for name, x, y, on in sorted(names, key=lambda n: n[1]):
        tw, best = chart._tw(name), None
        corners = [(-11, -8), (11, 18), (-11, 18), (11, -8)]                 # 左上、右下、左下、右上
        for k, (dx, dy) in enumerate(corners if on else corners[1:] + corners[:1]):
            x0 = x + dx - (tw if dx < 0 else 0)
            box = (x0 - 2, y + dy - 11, x0 + tw + 2, y + dy + 3)

            def hits(b, box=box):
                return box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3]
            cost = k + 1000 * (box[0] < left or box[2] > right) + 300 * sum(map(hits, taken)) + 60 * sum(map(hits, lines)) + 6 * sum(box[1] < g < box[3] for g in grid)
            if best is None or cost < best[0]:
                best = (cost, x + dx, y + dy, "end" if dx < 0 else "start", box)
        taken.append(best[4])
        out[name] = best[1:4]
    return out


def front_chart(points: list[tuple[str, float, float]], *, title: str, xlabel: str, ylabel: str, w: int = 760, h: int = 420) -> tuple[str, list[str]]:
    """散点图，加上一条阶梯线：走在线上的，没有哪一颗核能比它又小又快。"""
    front = pareto(points)
    ml, mt, mb, mr = 58, 74, 44, 24
    pw, ph = w - ml - mr, h - mt - mb
    xt, yt = chart.nice_ticks(max(p[1] for p in points) * 1.05, 5), chart.nice_ticks(max(p[2] for p in points) * 1.05, 5)
    X, Y = lambda v: ml + pw * v / xt[-1], lambda v: mt + ph - ph * v / yt[-1]                       # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">', f'<text class="c-title" x="12" y="18">{escape(title)}</text>']
    lx = 12.0
    for k, name in enumerate(("没有谁又小又快地胜过它", "有别的核又小又快")):
        o.append(f'<circle class="c-f{k + 1}" cx="{lx + 5:.1f}" cy="37" r="5"/><text class="c-leg" x="{lx + 16:.1f}" y="41">{name}</text>')
        lx += 16 + chart._tw(name) + 18
    for t in yt:
        o.append(f'<line class="{"c-axis" if t == 0 else "c-grid"}" x1="{ml}" y1="{Y(t):.1f}" x2="{ml + pw}" y2="{Y(t):.1f}"/><text class="c-tick" x="{ml - 8}" y="{Y(t) + 4:.1f}" text-anchor="end">{t:g}</text>')
    for t in xt:
        o.append(f'<text class="c-tick" x="{X(t):.1f}" y="{mt + ph + 17}" text-anchor="middle">{t:g}</text>')
    o.append(f'<text class="c-tick" x="{ml + pw / 2}" y="{h - 6}" text-anchor="middle">{escape(xlabel)}</text><text class="c-tick" x="{ml}" y="{mt - 9}">{escape(ylabel)}</text>')
    path = f"M{X(front[0][1]):.1f},{Y(0):.1f} V{Y(front[0][2]):.1f}" + "".join(f" H{X(b[1]):.1f} V{Y(b[2]):.1f}" for b in front[1:]) + f" H{ml + pw:.1f}"
    o.append(f'<path d="{path}" class="b-none s-dim" stroke-width="1.5" stroke-dasharray="5 4"/>')
    on, turn = {p[0] for p in front}, [(X(front[0][1]), Y(0))]
    for _, x, y in front:                                  # 虚线的拐点：先横着走到这颗核的面积，再竖着上到它的速度
        turn += [(X(x), turn[-1][1]), (X(x), Y(y))]
    turn.append((ml + pw, turn[-1][1]))
    lines = [(min(a[0], b[0]) - 1, min(a[1], b[1]) - 1, max(a[0], b[0]) + 1, max(a[1], b[1]) + 1) for a, b in zip(turn, turn[1:])]
    where = place([(n, X(x), Y(y), n in on) for n, x, y in points], lines, [Y(t) for t in yt], [(ml - 24, Y(t) - 8, ml - 7, Y(t) + 6) for t in yt], ml - 12, ml + pw + mr)
    for name, x, y in sorted(points, key=lambda p: -p[2]):
        tx, ty, anchor = where[name]
        o.append(f'<circle class="c-dot c-f{1 if name in on else 2}" cx="{X(x):.1f}" cy="{Y(y):.1f}" r="6"/><text class="c-lab" x="{tx:.1f}" y="{ty:.1f}" text-anchor="{anchor}">{escape(name)}</text>')
        o.append(f'<circle class="c-hit" cx="{X(x):.1f}" cy="{Y(y):.1f}" r="13" tabindex="0" data-tip="{escape(name)}：{x:.1f} 千门，速度 {y:.2f}"/>')
    return "".join(o) + "</svg>", [p[0] for p in front]


@gen("perf_scatter")
def perf_scatter(pg, pos, kw, cap):
    d = big({k: v for k, v in kw.items() if k != "must"})["rows"]
    pts = [(r["name"], r["kge"], r["asic_speed"]) for r in d.values()]
    svg, front = front_chart(pts, title="sky130：面积和速度", xlabel="面积（千门，不算 RAM）", ylabel="速度（单周期是 1）")
    claim(kw, {"front": "、".join(front)})
    return chart_figure(pg, [svg], cap, ["核", "千门", "速度", "在线上"], [[escape(n), f"{x:.1f}", f"{y:.2f}", "是" if n in front else ""] for n, x, y in pts], ident="perf_scatter", src="make table")


@gen("perf_steps")
def perf_steps(pg, pos, kw, cap):
    """core_sys 一级一级加功能：CPI、频率、面积。"""
    rows = measured("make -s steps FLAGS=--json", HARD + ["cpu/sys/results/ladder.json"])["rows"]
    got = {}
    for k, r in enumerate(rows):
        got |= {f"{k}.step": r["step"], f"{k}.cpi": f"{r['cpi10']:.2f}", f"{k}.x": f"{r['cycles10']:.2f}", f"{k}.mhz": f"{r['mhz']:.1f}", f"{k}.speed": f"{r['speed']:.2f}", f"{k}.kge": f"{r['kge']:.1f}", f"{k}.bits": str(r["bits"])}
    claim(kw, got)
    out = [[escape(r["step"]), f"{r['cpi10']:.2f}", f"{r['cycles10']:.2f} 倍", f"{r['mhz']:.1f}", f"<b>{r['speed']:.2f} 倍</b>", f"{r['kge']:.1f}", f"{r['bits'] / 8192:.1f}" if r["bits"] else "—"] for r in rows]
    return under(table(["加到这一级为止", "CPI", "周期省到", "ECP5 MHz", "实际快到", "千门", "RAM（KiB）"], out, align="." + "r" * 6), cap, pg)


def race_time(d: dict, core: str, ns: float, mhz: float) -> float | None:
    """十个程序平均要几毫秒。存储器 2 ns 以内当个周期就到，再慢就等 ns × 频率 个周期，进一。"""
    r, wait = d["cores"][core], 0 if ns <= 2 else max(1, math.ceil(ns * mhz / 1000 - 1e-9))
    if wait and r["kind"] == "fixed":
        return None
    logs = []
    for y in r["cycles"]:
        pts = list(zip(d["waits"], y))
        a, b = next(((p, q) for p, q in zip(pts, pts[1:]) if wait <= q[0]), pts[-2:]) if len(pts) > 1 else (pts[0], None)
        logs.append(math.log(a[1] + (b[1] - a[1]) * (wait - a[0]) / (b[0] - a[0]) if b else a[1]))
    return math.exp(sum(logs) / len(logs)) / mhz / 1000


@gen("perf_data")
def perf_data(pg, pos, kw, cap):
    """部件 corerace 的数据：每颗核、每个程序、每种 latency 的周期数，和两种工艺上的频率。must="ecp5.2=ooo,dual,…"：从快到慢的名次。"""
    d, hard = measured("make -s widget FLAGS=--json"), measured("make -s table FLAGS=--json", HARD)["rows"]
    for c, r in d["cores"].items():
        r["mhz"] = {k: round(hard[c][k], 1) for k in ("ecp5", "sky130")}
    got = {}
    for k in ("ecp5", "sky130"):                           # 部件一打开、十个程序取平均时，读者会看到的名次。和部件里的 model() 同一个算法，另写一遍
        for ns in (2, 100):
            t = {c: ms for c, r in d["cores"].items() if (ms := race_time(d, c, ns, r["mhz"][k]))}
            got |= {f"{k}.{ns}": ",".join(sorted(t, key=t.get))} | {f"{k}.{ns}.{c}": f"{v:.2f}" for c, v in t.items()}
            got |= {f"{k}.{ns}.lead": f"{100 * (sorted(t.values())[1] / min(t.values()) - 1):.0f}"} if len(t) > 1 else {}
    claim(kw, got)
    return data_block("perf-data", d)


# ─────────────────────────── 分数 ───────────────────────────
class Two(float):
    """chart 只写一位小数。这里 3.01 和 2.98 要分得开，所以换成自己会写两位小数的数。"""
    def __format__(self, spec: str) -> str:
        return float.__format__(self, ",.2f")


@gen("perf_flags")
def perf_flags(pg, pos, kw, cap):
    d = measured("make -s flags FLAGS=--json")
    rows, bad = d["rows"], d["bad"]
    claim(kw, {f"cm.{k}": f"{r['cm']:.2f}" for k, r in enumerate(rows)} | {f"dh.{k}": f"{r['dmips']:.2f}" for k, r in enumerate(rows)} | {"bad.O2": f"{bad['-O2']:.2f}", "bad.O3": f"{bad['-O3']:.2f}", "ratio": f"{max(r['cm'] for r in rows) / min(r['cm'] for r in rows):.1f}"})
    short = [re.sub(r"^-O3 -funroll-all-loops.*", "-O3 再加五个选项", r["flags"]) for r in rows]
    a = chart.hbar_chart([(s, Two(r["cm"])) for s, r in zip(short, rows)], title="CoreMark/MHz", w=384, label_w=138)
    b = chart.hbar_chart([(s, Two(r["dmips"])) for s, r in zip(short, rows)] + [("-O2，不守规矩", Two(bad["-O2"])), ("-O3，不守规矩", Two(bad["-O3"]))], title="DMIPS/MHz", w=384, label_w=138, series=2)
    out = [[code(r["flags"]), f"{r['cm']:.3f}", f"{r['cm_insns']:,}", f"{r['cm_cpi']:.3f}", f"{r['dmips']:.3f}"] for r in rows] + [["两个文件合成一个、允许内联，" + code(o), "—", "—", "—", f"{v:.3f}"] for o, v in bad.items()]
    return chart_figure(pg, [a, b], cap, ["GCC 15.2，-march=rv32imac", "CoreMark/MHz", "十圈 CoreMark 的指令数", "CPI", "DMIPS/MHz"], out, ident="perf_flags", src="make flags")


# ─────────────────────────── Amdahl ───────────────────────────
@gen("perf_amdahl")
def perf_amdahl(pg, pos, kw, cap):
    """用一个程序画：换掉之前、上限、实际。数字全部来自 make amdahl。"""
    p = kw.get("p", "coremark")
    d = measured("make -s amdahl FLAGS=--json")["rows"]
    claim(kw, {f"{q}.{k}": f"{100 * r['part']:.1f}" if k == "part" else f"{r[k]:.2f}" for q, r in d.items() for k in ("part", "bound", "real")}
          | {f"{q}.use{k}": str(r["use"][k]) for q, r in d.items() for k in (0, 1)})
    r = d[p]
    f, x0, full = Fig(860, 232), 190, 560
    px = full / r["slow"]
    lines = [("慢的乘法器", r["slow"], r["wait"], "量出来的"), ("乘法完全不花时间", r["slow"] - r["wait"], 0, "算出来的上限"), ("换成快的乘法器", r["fast"], 0, "量出来的")]
    for k, (name, total, wait, how) in enumerate(lines):
        y = 34 + k * 62
        f.text(x0 - 14, y + 13, name, 13, "f-ink", anchor="end", weight=650)
        f.text(x0 - 14, y + 31, how, 11.5, "f-dim", anchor="end")
        w1 = (total - wait) * px
        f.box(x0, y, w1, 38, f"其余 {total - wait:,}", role="data", size=12.5, rx=5)
        if wait:
            f.box(x0 + w1, y, wait * px, 38, f"等乘法 {wait:,}", role="hot", size=12.5, rx=5)
        ratio = "" if k == 0 else f"快到 {r['slow'] / total:.2f} 倍"
        f.text(x0 + total * px + 10, y + 19, ratio, 13, "t-gold", anchor="start", weight=700)
    f.line(x0 + (r["slow"] - r["wait"]) * px, 24, x0 + (r["slow"] - r["wait"]) * px, 206, role="gold", width=1.4, dash=True)
    f.text(x0 + (r["slow"] - r["wait"]) * px, 218, "再怎么改乘法器，也过不了这条线", 12, "t-gold", weight=600)
    f.text(x0, 14, f"{p}，latency 10，单位是周期", 12, "f-ink2", anchor="start")
    out = [[code(q), f"{v['slow']:,}", f"{v['wait']:,}", f"{100 * v['part']:.1f} %", f"{v['bound']:.2f} 倍", f"{v['fast']:,}", f"<b>{v['real']:.2f} 倍</b>"] for q, v in d.items() if v["wait"]]
    return drawn(pg, f, "perf_amdahl", cap, "make amdahl") + table(["程序", "慢的乘法器，周期", "其中等乘除", "占", "上限", "换掉以后", "真的快到"], out, align="." + "r" * 6)


# ─────────────────────────── 一次完整的优化 ───────────────────────────
@gen("perf_case")
def perf_case(pg, pos, kw, cap):
    d = measured("make -s case FLAGS=--json")
    rows, base = d["rows"], d["rows"][0]["cycles"]
    got = {}
    for k, r in enumerate(rows):
        got |= {f"{k}.x": f"{base / r['cycles']:.2f}", f"{k}.cpi": f"{r['cpi']:.2f}", f"{k}.insns": str(r["insns"]), f"{k}.cycles": str(r["cycles"]), f"{k}.miss": str(r["miss"])}
        got |= {f"{k}.p{j}": f"{100 * x / r['cycles']:.0f}" for j, x in enumerate([r["insns"], *r["lost"]])}
        got |= {f"{k}.step": f"{rows[k - 1]['cycles'] / r['cycles']:.2f}"} if k else {}
    claim(kw, got)
    bars = [(f"{k}　{r['name']}", [x / 1000 for x in [r["insns"], *r["lost"]]]) for k, r in enumerate(rows)]
    out = [[f'<span style="white-space:nowrap">{k}　{escape(r["name"])}</span>', f"{r['cycles']:,}", f"{r['insns']:,}", f"{r['cpi']:.2f}", *(f"{100 * r['lost'][j] / r['cycles']:.0f} %" for j in (0, 2, 3)), f"{r['miss']:,}", f"<b>{base / r['cycles']:.2f} 倍</b>"] for k, r in enumerate(rows)]
    return chart_figure(pg, [chart.stack_hbar(bars, d["groups"], title="模糊一张 128 × 64 的图要多少个周期（单位：千，latency 10）", w=850, digits=0)], cap,
                        ["", "周期数", "指令数", "CPI", "猜错", "等数和部件", "存储器", "miss", "快到"], out, ident="perf_case", src="make case")


# ─────────────────────────── 数字怎样骗人 ───────────────────────────
@gen("perf_lies")
def perf_lies(pg, pos, kw, cap):
    """每一行：听上去的说法，和同一批数据的另一面。两边的数都从量出来的数据里现取。"""
    flags = measured("make -s flags FLAGS=--json")["rows"]
    means = measured("make -s means FLAGS=--json")
    race = measured("make -s race P=matmul FLAGS=--json")
    pair = measured("make -s pair FLAGS=--json")["mean"]
    lines = measured("make -s lines FLAGS=--json")
    case = measured("make -s case FLAGS=--json")["rows"]
    top = {t: measured(f"make -s top LAT={t} FLAGS=--json")["rows"] for t in (1, 30)}
    score = measured("make -s score FLAGS=--json", timeout=20000)
    cm = [r["cm"] for r in flags]
    mips = [100 * (race["trap"]["cpi"] / race["sys"]["cpi"] - 1), race["trap"]["cycles"] / race["sys"]["cycles"]]
    lost = {p: 100 * (y / x - 1) for p, (x, y) in lines["rows"].items()}
    a, b = "a_over_b", "b_over_a"
    claim(kw, {"mips": f"{mips[0]:.0f}", "real": f"{mips[1]:.1f}", "flags": f"{max(cm) / min(cm):.1f}", "list": f"{top[30]['list']['cpi'] / top[1]['list']['cpi']:.1f}", "rest": f"{100 * (lines['rest'] - 1):.1f}", "listline": f"{lost['list']:.0f}",
               "a": f"{100 * (means[a] - 1):.0f}", "b": f"{100 * (means[b] - 1):.0f}", "order": f"{pair['两样都加'] / pair['只加 D-cache']:.2f}", "printed": str(score["printed"]), "true": f"{score['per_second']:.1f}"})
    rows = [
        ["每秒执行的指令多了一成", f"同一个 {code('matmul')}：每个周期多完成 {mips[0]:.0f} % 的指令，跑完却快到 {mips[1]:.1f} 倍", "指令集不同，数条数没有意义", "[[#law|铁律]]"],
        ["CPI 从 1.07 变差到 1.17", f"同一张图：周期从 {case[2]['cycles']:,} 减到 {case[3]['cycles']:,}", "少做事，剩下的事平均更贵一点", "[[#case|一次完整的优化]]"],
        [f"我们的核有 {max(cm):.2f} CoreMark/MHz", f"同一颗核，换一组编译选项是 {min(cm):.2f}", "编译器和选项没有写", "[[#bench|CoreMark 和 Dhrystone]]"],
        [f"{code('list')} 的 CPI 是 {top[1]['list']['cpi']:.2f}", f"存储器的 latency 从 1 变成 30，就是 {top[30]['list']['cpi']:.2f}", "存储器多慢没有写", "[[#lat|存储器慢一点]]"],
        [f"I-cache 让它快到 {pair['只加 I-cache']:.2f} 倍", f"先加了 D-cache，再加它，是 {pair['两样都加'] / pair['只加 D-cache']:.2f} 倍", "和谁比没有写", "[[#pair|两样一起加]]"],
        [f"一行加长一倍，平均省 {-100 * (lines['mean'] - 1):.1f} % 的周期", f"不算 {code('copy')}，剩下的平均慢了 {100 * (lines['rest'] - 1):.1f} %；{code('matmul')}、{code('list')} 各慢约 {lost['list']:.0f} %", "平均数盖住了变慢的那几个", "[[#others|别的程序答不答应]]"],
        [f"乙比甲平均慢 {100 * (means[b] - 1):.0f} %", f"换一个方向除，甲比乙平均慢 {100 * (means[a] - 1):.0f} %：同一批数据", "比值不能用算术平均", "[[#means|四种平均数]]"],
        [f"程序自己打印：每秒 {score['printed']} 圈", f"真的是 {score['per_second']:.1f} 圈：它把 {score['seconds']:.2f} 秒当成 {score['printed_secs']} 秒", "时间取了整", "[[#bench|CoreMark 和 Dhrystone]]"],
    ]
    return under(table(["听上去", "同一批数据的另一面", "毛病", "在哪里量的"], [[markup.inline(c, pg) if "[[" in c else c for c in r] for r in rows], align="...."), cap, pg)
