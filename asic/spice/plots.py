#!/usr/bin/env python3
"""把实验结果画成曲线，存成能用浏览器打开的网页（书里的曲线图也是这些函数画的）。

    python3 plots.py inv_dc        运行 inv_dc.sp，画传输曲线 → build/plot_inv_dc.html（make plot-inv_dc）
    python3 plots.py --list        有哪些可以画

每一项是：要运行的命令、它写出的数据文件、画图的函数。画图的函数拿到（命令的输出，读数据文件的函数），返回 (几张 SVG, 表头, 表格行)。
"""
from __future__ import annotations

import json
import math
import subprocess
import sys

from xyplot import num, page, si, xy

N, PMOS, IN, OUT = 1, 2, 3, 1                # 颜色：N 管 / 下降 / 输出用蓝，P 管 / 上升用橙，输入用绿


def scaled(xs, k):
    return [x * k for x in xs]


def sample(xs, step_count: int = 12) -> list[int]:
    """数据表里只列十来行：等间隔取下标。"""
    n = len(xs)
    return sorted({round(i * (n - 1) / step_count) for i in range(step_count + 1)})


# ── 一只晶体管 ──
def fets(out, data):
    x, n, p = data("fets_drain.txt")
    cuts = [k for k in range(1, len(x)) if x[k] < x[k - 1]]
    runs = list(zip([0] + cuts, cuts + [len(x)]))
    vg = [0.6, 0.9, 1.2, 1.5, 1.8]
    fam = [(f"栅压 {v} V", x[a:b], scaled(n[a:b], 1e6), {"color": f"q{k + 3}", "label": f"{v} V", "dy": -4 if v == 0.9 else 5 if v == 0.6 else 0}) for k, (v, (a, b)) in enumerate(zip(vg, runs))]
    a = xy(fam, title="N 管（0.65 µm）：每条线是一个栅压", xlabel="漏极电压 V", ylabel="电流 µA", w=400, legend=False, xname="漏压 {} V", yname="电流 {} µA")
    g, gn, gp = data("fets_gate.txt")
    b = xy([("N 管 0.65 µm", g, gn), ("P 管 1 µm", g, gp)], title="漏压 1.8 V 时的电流，纵轴取对数", xlabel="栅极电压 V（P 管：比电源低多少）", ylabel="电流", w=420, ylog=True, ylim=(1e-14, 1e-3),
           xname="栅压 {} V", yfmt=si("A"), yticks=[1e-14, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4], notes=[(0.68, 6e-12, "栅压是 0，电流不是 0"), (0.68, 6e-13, "每降 88 mV 才小十倍")])
    rows = [[f"{g[k]:.2f} V", si("A")(gn[k]), si("A")(gp[k])] for k in range(0, len(g), 15)]
    return [a, b], ["栅压（漏压 1.8 V）", "N 管", "P 管"], rows


# ── 反相器的传输曲线 ──
def inv_dc(out, data):
    x, y, i, _ = data("inv_dc.txt")
    m = {k: float(v) for k, v in __import__("re").findall(r"^(v\w+)\s+=\s+(\S+)", out, __import__("re").M)}
    a = xy([("输出 y", x, y, {"color": OUT}), ("y = a", [0, 1.8], [0, 1.8], {"color": "c-axis", "hide": True})], title="输出电压", xlabel="输入电压 V", ylabel="V", w=430, h=330, legend=False, xname="输入 {} V", yname="{} V",
           ylim=(0, 1.86), vlines=[(m["vil"], "vil"), (m["vih"], "vih")], notes=[(1.0, 0.68, f"翻转点 {m['vm']:.2f} V"), (0.05, 1.62, "输入在这一段算 0"), (1.78, 0.25, "输入在这一段算 1", "end")])
    b = xy([("电源电流", x, scaled(i, 1e6), {"color": PMOS})], title="从电源直通到地的电流", xlabel="输入电压 V", ylabel="µA", w=380, h=330, xname="输入 {} V", yname="{} µA")
    return [a, b], ["输入 V", "输出 V", "电源电流 A"], [[f"{x[k]:.2f}", f"{y[k]:.4f}", num(i[k])] for k in range(0, len(x), 24)]


# ── 延迟怎么量 ──
def inv_tran(out, data):
    t, a, y = data("inv_tran.txt")
    t = scaled(t, 1e12)

    def cross(v, level, up, after=0.0):
        for k in range(1, len(t)):
            if t[k] > after and ((v[k - 1] < level <= v[k]) if up else (v[k - 1] > level >= v[k])):
                return t[k - 1] + (t[k] - t[k - 1]) * (level - v[k - 1]) / (v[k] - v[k - 1])
        return None
    a50, y50 = cross(a, 0.9, True), cross(y, 0.9, False)
    y80, y20 = cross(y, 1.44, False), cross(y, 0.36, False)
    left = xy([("输入 a", t, a, {"color": IN}), ("输出 y", t, y, {"color": OUT})], title="输出下降：N 管在放电", xlabel="时间 ps", ylabel="V", xlim=(80, 320), ylim=(0, 1.9), w=420, h=320, xname="{} ps", yname="{} V",
              hlines=[(1.44, "80%"), (0.9, "50%"), (0.36, "20%")], spans=[(a50, y50, 1.12, f"延迟 {y50 - a50:.1f} ps", "r"), (y80, y20, 0.12, f"{y20 - y80:.1f} ps", "l")])
    b50, z50 = cross(a, 0.9, False, 900), cross(y, 0.9, True, 900)
    z20, z80 = cross(y, 0.36, True, 900), cross(y, 1.44, True, 900)
    right = xy([("输入 a", t, a, {"color": IN}), ("输出 y", t, y, {"color": OUT})], title="输出上升：P 管在充电", xlabel="时间 ps", ylabel="V", xlim=(1070, 1370), ylim=(0, 1.9), w=420, h=320, xname="{} ps", yname="{} V",
               hlines=[(1.44, "80%"), (0.9, "50%"), (0.36, "20%")], spans=[(b50, z50, 0.68, f"延迟 {z50 - b50:.1f} ps", "r"), (z20, z80, 1.62, f"转换时间 {z80 - z20:.1f} ps")])
    rows = [["下降", f"{a50:.1f}", f"{y50:.1f}", f"{y50 - a50:.1f}", f"{y20 - y80:.1f}"], ["上升", f"{b50:.1f}", f"{z50:.1f}", f"{z50 - b50:.1f}", f"{z80 - z20:.1f}"]]
    return [left, right], ["输出", "输入过 50%（ps）", "输出过 50%（ps）", "延迟（ps）", "转换时间（ps）"], rows


# ── 延迟表：点是仿真，线是库 ──
def char(out, data):
    d = json.loads(out)
    svgs, rows = [], []
    c = scaled(d["loads"], 1000)
    for name, title in (("cell_fall", "下降延迟"), ("cell_rise", "上升延迟")):
        ss = []
        for i, q in ((1, "q3"), (4, "q5"), (6, "q7")):
            s = f"输入 {1000 * d['slews'][i]:.0f} ps"
            ss.append((s, c, scaled(d["lib"][name][i], 1000), {"color": q}))
            ss.append((s + " 仿真", c, scaled(d["spice"][name][i], 1000), {"color": q, "only_dots": True, "hide": True}))
            rows += [[title, s, f"{c[j]:.1f}", f"{1000 * d['spice'][name][i][j]:.1f}", f"{1000 * d['lib'][name][i][j]:.1f}"] for j in range(7)]
        svgs.append(xy(ss, title=f"{title}：点是仿真，线是库里的表", xlabel="负载 fF", ylabel="ps", w=430, h=320, xlim=(0, 185), xname="负载 {} fF", yname="{} ps"))
    return svgs, ["", "输入转换时间", "负载 fF", "仿真 ps", "库里 ps"], rows


# ── 环形振荡器 ──
def ring(out, data):
    t, *v = data("ring.txt")
    t = scaled(t, 1e12)
    s = xy([(f"节点 {k}", t, v[k], {"color": k + 1}) for k in range(3)], title="相邻的三个节点", xlabel="时间 ps", ylabel="V", w=840, h=250, xlim=(800, 2400), ylim=(-0.15, 2.0), hits=40, xname="{} ps", yname="{} V")
    return [s], ["时间 ps", "节点 0", "节点 1", "节点 2"], [[f"{t[k]:.0f}"] + [f"{x[k]:.2f}" for x in v] for k in range(800, 1601, 50)]


# ── P 管做多宽 ──
def size(out, data):
    r = json.loads(out)
    w = [x["wp"] for x in r]
    s = xy([("上升", w, [x["rise"] for x in r], {"color": PMOS, "dots": True}), ("下降", w, [x["fall"] for x in r], {"color": N, "dots": True}), ("平均（FO4）", w, [x["fo4"] for x in r], {"color": 3, "dots": True})],
           title="每级带四个和自己一样的反相器，N 管 0.65 µm", xlabel="P 管宽 µm", ylabel="延迟 ps", w=520, h=300, xlim=(0.3, 4.3), ylim=(0, 115), xname="P 管 {} µm", yname="{} ps")
    return [s], ["P 管宽 µm", "上升 ps", "下降 ps", "平均 ps"], [[f"{x['wp']:.2f}", f"{x['rise']:.1f}", f"{x['fall']:.1f}", f"{x['fo4']:.1f}"] for x in r]


# ── 触发器 ──
def setup(out, data):
    both = [json.loads(t) for t in out.strip().splitlines()]
    ss, rows = [], []
    for d, name, c in zip(both, ("D 下降", "D 上升"), (N, PMOS)):
        pts = sorted((x, v) for x, v in zip(d["x"], d["d"]) if v)
        ss.append((name, [p[0] for p in pts], [p[1] for p in pts], {"color": c, "dots": True}))
        rows += [[name, f"{x:.1f}", f"{v:.1f}"] for x, v in pts[::-1]]
    top = 1.1 * both[0]["nominal"]
    s = xy(ss, title="D 离时钟沿越近，时钟到 Q 越慢", xlabel="D 比时钟沿早多少 ps", ylabel="时钟到 Q（ps）", w=600, h=320, xlim=(30, 205), ylim=(240, 500), hlines=[(top, "多 10%")], xname="早 {} ps", yname="{} ps")
    return [s], ["", "提前量 ps", "时钟到 Q ps"], rows


def meta(out, data):
    d = json.loads(out)
    g = d["gaps"]
    pick = [0, 2, 3, 4, 5, 6, 7]
    fan = []
    for j, k in enumerate(pick):
        t, q, m = data(f"meta{k}.txt")
        fan.append((f"早 {num(g[k])} ps", [1e12 * x - 1800 for x in t], q, {"color": f"q{min(7, j + 2)}" if j < 6 else "s2"}))
    a = xy(fan, title="Q 的波形：离临界点越近，拖得越久", xlabel="时钟沿之后 ps", ylabel="V", w=430, h=330, xlim=(0, 1000), ylim=(0, 1.95), xname="{} ps", yname="{} V", legend=False,
           notes=[(245, 0.25, "早 40 ps", "end"), (765, 0.9, "早 1/256 ps")])
    b = xy([("拟合", [g[-1], 1], [d["d"][3] + d["tau"] * math.log(1 / g[-1]), d["d"][3]], {"color": 2, "hide": True}),
            ("时钟到 Q", g, d["d"], {"color": 1, "only_dots": True, "hide": True})], title="横轴取对数，就成了一条直线", xlabel="比临界点早多少 ps", ylabel="时钟到 Q（ps）", w=410, h=330,
           xlog=True, xlim=(0.002, 60), xticks=[0.01, 0.1, 1, 10], ylim=(200, 800), xname="早 {} ps", yname="{} ps", notes=[(0.003, 380, f"斜率给出 τ = {d['tau']:.0f} ps")])
    return [a, b], ["比临界点早 ps", "时钟到 Q ps"], [[num(x), f"{y:.1f}"] for x, y in zip(g, d["d"])]


# ── 漏电 ──
def leak(out, data):
    d = json.loads(out)
    t = d["temps"]
    avg = {c: [(a + b) / 2 * 1e-9 for a, b in r] for c, r in d["rows"].items()}
    names = {"ff": "ff（快）", "tt": "tt（典型）", "ss": "ss（慢）"}
    s = xy([(names[c], t, avg[c], {"color": k + 1, "dots": True, "label": c}) for k, c in enumerate(("ff", "tt", "ss"))], title="inv_1 的漏电功耗，1.8 V，两种输入状态的平均", xlabel="温度 °C", ylabel="功耗", w=560, h=320,
           ylog=True, ylim=(1e-13, 1e-7), xname="{} °C", yfmt=si("W"), xticks=[-40, -20, 0, 25, 50, 75, 100, 125], legend=False)
    return [s], ["温度 °C", "ff", "tt", "ss"], [[str(x)] + [si("W")(avg[c][k]) for c in ("ff", "tt", "ss")] for k, x in enumerate(t)]


# ── SRAM ──
def sram(out, data):
    d = json.loads(out)
    svgs, rows = [], []
    for mode, zh in (("hold", "保持：字线关着"), ("read", "读：字线打开，两条位线都在 1.8 V")):
        x, y, (side, bx, by) = d[mode]["x"], d[mode]["y"], d[mode]["box"]
        svg = xy([("左边的反相器", x, y, {"color": 1}), ("右边的反相器", y, x, {"color": 2})], title=zh, xlabel="q 的电压 V", ylabel="qb 的电压 V", w=410, h=410, ylim=(0, 1.86), xlim=(0, 1.86), xname="q {} V", yname="qb {} V",
                 boxes=[(bx, by, bx + side, by + side, f"{1000 * side:.0f} mV")])
        svgs.append(svg)
        rows += [[zh.split("：")[0], f"{x[k]:.2f}", f"{y[k]:.3f}"] for k in range(0, len(x), 15)]
    return svgs, ["", "输入 V", "输出 V"], rows


# ── 能量与电压 ──
def energy(out, data):
    r = json.loads(out)
    v, e, d = zip(*r)
    e0, d0 = next((b, c) for a, b, c in r if a == 1.8)
    a = xy([("1.8 V 的值 × (V / 1.8)²", [0.8 + k * 0.0575 for k in range(21)], [e0 * ((0.8 + k * 0.0575) / 1.8) ** 2 for k in range(21)], {"color": 2}), ("仿真", v, e, {"color": 1, "only_dots": True})],
           title="一次来回的能量", xlabel="电源电压 V", ylabel="fJ", w=420, h=310, xlim=(0.75, 2), xname="{} V", yname="{} fJ")
    b = xy([("FO4", v, d, {"color": 1, "dots": True})], title="FO4 延迟（纵轴取对数）", xlabel="电源电压 V", ylabel="ps", w=400, h=310, ylog=True, ylim=(50, 5000), yticks=[50, 100, 200, 500, 1000, 2000, 5000], xlim=(0.75, 2),
           xname="{} V", yname="{} ps")
    return [a, b], ["电压 V", "能量 fJ", "是 1.8 V 的", "FO4 ps", "是 1.8 V 的"], [[f"{x:.2f}", f"{y:.1f}", f"{y / e0:.2f}", f"{z:.0f}", f"{z / d0:.2f}"] for x, y, z in r]


# 名字: (命令, 它写出的数据文件, 画图的函数, 结果依赖的源文件——网页的构建脚本据此判断要不要重跑)
PLOTS = {
    "fets": ("make -s fets", ["fets_drain.txt", "fets_gate.txt"], fets, ["fets.sp"]),
    "inv_dc": ("make -s inv_dc", ["inv_dc.txt"], inv_dc, ["inv_dc.sp"]),
    "inv_tran": ("make -s inv_tran", ["inv_tran.txt"], inv_tran, ["inv_tran.sp"]),
    "char": ("python3 -B char.py inv_1 --json", [], char, ["char.py"]),
    "ring": ("python3 -B chain.py ring 11", ["ring.txt"], ring, ["chain.py"]),
    "size": ("python3 -B sizing.py speed --json", [], size, ["sizing.py"]),
    "setup": ("python3 -B ff.py setup fall --json && python3 -B ff.py setup rise --json", [], setup, ["ff.py"]),
    "meta": ("python3 -B ff.py meta --json", [f"meta{k}.txt" for k in range(8)], meta, ["ff.py"]),
    "leak": ("python3 -B leak.py temp --json", [], leak, ["leak.py"]),
    "sram": ("python3 -B sram.py butterfly --json", [], sram, ["sram.py"]),
    "energy": ("python3 -B energy.py vdd --json", [], energy, ["energy.py", "chain.py"]),
}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in PLOTS:
        print(__doc__ + "\n可以画的：" + " ".join(PLOTS))
        return 0 if argv[:1] == ["--list"] else 2
    from spicelib import B, HERE, Result
    cmd, _, draw, _ = PLOTS[argv[0]]
    p = subprocess.run(cmd, shell=True, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(p.stdout)
    svgs, _, _ = draw(p.stdout, Result.data)
    page(str(B / f"plot_{argv[0]}.html"), svgs)
    print(f"曲线画在 build/plot_{argv[0]}.html，用浏览器打开")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
