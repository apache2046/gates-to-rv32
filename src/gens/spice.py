"""spice 一章的数据图。画图的代码就是 asic/spice/plots.py（读者用 make plot-… 画的是同一份），这里只负责运行、取数据、套上图注。"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import chart
import runner
from genlib import chart_figure, data_block, gen

HERE = Path(__file__).resolve().parents[2] / "asic" / "spice"
sys.path.insert(0, str(HERE))
import plots  # noqa: E402

sys.path.remove(str(HERE))

BASE = ["spicelib.py", "cells.py", ".spiceinit"]


def scope(*files: str) -> list[str]:
    return [f"asic/spice/{f}" for f in [*BASE, *files]]


def spice(cmd: str, *files: str, save: tuple[str, ...] = ()) -> runner.Result:
    """在 asic/spice 里运行；只有点名的文件变了才重跑。"""
    r = runner.run(cmd, "asic/spice", save=[f"build/{f}" for f in save], scope=scope(*files))
    if r.rc:
        raise RuntimeError(f"{cmd} 返回 {r.rc}\n{r.out[-1500:]}")
    return r


def columns(r: runner.Result, name: str) -> list[list[float]]:
    lines = [[float(x) for x in t.split()] for t in r.files[f"build/{name}"].read_text().splitlines() if t.strip()]
    cols = list(zip(*lines))
    return [list(cols[0])] + [list(c) for c in cols[1::2]]


@gen("spice_plot")
def spice_plot(pg, pos, kw, cap):
    """@gen spice_plot 名字 :: 图注　　名字见 plots.PLOTS"""
    cmd, files, draw, src = plots.PLOTS[pos[0]]
    r = spice(cmd, *src, save=tuple(files))
    svgs, head, rows = draw(r.out, lambda name: columns(r, name))
    return chart_figure(pg, svgs, cap, head, rows, ident=f"spice_{pos[0]}")


# ───────────────────────── 部件用的数据 ─────────────────────────
def sig(x: float, n: int = 4) -> float:
    return float(f"{x:.{n}g}")


@gen("spice_data")
def spice_data(pg, pos, kw, cap):
    """@gen spice_data vtc|edge：把事先扫好的数据嵌进页面，给 src/widgets/spice_*.js 用。"""
    if pos[0] == "vtc":
        d = json.loads(spice("python3 -B sizing.py --data", "sizing.py").out)
        rows = [{"vm": sig(r["vm"]), "vil": sig(r["vil"]), "voh": sig(r["voh"]), "vih": sig(r["vih"]), "vol": sig(r["vol"], 3), "imax": sig(r["imax"], 3),
                 "curve": [sig(a) for a in r["curve"]], "amps": [round(a, 2) for a in r["amps"]]} for r in d["rows"]]
        return data_block("spice-vtc-data", {"widths": d["widths"], "volts": d["volts"], "levels": d["levels"], "rows": rows})
    d = json.loads(spice("python3 -B ff.py --data", "ff.py").out)
    return data_block("spice-edge-data", d)


# ───────────────────────── 误差图、堆叠、工艺角、SRAM 的分布 ─────────────────────────
@gen("spice_error")
def spice_error(pg, pos, kw, cap):
    """整张 7 × 7 表和库逐格相比。"""
    d = json.loads(spice("python3 -B char.py inv_1 --json", "char.py").out)
    xl = [f"{1000 * c:.1f}" for c in d["loads"]]
    yl = [f"{1000 * s:.0f}" for s in d["slews"]]
    svgs, rows = [], []
    for name, zh in (("cell_fall", "下降延迟"), ("cell_rise", "上升延迟")):
        err = [[100 * (a / b - 1) for a, b in zip(x, y)] for x, y in zip(d["spice"][name], d["lib"][name])]
        svgs.append(heat(f"{zh}：仿真比库里多百分之几", err, d["lib"][name], xl, yl))
        rows += [[zh, f"{yl[i]} ps", f"{xl[j]} fF", f"{1000 * d['spice'][name][i][j]:.1f}", f"{1000 * d['lib'][name][i][j]:.1f}", f"{err[i][j]:+.1f}%"] for i in range(7) for j in range(7)]
    return chart_figure(pg, svgs, cap, ["", "输入转换时间", "负载", "仿真 ps", "库里 ps", "相差"], rows, ident="spice_error")


def heat(title, err, ref, xl, yl) -> str:
    """误差图：慢是橙色，快是蓝色，越深差得越多；格子里写百分数。库里不到 20 ps 的格子留白。"""
    cw, ch, L, T = 49, 30, 46, 62
    w, h = L + 7 * cw + 6, T + 7 * ch + 34
    o = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}"><text class="c-title" x="6" y="17">{title}</text>',
         f'<text class="c-tick" x="6" y="38">输入转换时间 ps ↓　　负载 fF →</text>']
    for j, s in enumerate(xl):
        o.append(f'<text class="c-tick" x="{L + (j + .5) * cw}" y="{T - 7}" text-anchor="middle">{s}</text>')
    for i, s in enumerate(yl):
        o.append(f'<text class="c-tick" x="{L - 6}" y="{T + (i + .5) * ch + 4}" text-anchor="end">{s}</text>')
        for j in range(7):
            e, small = err[i][j], ref[i][j] < 0.02
            k = min(abs(e) / 8, 1)
            fill = "none" if small else f"var(--{'s2' if e > 0 else 's1'})"
            tip = f"输入 {s} ps，负载 {xl[j]} fF：相差 {e:+.1f}%" + ("（库里不到 20 ps，百分数没有意义）" if small else "")
            o.append(f'<rect x="{L + j * cw + 1}" y="{T + i * ch + 1}" width="{cw - 2}" height="{ch - 2}" rx="4" style="fill:{fill};fill-opacity:{0.06 + 0.5 * k:.2f};stroke:var(--c-grid)" data-tip="{tip}" tabindex="0"/>')
            o.append(f'<text class="c-lab" x="{L + (j + .5) * cw}" y="{T + (i + .5) * ch + 4}" text-anchor="middle" style="pointer-events:none">{"–" if small else f"{e:+.1f}".replace("-", "−")}</text>')
    o.append(f'<text class="c-tick" x="{L}" y="{h - 10}">蓝色：仿真更快　橙色：仿真更慢　–：库里不到 20 ps，不比</text></svg>')
    return "".join(o)


@gen("spice_stack_plot")
def spice_stack_plot(pg, pos, kw, cap):
    d = json.loads(spice("python3 -B stack.py --json", "stack.py", "char.py").out)
    d = [r for r in d if r["where"] != "靠输出"]
    names = [r["cell"].split("_")[0] for r in d]
    rows = [[r["cell"], r["pin"], f"{r['spice'][0]:.1f}", f"{r['lib'][0]:.1f}", f"{r['spice'][1]:.1f}", f"{r['lib'][1]:.1f}"] for r in d]
    svg = chart.group_col(names, [("输出下降（N 管拉）", [r["spice"][0] for r in d]), ("输出上升（P 管拉）", [r["spice"][1] for r in d])], title="同样的输入斜率和负载，不同门的延迟", unit=" ps", pw=620, h=290, digits=0)
    return chart_figure(pg, [svg], cap, ["单元", "翻转的输入", "下降，仿真 ps", "下降，库里 ps", "上升，仿真 ps", "上升，库里 ps"], rows, ident="spice_stack_plot")


@gen("spice_pvt")
def spice_pvt(pg, pos, kw, cap):
    d = json.loads(spice("python3 -B chain.py pvt --json", "chain.py").out)
    lab = [f"{c}　{v:.2f} V　{t:g} °C".replace("-", "−") for c, v, t, _ in d]
    base = d[0][3]["fo4"]
    rows = [[n, f"{r['rise']:.1f}", f"{r['fall']:.1f}", f"{r['fo4']:.1f}", f"{r['fo4'] / base:.2f}"] for n, (_, _, _, r) in zip(lab, d)]
    svg = chart.hbar_chart([(n, round(r["fo4"])) for n, (*_, r) in zip(lab, d)], title="inv_1 的 FO4 延迟", unit=" ps", w=700)
    return chart_figure(pg, [svg], cap, ["条件", "上升 ps", "下降 ps", "FO4 ps", "倍数"], rows, ident="spice_pvt")


@gen("spice_mc")
def spice_mc(pg, pos, kw, cap):
    d = json.loads(spice("python3 -B sram.py mc 200 --json", "sram.py").out)
    v = [1000 * x for x in d["snm"]]
    lo, step = math.floor(min(v) / 10) * 10, 10
    n = int((max(v) - lo) // step) + 1
    cnt = [sum(lo + k * step <= x < lo + (k + 1) * step for x in v) for k in range(n)]
    lab = [f"{lo + k * step}" for k in range(n)]
    svg = chart.col_chart(cnt, lab, title="200 个位元，每根柱子宽 10 mV", xlabel="读噪声容限 mV", unit=" 个", pw=560, h=250)
    return chart_figure(pg, [svg], cap, ["读噪声容限（mV，从）", "位元个数"], [[a, str(b)] for a, b in zip(lab, cnt)], ident="spice_mc")
